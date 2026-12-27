from functools import wraps

from django.core.exceptions import PermissionDenied


def effective_role(user):
    if user.is_superuser or user.role == getattr(user, "Role").SUPER_ADMIN:
        return "SUPER_ADMIN"
    return user.role


def role_required(*roles):
    allowed_roles = set(roles)

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                from django.contrib.auth.views import redirect_to_login

                return redirect_to_login(request.get_full_path())
            if effective_role(request.user) not in allowed_roles:
                raise PermissionDenied("This dashboard is not available for your role.")
            return view_func(request, *args, **kwargs)

        return wrapped

    return decorator
