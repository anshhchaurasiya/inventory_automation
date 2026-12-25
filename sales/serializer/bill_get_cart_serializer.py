
from rest_framework import serializers
from sales.models.CartItem import CartItem


class BillCartItemSerializer(serializers.ModelSerializer):

    cart_item_id = serializers.IntegerField(source='id', read_only=True)

    product_name = serializers.CharField(
        source='product.name',
        read_only=True
    )

    MRP = serializers.DecimalField(
        source='product.MRP',
        max_digits=10,
        decimal_places=2,
        read_only=True
    )

    category = serializers.CharField(
        source='product.category.name',
        read_only=True
    )

    gst = serializers.DecimalField(
        source='product.gst',
        max_digits=5,
        decimal_places=2,
        read_only=True
    )

    Amount = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = [
            'cart_item_id',
            'product',
            'product_name',
            'quantity',
            'discounted_price',
            'MRP',
            'category',
            'gst',
            'Amount'
        ]

    def get_Amount(self, obj):
        return obj.quantity * obj.discounted_price

