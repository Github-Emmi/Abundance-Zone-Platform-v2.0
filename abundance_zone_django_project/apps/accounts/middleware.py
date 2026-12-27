from django.shortcuts import redirect


ROLE_DASHBOARD_PATHS = {
    "SUPER_ADMIN": "/dashboard/super-admin/",
    "BRANCH_COORDINATOR": "/dashboard/coordinator/",
    "DEPARTMENT_LEADER": "/dashboard/department-leader/",
    "YOUTH_MEMBER": "/dashboard/youth-member/",
}


class RoleDashboardMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            role = "SUPER_ADMIN" if request.user.is_superuser or request.user.role == request.user.Role.SUPER_ADMIN else request.user.role
            expected_path = ROLE_DASHBOARD_PATHS.get(role)

            if request.path in ("/accounts/dashboard/", "/dashboard/") and expected_path:
                return redirect(expected_path)

            if request.path.startswith("/dashboard/") and expected_path:
                if request.path != expected_path:
                    return redirect(expected_path)

        return self.get_response(request)
