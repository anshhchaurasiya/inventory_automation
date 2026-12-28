from django.db import models
from  inventory.models import Product,Outlet

class Stock(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="stocks")
    outlet = models.ForeignKey(Outlet, on_delete=models.PROTECT, related_name="stocks")
    quantity = models.PositiveIntegerField(default=0)              # Sellable / available
    in_transit_quantity = models.PositiveIntegerField(default=0)   # Dispatched, awaiting receipt
    damaged_quantity = models.PositiveIntegerField(default=0)      # Quarantine / non-sellable
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'Stock'
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'outlet'],
                name='unique_product_location'
            )
        ]