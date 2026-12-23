from django.urls import path
from . import views
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("attendance/submit/", views.submit_attendance, name="submit-attendance"),
    path("attendance/history/", views.attendance_history, name="attendance-history"),
    path("sp/pending/", views.sp_pending, name="sp-pending"),
    path("superadmin/pending/", views.superadmin_pending, name="superadmin-pending"),
    path("sp/employees/", views.sp_employees, name="sp-employees"),
    path("reports/district-attendance/", views.district_attendance, name="district-attendance"),
    path("reports/monthly-attendance/", views.monthly_attendance_report, name="monthly-attendance-report"),
    path("reports/district-attendance/<int:district_id>/export/", views.export_district_attendance, name="district-attendance-export"),
    path("sp/review/<int:pk>/<str:decision>/", views.sp_review, name="sp-review"),
    path("superadmin/review/<int:pk>/<str:decision>/", views.superadmin_review, name="superadmin-review"),
]
