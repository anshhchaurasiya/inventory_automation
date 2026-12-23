from django.db.models import Avg, Count, DecimalField, ExpressionWrapper, F, Sum, Value 
from sales.models import Purchase,PurchaseItem
from decimal import Decimal
from django.db.models.functions import Concat, Trim
from authentication.models import CustomUser



class ManagerDashboard:

    def __init__(self, outlet_id, start_date, end_date):
        self.outlet_id = outlet_id
        self.start_date = '2026-12-11 00:00:00+05:30'
        self.end_date = '2026-12-12 00:00:00+05:30'

    def get_purchases(self):
        return Purchase.objects.filter(
            outlet_id=self.outlet_id,
            purchase_date__gte=self.start_date,
            purchase_date__lt=self.end_date,
            status="Completed"
        )

    # 1. Today's total Sales + Total Bills + Average Order Value (AOV)
    def get_sales_summary(self):
        data = self.get_purchases().aggregate(
            total_sales=Sum("total_amount"),
            total_bills=Count("id"),
            aov=Avg("total_amount"),
        )
        return {
            "total_sales": data["total_sales"] or Decimal("0.00"),
            "total_bills": data["total_bills"] or 0,
            "aov": data["aov"] or Decimal("0.00"),
        }

    # 2. Total Products Sold
    def get_total_products_sold(self):
        total = PurchaseItem.objects.filter(
            purchase__in=self.get_purchases()
        ).aggregate(
            total=Sum("quantity")
        )["total"]
        return total or 0

    # 3. Top 3 most sold products based on quantity
    def get_product_sales(self):
        return PurchaseItem.objects.filter(
            purchase__in=self.get_purchases()
        ).values(
            "product_id",
            "product__name"
        ).annotate(
            total_quantity=Sum("quantity")
        ).order_by("-total_quantity")[:3]

    
    # 4. Top Selling Products
    def get_top_selling_products(self):
        return PurchaseItem.objects.filter(
            purchase__in=self.get_purchases()
        ).values(
            "product_id",
            "product__name"
        ).annotate(
            total_quantity=Sum("quantity"),
            total_revenue_by_product=Sum(F("discounted_price") * F("quantity")),
            total_gross_profit=Sum(
                ExpressionWrapper(
                    (F("discounted_price") - F("product__price")) * F("quantity"),  # Fixed: * instead of -
                    output_field=DecimalField(max_digits=12, decimal_places=2)
                )
            )
        ).order_by("-total_gross_profit")[:3]
# Sales contribution by each salesman

    def get_salesman_sales(self):

        return self.get_purchases().values(
            "user_id",
            salesman_name=Trim(
                Concat(
                    F("user__first_name"),
                    Value(" "),
                    F("user__last_name")
                )
            )
        ).annotate(
            total_sales=Sum("total_amount"),
            total_bills=Count("id")
        ).order_by("-total_sales")


    # 6. Gross Profit by Salesman
    def get_salesman_gross_profit(self):
        return PurchaseItem.objects.filter(
            purchase__in=self.get_purchases()
        ).values(
            "purchase__user_id",
            salesman_name=Trim(
                Concat(
                    F("purchase__user__first_name"),
                    Value(" "),
                    F("purchase__user__last_name")
                )
            )
        ).annotate(
            gross_profit=Sum(
                ExpressionWrapper(
                    (F("discounted_price") - F("product__price")) * F("quantity"),  # Fixed: * instead of -
                    output_field=DecimalField(max_digits=12, decimal_places=2)
                )
            )
        ).order_by("-gross_profit")[:3]


    # 7. Payment Summary
    def get_payment_summary(self):
        return self.get_purchases().values(
            "payment_method"
        ).annotate(
            total_sales=Sum("total_amount"),
            total_bills=Count("id")
        ).order_by("-total_sales")



# 8. Salesman-wise COD Sales

    def get_salesman_cod_sales(self):

        return self.get_purchases().filter(
            payment_method="COD"
        ).values(
            "user_id",
            "user__first_name",
            "user__last_name"
        ).annotate(
            total_cod=Sum("total_amount")
        ).order_by("-total_cod")

    def get_total_employees(self):
        return CustomUser.objects.filter(
            outlet_id=self.outlet_id,
            is_active=True
        ).count()