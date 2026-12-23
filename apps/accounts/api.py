from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

class ProfileAPIView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        u = request.user
        return Response({
            "id": u.id, "username": u.username, "employee_id": u.employee_id,
            "full_name": u.get_full_name(), "role": u.role,
            "designation": u.designation, "mobile_number": u.mobile_number,
            "district": u.district.name if u.district else None,
            "police_station": u.police_station.name if u.police_station else None,
        })
