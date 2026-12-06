from django.http import JsonResponse
from django.shortcuts import render

from django.db.models import Q
from inventory.models import Product
from sales.serializer.bill_cart_search_serializer import SearchCartSerializer
from sales.serializer.bill_add_to_cart_serializer import AddToCartSerializer
from sales.models import Cart, CartItem

from rest_framework.decorators import api_view
from rest_framework.response import Response

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db import transaction
from rest_framework import status
# Create your views here.


def billing_page(request):
    return render(request, 'sales/billing_system/billing.html')

@api_view(['GET'])
def search_product(request):
    search = request.GET.get('search', '').strip()

    if not search:
        return Response([], safe=False)

    products = Product.objects.filter(
        Q(name__icontains=search) |
        Q(sku__icontains=search) |
        Q(category__name__icontains=search)
    )[:10]
    for product in products:
        print(product.name, product.sku, product.category.name, product.price, product.gst, product.MRP)
    serializer = SearchCartSerializer(products, many=True)
    print(serializer.data)
    return Response(serializer.data)


# =====================================================
# ADD TO CART
# =====================================================
@login_required
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def add_to_cart_for_billing(request):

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
