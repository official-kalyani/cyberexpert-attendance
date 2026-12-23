from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Department profile", {"fields": ("employee_id", "role", "designation", "mobile_number", "district", "police_station")}),)
    list_display = ("username", "employee_id", "first_name", "last_name", "role", "district", "is_active")
    list_filter = ("role", "district", "is_active")

    def has_module_permission(self, request):
        """Keep account administration limited to Django superusers."""
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
