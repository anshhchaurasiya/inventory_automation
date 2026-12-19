from .order_history import (
    order_history,
    order_details,
)

from .billing_system_view import ( billing_page,search_product, add_to_cart_for_billing, 
                                  discounted_price,bill_get_cart,update_cart_item_quantity,
                                  delete_cart_item)

from .billing_checkout_view import checkout,invoice_page
from .customer_details_form import customer_details
from .dashboard_view import manager_dashboard, admin_dashboard
    
__all__ = [
    "customer_details",
    "invoice_page",
    "cart_page",
    "search_product",
    "add_to_cart",
    "get_cart",
    "update_cart_item",
    "remove_cart_item",
    "checkout",
    "order_history",
    "order_details",
    "billing_page",
    "search_product",
    "add_to_cart_for_billing",
    "discounted_price",
    "bill_get_cart",
    "update_cart_item_quantity",
    "delete_cart_item",
    "checkout",
    "customer_details",
    "manager_dashboard",
    "admin_dashboard"
]