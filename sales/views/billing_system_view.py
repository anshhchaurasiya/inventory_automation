from django.http import JsonResponse
from django.shortcuts import render

from django.db.models import Q, Sum, F, DecimalField, ExpressionWrapper
from django.urls import reverse
from inventory.models import Product , Stock
from sales.serializer import BillSearchCartSerializer
from sales.serializer import BillAddToCartSerializer, BillCartItemSerializer, BillDiscountedPriceSerializer,BillUpdateCartSerializer,BillDeleteCartSerializer
from sales.models import Cart, CartItem
from django.shortcuts import redirect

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
        return Response([])

    products = Product.objects.filter(
        Q(name__icontains=search) |
        Q(sku__icontains=search) |
        Q(category__name__icontains=search),
        stocks__outlet_id=request.user.outlet_id
    ).annotate(
        stock_quantity=F('stocks__quantity')
    ).select_related('category')[:10]

    serializer = BillSearchCartSerializer(products, many=True)
    return Response(serializer.data)


# =====================================================
# ADD TO CART
# =====================================================


from inventory.models import Product, Stock

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def add_to_cart_for_billing(request):

    if request.user.outlet_id is None:
        return Response(
            {"status": "error", "message": "User is not assigned to an outlet"},
            status=status.HTTP_400_BAD_REQUEST
        )

    serializer = BillAddToCartSerializer(data=request.data)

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
    outlet_id = request.user.outlet_id

    with transaction.atomic():

        # Get or create cart
        cart, created = Cart.objects.get_or_create(
            user=request.user
        )

        cart = Cart.objects.select_for_update().get(pk=cart.pk)

        # Get product
        try:
            product = Product.objects.get(id=product_id)
        except Product.DoesNotExist:
            return Response(
                {"status": "error", "message": "Product not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        # Lock stock for this product and outlet
        stock = Stock.objects.select_for_update().filter(
            product=product,
            outlet_id=outlet_id
        ).first()

        if stock is None or stock.quantity <= 0:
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

            if new_quantity > stock.quantity:
                return Response(
                    {
                        "status": "error",
                        "message": "Insufficient stock",
                        "available_stock": stock.quantity,
                        "cart_quantity": cart_item.quantity
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            cart_item.quantity = new_quantity
            cart_item.save(update_fields=['quantity'])

        else:

            if quantity > stock.quantity:
                return Response(
                    {
                        "status": "error",
                        "message": "Insufficient stock",
                        "available_stock": stock.quantity
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            cart_item = CartItem.objects.create(
                cart=cart,
                product=product,
                quantity=quantity,
                discounted_price=product.MRP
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
def bill_get_cart(request):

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
        'product', 'product__category'
    ).all()

    serializer = BillCartItemSerializer(
        cart_items,
        many=True
    )

    total_amount = cart_items.aggregate(
        total=Sum(
            ExpressionWrapper(
                F('quantity') * F('discounted_price'),
                output_field=DecimalField(
                    max_digits=20,
                    decimal_places=2
                )
            )
        )
    )['total'] or Decimal("0.00")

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
# DISCOUNTED PRICE
# =====================================================

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def discounted_price(request):
    cart_item_id = request.data.get('cart_item_id')

    if not cart_item_id:
        return Response(
            {'error': 'cart_item_id is required'},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        cart_item = CartItem.objects.select_related('product').get(
            id=cart_item_id,
            cart__user=request.user
        )
    except (CartItem.DoesNotExist, ValueError, TypeError):
        return Response(
            {'error': 'Cart item not found'},
            status=status.HTTP_404_NOT_FOUND
        )

    serializer = BillDiscountedPriceSerializer(
        data=request.data,
        context={'cart_item': cart_item}
    )

    if serializer.is_valid():
        updated_price = serializer.validated_data['discounted_price']
        cart_item.discounted_price = updated_price
        cart_item.save(update_fields=['discounted_price'])

        return Response({
            'message': 'Selling price updated successfully',
            'cart_item_id': cart_item.id,
            'product_name': cart_item.product.name,
            'original_price': str(cart_item.product.MRP),
            'discounted_price': str(updated_price),
            'quantity': cart_item.quantity
        })

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )



# =====================================================
# UPDATE CART ITEM QUANTITY
# =====================================================

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def update_cart_item_quantity(request):

    serializer = BillUpdateCartSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    cart_item_id = serializer.validated_data['cart_item_id']
    quantity = serializer.validated_data['quantity']

    if request.user.outlet_id is None:
        return Response(
            {
                "status": "error",
                "message": "User is not assigned to an outlet"
            },
            status=status.HTTP_400_BAD_REQUEST
        )

    with transaction.atomic():

        # Lock user's cart
        cart = Cart.objects.select_for_update().filter(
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

        # Find cart item
        cart_item = CartItem.objects.select_for_update().filter(
            id=cart_item_id,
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

        # Lock outlet-specific stock
        stock = Stock.objects.select_for_update().filter(
            product_id=cart_item.product_id,
            outlet_id=request.user.outlet_id
        ).first()

        if stock is None:
            return Response(
                {
                    "status": "error",
                    "message": "Product stock not found for your outlet"
                },
                status=status.HTTP_404_NOT_FOUND
            )

        # Check available stock
        if quantity > stock.quantity:
            return Response(
                {
                    "status": "error",
                    "message": "Insufficient stock",
                    "available_stock": stock.quantity,
                    "requested_quantity": quantity,
                    "current_cart_quantity": cart_item.quantity
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Update quantity
        cart_item.quantity = quantity
        cart_item.save(update_fields=['quantity'])

        amount = cart_item.quantity * cart_item.discounted_price

    return Response(
        {
            "status": "success",
            "message": "Cart item quantity updated successfully",
            "cart_item_id": cart_item.id,
            "product_id": cart_item.product_id,
            "product_name": cart_item.product.name,
            "quantity": cart_item.quantity,
            "discounted_price": str(cart_item.discounted_price),
            "amount": str(amount)
        },
        status=status.HTTP_200_OK
    )

# =====================================================
# DELETE CART ITEM
# =====================================================

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def delete_cart_item(request):

    serializer = BillDeleteCartSerializer(data=request.data)

    serializer.is_valid(raise_exception=True)

    cart_item_id = serializer.validated_data['cart_item_id']

    try:
        cart_item = CartItem.objects.get(
            id=cart_item_id,
            cart__user=request.user
        )

    except CartItem.DoesNotExist:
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
            "message": "Product removed from cart successfully",
            "cart_item_id": cart_item_id,
            "product_name": product_name
        },
        status=status.HTTP_200_OK
    )
