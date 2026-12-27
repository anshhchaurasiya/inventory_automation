from django.contrib import admin
from .models import Category, Outlet
from authentication.models import CustomUser

# Register your models here.

admin.site.register(Category)


@admin.register(Outlet)
class OutletAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'outlet_code',
        'name',
        'outlet_type',
        'city',
        'state',
        'manager',
        'is_active',
    )

    list_filter = ('outlet_type', 'is_active', 'city')
    search_fields = ('outlet_code', 'name', 'city', 'email')
    ordering = ('name',)
    list_editable = ('is_active',)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):

        if db_field.name == 'manager':
            kwargs['queryset'] = CustomUser.objects.filter(role__in=['Manager','Admin'])

        return super().formfield_for_foreignkey(db_field, request, **kwargs)