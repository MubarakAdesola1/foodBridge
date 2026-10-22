import re
from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from .models import CustomUser, UserProfile


def validate_nigerian_phone(value):
    """Validates standard Nigerian telephone numbers (e.g., 080..., 090..., +234...)."""
    cleaned = re.sub(r'[\s\-]', '', value)
    pattern = r'^(\+234|0)[789][01]\d{8}$'
    if not re.match(pattern, cleaned):
        raise ValidationError(_('Please enter a valid Nigerian telephone number (e.g., 08031234567 or +2348031234567).'))


class CustomUserCreationForm(UserCreationForm):
    first_name = forms.CharField(max_length=150, required=True, label=_('First Name / Contact Person'))
    last_name = forms.CharField(max_length=150, required=True, label=_('Last Name / Surname'))
    phone = forms.CharField(max_length=20, required=True, label=_('Phone Number'), validators=[validate_nigerian_phone])
    organization_name = forms.CharField(
        max_length=200,
        required=False,
        label=_('Business or Organization Name (Optional)'),
        help_text=_('e.g., Heritage Bakery, Ipata Fresh Greens, Hope Foundation')
    )
    terms_agreed = forms.BooleanField(
        required=True,
        label=_('I agree to the FoodBridge Food Safety Guidelines and Terms of Service.')
    )

    class Meta:
        model = CustomUser
        fields = ('email', 'first_name', 'last_name', 'phone', 'role', 'primary_neighborhood')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if not isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.update({'class': 'form-control'})
            else:
                field.widget.attrs.update({'class': 'form-check-input'})

    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            user.save()
            # Automatically create associated user profile
            org = self.cleaned_data.get('organization_name', '')
            UserProfile.objects.create(
                user=user,
                organization_name=org,
            )
        return user


class CustomUserLoginForm(AuthenticationForm):
    username = forms.EmailField(
        label=_('Email Address'),
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'name@example.com', 'autofocus': True})
    )
    password = forms.CharField(
        label=_('Password'),
        strip=False,
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '••••••••'})
    )


class CustomUserUpdateForm(forms.ModelForm):
    phone = forms.CharField(max_length=20, required=True, validators=[validate_nigerian_phone])

    class Meta:
        model = CustomUser
        fields = ('first_name', 'last_name', 'phone', 'primary_neighborhood')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'form-control'})


class UserProfileForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ('organization_name', 'business_type', 'address_landmark', 'preferred_contact', 'bio')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'form-control'})

