from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.models import User

from .models import StudentProfile


class StudentSelfForm(forms.Form):
    email = forms.EmailField(required=False)
    phone = forms.CharField(max_length=20, required=False)
    date_of_birth = forms.DateField(
        required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    address = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 3}))
    guardian_name = forms.CharField(max_length=150, required=False)
    guardian_phone = forms.CharField(max_length=20, required=False)
    photo = forms.ImageField(
        required=False, widget=forms.ClearableFileInput(attrs={"accept": "image/*"})
    )

    def __init__(self, *args, profile=None, **kwargs):
        self.profile = profile
        super().__init__(*args, **kwargs)
        if profile:
            self.fields["email"].initial = profile.user.email
            self.fields["phone"].initial = profile.user.phone
            self.fields["date_of_birth"].initial = profile.date_of_birth
            self.fields["address"].initial = profile.address
            self.fields["guardian_name"].initial = profile.guardian_name
            self.fields["guardian_phone"].initial = profile.guardian_phone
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
        profile.date_of_birth = data["date_of_birth"]
        profile.address = data["address"]
        profile.guardian_name = data["guardian_name"]
        profile.guardian_phone = data["guardian_phone"]
        photo = data.get("photo")
        if photo is False:
            profile.photo = None
        elif photo:
            profile.photo = photo
        profile.save()
        return profile


class StudentForm(forms.Form):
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
    admission_number = forms.CharField(max_length=30)
    date_of_birth = forms.DateField(
        required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    address = forms.CharField(
        required=False, widget=forms.Textarea(attrs={"rows": 3})
    )
    guardian_name = forms.CharField(max_length=150, required=False)
    guardian_phone = forms.CharField(max_length=20, required=False)
    admission_date = forms.DateField(
        initial=timezone.localdate, widget=forms.DateInput(attrs={"type": "date"})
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
            self.fields["admission_number"].initial = profile.admission_number
            self.fields["date_of_birth"].initial = profile.date_of_birth
            self.fields["address"].initial = profile.address
            self.fields["guardian_name"].initial = profile.guardian_name
            self.fields["guardian_phone"].initial = profile.guardian_phone
            self.fields["admission_date"].initial = profile.admission_date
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

    def clean_admission_number(self):
        admission_number = self.cleaned_data["admission_number"]
        queryset = StudentProfile.objects.filter(
            admission_number__iexact=admission_number
        )
        if self.profile:
            queryset = queryset.exclude(pk=self.profile.pk)
        if queryset.exists():
            raise ValidationError("This admission number is already in use.")
        return admission_number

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
            user = User(role=User.Role.STUDENT)
            profile = StudentProfile(user=user)

        user.username = data["username"]
        user.first_name = data["first_name"]
        user.last_name = data["last_name"]
        user.email = data["email"]
        user.phone = data["phone"]
        user.role = User.Role.STUDENT
        user.is_active = data["is_active"]
        if data.get("password1"):
            user.set_password(data["password1"])
        user.save()

        profile.admission_number = data["admission_number"]
        profile.date_of_birth = data["date_of_birth"]
        profile.address = data["address"]
        profile.guardian_name = data["guardian_name"]
        profile.guardian_phone = data["guardian_phone"]
        profile.admission_date = data["admission_date"]
        photo = data.get("photo")
        if photo is False:
            profile.photo = None
        elif photo:
            profile.photo = photo
        profile.save()
        return profile
