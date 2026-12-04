from django.shortcuts import render

# Create your views here.


def billing_page(request):
    return render(request, 'sales/billing_system/billing.html')
