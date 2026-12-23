from django.conf import settings
from django.db import models
from django.utils import timezone

class Attendance(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SP_APPROVED = "SP_APPROVED", "Approved by SP"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    class AttendanceType(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        HALF_DAY = "HALF_DAY", "Half Day"
        FIELD_DUTY = "FIELD_DUTY", "Field Duty"
        OFFICIAL_DUTY = "OFFICIAL_DUTY", "Official Duty"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="attendance_records")
    attendance_date = models.DateField(default=timezone.localdate)
    check_in = models.TimeField(null=True, blank=True)
    check_out = models.TimeField(null=True, blank=True)
    location = models.CharField(max_length=255, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    attendance_type = models.CharField(max_length=20, choices=AttendanceType.choices, default=AttendanceType.PRESENT)
    remarks = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-attendance_date", "-submitted_at"]
        constraints = [models.UniqueConstraint(fields=["user", "attendance_date"], name="uniq_attendance_user_date")]

    def __str__(self):
        return f"{self.user} - {self.attendance_date}"

    @property
    def working_minutes(self):
        if not self.check_in or not self.check_out:
            return None
        start = timezone.datetime.combine(self.attendance_date, self.check_in)
        end = timezone.datetime.combine(self.attendance_date, self.check_out)
        return max(0, int((end - start).total_seconds() // 60))

class AttendanceApproval(models.Model):
    class Action(models.TextChoices):
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    attendance = models.ForeignKey(Attendance, on_delete=models.PROTECT, related_name="approval_history")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="attendance_reviews")
    action = models.CharField(max_length=10, choices=Action.choices)
    remarks = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-reviewed_at"]

class AttendanceNotification(models.Model):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="attendance_notifications"
    )
    attendance = models.ForeignKey(Attendance, on_delete=models.CASCADE, related_name="notifications")
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(
            fields=["recipient", "attendance"], name="uniq_attendance_notification_recipient"
        )]
