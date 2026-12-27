from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.accounts.decorators import effective_role


class RolePermission(BasePermission):
    """Require an authenticated user with a role allowed for this action."""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        allowed_roles = getattr(view, "read_roles", ()) if request.method in SAFE_METHODS else getattr(view, "write_roles", ())
        return effective_role(request.user) in allowed_roles