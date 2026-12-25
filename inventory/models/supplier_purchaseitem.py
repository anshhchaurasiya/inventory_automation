from decimal import Decimal
from django.db import models
from authentication.models import CustomUser
from inventory.models import SupplierPurchase





class SupplierPurchaseItem(models.Model):
    purchase = models.ForeignKey(SupplierPurchase, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey('Product', on_delete=models.PROTECT)
    batch_code = models.CharField(max_length=64)
    ordered_qty = models.PositiveIntegerField()
    received_qty = models.PositiveIntegerField(default=0)
    damaged_qty = models.PositiveIntegerField(default=0)
    unit_purchase_price = models.DecimalField(max_digits=12, decimal_places=2)
    gst_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    mrp = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = 'Supplier_Purchase_Item'

    def __str__(self):
        return f"{self.product.sku} ({self.batch_code}) - {self.ordered_qty}"