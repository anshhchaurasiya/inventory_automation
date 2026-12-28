from django.db import models
from authentication.models import CustomUser


class OutletRequest(models.Model):
    STATUS_CHOICES = [
        ('DRAFT', 'Draft'),
        ('PENDING', 'Pending Approval'),
        ('APPROVED', 'Approved'),
        ('PARTIALLY_APPROVED', 'Partially Approved'),
        ('REJECTED', 'Rejected'),
        ('DISPATCHED', 'Dispatched'),
        ('COMPLETED', 'Completed'),
    ]

    request_number = models.CharField(max_length=60, unique=True)
    outlet = models.ForeignKey(
        'Outlet',
        on_delete=models.PROTECT,
        related_name='stock_requests'
    )
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default='DRAFT')
    notes = models.TextField(blank=True, null=True)
    requested_by = models.ForeignKey(
        CustomUser,
        on_delete=models.PROTECT,
        related_name='created_outlet_requests'
    )
    reviewed_by = models.ForeignKey(
        CustomUser,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='reviewed_outlet_requests'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'Outlet_Request'

    def __str__(self):
        return f"{self.request_number} - {self.outlet.name} ({self.status})"