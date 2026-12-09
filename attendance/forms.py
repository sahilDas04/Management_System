from django import forms

from .models import Attendance


class AttendanceRowForm(forms.Form):
    status = forms.ChoiceField(choices=Attendance.Status.choices)
    remarks = forms.CharField(max_length=200, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].widget.attrs.update({"class": "form-input"})
        self.fields["remarks"].widget.attrs.update(
            {"class": "form-input", "placeholder": "Optional remark"}
        )
