from sales.sales_services.manager_dashboard_analytics import ManagerDashboard
from sales.sales_services.admin_dashboard_analytics import AdminDashboardAnalytics
from django.http import HttpResponse
from django.shortcuts import redirect,render
from django.utils import timezone
from datetime import datetime, time, timedelta
from inventory.models import Outlet





def manager_dashboard(request):
    if request.user.role not in ['Admin','Manager']:
        return redirect("login") # if slaesman enter

    if request.user.outlet_id==None and request.user.role == 'Manager':
        return redirect("login")

    today = timezone.localdate()

    start_date = timezone.make_aware(
        datetime.combine(today, time.min)
    )

    end_date = timezone.make_aware(
        datetime.combine(today + timedelta(days=1), time.min)
    )

    outlet_id=request.user.outlet_id
    if request.user.role=='Admin':
        outlet_id=request.GET.get('outlet_id')
        if outlet_id==None:
            return redirect('admin_dashboard')

        if not Outlet.objects.filter(id=outlet_id, is_active=True).exists():
            return redirect('admin_dashboard')
        

    dashboard=ManagerDashboard(outlet_id,start_date,end_date)
    sales_summary=dashboard.get_sales_summary()
    total_employee=dashboard.get_total_employees()
    sales_summary["total_product_qty_sold"]=dashboard.get_total_products_sold()
    top_3_sold_product_by_gross_profit=dashboard.get_top_selling_products()
    top_3_sold_product_by_qty=dashboard.get_product_sales() 
    salesman_performance=dashboard.get_salesman_sales()
    
    context={
    "sales_summary":sales_summary,
    "total_employee":total_employee,
    "top_3_products_by_gross_profit":top_3_sold_product_by_gross_profit,
    "top_3_sold_product_by_qty":top_3_sold_product_by_qty,
    "salesman_performance":salesman_performance }

    return render(request,"sales/dashboard/manager_dashboard.html" ,context)

def admin_dashboard(request):

    # Create analytics object
    analytics = AdminDashboardAnalytics()

    # Collect all analytics results
    dashboard_data = {
        "get_total_business_sales":analytics.get_total_business_sales(),
        "total_outlets": analytics.get_total_outlets(),
        "total_employees": analytics.get_total_employees(),
        "daily_sales": analytics.get_daily_sales(),
        "highest_sales_month": analytics.get_highest_sales_month(),
        "outlet_wise_sales": analytics.get_outlet_wise_sales(),
        "top_selling_products": analytics.get_top_selling_products(),
        "get_all_outlets":analytics.get_all_outlets(),
        "top_three_gross_profit":analytics.top_three_gross_profit()
        }
    
    
    return render(
        request,
        "sales/dashboard/admin_dashboard.html",
        dashboard_data
    )