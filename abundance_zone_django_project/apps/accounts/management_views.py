from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.decorators import role_required
from apps.branches.models import Branch

from .forms import ManagedUserCreateForm, ManagedUserForm, PersonalProfileForm
from .models import User
from .user_management import log_user_change, save_managed_user, toggle_user_active, user_state


@login_required
@role_required("SUPER_ADMIN")
def user_management_list(request):
    query = request.GET.get("q", "").strip()[:100]
    role_filter = request.GET.get("role", "").strip()
    branch_filter = request.GET.get("branch", "").strip()
    status_filter = request.GET.get("status", "").strip()

    users = User.objects.select_related("branch", "department").order_by("last_name", "first_name", "username")
    if query:
        users = users.filter(
            Q(username__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(email__icontains=query)
        )
    if role_filter in User.Role.values:
        users = users.filter(role=role_filter)
    if branch_filter.isdigit():
        users = users.filter(branch_id=branch_filter)
    if status_filter == "active":
        users = users.filter(is_active=True)
    elif status_filter == "inactive":
        users = users.filter(is_active=False)

    page_obj = Paginator(users, 25).get_page(request.GET.get("page"))
    context = {
        "page_title": "Users & Roles",
        "page_eyebrow": "Access management",
        "page_description": "Manage accounts, platform roles, branch assignments, and access status.",
        "users": page_obj.object_list,
        "page_obj": page_obj,
        "query": query,
        "role_filter": role_filter,
        "branch_filter": branch_filter,
        "status_filter": status_filter,
        "role_choices": User.Role.choices,
        "branches": Branch.objects.order_by("name"),
        "total_users": User.objects.count(),
        "active_users": User.objects.filter(is_active=True).count(),
        "super_admin_count": User.objects.filter(
            Q(role=User.Role.SUPER_ADMIN) | Q(is_superuser=True), is_active=True
        ).count(),
    }
    template = "accounts/partials/user_table.html" if request.headers.get("HX-Request") else "accounts/users.html"
    return render(request, template, context)


@login_required
@role_required("SUPER_ADMIN")
def user_management_form(request, pk=None):
    target = get_object_or_404(User, pk=pk) if pk is not None else None
    if target and target.is_superuser:
        messages.warning(request, "Django superuser accounts are managed through Django admin.")
        return redirect("accounts:users")
    create_mode = target is None
    form_class = ManagedUserCreateForm if create_mode else ManagedUserForm
    form = form_class(request.POST or None, instance=target)

    if request.method == "POST" and form.is_valid():
        try:
            saved_user = save_managed_user(request.user, form)
        except ValidationError as exc:
            if hasattr(exc, "error_dict"):
                for field_name, errors in exc.error_dict.items():
                    for error in errors:
                        form.add_error(field_name if field_name in form.fields else None, error)
            else:
                form.add_error(None, exc)
        else:
            messages.success(request, f"Account for {saved_user.get_full_name() or saved_user.username} saved.")
            return redirect("accounts:users")

    context = {
        "page_title": "Add user" if create_mode else f"Edit {target.get_full_name() or target.username}",
        "page_eyebrow": "Access management",
        "page_description": "Assign a role and only the branch or department scope that role needs.",
        "form": form,
        "create_mode": create_mode,
        "target": target,
    }
    return render(request, "accounts/user_form.html", context)


@login_required
@role_required("SUPER_ADMIN")
@require_POST
def user_toggle_active(request, pk):
    try:
        user = toggle_user_active(request.user, pk)
    except User.DoesNotExist as exc:
        raise Http404 from exc
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    else:
        state = "activated" if user.is_active else "deactivated"
        messages.success(request, f"{user.get_full_name() or user.username} was {state}.")
    return redirect("accounts:users")


@login_required
@role_required("SUPER_ADMIN")
def personal_settings(request):
    profile_form = PersonalProfileForm(instance=request.user)
    password_form = PasswordChangeForm(request.user)

    if request.method == "POST" and request.POST.get("action") == "profile":
        profile_form = PersonalProfileForm(request.POST, instance=request.user)
        if profile_form.is_valid():
            before = user_state(request.user)
            user = profile_form.save()
            log_user_change(request.user, user, "profile_updated", before)
            messages.success(request, "Your profile settings were saved.")
            return redirect("accounts:settings")
    elif request.method == "POST" and request.POST.get("action") == "password":
        password_form = PasswordChangeForm(request.user, request.POST)
        if password_form.is_valid():
            user = password_form.save()
            update_session_auth_hash(request, user)
            log_user_change(request.user, user, "password_changed", user_state(user))
            messages.success(request, "Your password was changed.")
            return redirect("accounts:settings")

    return render(request, "accounts/settings.html", {
        "page_title": "Settings",
        "page_eyebrow": "Personal account",
        "page_description": "Update your profile and sign-in security.",
        "profile_form": profile_form,
        "password_form": password_form,
    })