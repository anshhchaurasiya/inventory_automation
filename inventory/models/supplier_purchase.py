from decimal import Decimal
from django.db import models
from authentication.models import CustomUser
from django.db.models import Sum, F, ExpressionWrapper, DecimalField



class SupplierPurchase(models.Model):
    STATUS_CHOICES = [
        ('DRAFT', 'Draft'),
        ('ORDERED', 'Ordered'),
        ('PARTIALLY_RECEIVED', 'Partially Received'),
        ('RECEIVED', 'Received'),
        ('CANCELLED', 'Cancelled'),
    ]

    purchase_number=models.CharField(max_length=60, unique=True)
    invoice_number = models.CharField(max_length=60, unique=True, null=True, blank=True)
    supplier = models.ForeignKey('Supplier', on_delete=models.PROTECT, related_name='supplier_purchases')
    warehouse = models.ForeignKey('Outlet', on_delete=models.PROTECT, related_name='warehouse_purchases')
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default='DRAFT')
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    purchased_at = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(CustomUser, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    notes=models.TextField(blank=True, null=True) 

    class Meta:
        db_table = 'Supplier_Purchase'

    def __str__(self):
        return f"{self.invoice_number} - {self.supplier.name}"

    def calculate_total_amount(self):
        total = self.items.aggregate(
            total=Sum(
                ExpressionWrapper(
                    F('ordered_qty') * F('unit_purchase_price'),
                    output_field=DecimalField(
                        max_digits=14,
                        decimal_places=2
                    )
                )
            )
        )['total']

        self.total_amount = total or Decimal('0.00')
        self.save(update_fields=['total_amount'])

