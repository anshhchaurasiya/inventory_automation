from decimal import Decimal
import uuid
from django.http import HttpResponseNotAllowed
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
        'inventory/supplier_purchase/supplier_purchase_list.html',
        {'purchases': purchases},
    )


@login_required
def supplier_purchase_create(request):
    if request.method == 'POST':
        supplier_id = request.POST.get('supplier')
        warehouse_id = request.POST.get('warehouse')
        invoice_number = request.POST.get('invoice_number', '').strip()
        notes = request.POST.get('notes', '').strip()
        status=request.POST.get('status', 'DRAFT').strip()

        product_ids = request.POST.getlist('product_id')
        quantities = request.POST.getlist('ordered_qty')
        prices = request.POST.getlist('unit_purchase_price')
        tax_rates = request.POST.getlist('tax_rate')

        if not (len(product_ids) == len(quantities) == len(prices) == len(tax_rates)):
            messages.error(request, 'Invalid purchase item data. Please try again.')
            return redirect('supplier_purchase_create')

        if not supplier_id or not warehouse_id or not product_ids:
            messages.error(request, 'Supplier, warehouse, and at least one product are required.')
            return redirect('supplier_purchase_create')

        purchase = SupplierPurchase.objects.create(
            purchase_number=f"PO-{timezone.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}",
            supplier_id=supplier_id,
            warehouse_id=warehouse_id,
            invoice_number=invoice_number or None,
            status=status,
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
                gst_percent=Decimal(tax or '0.00'),
            )
        # Calculate total after all items are created.
        purchase.calculate_total_amount()

        messages.success(request, f'Purchase order #{purchase.id} created.')
        return redirect('supplier_purchase_detail', purchase_id=purchase.id)

    context = {
        'suppliers': Supplier.objects.all().order_by('name'),
        'warehouses': Outlet.objects.filter(outlet_type='Warehouse').order_by('name'),
        'products': Product.objects.all().order_by('name'),
    }
    return render(request, 'inventory/supplier_purchase/supplier_purchase_create.html', context)


@login_required
def supplier_purchase_detail(request, purchase_id):
    purchase = get_object_or_404(
        SupplierPurchase.objects.select_related('supplier', 'warehouse', 'created_by')
        .prefetch_related('items__product'),
        pk=purchase_id,
    )

    return render(
        request,
        'inventory/supplier_purchase/supplier_purchase_detail.html',
        {'purchase': purchase},
    )


@login_required
def supplier_purchase_receive(request, purchase_id):
    purchase = get_object_or_404(SupplierPurchase, pk=purchase_id)
    if request.method == 'POST':
        invoice_number = request.POST.get('invoice_number', '').strip()
        purchased_at = request.POST.get('purchased_at', '').strip()

        update_fields = []
        if invoice_number and not purchase.invoice_number:
            purchase.invoice_number = invoice_number
            update_fields.append('invoice_number')
        if purchased_at and not purchase.purchased_at:
            purchase.purchased_at = purchased_at
            update_fields.append('purchased_at')
        if update_fields:
            purchase.save(update_fields=update_fields)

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
            messages.success(request, f'Stock received for purchase order #{purchase.id}.')
        except ValidationError as exc:
            messages.error(request, str(exc))

    return redirect('supplier_purchase_detail', purchase_id=purchase.id)


@login_required
def supplier_purchase_place_order(request, purchase_id):

    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    purchase = get_object_or_404(SupplierPurchase, pk=purchase_id)

    if purchase.status != 'DRAFT':
        messages.error(request, 'Only draft purchases can be placed.')
        return redirect('supplier_purchase_detail', purchase_id=purchase.id)

    purchase.status = 'ORDERED'
    purchase.save(update_fields=['status'])

    messages.success(request, 'Purchase order placed successfully.')

    return redirect('supplier_purchase_detail', purchase_id=purchase.id)

@login_required
def supplier_purchase_cancel(request, purchase_id):
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    purchase = get_object_or_404(SupplierPurchase, pk=purchase_id)

    if purchase.status == 'ORDERED':
        purchase.status = 'CANCELED'
        purchase.save(update_fields=['status'])
        messages.success(request, 'Purchase order canceled successfully.')
        return redirect('supplier_purchase_detail', purchase_id=purchase.id)

    elif purchase.status == 'DRAFT':
        purchase.delete()
        messages.success(request, 'Purchase order deleted successfully.')
        return redirect('supplier_purchase_list')
    
    else:
        messages.error(request, 'Invalid purchase status.')
        return redirect('supplier_purchase_detail', purchase_id=purchase.id)
    

    



    
