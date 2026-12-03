
import calendar
from datetime import date, datetime

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import render, redirect
from django.utils import timezone

from authentication.models import CustomUser
from inventory.models import Outlet
from hr.models import Attendance


@login_required
def attendance_view(request):

    # Step 1: Check Manager role
    if request.user.role != 'Manager' and request.user.role != 'Admin':
        raise PermissionDenied

    # Step 2: Get outlets managed by the logged-in Manager
    outlets = Outlet.objects.filter(
        manager=request.user,
        is_active=True
    )

    if not outlets.exists():
        return render(request, 'hr/attendance.html', {
            'no_outlet': True
        })

    # Step 3: Get eligible employees from those outlets
    employees = CustomUser.objects.filter(
        outlet__in=outlets,
        role__in=['Staff', 'Sales']
    ).order_by('first_name', 'last_name', 'id')

    # Step 4: Determine which view to display
    view_mode = request.GET.get('view', 'monthly')
    

    # ==========================================
    # DAILY ATTENDANCE FORM
    # ==========================================

    if view_mode == 'daily':

        today = timezone.localdate()
        selected_date = today

        # Step 5: Read selected attendance date
        date_value = (
            request.POST.get('date')
            if request.method == 'POST'
            else request.GET.get('date')
        )

        if date_value:
            try:
                selected_date = date.fromisoformat(date_value)
            except (ValueError, TypeError):
                selected_date = today

        # Step 6: Handle bulk attendance submission
        if request.method == 'POST':

            valid_statuses = [
                'Present',
                'Absent',
                'Halfday',
                'On Leave'
            ]

            attendance_to_save = []

            for employee in employees:

                status = request.POST.get(
                    f'attendance_{employee.id}'
                )

                # Unselected employees remain unchanged
                if not status:
                    continue

                if status not in valid_statuses:
                    raise PermissionDenied(
                        'Invalid attendance status.'
                    )

                attendance_to_save.append({
                    'employee': employee,
                    'status': status
                })

            # Save all selected attendance records
            with transaction.atomic():

                for item in attendance_to_save:

                    Attendance.objects.update_or_create(
                        employee=item['employee'],
                        date=selected_date,
                        defaults={
                            'status': item['status'],
                            'recorded_by': request.user
                        }
                    )

            # Redirect after successful submission
            return redirect(
                f"{request.path}?view=daily&date={selected_date.isoformat()}"
            )

        # Step 7: Retrieve existing attendance for selected date
        existing_records = Attendance.objects.filter(
            employee__in=employees,
            date=selected_date
        )

        attendance_data = {
            record.employee_id: record.status
            for record in existing_records
        }

        # Step 8: Prepare employee rows for template
        employee_rows = []

        for employee in employees:

            employee_rows.append({
                'employee': employee,
                'status': attendance_data.get(employee.id, '')
            })

        context = {
            'daily_view': True,
            'employee_rows': employee_rows,
            'selected_date': selected_date,
        }

        return render(
            request,
            'hr/attendance.html',
            context
        )

    # ==========================================
    # MONTHLY ATTENDANCE REPORT
    # ==========================================

    # Step 9: Default to current month
    today = timezone.localdate()

    try:
        month = int(request.GET.get('month', today.month))
        year = int(request.GET.get('year', today.year))

        if month < 1 or month > 12 or year < 1 or year > 9999:
            raise ValueError

    except (ValueError, TypeError):
        month = today.month
        year = today.year

    # Step 10: Generate dates for selected month
    total_days = calendar.monthrange(year, month)[1]

    dates = [
        date(year, month, day)
        for day in range(1, total_days + 1)
    ]

    # Step 11: Paginate employees (10 per page)
    paginator = Paginator(employees, 10)

    page_obj = paginator.get_page(
        request.GET.get('page')
    )

    # Step 12: Retrieve attendance for displayed employees
    attendance_records = Attendance.objects.filter(
        employee__in=page_obj.object_list,
        date__year=year,
        date__month=month
    )

    attendance_lookup = {
        (record.employee_id, record.date): record.status
        for record in attendance_records
    }

    # Step 13: Prepare employee attendance rows
    employee_rows = []

    for employee in page_obj.object_list:

        daily_statuses = []

        for day in dates:

            status = attendance_lookup.get(
                (employee.id, day),
                ''
            )

            daily_statuses.append(status)

        employee_rows.append({
            'employee': employee,
            'daily_statuses': daily_statuses
        })

    # Step 14: Send data to template
    context = {
        'daily_view': False,
        'employee_rows': employee_rows,
        'dates': dates,
        'selected_month': month,
        'selected_year': year,
        'month_name': calendar.month_name[month],
        'month_choices': [
            (i, calendar.month_name[i])
            for i in range(1, 13)
        ],
        'page_obj': page_obj,
    }

    return render(
        request,
        'hr/attendance.html',
        context
    )



def attendance(request):
    if request.user.role != 'Manager':
        raise PermissionDenied  # so here first check if the user is a manager or not
    # now we have manager . so we have to check if the manager has any outlet or not. if not then we will show a message that you have no outlet to manage
    outlets = Outlet.objects.filter(manager=request.user, is_active=True)
    if not outlets.exists():
        return render(request, 'hr/attendance.html', {
            'no_outlet': True
        })  # here we are checking if manager has not assgined any outlet then we dont have any employee attendance to show.
    # now we are at the page where user is manager and has outlet assigned to him.
    current_month = datetime.now().month # here we are taking the current month so show when no month is selected by the user. by default
    # we will show the current month attendance of the employees.
    current_year = datetime.now().year # here we are taking the current year so show when no year is selected by the user. by default we will show the current year attendance of the employees.
    # now we have to get the month and year from the user if he has selected any    
    month = int(request.GET.get('month', current_month)) # if user has selected a month and year then we will take it from get else default month
    year = int(request.GET.get('year', current_year))

    # now we have to fetch all the attendance data of this month and year of the employees of this manager. so first we will get all the employees of this manager's outlet and then we will get the attendance data of these employees.
    employees = CustomUser.objects.filter(outlet_id=outlets, role__in=['Staff', 'Sales']).order_by('first_name', 'last_name', 'id') # here we are getting all the employees of this manager's outlet and then we will get the attendance data of these employees.
    # now we have employees of this manager's outlet. now we have to get the attendance data of these employees of this month and year.
    attendance_records = Attendance.objects.filter(employee_id=employees, date__year=year, date__month=month) # here we are getting the attendance data of these employees of this month and year.
    #now we have to create a dictionary of attendance data of these employees of this month and year. so that we can easily access the attendance data of these employees in the template.
    attendance_dict = {}
    