from django import forms

from .models import (
    AcademicYear,
    ClassRoom,
    Enrollment,
    Section,
    Subject,
    TeachingAssignment,
)


class TailwindModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.update({"class": "form-checkbox"})
            elif isinstance(widget, forms.SelectMultiple):
                widget.attrs.update({"class": "form-input", "size": 6})
            else:
                widget.attrs.update({"class": "form-input"})


class AcademicYearForm(TailwindModelForm):
    class Meta:
        model = AcademicYear
        fields = ["name", "start_date", "end_date", "is_current"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
        }


class SubjectForm(TailwindModelForm):
    class Meta:
        model = Subject
        fields = ["name", "code"]


class ClassRoomForm(TailwindModelForm):
    class Meta:
        model = ClassRoom
        fields = ["name", "subjects", "class_teacher"]


class SectionForm(TailwindModelForm):
    class Meta:
        model = Section
        fields = ["classroom", "name"]


class EnrollmentForm(TailwindModelForm):
    class Meta:
        model = Enrollment
        fields = ["student", "academic_year", "classroom", "section", "roll_number"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = self.fields["student"].queryset.select_related(
            "user"
        )
        self.fields["section"].queryset = self.fields["section"].queryset.select_related(
            "classroom"
        )


class TeachingAssignmentForm(TailwindModelForm):
    class Meta:
        model = TeachingAssignment
        fields = ["teacher", "subject", "academic_year", "classroom", "section"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["teacher"].queryset = self.fields["teacher"].queryset.select_related(
            "user"
        )
        self.fields["section"].queryset = self.fields["section"].queryset.select_related(
            "classroom"
        )
