from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Department profile", {"fields": ("employee_id", "role", "designation", "mobile_number", "district", "police_station")}),)
    list_display = ("username", "employee_id", "first_name", "last_name", "role", "district", "is_active")
    list_filter = ("role", "district", "is_active")
