from rest_framework import serializers
from .models import Attendance, AttendanceApproval

class AttendanceSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="user.get_full_name", read_only=True)
    employee_id = serializers.CharField(source="user.employee_id", read_only=True)
    police_station_name = serializers.CharField(source="user.police_station.name", read_only=True, default=None)
    working_minutes = serializers.IntegerField(read_only=True)
    status = serializers.ChoiceField(
        choices=Attendance.Status.choices,
        read_only=True,
        help_text=(
            "PENDING: awaiting SP review; SP_APPROVED: awaiting administrator review; "
            "APPROVED: final approval; REJECTED: rejected at either review stage."
        ),
    )

    class Meta:
        model = Attendance
        fields = [
            "id", "user", "employee_name", "employee_id", "police_station_name",
            "attendance_date", "check_in", "check_out", "location", "latitude",
            "longitude", "attendance_type", "remarks", "status",
            "submitted_at", "updated_at", "working_minutes",
        ]
        read_only_fields = ("id", "user", "status", "submitted_at", "updated_at")

    def validate(self, attrs):
        check_in = attrs.get("check_in", getattr(self.instance, "check_in", None))
        check_out = attrs.get("check_out", getattr(self.instance, "check_out", None))
        if check_in and check_out and check_out <= check_in:
            raise serializers.ValidationError({"check_out": "Check-out must be later than check-in."})
        if self.instance and self.instance.status != Attendance.Status.PENDING:
            raise serializers.ValidationError("Only pending attendance can be edited.")
        return attrs

class ApprovalSerializer(serializers.Serializer):
    remarks = serializers.CharField(required=False, allow_blank=True)

class AttendanceApprovalSerializer(serializers.ModelSerializer):
    reviewer_name = serializers.CharField(source="reviewed_by.get_full_name", read_only=True)
    class Meta:
        model = AttendanceApproval
        fields = ("id", "action", "remarks", "reviewed_at", "reviewer_name")
