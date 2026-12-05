
from rest_framework import serializers
from sales.models import CartItem
from inventory.models import Product
from inventory.models import Category

# class CategorySerializer(serializers.ModelSerializer):
#     class Meta:
#         model = Category
#         fields = ['id','name']

class SearchCartSerializer(serializers.ModelSerializer):
    category = serializers.StringRelatedField()

    class Meta:
        model = Product
        fields = [
            'id',
            'name',
            'category',
            'sku',
            'price',
            'stock_quantity',
            'gst',
            'MRP'
        ]
