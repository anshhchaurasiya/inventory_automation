
# ==========================================
# IMPORTS
# ==========================================

from datetime import timedelta

from django.db.models import Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone

from sales.models import Purchase, PurchaseItem
from inventory.models import Outlet
from authentication.models import CustomUser
from datetime import timedelta, datetime, time
from django.utils import timezone
from django.db.models import Avg, Count, DecimalField, ExpressionWrapper, F, Sum, Value 
from inventory.models import Product


# ==========================================
# ADMIN DASHBOARD ANALYTICS
# ==========================================

class AdminDashboardAnalytics:

    def __init__(self):

        # Get today's local date
        self.today = timezone.localdate()

        # First day of current month
        self.start_date = self.today.replace(day=1)

        # First day of next month
        self.end_date = (
            self.start_date.replace(day=28) + timedelta(days=4)
        ).replace(day=1)

        # Convert date boundaries into timezone-aware datetimes
        current_timezone = timezone.get_current_timezone()

        self.start_date = timezone.make_aware(
            datetime.combine(self.start_date, time.min),
            current_timezone
        )

        self.end_date = timezone.make_aware(
            datetime.combine(self.end_date, time.min),
            current_timezone
        )

        # Common queryset for completed purchases
        self.purchases = Purchase.objects.filter(
            status="Completed"
        )


    # ==========================================
    # 1. TOTAL ACTIVE OUTLETS
    # ==========================================

    def get_total_outlets(self):

        # Count only active outlets across the business
        return Outlet.objects.filter(
            is_active=True
        ).count()


    # ==========================================
    # 2. DAILY SALES OF CURRENT MONTH
    # ==========================================

    def get_daily_sales(self):

        # Group completed purchases by date
        # and calculate total sales for each day

        return self.purchases.filter(
            purchase_date__gte=self.start_date,
            purchase_date__lt=self.end_date
        ).annotate(
            sale_date=TruncDate("purchase_date")
        ).values(
            "sale_date"
        ).annotate(
            total_sales=Sum("total_amount")
        ).order_by(
            "sale_date"
        )


    # ==========================================
    # 3. TOTAL EMPLOYEES EXCLUDING ADMIN
    # ==========================================

    def get_total_employees(self):

        # Count all business employees except Admin
        return CustomUser.objects.filter(
            is_active=True
        ).exclude(
            role="Admin"
        ).count()


    # ==========================================
    # 4. HIGHEST SALES MONTH
    # ==========================================

    def get_highest_sales_month(self):

        # Group completed purchases by month and year
        # Find the month with the highest total sales

        return self.purchases.annotate(
            month=TruncMonth("purchase_date")
        ).values(
            "month"
        ).annotate(
            total_sales=Sum("total_amount")
        ).order_by(
            "-total_sales"
        ).first()


    # ==========================================
    # 5. OUTLET-WISE SALES OF CURRENT MONTH
    # ==========================================

    def get_outlet_wise_sales(self):

        # Group current month's completed purchases by outlet
        # Calculate and sort total sales for each outlet

        return self.purchases.filter(
            purchase_date__gte=self.start_date,
            purchase_date__lt=self.end_date
        ).values(
            "outlet_id",
            "outlet__name"
        ).annotate(
            total_sales=Sum("total_amount")
        ).order_by(
            "-total_sales"
        )


    # ==========================================
    # 6. TOP 3 SELLING PRODUCTS OF CURRENT MONTH
    # ==========================================

    def get_top_selling_products(self):

        # Start from PurchaseItem because quantity belongs to PurchaseItem
        # Group by product and calculate total quantity sold
        # Return only the top 3 products

        return PurchaseItem.objects.filter(
            purchase__status="Completed",
            purchase__purchase_date__gte=self.start_date,
            purchase__purchase_date__lt=self.end_date
        ).values(
            "product_id",
            "product__name"
        ).annotate(
            total_quantity=Sum("quantity")
        ).order_by(
            "-total_quantity"
        )[:3]


# ==========================================
# 7. TOTAL BUSINESS SALES OF CURRENT MONTH
# ==========================================

    def get_total_business_sales(self):

        # Calculate total sales across all outlets
        # for the current month

        total_sales = self.purchases.filter(
            purchase_date__gte=self.start_date,
            purchase_date__lt=self.end_date
        ).aggregate(
            total=Sum("total_amount")
        )["total"]

        # Return 0 if no completed purchases exist
        return total_sales or 0


# ==========================================
# 8. ALL OUTLETS DATA 
# ==========================================

    def get_all_outlets(self):
         return Outlet.objects.filter(
                    is_active=True
                )
    

# ==========================================
# 9 GROSS PROFIT OF CURRENT MONTH
# ==========================================

    def get_top_gross_profit_products(self):
        return Product.objects.filter(
            purchaseitem__purchase__status="Completed",
            purchaseitem__purchase__purchase_date__gte=self.start_date,
            purchaseitem__purchase__purchase_date__lt=self.end_date
        ).annotate(
            total_quantity=Sum(
                "purchaseitem__quantity"
            ),
            total_revenue_by_product=Sum(
                F("purchaseitem__discounted_price") *
                F("purchaseitem__quantity")
            ),
            total_gross_profit=Sum(
                ExpressionWrapper(
                    (
                        F("purchaseitem__discounted_price") -
                        F("purchase_price")
                    ) * F("purchaseitem__quantity"),
                    output_field=DecimalField(
                        max_digits=12,
                        decimal_places=2
                    )
                )
            )
        ).order_by("-total_gross_profit")[:3]
    
    def top_three_gross_profit(self):
        return Product.objects.filter(
            purchase_items__purchase__status="Completed",
            purchase_items__purchase__purchase_date__gte=self.start_date,
            purchase_items__purchase__purchase_date__lt=self.end_date
        ).annotate(
            total_quantity=Sum(
                "purchase_items__quantity"
            ),
            total_revenue_by_product=Sum(
                F("purchase_items__discounted_price") *
                F("purchase_items__quantity")
            ),
            total_gross_profit=Sum(
                ExpressionWrapper(
                    (
                        F("purchase_items__discounted_price") -
                        F("purchase_price")
                    ) * F("purchase_items__quantity"),
                    output_field=DecimalField(
                        max_digits=12,
                        decimal_places=2
                    )
                )
            )
        ).order_by("-total_gross_profit")[:3]