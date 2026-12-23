from django.contrib import admin
from .models import Attendance, AttendanceApproval
class ApprovalInline(admin.TabularInline):
    model = AttendanceApproval
    extra = 0
    readonly_fields = ("reviewed_by", "action", "remarks", "reviewed_at")
    can_delete = False
@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("user", "attendance_date", "check_in", "check_out", "status")
    list_filter = ("status", "attendance_type", "attendance_date")
    search_fields = ("user__username", "user__employee_id", "user__first_name", "user__last_name")
    inlines = [ApprovalInline]
    readonly_fields = ("submitted_at", "updated_at")
admin.site.register(AttendanceApproval)
