from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.core.paginator import Paginator
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.text import slugify
from datetime import date
from apps.accounts.permissions import is_admin
from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.organization.models import District, PoliceStation
from .models import Attendance, AttendanceApproval, AttendanceNotification


def _notify_respective_sps(attendance):
    employee = attendance.user
    district_id = employee.district_id or (
        employee.police_station.district_id if employee.police_station_id else None
    )
    if not district_id:
        return

    recipients = User.objects.filter(role="SP", is_active=True).filter(
        Q(district_id=district_id) | Q(police_station__district_id=district_id)
    ).distinct()
    now = timezone.now()
    for recipient in recipients:
        notification, created = AttendanceNotification.objects.get_or_create(
            recipient=recipient, attendance=attendance
        )
        if not created:
            notification.read_at = None
            notification.created_at = now
            notification.save(update_fields=["read_at", "created_at"])

def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method == "POST":
        user = authenticate(request, username=request.POST.get("username"), password=request.POST.get("password"))
        if user:
            login(request, user)
            return redirect("dashboard")
        messages.error(request, "Invalid username or password.")
    return render(request, "auth/login.html")

def logout_view(request):
    logout(request)
    return redirect("login")

@login_required
def dashboard(request):
    qs = Attendance.objects.all()
    if not is_admin(request.user):
        qs = qs.filter(user__district=request.user.district) if request.user.role == "SP" else qs.filter(user=request.user)
    context = {
        "total": qs.count(),
        "pending": qs.filter(status=Attendance.Status.SP_APPROVED if is_admin(request.user) else Attendance.Status.PENDING).count(),
        "approved": qs.filter(status="APPROVED").count(),
        "rejected": qs.filter(status="REJECTED").count(),
        "recent": qs.select_related("user").order_by("-submitted_at")[:10],
    }
    if request.user.role == "SP":
        notifications = AttendanceNotification.objects.filter(
            recipient=request.user, read_at__isnull=True, attendance__status="PENDING"
        ).select_related("attendance__user", "attendance__user__police_station")
        context["attendance_notifications"] = notifications[:10]
        context["unread_notification_count"] = notifications.count()
    return render(request, "dashboard/index.html", context)

@login_required
def sp_employees(request):
    if request.user.role != "SP" and not is_admin(request.user):
        messages.error(request, "You are not authorized to view employees.")
        return redirect("dashboard")
    employees = User.objects.filter(role="USER", is_active=True).select_related(
        "district", "police_station"
    ).order_by("last_name", "first_name", "username")
    if not is_admin(request.user):
        employees = employees.filter(district=request.user.district)
    return render(request, "sp/employees.html", {"employees": employees})

@login_required
def district_attendance(request):
    if not is_admin(request.user):
        return HttpResponseForbidden("You are not authorized to view district attendance.")
    districts = District.objects.annotate(
        employee_count=Count("users", filter=Q(users__role="USER", users__is_active=True), distinct=True),
        attendance_count=Count("users__attendance_records", filter=Q(users__role="USER", users__is_active=True), distinct=True),
    ).order_by("name")
    return render(request, "admin/district_attendance.html", {"districts": districts})

@login_required
def export_district_attendance(request, district_id):
    if not is_admin(request.user):
        return HttpResponseForbidden("You are not authorized to export district attendance.")
    district = get_object_or_404(District, pk=district_id)
    records = Attendance.objects.filter(user__district=district, user__role="USER", user__is_active=True).select_related(
        "user", "user__district", "user__police_station"
    ).order_by("attendance_date", "user__last_name", "user__first_name", "user__username")

    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Attendance"
    headers = ["Date", "Employee ID", "Employee Name", "Designation", "Mobile Number", "District",
               "Police Station", "Attendance Type", "Check In", "Check Out", "Location", "Status", "Remarks"]
    sheet.append(headers)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="18264F")
    for record in records:
        user = record.user
        sheet.append([
            record.attendance_date, user.employee_id or "", user.get_full_name() or user.username,
            user.designation, user.mobile_number, district.name,
            user.police_station.name if user.police_station else "",
            record.get_attendance_type_display(), record.check_in, record.check_out,
            record.location, record.get_status_display(), record.remarks,
        ])
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for column, width in {"A": 14, "B": 18, "C": 26, "D": 22, "E": 18, "F": 20,
                          "G": 24, "H": 20, "I": 14, "J": 14, "K": 28, "L": 14, "M": 36}.items():
        sheet.column_dimensions[column].width = width
    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = f'attachment; filename="{slugify(district.name) or "district"}-attendance.xlsx"'
    workbook.save(response)
    return response

@login_required
def monthly_attendance_report(request):
    if not is_admin(request.user) and request.user.role != "SP":
        return HttpResponseForbidden("You are not authorized to export monthly attendance.")
    if request.user.role == "SP" and not request.user.district_id:
        return HttpResponseForbidden("Your account is not assigned to a district.")
    districts = District.objects.order_by("name") if is_admin(request.user) else District.objects.filter(pk=request.user.district_id)
    month_value = request.GET.get("month", "").strip()
    district_id = request.GET.get("district", "").strip()
    if is_admin(request.user) and not district_id.isdigit():
        return render(request, "admin/monthly_attendance.html", {"districts": districts})
    if not is_admin(request.user):
        district_id = str(request.user.district_id)
    if not month_value:
        return render(request, "admin/monthly_attendance.html", {"districts": districts})
    try:
        year, month = (int(value) for value in month_value.split("-", 1))
        first_day = date(year, month, 1)
        next_month = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
    except (ValueError, TypeError):
        messages.error(request, "Choose a valid month and district.")
        return render(request, "admin/monthly_attendance.html", {"districts": districts})
    district = get_object_or_404(District, pk=int(district_id))
    records = Attendance.objects.filter(
        user__district=district,
        user__role="USER",
        attendance_date__gte=first_day,
        attendance_date__lt=next_month,
        status=Attendance.Status.APPROVED,
    ).select_related("user", "user__police_station").order_by(
        "user__last_name", "user__first_name", "user__username", "attendance_date"
    )
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Candidates Attendance"
    sheet.append(["Date", "Employee ID", "Candidate Name", "Designation", "Police Station",
                  "Attendance Type", "Check In", "Check Out", "Total Working Hours", "Location", "Remarks"])
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="18264F")
    for record in records:
        user = record.user
        working_hours = record.working_minutes
        working_hours = round(working_hours / 60, 2) if working_hours is not None else ""
        sheet.append([record.attendance_date, user.employee_id or "", user.get_full_name() or user.username,
                      user.designation, user.police_station.name if user.police_station else "",
                      record.get_attendance_type_display(), record.check_in, record.check_out,
                      working_hours, record.location, record.remarks])
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for column, width in {"A": 14, "B": 18, "C": 28, "D": 22, "E": 24,
                          "F": 20, "G": 14, "H": 14, "I": 22, "J": 28, "K": 36}.items():
        sheet.column_dimensions[column].width = width
    response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    month_name = first_day.strftime("%B")
    filename = slugify(f"{month_name}-{district.name}-candidates-attendance") + ".xlsx"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    workbook.save(response)
    return response

@login_required
def submit_attendance(request):
    if request.user.role != "USER":
        messages.error(request, "Only normal users can submit their attendance here.")
        return redirect("dashboard")
    if request.method == "POST":
        date = request.POST.get("attendance_date") or timezone.localdate()
        defaults = {
            "check_in": request.POST.get("check_in") or None,
            "check_out": request.POST.get("check_out") or None,
            "location": request.POST.get("location", "").strip(),
            "attendance_type": request.POST.get("attendance_type", "PRESENT"),
            "remarks": request.POST.get("remarks", "").strip(),
            "status": "PENDING",
        }
        if defaults["check_in"] and defaults["check_out"] and defaults["check_out"] <= defaults["check_in"]:
            messages.error(request, "Check-out must be later than check-in.")
        else:
            obj, created = Attendance.objects.get_or_create(user=request.user, attendance_date=date, defaults=defaults)
            if not created:
                if obj.status != "PENDING":
                    messages.error(request, "Attendance for this date already exists and has been reviewed.")
                else:
                    for key, value in defaults.items():
                        setattr(obj, key, value)
                    obj.save()
                    _notify_respective_sps(obj)
                    messages.success(request, "Pending attendance updated.")
                    return redirect("attendance-history")
            else:
                AuditLog.objects.create(actor=request.user, action="ATTENDANCE_SUBMITTED",
                                         object_type="Attendance", object_id=str(obj.pk))
                _notify_respective_sps(obj)
                messages.success(request, "Attendance submitted and sent for SP approval.")
                return redirect("attendance-history")
    return render(request, "attendance/submit.html")

@login_required
def attendance_history(request):
    qs = Attendance.objects.filter(user=request.user).prefetch_related("approval_history").order_by("-attendance_date", "-id")
    records = Paginator(qs, 10).get_page(request.GET.get("page"))
    return render(request, "attendance/history.html", {"records": records})

@login_required
def sp_pending(request):
    if request.user.role != "SP":
        messages.error(request, "You are not authorized to access this page.")
        return redirect("dashboard")
    return _pending_queue(request, Attendance.Status.PENDING, "sp-review", False)

@login_required
def superadmin_pending(request):
    if not is_admin(request.user):
        messages.error(request, "You are not authorized to access this page.")
        return redirect("dashboard")
    return _pending_queue(request, Attendance.Status.SP_APPROVED, "superadmin-review", True)

def _pending_queue(request, status, review_url, is_superadmin_queue):
    qs = Attendance.objects.filter(status=status).select_related("user", "user__police_station")
    if not is_superadmin_queue:
        qs = qs.filter(user__district=request.user.district)
        AttendanceNotification.objects.filter(
            recipient=request.user, read_at__isnull=True, attendance__status=status
        ).update(read_at=timezone.now())
    search = request.GET.get("q", "").strip()
    station_id = request.GET.get("station", "").strip()
    date_from = request.GET.get("date_from", "").strip()
    date_to = request.GET.get("date_to", "").strip()
    if search:
        qs = qs.filter(
            Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
            | Q(user__username__icontains=search)
            | Q(user__employee_id__icontains=search)
        )
    if station_id.isdigit():
        qs = qs.filter(user__police_station_id=int(station_id))
    parsed_from = parse_date(date_from) if date_from else None
    parsed_to = parse_date(date_to) if date_to else None
    if parsed_from:
        qs = qs.filter(attendance_date__gte=parsed_from)
    if parsed_to:
        qs = qs.filter(attendance_date__lte=parsed_to)
    stations = PoliceStation.objects.filter(
        users__attendance_records__status=status
    ).distinct().order_by("name") if is_superadmin_queue else PoliceStation.objects.filter(
        district=request.user.district
    ).order_by("name")
    records = Paginator(qs.order_by("-attendance_date", "-submitted_at"), 20).get_page(request.GET.get("page"))
    return render(request, "sp/pending.html", {
        "records": records,
        "stations": stations,
        "filter_q": search,
        "filter_station": station_id,
        "filter_date_from": date_from,
        "filter_date_to": date_to,
        "is_superadmin_queue": is_superadmin_queue,
        "review_url": review_url,
    })

@login_required
def sp_review(request, pk, decision):
    if request.user.role != "SP":
        messages.error(request, "You are not authorized to review attendance.")
        return redirect("dashboard")
    if decision not in ("approve", "reject") or request.method != "POST":
        return redirect("sp-pending")
    return _review_attendance(request, pk, decision, Attendance.Status.PENDING, Attendance.Status.SP_APPROVED, "sp-pending")

@login_required
def superadmin_review(request, pk, decision):
    if not is_admin(request.user):
        messages.error(request, "You are not authorized to review attendance.")
        return redirect("dashboard")
    if decision not in ("approve", "reject") or request.method != "POST":
        return redirect("superadmin-pending")
    return _review_attendance(request, pk, decision, Attendance.Status.SP_APPROVED, Attendance.Status.APPROVED, "superadmin-pending")

def _review_attendance(request, pk, decision, required_status, approved_status, queue_name):
    qs = Attendance.objects.all() if is_admin(request.user) else Attendance.objects.filter(user__district=request.user.district)
    with transaction.atomic():
        attendance = get_object_or_404(qs.select_for_update(), pk=pk, status=required_status)
        remarks = request.POST.get("remarks", "").strip()
        if decision == "reject" and not remarks:
            messages.error(request, "A rejection reason is required.")
            return redirect(queue_name)
        new_status = approved_status if decision == "approve" else Attendance.Status.REJECTED
        attendance.status = new_status
        attendance.save(update_fields=["status", "updated_at"])
        approval_action = AttendanceApproval.Action.APPROVED if new_status == Attendance.Status.SP_APPROVED else new_status
        AttendanceApproval.objects.create(attendance=attendance, reviewed_by=request.user,
                                          action=approval_action, remarks=remarks)
        audit_action = "ATTENDANCE_SP_APPROVED" if new_status == Attendance.Status.SP_APPROVED else f"ATTENDANCE_{new_status}"
        AuditLog.objects.create(actor=request.user, action=audit_action,
                                object_type="Attendance", object_id=str(attendance.pk),
                                details={"remarks": remarks})
    messages.success(request, f"Attendance {new_status.lower()} successfully.")
    return redirect(queue_name)
