from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from drf_spectacular.types import OpenApiTypes
from .models import Attendance, AttendanceApproval, AttendanceNotification

class AttendanceApprovalSerializer(serializers.ModelSerializer):
    reviewer_name = serializers.CharField(source="reviewed_by.get_full_name", read_only=True)
    class Meta:
        model = AttendanceApproval
        fields = ("id", "action", "remarks", "reviewed_at", "reviewer_name")

class AttendanceSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="user.get_full_name", read_only=True)
    employee_id = serializers.CharField(source="user.employee_id", read_only=True)
    police_station_name = serializers.CharField(source="user.police_station.name", read_only=True, default=None)
    working_minutes = serializers.IntegerField(read_only=True)
    approval_history = serializers.SerializerMethodField()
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
            "approval_history",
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

    @extend_schema_field(AttendanceApprovalSerializer(many=True))
    def get_approval_history(self, obj):
        return AttendanceApprovalSerializer(
            obj.approval_history.select_related("reviewed_by").all(), many=True
        ).data

class ApprovalSerializer(serializers.Serializer):
    remarks = serializers.CharField(required=False, allow_blank=True)

class AttendanceNotificationSerializer(serializers.ModelSerializer):
    attendance_id = serializers.IntegerField(read_only=True)
    attendance_status = serializers.CharField(source="attendance.status", read_only=True)
    attendance_date = serializers.DateField(source="attendance.attendance_date", read_only=True)
    employee_name = serializers.CharField(source="attendance.user.get_full_name", read_only=True)
    employee_id = serializers.CharField(source="attendance.user.employee_id", read_only=True)
    is_read = serializers.SerializerMethodField()

    class Meta:
        model = AttendanceNotification
        fields = (
            "id", "attendance_id", "attendance_status", "attendance_date",
            "employee_name", "employee_id", "created_at", "read_at", "is_read",
        )
        read_only_fields = fields

    @extend_schema_field(OpenApiTypes.BOOL)
    def get_is_read(self, obj):
        return obj.read_at is not None
