from django.urls import path
from inventory.views import SupplierView, SupplierDetailView
from inventory.views.product_view import ProductView, add_existing_product
from .views import supplier_purchase_list,supplier_purchase_create,supplier_purchase_detail,supplier_purchase_receive

urlpatterns = [
    path('suppliers/', SupplierView.as_view(), name='supplier-list'),
    path('suppliers/add/', SupplierView.as_view(), name='supplier-add'),
    path('suppliers/<int:pk>/', SupplierDetailView.as_view(), name='supplier-detail'),

    path('products/', ProductView.as_view(), name='product-list'),
    path('products/add/', ProductView.as_view(), name='product-add'),
    path('products/add-existing/', add_existing_product, name='add-existing-product'),

    path('purchases/', supplier_purchase_list, name='supplier_purchase_list'),
    path('purchases/create/', supplier_purchase_create, name='supplier_purchase_create'),
    path('purchases/<int:purchase_id>/', supplier_purchase_detail, name='supplier_purchase_detail'),
    path('purchases/<int:purchase_id>/receive/', supplier_purchase_receive, name='supplier_purchase_receive'),






]