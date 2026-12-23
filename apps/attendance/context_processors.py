from .models import Attendance


def pending_approval_count(request):
    user = request.user
    count = 0
    if user.is_authenticated and user.role == "SP":
        count = Attendance.objects.filter(
            status="PENDING", user__district_id=user.district_id
        ).count()
    elif user.is_authenticated and (user.is_superuser or user.role == "SUPER_ADMIN"):
        count = Attendance.objects.filter(status="SP_APPROVED").count()
    return {"pending_approval_count": count}
