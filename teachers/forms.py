from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.models import User

from .models import TeacherProfile


class TeacherSelfForm(forms.Form):
    email = forms.EmailField(required=False)
    phone = forms.CharField(max_length=20, required=False)
    qualification = forms.CharField(max_length=150, required=False)
    address = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 3}))
    photo = forms.ImageField(
        required=False, widget=forms.ClearableFileInput(attrs={"accept": "image/*"})
    )

    def __init__(self, *args, profile=None, **kwargs):
        self.profile = profile
        super().__init__(*args, **kwargs)
        if profile:
            self.fields["email"].initial = profile.user.email
            self.fields["phone"].initial = profile.user.phone
            self.fields["qualification"].initial = profile.qualification
            self.fields["address"].initial = profile.address
        for field in self.fields.values():
            field.widget.attrs.update({"class": "form-input"})

    def clean_photo(self):
        photo = self.cleaned_data.get("photo")
        if not photo:
            return photo
        if photo.size > 2 * 1024 * 1024:
            raise ValidationError("The photo must be 2 MB or smaller.")
        content_type = getattr(photo, "content_type", "")
        if content_type and content_type not in {"image/jpeg", "image/png", "image/webp"}:
            raise ValidationError("Upload a JPG, PNG, or WebP image.")
        return photo

    @transaction.atomic
    def save(self):
        data = self.cleaned_data
        user = self.profile.user
        user.email = data["email"]
        user.phone = data["phone"]
        user.save(update_fields=["email", "phone"])

        profile = self.profile
        profile.qualification = data["qualification"]
        profile.address = data["address"]
        photo = data.get("photo")
        if photo is False:
            profile.photo = None
        elif photo:
            profile.photo = photo
        profile.save()
        return profile


class TeacherForm(forms.Form):
    username = forms.CharField(max_length=150)
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150, required=False)
    email = forms.EmailField(required=False)
    phone = forms.CharField(max_length=20, required=False)
    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput,
        required=False,
        help_text="Leave blank when editing to keep the current password.",
    )
    password2 = forms.CharField(
        label="Confirm password",
        widget=forms.PasswordInput,
        required=False,
    )
    employee_id = forms.CharField(max_length=30)
    qualification = forms.CharField(max_length=150, required=False)
    joining_date = forms.DateField(
        initial=timezone.localdate, widget=forms.DateInput(attrs={"type": "date"})
    )
    address = forms.CharField(
        required=False, widget=forms.Textarea(attrs={"rows": 3})
    )
    photo = forms.ImageField(
        required=False, widget=forms.ClearableFileInput(attrs={"accept": "image/*"})
    )
    is_active = forms.BooleanField(required=False, initial=True, label="Active account")

    def __init__(self, *args, profile=None, **kwargs):
        self.profile = profile
        super().__init__(*args, **kwargs)
        if profile:
            user = profile.user
            self.fields["username"].initial = user.username
            self.fields["first_name"].initial = user.first_name
            self.fields["last_name"].initial = user.last_name
            self.fields["email"].initial = user.email
            self.fields["phone"].initial = user.phone
            self.fields["is_active"].initial = user.is_active
            self.fields["employee_id"].initial = profile.employee_id
            self.fields["qualification"].initial = profile.qualification
            self.fields["joining_date"].initial = profile.joining_date
            self.fields["address"].initial = profile.address
        else:
            self.fields["password1"].required = True
            self.fields["password2"].required = True
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.update({"class": "form-checkbox"})
            else:
                field.widget.attrs.update({"class": "form-input"})

    def clean_username(self):
        username = self.cleaned_data["username"]
        queryset = User.objects.filter(username__iexact=username)
        if self.profile:
            queryset = queryset.exclude(pk=self.profile.user_id)
        if queryset.exists():
            raise ValidationError("This username is already in use.")
        return username

    def clean_employee_id(self):
        employee_id = self.cleaned_data["employee_id"]
        queryset = TeacherProfile.objects.filter(employee_id__iexact=employee_id)
        if self.profile:
            queryset = queryset.exclude(pk=self.profile.pk)
        if queryset.exists():
            raise ValidationError("This employee ID is already in use.")
        return employee_id

    def clean_photo(self):
        photo = self.cleaned_data.get("photo")
        if not photo:
            return photo
        if photo.size > 2 * 1024 * 1024:
            raise ValidationError("The photo must be 2 MB or smaller.")
        content_type = getattr(photo, "content_type", "")
        if content_type and content_type not in {"image/jpeg", "image/png", "image/webp"}:
            raise ValidationError("Upload a JPG, PNG, or WebP image.")
        return photo

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 or password2:
            if password1 != password2:
                self.add_error("password2", "The passwords do not match.")
            elif password1:
                try:
                    validate_password(
                        password1,
                        self.profile.user if self.profile else None,
                    )
                except ValidationError as error:
                    self.add_error("password1", error)
        return cleaned

    @transaction.atomic
    def save(self):
        data = self.cleaned_data
        if self.profile:
            user = self.profile.user
            profile = self.profile
        else:
            user = User(role=User.Role.TEACHER)
            profile = TeacherProfile(user=user)

        user.username = data["username"]
        user.first_name = data["first_name"]
        user.last_name = data["last_name"]
        user.email = data["email"]
        user.phone = data["phone"]
        user.role = User.Role.TEACHER
        user.is_active = data["is_active"]
        if data.get("password1"):
            user.set_password(data["password1"])
        user.save()

        profile.employee_id = data["employee_id"]
        profile.qualification = data["qualification"]
        profile.joining_date = data["joining_date"]
        profile.address = data["address"]
        photo = data.get("photo")
        if photo is False:
            profile.photo = None
        elif photo:
            profile.photo = photo
        profile.save()
        return profile
