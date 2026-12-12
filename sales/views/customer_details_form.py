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

    print(request.user.outlet_id)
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