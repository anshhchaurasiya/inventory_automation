from rest_framework import serializers

class BillUpdateCartSerializer(serializers.Serializer):

    cart_item_id = serializers.IntegerField(min_value=1)

    quantity = serializers.IntegerField(min_value=1)
