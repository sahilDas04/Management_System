from django import forms

from .models import Exam, ExamSubject


class TailwindModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.setdefault("class", "form-checkbox")
            else:
                field.widget.attrs.setdefault("class", "form-input")


class ExamForm(TailwindModelForm):
    class Meta:
        model = Exam
        fields = ["name", "academic_year", "start_date", "end_date", "is_published"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
        }


class ExamSubjectForm(TailwindModelForm):
    class Meta:
        model = ExamSubject
        fields = ["classroom", "section", "subject", "max_marks", "pass_marks"]


class MarkRowForm(forms.Form):
    marks = forms.DecimalField(
        required=False,
        max_digits=6,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={"class": "form-input", "step": "0.01", "min": "0", "placeholder": "Marks"}
        ),
    )
    is_absent = forms.BooleanField(required=False)

    def __init__(self, *args, max_marks=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.max_marks = max_marks
        if max_marks is not None:
            self.fields["marks"].widget.attrs["max"] = str(max_marks)

    def clean(self):
        cleaned_data = super().clean()
        marks = cleaned_data.get("marks")
        is_absent = cleaned_data.get("is_absent")
        if is_absent and marks is not None:
            raise forms.ValidationError(
                "Clear the marks when marking a student absent."
            )
        if marks is not None and self.max_marks is not None and marks > self.max_marks:
            self.add_error(
                "marks", f"Marks cannot exceed the subject maximum of {self.max_marks}."
            )
        return cleaned_data
