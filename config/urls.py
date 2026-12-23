from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView
from apps.attendance import views as attendance_web_views
from apps.attendance.api import AttendanceViewSet, SPApprovalViewSet, DashboardAPIView, NotificationViewSet
from apps.accounts.api import ProfileAPIView

router = DefaultRouter()
router.register("attendance", AttendanceViewSet, basename="attendance")
router.register("sp/attendance", SPApprovalViewSet, basename="sp-attendance")
router.register("notifications", NotificationViewSet, basename="notifications")

urlpatterns = [
    # These report URLs must come before admin.site.urls, whose catch-all would otherwise take them.
    path("admin/district-attendance/", attendance_web_views.district_attendance, name="admin-district-attendance"),
    path("admin/district-attendance/<int:district_id>/export/", attendance_web_views.export_district_attendance, name="admin-district-attendance-export"),
    path("admin/", admin.site.urls),
    path("", include("apps.attendance.web_urls")),
    path("api/v1/auth/login/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/v1/auth/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/v1/auth/profile/", ProfileAPIView.as_view(), name="api-profile"),
    path("api/v1/dashboard/", DashboardAPIView.as_view(), name="api-dashboard"),
    path("api/v1/", include(router.urls)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]
