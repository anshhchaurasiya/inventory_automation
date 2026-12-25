from rest_framework import serializers

class BillDeleteCartSerializer(serializers.Serializer):

    cart_item_id = serializers.IntegerField(min_value=1)