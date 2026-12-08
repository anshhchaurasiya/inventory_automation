from decimal import Decimal, ROUND_HALF_UP
from rest_framework import serializers


class BillDiscountedPriceSerializer(serializers.Serializer):
    discounted_price = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal('0.01')
    )

    def validate_discounted_price(self, value):
        cart_item = self.context['cart_item']
        original_price = cart_item.product.price

        if value > original_price:
            raise serializers.ValidationError(
                "Selling price cannot be greater than original price."
            )

        minimum_selling_price = (original_price * Decimal('0.70')).quantize(
            Decimal('0.01'),
            rounding=ROUND_HALF_UP
        )

        if value < minimum_selling_price:
            raise serializers.ValidationError(
                f"Discount cannot exceed 30%. Minimum selling price is {minimum_selling_price}."
            )

        return value