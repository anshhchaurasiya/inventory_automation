from django.db import models
from authentication.models import CustomUser


class Outlet(models.Model):

    OUTLET_TYPE_CHOICES = (
        ('Retail', 'Retail'),
        ('Warehouse', 'Warehouse'),
        ('Both', 'Both'),
    )

    outlet_code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=150)

    outlet_type = models.CharField(
        max_length=20,
        choices=OUTLET_TYPE_CHOICES
    )

    address_line_1 = models.CharField(max_length=255)
    address_line_2 = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=10)
    country = models.CharField(max_length=100, default='India')

    phone_number = models.CharField(
        max_length=15,
        blank=True,
        null=True
    )

    email = models.EmailField(blank=True, null=True)

    manager = models.ForeignKey(
        CustomUser,
        on_delete=models.PROTECT,
        related_name='managed_outlets',
        blank=True,
        null=True,
        help_text="Only users with the Manager or admin role can be assigned as outlet managers but for warehouse admin should be the only manager"
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'Outlets'

    def __str__(self):
        return f"{self.name} ({self.outlet_code})"