from decimal import Decimal
import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from inventory.models import Outlet, Product, Supplier, SupplierPurchase, SupplierPurchaseItem
from inventory.services import receive_supplier_purchase


@login_required
def supplier_purchase_list(request):
    purchases = (
        SupplierPurchase.objects.select_related('supplier', 'warehouse', 'created_by')
        .order_by('-created_at')
    )
    return render(
        request,
        'inventory/purchase/supplier_purchase_list.html',
        {'purchases': purchases},
    )


@login_required
def supplier_purchase_create(request):
    if request.method == 'POST':
        supplier_id = request.POST.get('supplier')
        warehouse_id = request.POST.get('warehouse')
        invoice_number = request.POST.get('invoice_number', '').strip()
        notes = request.POST.get('notes', '').strip()

        product_ids = request.POST.getlist('product_id')
        quantities = request.POST.getlist('ordered_qty')
        prices = request.POST.getlist('unit_purchase_price')
        tax_rates = request.POST.getlist('tax_rate')

        if not supplier_id or not warehouse_id or not product_ids:
            messages.error(request, 'Supplier, warehouse, and at least one product are required.')
            return redirect('supplier_purchase_create')

        purchase = SupplierPurchase.objects.create(
            purchase_number=f"PO-{timezone.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}",
            supplier_id=supplier_id,
            warehouse_id=warehouse_id,
            invoice_number=invoice_number or None,
            status='ORDERED',
            notes=notes or None,
            created_by=request.user,
        )

        for prod_id, qty, price, tax in zip(product_ids, quantities, prices, tax_rates):
            if not prod_id or not qty:
                continue
            SupplierPurchaseItem.objects.create(
                purchase=purchase,
                product_id=prod_id,
                batch_code=f"B-{timezone.now().strftime('%y%m%d')}-{uuid.uuid4().hex[:4].upper()}",
                ordered_qty=int(qty),
                unit_purchase_price=Decimal(price or '0.00'),
                tax_rate=Decimal(tax or '0.00'),
            )

        messages.success(request, f'Purchase order {purchase.purchase_number} created.')
        return redirect('supplier_purchase_detail', purchase_id=purchase.id)

    context = {
        'suppliers': Supplier.objects.all().order_by('name'),
        'warehouses': Outlet.objects.filter(outlet_type='Warehouse').order_by('name'),
        'products': Product.objects.all().order_by('name'),
    }
    return render(request, 'inventory/purchase/supplier_purchase_create.html', context)


@login_required
def supplier_purchase_detail(request, purchase_id):
    purchase = get_object_or_404(
        SupplierPurchase.objects.select_related('supplier', 'warehouse', 'created_by')
        .prefetch_related('items__product'),
        pk=purchase_id,
    )
    return render(
        request,
        'inventory/purchase/supplier_purchase_detail.html',
        {'purchase': purchase},
    )


@login_required
def supplier_purchase_receive(request, purchase_id):
    purchase = get_object_or_404(SupplierPurchase, pk=purchase_id)

    if request.method == 'POST':
        received_items = []
        for item in purchase.items.all():
            accepted = int(request.POST.get(f'accepted_{item.id}', 0) or 0)
            damaged = int(request.POST.get(f'damaged_{item.id}', 0) or 0)
            if accepted > 0 or damaged > 0:
                received_items.append({
                    'item_id': item.id,
                    'accepted_qty': accepted,
                    'damaged_qty': damaged,
                })

        try:
            receive_supplier_purchase(purchase.id, received_items, request.user)
            messages.success(request, f'Stock received for {purchase.purchase_number}.')
        except ValidationError as exc:
            messages.error(request, str(exc))

    return redirect('supplier_purchase_detail', purchase_id=purchase.id)