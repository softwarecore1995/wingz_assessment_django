from rest_framework.permissions import BasePermission


class IsAdminRole(BasePermission):
    """
    Allow only authenticated users whose `role` is exactly 'admin' (case-sensitive
    per assessment examples).
    """

    message = "Only users with role 'admin' may access this API."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and getattr(user, "role", None) == "admin")
