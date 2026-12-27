from django import forms

from .models import Payment, Transaction


class PaymentForm(forms.ModelForm):
    paid_at = forms.DateTimeField(
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")
    )
    verified_at = forms.DateTimeField(
        required=False,
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )

    class Meta:
        model = Payment
        fields = ("pledge", "amount", "paid_at", "verified_at", "receipt", "notes")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["pledge"].queryset = self.fields["pledge"].queryset.select_related("user", "branch").order_by("-created_at")
        for name, field in self.fields.items():
            field.widget.attrs.setdefault("class", "input input-bordered w-full rounded-xl bg-white")
        self.fields["pledge"].widget.attrs["class"] = "select select-bordered w-full rounded-xl bg-white"
        self.fields["notes"].widget.attrs["rows"] = 3

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        pledge = self.cleaned_data.get("pledge")
        if amount is None or amount <= 0:
            raise forms.ValidationError("Payment amount must be greater than zero.")
        if pledge:
            paid_before = pledge.amount_paid
            old_amount = self.instance.amount if self.instance.pk else 0
            effective_paid = paid_before - old_amount
            if effective_paid + amount > pledge.amount:
                raise forms.ValidationError(
                    f"Payment would exceed the pledge balance of {pledge.amount - effective_paid}."
                )
        return amount


class TransactionForm(forms.ModelForm):
    transaction_date = forms.DateField(
        widget=forms.DateInput(attrs={"type": "date"})
    )

    class Meta:
        model = Transaction
        fields = ("branch", "transaction_type", "amount", "description", "recorded_by", "transaction_date")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            field.widget.attrs.setdefault("class", "input input-bordered w-full rounded-xl bg-white")
        for name in ("branch", "transaction_type", "recorded_by"):
            self.fields[name].widget.attrs["class"] = "select select-bordered w-full rounded-xl bg-white"

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount is None or amount <= 0:
            raise forms.ValidationError("Transaction amount must be greater than zero.")
        return amount
