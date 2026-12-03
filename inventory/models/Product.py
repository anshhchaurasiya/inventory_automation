from django.db import models
from decimal import Decimal


class Product(models.Model):
    id = models.AutoField(primary_key=True)
    name=models.CharField(max_length=100)
    sku=models.CharField(max_length=100, unique=True)
    category=models.ForeignKey('Category', on_delete=models.PROTECT, related_name='products')
    supplier=models.ForeignKey('Supplier', on_delete=models.PROTECT, related_name='products')
    price=models.DecimalField(max_digits=10, decimal_places=2)
    gst=models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    MRP=models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    stock_quantity=models.IntegerField(default=0)


    def save(self, *args, **kwargs):

        # Calculate MRP based on price and GST
        if self.MRP is None or self.MRP == 0:
            self.MRP = self.price + (self.price * self.gst / Decimal('100.00'))
        super().save(*args, **kwargs)

    class Meta:
        # Set your custom table name here
        db_table = 'Product'

    def __str__(self):
        return self.name