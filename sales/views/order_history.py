

from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404,redirect
from sales.models import Purchase


@login_required()
def order_history(request):
    outlet_id=request.user.outlet_id
    if request.user.role=='Admin':
         order_history=order_history = Purchase.objects.all().order_by("-purchase_date")
         return render(request,"sales/orders_history_page.html",{"order_history":order_history})
         
    if outlet_id:
        if request.user.role=="Manager":
            order_history=order_history = Purchase.objects.filter(outlet_id=outlet_id).order_by("-purchase_date")

        else: # if salesman seeing order history
            order_history=order_history = Purchase.objects.filter(outlet_id=outlet_id,user_id=request.user).order_by("-purchase_date")
    else:
        return  redirect("login")
    return render(request,"sales/orders_history_page.html",{"order_history":order_history})

@login_required()
def order_details(request,purchase_id):
    if  request.user.role=="Admin":
        order_details = get_object_or_404(
        Purchase.objects.prefetch_related('items__product'),
        id=purchase_id
    )
        
    elif request.user.role=="Manager":
            if request.user.outlet_id:
                order_details = get_object_or_404(
            Purchase.objects.prefetch_related('items__product'),
            id=purchase_id,
            outlet_id=request.user.outlet_id)
            else: #show object 404 when manager enter but dont have any outlet id assigned to them
                order_details = get_object_or_404(
            Purchase.objects.prefetch_related('items__product'),
            id=purchase_id,
            outlet_id=0
            )
                
            
    else:
        order_details = get_object_or_404(
        Purchase.objects.prefetch_related('items__product'),
        id=purchase_id,
        user=request.user
    )

    return render(request, 'sales/order_details.html', {
        "order_details":order_details
    })
