from decimal import Decimal
from django.db import transaction
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import HttpResponseForbidden,HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.db.models import F
import uuid
from django.utils import timezone
from inventory.models import (
    Outlet,
    OutletRequest,
    Product,
    StockTransfer,
    StockTransferItem,
)
from inventory.services import dispatch_stock_transfer, verify_stock_transfer
from django.views import View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q


@login_required
def stock_transfer_list(request):

    if request.user.role == "Admin":
        transfers = StockTransfer.objects.all()
        outlet_id = 3

    elif request.user.role == "Manager":
        if request.user.outlet_id is None:
            return HttpResponseForbidden("You don't have any outlet assigned.")

        outlet_id = request.user.outlet_id

        transfers = StockTransfer.objects.filter(
            Q(source_outlet_id=outlet_id) |
            (
                Q(destination_outlet_id=outlet_id) &
                ~Q(status='DRAFT')
            )
        )

    else:
        return HttpResponseForbidden("You are not allowed to access stock transfers.")

    # Status filter
    selected_status = request.GET.get('status', '')

    if selected_status in dict(StockTransfer.STATUS_CHOICES):
        transfers = transfers.filter(status=selected_status)
    else:
        selected_status = ''

    # Source / Destination filter
    selected_direction = request.GET.get('direction', '')

    if selected_direction == 'source':
        transfers = transfers.filter(source_outlet_id=outlet_id)

    elif selected_direction == 'destination':
        transfers = transfers.filter(destination_outlet_id=outlet_id)

    else:
        selected_direction = ''

    transfers = (
        transfers.select_related(
            'source_outlet', 'destination_outlet', 'outlet_request',
            'dispatched_by', 'received_by'
        )
        .order_by('-created_at')
    )

    return render(
        request,
        'inventory/stock_transfer/stock_transfer_list.html',
        {
            'transfers': transfers,
            'status_choices': StockTransfer.STATUS_CHOICES,
            'selected_status': selected_status,
            'selected_direction': selected_direction,
        },
    )



class StockTransferCreateView(LoginRequiredMixin, View):

    def get(self, request):

        approved_requests = OutletRequest.objects.filter(
            status='APPROVED'
        ).select_related('outlet')

        if request.user.role == "Admin":

            outlet_id = 3  # Minal Warehouse

            products = Product.objects.filter(
            stocks__outlet_id=outlet_id,
            stocks__quantity__gt=0
        ).annotate(
            stock_quantity=F('stocks__quantity'),
            stock_damaged_quantity=F("stocks__damaged_quantity")
        ).order_by('name')
            

            context = {
                "source_outlet": Outlet.objects.filter(
                    id=outlet_id
                ).first(),
                "destination_outlets": Outlet.objects.exclude(
                    id=outlet_id
                ).order_by('name'),
                "products": products,
                "approved_requests": approved_requests,
            }

        else:  # Manager

            if request.user.outlet_id is None:
                return HttpResponseForbidden(
                    "You are not allowed to create transfer as u dont have any outlet assigned under you."
                )

            outlet_id = request.user.outlet_id

            products = Product.objects.filter(
                    stocks__outlet_id=outlet_id,
                    stocks__quantity__gt=0
                ).annotate(
                    stock_quantity=F('stocks__quantity'),
                    stock_damaged_quantity=F("stocks__damaged_quantity")
                ).order_by('name')            

            context = {
                "source_outlet": Outlet.objects.get(id=outlet_id),
                "destination_outlets": Outlet.objects.exclude(
                    id=outlet_id
                ).order_by('name'),
                "products": products,
                "approved_requests": approved_requests,
            }

        return render(
            request,
            'inventory/stock_transfer/stock_transfer_create.html',
            context
        )

    def post(self, request):

        if request.user.role not in ["Manager", "Admin"]:
            return HttpResponseForbidden(
                "You are not allowed to access this request."
            )

        source_outlet_id = request.POST.get('source_outlet')
        destination_outlet_id = request.POST.get('destination_outlet')
        outlet_request_id = request.POST.get('outlet_request') or None
        notes = request.POST.get('notes', '').strip() or None

        product_ids = request.POST.getlist('product_id')
        dispatched_qtys = request.POST.getlist('dispatched_qty')
        unit_costs = request.POST.getlist('unit_cost')

        # Validate submitted item data before database insertion
        if not (
            len(product_ids) == len(dispatched_qtys) == len(unit_costs)
        ):
            messages.error(
                request,
                'Invalid transfer item data. Please try again.'
            )
            return redirect('stock_transfer_create')

        if len([i for i in product_ids if i]) != len(
            set(i for i in product_ids if i)
        ):
            messages.error(
                request,
                'Invalid transfer item data. Please try again.'
            )
            return redirect('stock_transfer_create')

        if not source_outlet_id or not destination_outlet_id or not product_ids:
            messages.error(
                request,
                'Source, destination, and at least one product are required.'
            )
            return redirect('stock_transfer_create')

        if source_outlet_id == destination_outlet_id:
            messages.error(
                request,
                'Source and destination outlets cannot be the same.'
            )
            return redirect('stock_transfer_create')

        # Prepare valid items before creating the transfer
        valid_items = []

        for prod_id, qty, cost in zip(
            product_ids, dispatched_qtys, unit_costs
        ):

            if not prod_id or not qty:
                continue

            try:
                qty_int = int(qty)
                unit_cost = Decimal(cost or '0.00')

            except (ValueError, ArithmeticError):
                messages.error(
                    request,
                    'Invalid transfer item data. Please try again.'
                )
                return redirect('stock_transfer_create')

            if qty_int <= 0:
                continue

            valid_items.append({
                'product_id': prod_id,
                'dispatched_qty': qty_int,
                'unit_cost': unit_cost,
            })

        if not valid_items:
            messages.error(
                request,
                'Please add at least one valid product row.'
            )
            return redirect('stock_transfer_create')

        # Create transfer and items only after validation
        with transaction.atomic():

            transfer = StockTransfer.objects.create(
                transfer_number=f"TR-{timezone.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}",
                source_outlet_id=source_outlet_id,
                destination_outlet_id=destination_outlet_id,
                outlet_request_id=outlet_request_id,
                status='DRAFT',
                notes=notes,
                created_by=request.user,
                dispatched_by=request.user
            )

            for item in valid_items:

                StockTransferItem.objects.create(
                    transfer=transfer,
                    product_id=item['product_id'],
                    dispatched_qty=item['dispatched_qty'],
                    unit_cost=item['unit_cost'],
                )

        messages.success(
            request,
            f'Stock transfer #{transfer.id} created as DRAFT.'
        )

        return redirect(
            'stock_transfer_detail',
            transfer_id=transfer.id
        )

@login_required
def stock_transfer_delete(request, transfer_id):

    if request.method != "POST":
        return HttpResponseForbidden("Invalid request method.")

    transfer = StockTransfer.objects.filter(
        id=transfer_id
    ).first()

    if transfer is None:
        return HttpResponseForbidden(
            "Stock transfer not found."
        )

    if transfer.status != 'DRAFT':
        return HttpResponseForbidden(
            "Only DRAFT transfers can be deleted."
        )

    transfer.delete()

    messages.success(
        request,
        "Stock transfer deleted successfully."
    )

    return redirect('stock_transfer_list')

@login_required
def stock_transfer_detail(request, transfer_id):

    if request.user.role == "Admin":
        transfers = StockTransfer.objects.all()

    elif request.user.role == "Manager":
        if request.user.outlet_id is None:
            return HttpResponseForbidden( "Your role does not have permission to view stock transfers as you dont have any outlet assigned" )
        else:
            transfers = StockTransfer.objects.filter(
                Q(source_outlet_id=request.user.outlet_id) |
                Q(destination_outlet_id=request.user.outlet_id)
            )

    else:
        return HttpResponseForbidden(
            "Your role does not have permission to view stock transfers."
        )

    transfer = (
        transfers.select_related(
            'source_outlet',
            'destination_outlet',
            'outlet_request',
            'dispatched_by',
            'received_by'
        )
        .prefetch_related('items__product')
        .filter(pk=transfer_id)
        .first()
    )

    if transfer is None:
        return HttpResponse("Stock transfer not found or access denied.", status=404)

    # Continue with your detail logic
    return render(
        request,
        'inventory/stock_transfer/stock_transfer_detail.html',
        {'transfer': transfer},
    )


@login_required
def stock_transfer_dispatch(request, transfer_id):

    transfer = get_object_or_404(StockTransfer, pk=transfer_id)

    if request.method != 'POST':
        return HttpResponseForbidden("Invalid request method.")

    if not (
        request.user.role == "Admin" or
        (
            request.user.role == "Manager" and
            request.user.outlet_id == transfer.source_outlet_id
        )
    ):
        return HttpResponseForbidden("You are not authorized to dispatch this transfer.")

    try:
        dispatch_stock_transfer(transfer.id, request.user)
        messages.success(request, f'Transfer #{transfer.id} dispatched (IN_TRANSIT).')

    except ValidationError as exc:
        messages.error(request, str(exc))

    return redirect('stock_transfer_detail', transfer_id=transfer.id)


@login_required
def stock_transfer_verify(request, transfer_id):

    transfer = get_object_or_404(StockTransfer, pk=transfer_id)

    # Authorization check
    if not (
        request.user.role == "Admin" or
        (
            request.user.role == "Manager" and
            request.user.outlet_id == transfer.destination_outlet_id
        )
    ):
        return HttpResponseForbidden("You are not authorized to verify this transfer.")

    if request.method != 'POST':
        return HttpResponseForbidden("Invalid request method.")

    received_items = []

    for item in transfer.items.all():
        accepted = int(request.POST.get(f'accepted_{item.id}', 0) or 0)
        damaged = int(request.POST.get(f'damaged_{item.id}', 0) or 0)

        if accepted > 0 or damaged > 0:
            received_items.append({
                'item_id': item.id,
                'accepted_qty': accepted,
                'damaged_qty': damaged,
            })

    try:
        verify_stock_transfer(transfer.id, received_items, request.user)
        messages.success(request, f'Transfer #{transfer.id} verified.')

    except ValidationError as exc:
        messages.error(request, str(exc))

    return redirect('stock_transfer_detail', transfer_id=transfer.id)