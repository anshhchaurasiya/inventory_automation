from django.db import models
from authentication.models import CustomUser

class StockMovement(models.Model):
    MOVEMENT_TYPES = [
        ('PURCHASE_IN', 'Purchase Received'),
        ('TRANSFER_OUT', 'Transfer Dispatched'),
        ('TRANSFER_IN', 'Transfer Accepted'),
        ('RETURN_IN', 'Return to Warehouse'),
        ('DAMAGE', 'Damaged / Rejected'),
        ('ADJUSTMENT', 'Manual Adjustment'),
    ]

    product = models.ForeignKey(
        'Product',
        on_delete=models.PROTECT,
        related_name='stock_movements'
    )
    movement_type = models.CharField(max_length=20, choices=MOVEMENT_TYPES)
    source_outlet = models.ForeignKey(
        'Outlet',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='outgoing_movements'
    )
    destination_outlet = models.ForeignKey(
        'Outlet',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='incoming_movements'
    )
    quantity = models.PositiveIntegerField()  # Always positive; direction set by movement_type
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    reference_type = models.CharField(max_length=40)  # e.g., 'SupplierPurchase', 'StockTransfer'
    reference_id = models.PositiveIntegerField()
    batch_code = models.CharField(max_length=64, blank=True, null=True)
    reason = models.TextField(blank=True, null=True)
    created_by = models.ForeignKey(CustomUser, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'Stock_Movement'
        indexes = [
            models.Index(fields=['reference_type', 'reference_id']),
        ]

    def __str__(self):
        return f"{self.movement_type} - {self.product.sku} ({self.quantity})"