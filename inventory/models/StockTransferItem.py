from django.db import models


class StockTransferItem(models.Model):
    transfer = models.ForeignKey(
        'StockTransfer',
        on_delete=models.CASCADE,
        related_name='items'
    )
    product = models.ForeignKey('Product', on_delete=models.PROTECT)
    batch_code = models.CharField(max_length=64)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2)
    dispatched_qty = models.PositiveIntegerField()
    received_qty = models.PositiveIntegerField(default=0)
    damaged_qty = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'Stock_Transfer_Item'

    def __str__(self):
        return f"{self.product.sku} ({self.batch_code}) - sent: {self.dispatched_qty}"