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





from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from decimal import Decimal

from sales.models.Cart import Cart


@login_required()
def customer_details(request):

    cart = Cart.objects.filter(
        user=request.user
    ).first()

    total_quantity = 0
    total_price = Decimal('0.00')
    total_discount = Decimal('0.00')
    final_price = Decimal('0.00')

    if cart:

        cart_items = cart.items.select_related('product').all()

        for item in cart_items:

            total_quantity += item.quantity

            total_price += item.quantity * item.product.MRP

            total_discount += item.quantity * (
                item.product.MRP - item.discounted_price
            )

        final_price = total_price - total_discount

    context = {
        'total_quantity': total_quantity,
        'total_price': total_price,
        'total_discount': total_discount,
        'final_price': final_price
    }

    return render(
        request,
        "sales/customer_form.html",
        context
    )



@login_required()
def invoice_page(request):
    return render(request, "sales/invoice.html")

# =====================================================
# HTML CART PAGE
# =====================================================

@login_required
def cart_page(request):
    return render(request, 'sales/cart.html')


# =====================================================
# PRODUCT SEARCH
# =====================================================

@api_view(['GET'])
@permission_classes([AllowAny])
def search_product(request):

    query = request.query_params.get('q', '').strip()

    if not query:
        return Response(
            {
                "status": "error",
                "message": "Please enter product name or SKU"
            },
            status=status.HTTP_400_BAD_REQUEST
        )

    products = Product.objects.filter(
        Q(name__icontains=query) |
        Q(sku__iexact=query)
    ).order_by('name').distinct()

    if not products.exists():
        return Response(
            {
                "status": "error",
                "message": "Product not found"
            },
            status=status.HTTP_404_NOT_FOUND
        )

    serializer = ProductSearchSerializer(
        products,
        many=True
    )

    return Response(
        {
            "status": "success",
            "message": "Products found",
            "data": serializer.data
        },
        status=status.HTTP_200_OK
    )


# =====================================================
# ADD TO CART
# =====================================================
@login_required
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def add_to_cart(request):

    serializer = AddToCartSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            {
                "status": "error",
                "errors": serializer.errors
            },
            status=status.HTTP_400_BAD_REQUEST
        )

    product_id = serializer.validated_data['product_id']
    quantity = serializer.validated_data['quantity']

    with transaction.atomic():

        # Create cart if it does not exist
        cart, created = Cart.objects.get_or_create(
            user=request.user
        )

        # Lock cart row
        cart = Cart.objects.select_for_update().get(
            pk=cart.pk
        )

        # Lock product row
        try:
            product = Product.objects.select_for_update().get(
                id=product_id
            )
        except Product.DoesNotExist:
            return Response(
                {
                    "status": "error",
                    "message": "Product not found"
                },
                status=status.HTTP_404_NOT_FOUND
            )

        if product.stock_quantity <= 0:
            return Response(
                {
                    "status": "error",
                    "message": "Product is out of stock"
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Find existing cart item
        cart_item = CartItem.objects.select_for_update().filter(
            cart=cart,
            product=product
        ).first()

        if cart_item:

            new_quantity = cart_item.quantity + quantity

            if new_quantity > product.stock_quantity:
                return Response(
                    {
                        "status": "error",
                        "message": "Insufficient stock",
                        "available_stock": product.stock_quantity,
                        "cart_quantity": cart_item.quantity
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            cart_item.quantity = new_quantity
            cart_item.save(update_fields=['quantity'])

        else:

            if quantity > product.stock_quantity:
                return Response(
                    {
                        "status": "error",
                        "message": "Insufficient stock",
                        "available_stock": product.stock_quantity
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            cart_item = CartItem.objects.create(
                cart=cart,
                product=product,
                quantity=quantity
            )

    return Response(
        {
            "status": "success",
            "message": "Product added to cart",
            "product": product.name,
            "cart_quantity": cart_item.quantity
        },
        status=status.HTTP_200_OK
    )


# =====================================================
# GET CART
# =====================================================

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_cart(request):

    cart = Cart.objects.filter(
        user=request.user
    ).first()

    if not cart:
        return Response(
            {
                "status": "success",
                "message": "Cart is empty",
                "data": {
                    "items": [],
                    "total_amount": Decimal("0.00")
                }
            },
            status=status.HTTP_200_OK
        )

    cart_items = cart.items.select_related(
        'product'
    ).all()

    serializer = CartItemSerializer(
        cart_items,
        many=True
    )

    total_amount = cart_items.aggregate(
        total=Sum(
            ExpressionWrapper(
                F('quantity') * F('product__price'),
                output_field=DecimalField(
                    max_digits=20,
                    decimal_places=2
                )
            )
        )
    )['total'] or Decimal("0.00")
    print(        {
            "status": "success",
            "message": "Cart retrieved successfully",
            "data": {
                "cart_id": cart.id,
                "items": serializer.data,
                "total_amount": total_amount
            }
        })
    return Response(
        {
            "status": "success",
            "message": "Cart retrieved successfully",
            "data": {
                "cart_id": cart.id,
                "items": serializer.data,
                "total_amount": total_amount
            }
        },
        status=status.HTTP_200_OK
    )


# =====================================================
# UPDATE CART ITEM
# =====================================================
login_required
@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def update_cart_item(request, item_id):

    serializer = UpdateCartSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            {
                "status": "error",
                "errors": serializer.errors
            },
            status=status.HTTP_400_BAD_REQUEST
        )

    quantity = serializer.validated_data['quantity']

    with transaction.atomic():

        # Only access the authenticated user's cart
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

        cart = Cart.objects.select_for_update().get(
            pk=cart.pk
        )

        # Restrict item lookup to this user's cart
        cart_item = CartItem.objects.select_for_update().filter(
            id=item_id,
            cart=cart
        ).first()

        if not cart_item:
            return Response(
                {
                    "status": "error",
                    "message": "Cart item not found"
                },
                status=status.HTTP_404_NOT_FOUND
            )

        product = Product.objects.select_for_update().get(
            id=cart_item.product_id
        )

        if quantity > product.stock_quantity:
            return Response(
                {
                    "status": "error",
                    "message": "Insufficient stock",
                    "available_stock": product.stock_quantity
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        cart_item.quantity = quantity

        cart_item.save(
            update_fields=['quantity']
        )

        subtotal = quantity * product.price

    return Response(
        {
            "status": "success",
            "message": "Cart quantity updated",
            "product": product.name,
            "quantity": quantity,
            "subtotal": subtotal
        },
        status=status.HTTP_200_OK
    )


# =====================================================
# REMOVE CART ITEM
# =====================================================

@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def remove_cart_item(request, item_id):

    with transaction.atomic():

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

        cart = Cart.objects.select_for_update().get(
            pk=cart.pk
        )

        cart_item = CartItem.objects.select_for_update().filter(
            id=item_id,
            cart=cart
        ).first()

        if not cart_item:
            return Response(
                {
                    "status": "error",
                    "message": "Cart item not found"
                },
                status=status.HTTP_404_NOT_FOUND
            )

        product_name = cart_item.product.name

        cart_item.delete()

    return Response(
        {
            "status": "success",
            "message": "Product removed from cart",
            "product": product_name
        },
        status=status.HTTP_200_OK
    )

from decimal import Decimal
from django.db import transaction
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status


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
            status='Completed'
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
