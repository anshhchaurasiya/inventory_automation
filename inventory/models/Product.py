from django.db import models
from decimal import Decimal


class Product(models.Model):

    id = models.AutoField(primary_key=True)

    # Product identification
    name = models.CharField(max_length=100)
    sku = models.CharField(max_length=100, unique=True)

    # Product classification
    category = models.ForeignKey(
        'Category',
        on_delete=models.PROTECT,
        related_name='products'
    )

    # Associated supplier
    supplier = models.ForeignKey(
        'Supplier',
        on_delete=models.PROTECT,
        related_name='products'
    )

    # Pricing
    purchase_price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    gst = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00')
    )

    MRP = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00')
    )

    # Product status
    is_active = models.BooleanField(default=True,db_index=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'Product'

    def save(self, *args, **kwargs):

        if self.MRP is None or self.MRP == 0:
            self.MRP = self.purchase_price + (
                self.purchase_price * self.gst / Decimal('100.00')
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return self.name
