
from django.contrib import messages
import uuid
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.http import HttpResponseForbidden
from inventory.models import OutletRequest, OutletRequestItem, Product
from django.db import transaction


@login_required
def outlet_request_list(request):
    requests_qs = None

    if request.user.role == "Admin":
        requests_qs = (
            OutletRequest.objects.select_related('outlet', 'requested_by', 'reviewed_by')
            .order_by('-created_at')
        )

    elif request.user.role == "Manager":
        requests_qs = (
            OutletRequest.objects.select_related('outlet', 'requested_by', 'reviewed_by')
            .filter(requested_by=request.user)
            .order_by('-created_at')
        )

    else:
        return HttpResponseForbidden("You are not allowed to access outlet requests.")

    return render(
        request,
        'inventory/outlet_request/outlet_request_list.html',
        {'outlet_requests': requests_qs},
    )



@login_required
def outlet_request_create(request):

    if request.user.role != "Manager":
        return HttpResponseForbidden("Only managers can create outlet requests.")

    if request.user.outlet is None:
        messages.error(request, "You do not have an assigned outlet.")
        return redirect('outlet_request_list')

    if request.method == 'POST':

        notes = request.POST.get('notes', '').strip() or None

        product_ids = request.POST.getlist('product_id')
        requested_qtys = request.POST.getlist('requested_qty')

        if not product_ids:
            messages.error(request, 'At least one product is required.')
            return redirect('outlet_request_create')

        if len(product_ids) != len(requested_qtys):
            messages.error(request, 'Invalid request item data. Please try again.')
            return redirect('outlet_request_create')

        valid_items = []

        for prod_id, qty in zip(product_ids, requested_qtys):
            if not prod_id or not qty:
                continue

            qty_int = int(qty)

            if qty_int <= 0:
                continue

            valid_items.append({
                'product_id': prod_id,
                'requested_qty': qty_int,
            })

        if not valid_items:
            messages.error(request, 'Please add at least one valid product row.')
            return redirect('outlet_request_create')

        outlet_req = OutletRequest.objects.create(
            request_number=f"REQ-{uuid.uuid4().hex[:10].upper()}",
            outlet=request.user.outlet,
            status='PENDING',
            notes=notes,
            requested_by=request.user,
        )

        for item in valid_items:
            OutletRequestItem.objects.create(
                outlet_request=outlet_req,
                product_id=item['product_id'],
                requested_qty=item['requested_qty'],
            )

        messages.success(request, f'Outlet request #{outlet_req.id} submitted.')

        return redirect('outlet_request_detail', request_id=outlet_req.id)

    context = {
        'outlets': request.user.outlet,
        'products': Product.objects.all().order_by('name'),
    }

    return render(request, 'inventory/outlet_request/outlet_request_create.html', context)


@login_required
def outlet_request_detail(request, request_id):

    outlet_req = get_object_or_404(
        OutletRequest.objects.select_related('outlet', 'requested_by', 'reviewed_by')
        .prefetch_related('items__product'),
        pk=request_id,
    )

    if request.user.role == "Admin":
        pass

    elif request.user.role == "Manager":
        if outlet_req.requested_by != request.user:
            return HttpResponseForbidden("You cannot access another manager's request.")

    else:
        return HttpResponseForbidden("You are not allowed to access this request.")

    return render(
        request,
        'inventory/outlet_request/outlet_request_detail.html',
        {'outlet_req': outlet_req},
    )




@login_required
@transaction.atomic
def outlet_request_approve(request, request_id):

    if request.user.role != "Admin":
        return HttpResponseForbidden("Only admins can approve outlet requests.")

    outlet_req = get_object_or_404(OutletRequest, pk=request_id)

    if request.method == 'POST':
        print(request.POST)
        if outlet_req.status != 'PENDING':
            messages.error(request, f'Cannot approve a request in {outlet_req.status} status.')
            return redirect('outlet_request_detail', request_id=outlet_req.id)

        status=request.POST.get("status","")

        if status == "Approved":

            for item in outlet_req.items.all():
                approved_val = int(request.POST.get(f'approved_{item.id}', 0) or 0)

                if approved_val < 0:
                    approved_val = 0

                item.approved_qty = approved_val
                item.save(update_fields=['approved_qty'])

            outlet_req.status = 'APPROVED'
            outlet_req.reviewed_by = request.user
            outlet_req.save(update_fields=['status', 'reviewed_by', 'updated_at'])

            messages.success(request, f'Outlet request #{outlet_req.id} approved.')
        elif status=="Rejected":

            outlet_req.status ="REJECTED"
            outlet_req.reviewed_by = request.user
            outlet_req.save(update_fields=['status', 'reviewed_by', 'updated_at'])
            messages.success(request, f'Outlet request #{outlet_req.id} rejected.')

        else:
            return HttpResponseForbidden("Bad request.")

    return redirect('outlet_request_detail', request_id=outlet_req.id)