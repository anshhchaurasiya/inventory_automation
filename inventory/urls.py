from django.urls import path
from inventory.views import SupplierView, SupplierDetailView
from inventory.views.product_view import ProductView, add_existing_product
from .views import supplier_purchase_list,supplier_purchase_create,supplier_purchase_detail,supplier_purchase_receive,supplier_purchase_place_order,supplier_purchase_cancel
from .views import outlet_request_list,outlet_request_create,outlet_request_detail,outlet_request_approve
from .views import stock_transfer_list,StockTransferCreateView,stock_transfer_detail,stock_transfer_dispatch,stock_transfer_verify,stock_transfer_delete
from .views import stock_movement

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
    path('purchases/<int:purchase_id>/place-order/', supplier_purchase_place_order, name='supplier_purchase_place_order'),
    path('purchases/<int:purchase_id>/cancel/', supplier_purchase_cancel, name='supplier_purchase_cancel'),

    path('requests/', outlet_request_list, name='outlet_request_list'),
    path('requests/create/', outlet_request_create, name='outlet_request_create'),
    path('requests/<int:request_id>/', outlet_request_detail, name='outlet_request_detail'),
    path('requests/<int:request_id>/approve/', outlet_request_approve, name='outlet_request_approve'),


    path('transfers/', stock_transfer_list, name='stock_transfer_list'),
    path('transfers/create/', StockTransferCreateView.as_view(), name='stock_transfer_create'),
    path('transfers/<int:transfer_id>/', stock_transfer_detail, name='stock_transfer_detail'),
    path('transfers/<int:transfer_id>/dispatch/', stock_transfer_dispatch, name='stock_transfer_dispatch'),
    path('transfers/<int:transfer_id>/verify/', stock_transfer_verify, name='stock_transfer_verify'),
    path('stock-transfer/<int:transfer_id>/delete/',stock_transfer_delete,name='stock_transfer_delete'),

    path("stock_movement/", stock_movement ,name='stock_movement')




]