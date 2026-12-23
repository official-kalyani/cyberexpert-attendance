from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import viewsets, status, mixins
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema, OpenApiResponse
from apps.accounts.permissions import IsSP, is_admin
from apps.audit.models import AuditLog
from .models import Attendance, AttendanceApproval, AttendanceNotification
from .serializers import AttendanceSerializer, ApprovalSerializer, AttendanceNotificationSerializer
from apps.accounts.models import User

class AttendanceViewSet(viewsets.ModelViewSet):
    """Attendance records visible to the signed-in employee, SP, or administrator."""
    queryset = Attendance.objects.none()
    serializer_class = AttendanceSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "attendance_type", "attendance_date"]
    search_fields = ["user__username", "user__employee_id", "user__first_name", "user__last_name"]
    ordering_fields = ["attendance_date", "submitted_at"]

    def get_queryset(self):
        u = self.request.user
        qs = Attendance.objects.select_related("user", "user__district", "user__police_station")
        if is_admin(u):
            return qs
        if u.role == "SP":
            return qs.filter(user__district=u.district)
        return qs.filter(user=u)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user, status=Attendance.Status.PENDING)
        obj = serializer.instance
        self._notify_respective_sps(obj)
        AuditLog.objects.create(actor=self.request.user, action="ATTENDANCE_SUBMITTED",
                                object_type="Attendance", object_id=str(obj.pk))

    @staticmethod
    def _notify_respective_sps(attendance):
        district_id = attendance.user.district_id
        if not district_id and attendance.user.police_station_id:
            district_id = attendance.user.police_station.district_id
        if not district_id:
            return
        recipients = User.objects.filter(
            role="SP", is_active=True
        ).filter(
            Q(district_id=district_id) | Q(police_station__district_id=district_id)
        ).distinct()
        AttendanceNotification.objects.bulk_create([
            AttendanceNotification(recipient=recipient, attendance=attendance)
            for recipient in recipients
        ], ignore_conflicts=True)

    def perform_update(self, serializer):
        obj = serializer.save()
        self._notify_respective_sps(obj)
        AuditLog.objects.create(actor=self.request.user, action="ATTENDANCE_UPDATED",
                                object_type="Attendance", object_id=str(obj.pk))

class SPApprovalViewSet(viewsets.GenericViewSet):
    """Two-stage attendance review: SP review first, administrator review second."""
    queryset = Attendance.objects.none()
    serializer_class = AttendanceSerializer
    permission_classes = [IsAuthenticated, IsSP]

    def get_queryset(self):
        qs = Attendance.objects.select_related("user", "user__district", "user__police_station")
        if is_admin(self.request.user):
            return qs
        return qs.filter(user__district=self.request.user.district)

    @action(detail=False, methods=["get"], url_path="pending")
    @extend_schema(
        summary="List attendance awaiting this role's review",
        description=(
            "SPs receive PENDING records in their assigned district. Super Admins and "
            "Django superusers receive SP_APPROVED records awaiting final review."
        ),
        responses={200: AttendanceSerializer(many=True)},
    )
    def pending(self, request):
        stage = Attendance.Status.SP_APPROVED if is_admin(request.user) else Attendance.Status.PENDING
        qs = self.get_queryset().filter(status=stage)
        page = self.paginate_queryset(qs)
        serializer = self.get_serializer(page if page is not None else qs, many=True)
        return self.get_paginated_response(serializer.data) if page is not None else Response(serializer.data)

    @action(detail=True, methods=["get"], url_path="detail")
    @extend_schema(
        summary="Get an attendance record for review",
        description="Returns a record within the caller's review scope.",
        responses={200: AttendanceSerializer},
    )
    def detail(self, request, pk=None):
        return Response(self.get_serializer(self.get_object()).data)

    def _review(self, request, pk, action_name):
        serializer = ApprovalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        remarks = serializer.validated_data.get("remarks", "").strip()
        if action_name == AttendanceApproval.Action.REJECTED and not remarks:
            return Response({"detail": "A rejection reason is required."}, status=400)
        with transaction.atomic():
            attendance = self.get_queryset().select_for_update().get(pk=pk)
            expected_status = Attendance.Status.SP_APPROVED if is_admin(request.user) else Attendance.Status.PENDING
            if attendance.status != expected_status:
                return Response({"detail": "This attendance has already been reviewed."}, status=409)
            attendance.status = (
                Attendance.Status.APPROVED if action_name == AttendanceApproval.Action.APPROVED and is_admin(request.user)
                else Attendance.Status.SP_APPROVED if action_name == AttendanceApproval.Action.APPROVED
                else Attendance.Status.REJECTED
            )
            attendance.save(update_fields=["status", "updated_at"])
            AttendanceApproval.objects.create(attendance=attendance, reviewed_by=request.user,
                                               action=action_name, remarks=remarks)
            audit_action = "ATTENDANCE_SP_APPROVED" if attendance.status == Attendance.Status.SP_APPROVED else f"ATTENDANCE_{attendance.status}"
            AuditLog.objects.create(actor=request.user, action=audit_action,
                                    object_type="Attendance", object_id=str(attendance.pk),
                                    details={"remarks": remarks})
        return Response({"success": True, "message": f"Attendance {action_name.lower()} successfully.",
                         "attendance_id": attendance.pk, "status": attendance.status})

    @action(detail=True, methods=["post"], url_path="approve")
    @extend_schema(
        summary="Approve attendance at the caller's review stage",
        description=(
            "An SP can approve a PENDING record, moving it to SP_APPROVED. A Super Admin "
            "or Django superuser can approve an SP_APPROVED record, moving it to final "
            "APPROVED status. No request body is required. A record outside the caller's "
            "scope returns 404; a record not awaiting this stage returns 409."
        ),
        request=None,
        responses={
            200: OpenApiResponse(description="Approval succeeded; response includes success, message, attendance_id, and status."),
            404: OpenApiResponse(description="Record not found or outside the caller's scope."),
            409: OpenApiResponse(description="Record is not awaiting this review stage."),
        },
    )
    def approve(self, request, pk=None):
        return self._review(request, pk, AttendanceApproval.Action.APPROVED)

    @action(detail=True, methods=["post"], url_path="reject")
    @extend_schema(
        summary="Reject attendance at the caller's review stage",
        description=(
            "An SP can reject a PENDING record; a Super Admin or Django superuser can "
            "reject an SP_APPROVED record. A non-empty remarks value is required. "
            "A record outside the caller's scope returns 404; a record not awaiting this "
            "stage returns 409."
        ),
        request=ApprovalSerializer,
        responses={
            200: OpenApiResponse(description="Rejection succeeded; response includes success, message, attendance_id, and status=REJECTED."),
            400: OpenApiResponse(description="A rejection reason is required."),
            404: OpenApiResponse(description="Record not found or outside the caller's scope."),
            409: OpenApiResponse(description="Record is not awaiting this review stage."),
        },
    )
    def reject(self, request, pk=None):
        return self._review(request, pk, AttendanceApproval.Action.REJECTED)

class DashboardAPIView(APIView):
    permission_classes = [IsAuthenticated]
    @extend_schema(
        summary="Get attendance totals for the caller's scope",
        description=(
            "Returns total, pending, approved, and rejected counts. pending counts only "
            "PENDING records; SP_APPROVED records awaiting administrator review are not "
            "included in that count."
        ),
        responses={200: OpenApiResponse(description="Counts: total, pending, approved, rejected." )},
    )
    def get(self, request):
        u = request.user
        qs = Attendance.objects.all()
        if not is_admin(u):
            qs = qs.filter(user__district=u.district) if u.role == "SP" else qs.filter(user=u)
        counts = qs.aggregate(
            total=Count("id"),
            pending=Count("id", filter=Q(status="PENDING")),
            approved=Count("id", filter=Q(status="APPROVED")),
            rejected=Count("id", filter=Q(status="REJECTED")),
        )
        return Response(counts)


class NotificationViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Notifications belonging only to the authenticated user."""
    serializer_class = AttendanceNotificationSerializer
    queryset = AttendanceNotification.objects.none()
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset
        return AttendanceNotification.objects.filter(
            recipient=self.request.user
        ).select_related("attendance", "attendance__user").order_by("-created_at")

    @action(detail=True, methods=["post"], url_path="read")
    def read(self, request, pk=None):
        notification = self.get_object()
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at"])
        return Response(self.get_serializer(notification).data)

    @action(detail=False, methods=["post"], url_path="read-all")
    def read_all(self, request):
        updated = self.get_queryset().filter(read_at__isnull=True).update(read_at=timezone.now())
        return Response({"success": True, "updated": updated})
