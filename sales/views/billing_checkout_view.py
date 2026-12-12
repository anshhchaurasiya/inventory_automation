from decimal import Decimal
from django.db import transaction
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q, Sum, F, DecimalField, ExpressionWrapper
from django.shortcuts import render, get_object_or_404,redirect

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework import status

from inventory.models import Product

from sales.models import Cart
from sales.models import CartItem
from sales.models import Purchase
from sales.models import PurchaseItem

from sales.serializer import PurchaseSerializer,ProductSearchSerializer,AddToCartSerializer,CartItemSerializer,PurchaseItemSerializer
from sales.serializer import UpdateCartSerializer,CustomerDetailsSerializer,CheckoutSerializer

import json
from django.http import JsonResponse



@api_view(['POST'])
@permission_classes([IsAuthenticated])
def checkout(request):

    serializer = CheckoutSerializer(data=request.data)

    serializer.is_valid(raise_exception=True)

    if not serializer.validated_data.get('confirm_checkout', True):
        return Response(
            {
                "status": "error",
                "message": "Checkout was not confirmed"
            },
            status=status.HTTP_400_BAD_REQUEST
        )

    # Validate customer details
    customer_details_serializer = CustomerDetailsSerializer(
        data=request.data
    )

    customer_details_serializer.is_valid(raise_exception=True)
    payment_method=customer_details_serializer.validated_data['payment_method']
    
    with transaction.atomic():

        # Get user's cart
        cart = Cart.objects.filter(
            user=request.user
        ).first()

        if not cart:
            return Response(
                {
                    "status": "error",
                    "message": "Cart not found"
                },
                status=status.HTTP_404_NOT_FOUND
            )

        # Lock cart
        cart = Cart.objects.select_for_update().get(
            pk=cart.pk
        )

        # Get and lock cart items
        cart_items = list(
            CartItem.objects.select_for_update()
            .filter(cart=cart)
            .order_by('product_id')
        )

        if not cart_items:
            return Response(
                {
                    "status": "error",
                    "message": "Your cart is empty"
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Lock all required product rows
        product_ids = [
            item.product_id for item in cart_items
        ]

        products = Product.objects.select_for_update().filter(
            id__in=product_ids
        ).order_by('id')

        product_map = {
            product.id: product for product in products
        }

        # Initialize totals
        total_quantity = 0
        total_price = Decimal("0.00")
        total_discount = Decimal("0.00")
        final_price = Decimal("0.00")

        purchase_items = []

        # Validate stock and calculate totals
        for item in cart_items:

            product = product_map.get(item.product_id)

            if not product:
                return Response(
                    {
                        "status": "error",
                        "message": "A product in your cart no longer exists"
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            if item.quantity > product.stock_quantity:
                return Response(
                    {
                        "status": "error",
                        "message": "Insufficient stock during checkout",
                        "product": product.name,
                        "requested_quantity": item.quantity,
                        "available_stock": product.stock_quantity
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Total quantity
            total_quantity += item.quantity

            # Original price (MRP)
            total_price += product.MRP * item.quantity

            # Discount amount
            discount = product.MRP - item.discounted_price

            total_discount += discount * item.quantity

            # Final selling price
            final_price += item.discounted_price * item.quantity

            purchase_items.append(
                {
                    "product": product,
                    "quantity": item.quantity,
                    "unit_price": product.MRP,
                    "discounted_price": item.discounted_price
                }
            )

        # Create purchase
        purchase = Purchase.objects.create(
            user=request.user,
            total_amount=final_price,
            status='Completed',
            outlet_id=request.user.outlet_id,
            payment_method=payment_method
        )

        purchase_item_objects = []

        # Deduct stock and prepare purchase items
        for item_data in purchase_items:

            product = item_data['product']

            product.stock_quantity -= item_data['quantity']

            product.save(
                update_fields=['stock_quantity']
            )

            purchase_item_objects.append(
                PurchaseItem(
                    purchase=purchase,
                    product=product,
                    quantity=item_data['quantity'],
                    unit_price=item_data['unit_price'],
                    discounted_price=item_data['discounted_price']
                )
            )

        # Bulk create purchase items
        PurchaseItem.objects.bulk_create(
            purchase_item_objects
        )

        # Save customer details against purchase
        customer_details_serializer.save(
            purchase=purchase
        )

        # Clear cart after successful checkout
        CartItem.objects.filter(
            cart=cart
        ).delete()

    # Prepare purchase response
    purchase_serializer = PurchaseSerializer(purchase)

    data = dict(purchase_serializer.data) | dict(request.data)

    data.update({
        'total_quantity': total_quantity,
        'total_price': str(total_price),
        'total_discount': str(total_discount),
        'final_price': str(final_price),
        'customer_details': customer_details_serializer.data
    })

    return Response(
        {
            "status": "success",
            "message": "Purchase created successfully",
            "data": data
        },
        status=status.HTTP_201_CREATED
    )


@login_required()
def invoice_page(request):
    return render(request, "sales/invoice.html")