from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction as db_transaction
from django.db.models import Q, Sum
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from apps.accounts.decorators import effective_role
from apps.branches.models import Branch

from .forms import PaymentForm, TransactionForm
from .models import Payment, Pledge, Transaction


class SuperAdminFinanceMixin(LoginRequiredMixin):
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and effective_role(request.user) != "SUPER_ADMIN":
            raise PermissionDenied("Super Administrator access is required.")
        return super().dispatch(request, *args, **kwargs)


def refresh_pledge_status(pledge):
    paid = pledge.payments.aggregate(total=Sum("amount"))["total"] or 0
    pledge.amount_paid = paid
    if pledge.status == Pledge.Status.CANCELLED:
        pledge.save(update_fields=["amount_paid"])
        return
    if paid >= pledge.amount:
        pledge.status = Pledge.Status.COMPLETED
    elif paid > 0:
        pledge.status = Pledge.Status.PARTIALLY_PAID
    elif pledge.status != Pledge.Status.OVERDUE:
        pledge.status = Pledge.Status.PLEDGED
    pledge.save(update_fields=["amount_paid", "status"])


class PaymentListView(SuperAdminFinanceMixin, ListView):
    model = Payment
    template_name = "finance/payments/list.html"
    context_object_name = "payments"
    paginate_by = 25

    def get_queryset(self):
        queryset = super().get_queryset().select_related("pledge__user", "pledge__branch")
        query = self.request.GET.get("q", "").strip()
        branch = self.request.GET.get("branch", "").strip()
        verified = self.request.GET.get("verified", "").strip()
        if query:
            queryset = queryset.filter(
                Q(notes__icontains=query)
                | Q(pledge__project__icontains=query)
                | Q(pledge__user__username__icontains=query)
                | Q(pledge__user__email__icontains=query)
                | Q(pledge__user__first_name__icontains=query)
                | Q(pledge__user__last_name__icontains=query)
            )
        if branch:
            queryset = queryset.filter(pledge__branch_id=branch)
        if verified == "yes":
            queryset = queryset.filter(verified_at__isnull=False)
        elif verified == "no":
            queryset = queryset.filter(verified_at__isnull=True)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            "page_title": "Payments",
            "page_eyebrow": "Finance management",
            "page_description": "Review receipts, verification status, and branch payment history.",
            "branches": Branch.objects.filter(is_active=True),
            "query": self.request.GET.get("q", ""),
            "selected_branch": self.request.GET.get("branch", ""),
            "selected_verified": self.request.GET.get("verified", ""),
        })
        return context


class PaymentCreateView(SuperAdminFinanceMixin, CreateView):
    model = Payment
    form_class = PaymentForm
    template_name = "finance/payments/form.html"

    def get_success_url(self):
        return reverse_lazy("accounts:finance_payments")

    @db_transaction.atomic
    def form_valid(self, form):
        response = super().form_valid(form)
        refresh_pledge_status(form.instance.pledge)
        return response


class PaymentUpdateView(SuperAdminFinanceMixin, UpdateView):
    model = Payment
    form_class = PaymentForm
    template_name = "finance/payments/form.html"

    def get_success_url(self):
        return reverse_lazy("accounts:finance_payments")

    @db_transaction.atomic
    def form_valid(self, form):
        old_pledge_id = Payment.objects.filter(pk=self.object.pk).values_list("pledge_id", flat=True).first()
        response = super().form_valid(form)
        refresh_pledge_status(form.instance.pledge)
        if old_pledge_id != form.instance.pledge_id:
            old_pledge = Pledge.objects.filter(pk=old_pledge_id).first()
            if old_pledge:
                refresh_pledge_status(old_pledge)
        return response


class PaymentDeleteView(SuperAdminFinanceMixin, DeleteView):
    model = Payment
    template_name = "finance/payments/confirm_delete.html"

    def get_success_url(self):
        return reverse_lazy("accounts:finance_payments")

    @db_transaction.atomic
    def form_valid(self, form):
        pledge = self.object.pledge
        response = super().form_valid(form)
        refresh_pledge_status(pledge)
        return response


class TransactionListView(SuperAdminFinanceMixin, ListView):
    model = Transaction
    template_name = "finance/transactions/list.html"
    context_object_name = "transactions"
    paginate_by = 25

    def get_queryset(self):
        queryset = super().get_queryset().select_related("branch", "recorded_by")
        query = self.request.GET.get("q", "").strip()
        branch = self.request.GET.get("branch", "").strip()
        kind = self.request.GET.get("type", "").strip()
        if query:
            queryset = queryset.filter(Q(description__icontains=query) | Q(recorded_by__username__icontains=query))
        if branch:
            queryset = queryset.filter(branch_id=branch)
        if kind:
            queryset = queryset.filter(transaction_type=kind)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            "page_title": "Transactions",
            "page_eyebrow": "Finance management",
            "page_description": "Record income and expenses across the Abundance Zone network.",
            "branches": Branch.objects.filter(is_active=True),
            "query": self.request.GET.get("q", ""),
            "selected_branch": self.request.GET.get("branch", ""),
            "selected_type": self.request.GET.get("type", ""),
        })
        return context


class TransactionCreateView(SuperAdminFinanceMixin, CreateView):
    model = Transaction
    form_class = TransactionForm
    template_name = "finance/transactions/form.html"

    def get_initial(self):
        initial = super().get_initial()
        initial["recorded_by"] = self.request.user
        return initial

    def get_success_url(self):
        return reverse_lazy("accounts:finance_transactions")


class TransactionUpdateView(SuperAdminFinanceMixin, UpdateView):
    model = Transaction
    form_class = TransactionForm
    template_name = "finance/transactions/form.html"

    def get_success_url(self):
        return reverse_lazy("accounts:finance_transactions")


class TransactionDeleteView(SuperAdminFinanceMixin, DeleteView):
    model = Transaction
    template_name = "finance/transactions/confirm_delete.html"

    def get_success_url(self):
        return reverse_lazy("accounts:finance_transactions")
