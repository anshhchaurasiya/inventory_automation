from django.db import models


class OutletRequestItem(models.Model):
    outlet_request = models.ForeignKey(
        'OutletRequest',
        on_delete=models.CASCADE,
        related_name='items'
    )
    product = models.ForeignKey('Product', on_delete=models.PROTECT)
    requested_qty = models.PositiveIntegerField()
    approved_qty = models.PositiveIntegerField(default=0)
    dispatched_qty = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'Outlet_Request_Item'
        constraints = [
            models.UniqueConstraint(
                fields=['outlet_request', 'product'],
                name='unique_product_per_outlet_request'
            )
        ]

    def __str__(self):
        return f"{self.product.sku} - req: {self.requested_qty}, app: {self.approved_qty}"