from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    class Role(models.TextChoices):
        SUPER_ADMIN = "SUPER_ADMIN", "Super Admin"
        SP = "SP", "Superintendent of Police"
        USER = "USER", "User"

    employee_id = models.CharField(max_length=40, unique=True, null=True, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.USER)
    designation = models.CharField(max_length=120, blank=True)
    mobile_number = models.CharField(max_length=20, blank=True)
    district = models.ForeignKey("organization.District", null=True, blank=True, on_delete=models.PROTECT, related_name="users")
    police_station = models.ForeignKey("organization.PoliceStation", null=True, blank=True, on_delete=models.PROTECT, related_name="users")

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.role})"
