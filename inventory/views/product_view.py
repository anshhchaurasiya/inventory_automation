from django.core.checks import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from inventory.models import Product, Category, Supplier, StockMovement,Stock,Outlet
from inventory.serializer import ProductSerializer, AddExistingProductSerializer
from django.db import transaction



class ProductView(View):

    def get(self, request):

        if request.path.endswith('/add/'):
            categories = Category.objects.all()
            suppliers = Supplier.objects.all()

            return render(request, 'inventory/product/product_add.html', {
                'categories': categories,
                'suppliers': suppliers
            })

        name = request.GET.get('name', '').strip()
        sku = request.GET.get('sku', '').strip().upper()
        if request.user.role =='Admin':
            outlet_id=3 # warehouse id
        else:
            outlet_id=request.user.outlet_id
        
        products = Product.objects.filter(
            stocks__outlet_id=outlet_id
        ).values(
            'id',
            'sku',
            'name',
            'category__name',
            'purchase_price',
            'gst',
            'MRP',
            'stocks__quantity'
        )

        if name:
            products = products.filter(name__icontains=name)

        if sku:
            products = products.filter(sku__icontains=sku)

        return render(request, 'inventory/product/product_list.html', {
            'products': products
        })

    # Add product
    def post(self, request):
        data = request.POST
        serializer = ProductSerializer(data=data)
        reason = data.get('Reason', 'Initial stock')  # Default reason if not provided
        if reason is None or reason.strip() == '':
            reason = 'Initial stock'  # Set default reason if empty
        if serializer.is_valid():
            product=serializer.save()
        #     StockMovement.objects.create(
        #     product=product,  # Assuming you want to create a stock movement for the first product
        #     movement_type='IN',
        #     quantity=product.stock_quantity,
        #     reason=reason
        # )
            return render(request, 'inventory/product/product_add.html', {
            'success': f"Successfully added {product.stock_quantity} items to stock for {product.name}."
        })

        # If invalid, re-render form with errors and dropdown data
        categories = Category.objects.all()
        suppliers = Supplier.objects.all()
        return render(request, 'inventory/product/product_add.html', {
            'errors': serializer.errors,
            'categories': categories,
            'suppliers': suppliers,
            'form_data': request.POST
        })



# adding existing product
def add_existing_product(request):

    if request.method == 'POST':
        if request.user.role == 'Admin':
            outlet_id = 1
        else:
            outlet_id = request.user.outlet_id

        data = request.POST
        serializer = AddExistingProductSerializer(data=data)

        reason = data.get('Reason', 'Initial stock')
        if reason is None or reason.strip() == '':
            reason = 'Initial stock'

        if serializer.is_valid():

            sku = serializer.validated_data['sku']
            quantity = serializer.validated_data['additional_quantity']

            with transaction.atomic():

                product = Product.objects.get(sku=sku)
                outlet = Outlet.objects.get(id=outlet_id)

                stock = Stock.objects.filter(product=product, outlet=outlet).first()

                if stock is None:
                    Stock.objects.create(
                        product=product,
                        outlet=outlet,
                        quantity=quantity
                    )
                else:
                    stock.quantity += quantity
                    stock.save()

            return render(request, 'inventory/product/add_existing_product.html', {
                'success': f"Successfully added {quantity} items to stock for {product.name}."
            })

        return render(request, 'inventory/product/add_existing_product.html', {
            'errors': serializer.errors
        })

    return render(request, 'inventory/product/add_existing_product.html')