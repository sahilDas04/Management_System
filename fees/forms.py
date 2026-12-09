from django import forms

from .models import FeeStructure, FeeType, Payment, StudentFee


class TailwindModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.setdefault("class", "form-checkbox")
            else:
                field.widget.attrs.setdefault("class", "form-input")


class FeeTypeForm(TailwindModelForm):
    class Meta:
        model = FeeType
        fields = ["name", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class FeeStructureForm(TailwindModelForm):
    class Meta:
        model = FeeStructure
        fields = [
            "fee_type",
            "academic_year",
            "classroom",
            "amount",
            "due_date",
            "late_fee_amount",
            "late_fee_after_days",
        ]
        widgets = {"due_date": forms.DateInput(attrs={"type": "date"})}


class FeeAssignForm(forms.Form):
    fee_structure = forms.ModelChoiceField(
        queryset=FeeStructure.objects.select_related(
            "fee_type", "academic_year", "classroom"
        ),
        widget=forms.Select(attrs={"class": "form-input"}),
    )
    section = forms.ModelChoiceField(
        queryset=None,
        required=False,
        widget=forms.Select(attrs={"class": "form-input"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from academics.models import Section

        self.fields["section"].queryset = Section.objects.select_related(
            "classroom"
        ).order_by("classroom__name", "name")

    def clean(self):
        cleaned_data = super().clean()
        structure = cleaned_data.get("fee_structure")
        section = cleaned_data.get("section")
        if structure and section and section.classroom_id != structure.classroom_id:
            self.add_error(
                "section", "The section must belong to the selected fee structure's class."
            )
        return cleaned_data


class StudentFeeUpdateForm(TailwindModelForm):
    class Meta:
        model = StudentFee
        fields = ["amount_due", "due_date"]
        widgets = {"due_date": forms.DateInput(attrs={"type": "date"})}


class PaymentForm(TailwindModelForm):
    class Meta:
        model = Payment
        fields = ["amount", "payment_date", "method", "reference", "notes"]
        widgets = {
            "payment_date": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, student_fee=None, **kwargs):
        self.student_fee = student_fee
        super().__init__(*args, **kwargs)
        if student_fee:
            self.fields["amount"].widget.attrs["max"] = str(student_fee.balance)
            self.fields["amount"].help_text = (
                f"Outstanding balance: {student_fee.balance}"
            )

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount is not None and amount <= 0:
            raise forms.ValidationError("Payment amount must be greater than zero.")
        if self.student_fee and amount > self.student_fee.balance:
            raise forms.ValidationError(
                f"Payment cannot exceed the outstanding balance of {self.student_fee.balance}."
            )
        return amount
