from django import forms

from .models import TimetableEntry


class TailwindModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-input")


class TimetableEntryForm(TailwindModelForm):
    class Meta:
        model = TimetableEntry
        fields = [
            "academic_year",
            "classroom",
            "section",
            "subject",
            "teacher",
            "day",
            "start_time",
            "end_time",
        ]
        widgets = {
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
        }
