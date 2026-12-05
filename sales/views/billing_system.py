from django.http import JsonResponse
from django.shortcuts import render

from django.db.models import Q
from inventory.models import Product
from sales.serializer.cart_search_serializer import SearchCartSerializer
from rest_framework.decorators import api_view
from rest_framework.response import Response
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