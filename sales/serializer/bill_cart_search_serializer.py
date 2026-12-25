
from rest_framework import serializers
from sales.models import CartItem
from inventory.models import Product
from inventory.models import Category
from inventory.models import Stock


class BillSearchCartSerializer(serializers.ModelSerializer):
    category = serializers.StringRelatedField()
    stock_quantity = serializers.IntegerField(read_only=True)

    class Meta:
        model = Product
        fields = [
            'id',
            'name',
            'category',
            'sku',
            'purchase_price',
            'stock_quantity',
            'gst',
            'MRP'
        ]