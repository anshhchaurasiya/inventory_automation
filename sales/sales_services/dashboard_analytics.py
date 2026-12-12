from django.db.models import Sum, Count, Avg, F, ExpressionWrapper, DecimalField
from sales.models import Purchase, PurchaseItem
from inventory.models import Product

# Common purchase filter
def get_purchases(outlet_id, start_date, end_date):

    return Purchase.objects.filter(
        outlet_id=outlet_id,
        purchase_date__gte=start_date,
        purchase_date__lt=end_date,
        status="Completed"
    )

# 2. Today's Sales
def get_total_sales(outlet_id, start_date, end_date):

    total = get_purchases(
        outlet_id,
        start_date,
        end_date
    ).aggregate(
        total=Sum("total_amount")
    )["total"]

    return total or 0

# 3. Total Bills
def get_total_bills(outlet_id, start_date, end_date):

    total = get_purchases(
        outlet_id,
        start_date,
        end_date
    ).aggregate(
        total=Count("id")
    )["total"]

    return total or 0

# 4. Average Order Value (AOV)
def get_average_order_value(outlet_id, start_date, end_date):

    result = get_purchases(
        outlet_id,
        start_date,
        end_date
    ).aggregate(
        aov=Avg("total_amount")
    )["aov"]

    return result or 0

# 5. Total Products Sold
def get_total_products_sold(outlet_id, start_date, end_date):

    total = PurchaseItem.objects.filter(
        purchase__in=get_purchases(
            outlet_id,
            start_date,
            end_date
        )
    ).aggregate(
        total=Sum("quantity")
    )["total"]

    return total or 0



# 6. Most Sold Product
def get_most_sold_product(outlet_id, start_date, end_date):

    return PurchaseItem.objects.filter(
        purchase__in=get_purchases(
            outlet_id,
            start_date,
            end_date
        )
    ).values(
        "product_id",
        "product__name"
    ).annotate(
        total_units_sold=Sum("quantity")
    ).order_by(
        "-total_units_sold"
    ).first()


# 7. Total Quantity Sold Per Product
def get_product_sales(outlet_id, start_date, end_date):

    return PurchaseItem.objects.filter(
        purchase__in=get_purchases(
            outlet_id,
            start_date,
            end_date
        )
    ).values(
        "product_id",
        "product__name"
    ).annotate(
        total_quantity=Sum("quantity")
    ).order_by(
        "-total_quantity"
    )


# 8. Salesman Sales Comparison
def get_salesman_sales(outlet_id, start_date, end_date):

    return get_purchases(
        outlet_id,
        start_date,
        end_date
    ).values(
        "user_id",
        "user__first_name",
        "user__last_name"
    ).annotate(
        total_sales=Sum("total_amount"),
        total_bills=Count("id")
    ).order_by(
        "-total_sales"
    )


# 9. Gross Profit by Salesman
def get_salesman_gross_profit(outlet_id, start_date, end_date):

    return PurchaseItem.objects.filter(
        purchase__in=get_purchases(
            outlet_id,
            start_date,
            end_date
        )
    ).values(
        "purchase__user_id",
        "purchase__user__first_name",
        "purchase__user__last_name"
    ).annotate(
        gross_profit=Sum(
            ExpressionWrapper(
                (F("discounted_price") - F("product__price"))
                * F("quantity"),
                output_field=DecimalField(
                    max_digits=12,
                    decimal_places=2
                )
            )
        )
    ).order_by(
        "-gross_profit"
    )

# 10. Payment Summary
def get_payment_summary(outlet_id, start_date, end_date):

    return get_purchases(
        outlet_id,
        start_date,
        end_date
    ).values(
        "payment_method"
    ).annotate(
        total_sales=Sum("total_amount"),
        total_bills=Count("id")
    ).order_by(
        "-total_sales"
    )

# 11. Top Selling Products
def get_top_selling_products(outlet_id, start_date, end_date):

    return PurchaseItem.objects.filter(
        purchase__in=get_purchases(
            outlet_id,
            start_date,
            end_date
        )
    ).values(
        "product_id",
        "product__name"
    ).annotate(
        total_quantity=Sum("quantity"),
        total_revenue=Sum(
            F("discounted_price") * F("quantity")
        )
    ).order_by(
        "-total_quantity"
    )[:5]

# 12. Top 3 Lowest Stock Products
def get_lowest_stock_products():

    return Product.objects.order_by(
        "stock_quantity"
    )[:3]