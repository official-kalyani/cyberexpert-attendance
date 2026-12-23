from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import User


class ProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="get_full_name", read_only=True)
    district = serializers.CharField(source="district.name", read_only=True, allow_null=True)
    police_station = serializers.CharField(source="police_station.name", read_only=True, allow_null=True)

    class Meta:
        model = User
        fields = (
            "id", "username", "employee_id", "full_name", "role", "designation",
            "mobile_number", "district", "police_station",
        )

class ProfileAPIView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ProfileSerializer

    def get(self, request):
        return Response(self.serializer_class(request.user).data)
