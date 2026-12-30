from django.db import models
from authentication.models import CustomUser


class StockTransfer(models.Model):
    STATUS_CHOICES = [
        ('DRAFT', 'Draft'),
        ('IN_TRANSIT', 'In Transit'),
        ('PARTIALLY_RECEIVED', 'Partially Received'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
    ]

    transfer_number = models.CharField(max_length=60, unique=True)
    outlet_request = models.ForeignKey(
        'OutletRequest',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='transfers'
    )
    source_outlet = models.ForeignKey(
        'Outlet',
        on_delete=models.PROTECT,
        related_name='outgoing_transfers'
    )
    destination_outlet = models.ForeignKey(
        'Outlet',
        on_delete=models.PROTECT,
        related_name='incoming_transfers'
    )
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default='DRAFT')
    dispatched_by = models.ForeignKey(
        CustomUser,
        on_delete=models.PROTECT,
        related_name='dispatched_transfers'
    )
    received_by = models.ForeignKey(
        CustomUser,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='received_transfers'
    )
    dispatched_at = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(CustomUser,on_delete=models.PROTECT,related_name='created_transfers')

    class Meta:
        db_table = 'Stock_Transfer'

    def __str__(self):
        return f"{self.transfer_number}: {self.source_outlet.name} -> {self.destination_outlet.name} ({self.status})"