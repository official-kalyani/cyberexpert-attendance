from datetime import date
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from apps.accounts.models import User
from apps.organization.models import District
from .models import Attendance

class AttendanceAPITests(TestCase):
    def setUp(self):
        self.district = District.objects.create(name="Demo District")
        self.user = User.objects.create_user(username="employee", password="Pass12345!", role="USER", district=self.district)
        self.sp = User.objects.create_user(username="sp", password="Pass12345!", role="SP", district=self.district)
        self.client = APIClient()

    def test_user_can_submit_attendance(self):
        self.client.force_authenticate(self.user)
        response = self.client.post("/api/v1/attendance/", {
            "attendance_date": str(date.today()), "check_in": "09:00:00",
            "check_out": "18:00:00", "attendance_type": "PRESENT"
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Attendance.objects.count(), 1)
        self.assertEqual(Attendance.objects.first().status, "PENDING")

    def test_sp_can_approve_own_district(self):
        attendance = Attendance.objects.create(user=self.user, attendance_date=date.today())
        self.client.force_authenticate(self.sp)
        response = self.client.post(f"/api/v1/sp/attendance/{attendance.id}/approve/", {"remarks": "Verified"}, format="json")
        self.assertEqual(response.status_code, 200)
        attendance.refresh_from_db()
        self.assertEqual(attendance.status, "APPROVED")

    def test_user_cannot_access_sp_approval(self):
        attendance = Attendance.objects.create(user=self.user, attendance_date=date.today())
        self.client.force_authenticate(self.user)
        response = self.client.post(f"/api/v1/sp/attendance/{attendance.id}/approve/", {}, format="json")
        self.assertEqual(response.status_code, 403)
