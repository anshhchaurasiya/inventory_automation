from django.db.models import Avg, Count, DecimalField, ExpressionWrapper, F, Sum
from sales.models import Purchase,PurchaseItem


class ManagerDashboard:

    def __init__(self, outlet_id, start_date, end_date):
        self.outlet_id = outlet_id
        self.start_date = start_date
        self.end_date = end_date

    def get_purchases(self):
        return Purchase.objects.filter(
            outlet_id=self.outlet_id,
            purchase_date__gte=self.start_date,
            purchase_date__lt=self.end_date,
            status="Completed"
        )

    # 2. Today's total Sales
    def get_total_sales(self):
        total = self.get_purchases().aggregate(
            total=Sum("total_amount")
        )["total"]
        return total or 0

    # 3. Total Bills
    def get_total_bills(self):
        total = self.get_purchases().aggregate(
            total=Count("id")
        )["total"]
        return total or 0

    # 4. Average Order Value (AOV)
    def get_average_order_value(self):
        result = self.get_purchases().aggregate(
            aov=Avg("total_amount")
        )["aov"]
        return result or 0

    # 5. Total Products Sold
    def get_total_products_sold(self):
        total = PurchaseItem.objects.filter(
            purchase__in=self.get_purchases()
        ).aggregate(
            total=Sum("quantity")
        )["total"]
        return total or 0

    # 7. Top 3 most sold products based on quantity
    def get_product_sales(self):
        return PurchaseItem.objects.filter(
            purchase__in=self.get_purchases()
        ).values(
            "product_id",
            "product__name"
        ).annotate(
            total_quantity=Sum("quantity")
        ).order_by("-total_quantity")[:3]

    # 8. Total quantity & sales by salesman
    def get_salesman_sales(self):
        # Query from PurchaseItem so total_sales and total_bills don't multiply by item count
        return PurchaseItem.objects.filter(
            purchase__in=self.get_purchases()
        ).values(
            "purchase__user_id",
            "purchase__user__first_name",
            "purchase__user__last_name"
        ).annotate(
            total_sales=Sum(F("discounted_price") * F("quantity")),
            total_bills=Count("purchase_id", distinct=True),
            total_quantity_sold=Sum("quantity")
        ).order_by("-total_quantity_sold")[:3]

    # 9. Gross Profit by Salesman
    def get_salesman_gross_profit(self):
        return PurchaseItem.objects.filter(
            purchase__in=self.get_purchases()
        ).values(
            "purchase__user_id",
            "purchase__user__first_name",
            "purchase__user__last_name"
        ).annotate(
            gross_profit=Sum(
                ExpressionWrapper(
                    (F("discounted_price") - F("product__price")) * F("quantity"),  # Fixed: * instead of -
                    output_field=DecimalField(max_digits=12, decimal_places=2)
                )
            )
        ).order_by("-gross_profit")[:3]

    # 10. Payment Summary
    def get_payment_summary(self):
        return self.get_purchases().values(
            "payment_method"
        ).annotate(
            total_sales=Sum("total_amount"),
            total_bills=Count("id")
        ).order_by("-total_sales")

    # 11. Top Selling Products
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