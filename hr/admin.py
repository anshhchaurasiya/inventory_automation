from django.contrib import admin
from hr.models import Attendance


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):

    list_display = (
        'employee',
        'date',
        'status',
        'recorded_by',
        'created_at',
    )

    list_filter = ('status', 'date')

    search_fields = (
        'employee__email',
        'employee__first_name',
        'employee__last_name',
    )

    ordering = ('-date',)