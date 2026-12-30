from django.http import HttpResponse
from authentication.serializers import RegisterSerializer
from django.contrib.auth import authenticate, login as auth_login, logout 
from django.contrib.auth.decorators import login_required
from authentication.models import CustomUser
from django.shortcuts import render,redirect
from django.contrib import messages





def register_view(request):

    if request.method == 'POST':
        serializer = RegisterSerializer(data=request.POST)
        if serializer.is_valid():
            serializer.save()
            return redirect('cart-page')
        print(serializer.errors)
        # print(request.POST)
        form_data=request.POST.copy()
        form_data.pop('password', None)
        form_data.pop('confirm_password', None)
        return render(request, 'authentication/registration.html',{ 'errors': serializer.errors,
                'form_data': form_data})

    else:
        return render(request, 'authentication/registration.html')

def login(request):
    if request.method=='POST':
        email=request.POST.get('email')
        password=request.POST.get('password')
        user = authenticate(request, email=email, password=password) 
        if user is not None:
            auth_login(request, user)
            if request.user.role == 'Manager':
                # return redirect('manager_dashboard')
                return redirect('billing-page')
            elif request.user.role =='Admin':
                # return redirect('admin_dashboard')
                return redirect('billing-page')
            else:
                return redirect('billing-page')
        
        else:
            return render(request, 'authentication/login.html',context={"error":"Invalid email or password",
                                                                        "email":email})
    else:
        return render(request, 'authentication/login.html')

@login_required()
def logout_view(request):
    logout(request)
    messages.success(request, "You have been logged out successfully",extra_tags="auth")
    return redirect("login")  # or reverse("login") with no args/kwargs
    
