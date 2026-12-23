from django.db import models
from  inventory.models import Product,Outlet

class Stock(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    product = models.ForeignKey(Product, on_delete=models.PROTECT,related_name="stocks")
    location = models.ForeignKey(Outlet, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)


    class Meta:
        db_table = 'Stock'
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'location'],
                name='unique_product_location'
            )
        ]
        