from rest_framework.permissions import BasePermission, SAFE_METHODS

def is_admin(user):
    return user.is_authenticated and (user.is_superuser or user.role == "SUPER_ADMIN")

def is_sp(user):
    return user.is_authenticated and user.role == "SP"

class IsAdminOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and (request.method in SAFE_METHODS or is_admin(request.user))

class IsSP(BasePermission):
    def has_permission(self, request, view):
        return is_sp(request.user) or is_admin(request.user)
