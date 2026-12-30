from django.views import View
from inventory.models import StockMovement
from django.http import HttpResponseForbidden
from django.shortcuts import render


def stock_movement(request):
    if request.user.role == "Admin":
        stock_movement=StockMovement.objects.all().order_by("-created_at")
        return  render(request,'inventory/stock_movement_logs/stock_movement.html',{"stock_movement":stock_movement})
    else:
        return HttpResponseForbidden("You are not allowed to access" )