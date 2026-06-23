from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from .models import Property, UserProfile, Tenant


# ===============================
# PROPERTY FORM (ENHANCED)
# ===============================
class PropertyForm(forms.ModelForm):
    images = forms.FileField(
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
        required=False,
        label="Upload Property Images"
    )
    
    class Meta:
        model = Property
        fields = [
            'name', 'property_type', 'location', 'city', 'area',
            'price', 'gender_allowed', 'description',
            'total_rooms', 'available_rooms',
            'single_bed', 'double_bed',
            'attached_bathroom', 'common_bathroom',
            'wifi', 'food', 'ac', 'meal_type',
            'cctv', 'security_guard', 'biometric_entry',
            'laundry', 'parking', 'power_backup',
            'water_supply', 'electricity_supply',
            'deposit_amount', 'installation_fee',
            'map_link',
        ]
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Property Name'
            }),
            'property_type': forms.Select(attrs={'class': 'form-control'}),
            'location': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Full Address'
            }),
            'city': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'City'
            }),
            'area': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Area/Locality'
            }),
            'price': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Monthly Rent'
            }),
            'gender_allowed': forms.Select(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Detailed description of property'
            }),
            'total_rooms': forms.NumberInput(attrs={'class': 'form-control'}),
            'available_rooms': forms.NumberInput(attrs={'class': 'form-control'}),
            'single_bed': forms.NumberInput(attrs={'class': 'form-control'}),
            'double_bed': forms.NumberInput(attrs={'class': 'form-control'}),
            'meal_type': forms.Select(attrs={'class': 'form-control'}),
            'deposit_amount': forms.NumberInput(attrs={'class': 'form-control'}),
            'installation_fee': forms.NumberInput(attrs={'class': 'form-control'}),
            'map_link': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'Google Maps Link'
            }),
        }


# ===============================
# TENANT FORM
# ===============================
class TenantForm(forms.ModelForm):
    class Meta:
        model = Tenant
        fields = [
            'name', 'email', 'phone', 'aadhaar_number',
            'id_proof', 'check_in_date', 'status'
        ]
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Tenant Name'
            }),
            'email': forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'Email Address'
            }),
            'phone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Phone Number'
            }),
            'aadhaar_number': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '12-digit Aadhaar'
            }),
            'id_proof': forms.FileInput(attrs={'class': 'form-control'}),
            'check_in_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date'
            }),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }



# ===============================
# SIGNUP FORM
# ===============================
class SignupForm(UserCreationForm):
    ROLE_CHOICES = [
        ("user", "User"),
        ("owner", "Owner"),
    ]

    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            "placeholder": "Enter email address"
        })
    )

    phone = forms.CharField(
        max_length=15,
        required=True,
        widget=forms.TextInput(attrs={
            "placeholder": "Enter phone number"
        })
    )

    aadhaar_number = forms.CharField(
        max_length=14,
        required=True,
        widget=forms.TextInput(attrs={
            "placeholder": "XXXX XXXX XXXX"
        })
    )

    id_proof = forms.FileField(required=True)

    role = forms.ChoiceField(
        choices=ROLE_CHOICES,
        required=True,
        widget=forms.RadioSelect
    )

    class Meta:
        model = User
        fields = [
            "username",
            "email",
            "password1",
            "password2",
            "phone",
            "aadhaar_number",
            "id_proof",
            "role",
        ]

    def clean_email(self):
        email = self.cleaned_data.get("email")

        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("This email is already registered.")

        return email

    def clean_phone(self):
        phone = self.cleaned_data.get("phone")

        if not phone.isdigit():
            raise forms.ValidationError("Phone number must contain only digits.")

        if UserProfile.objects.filter(phone=phone).exists():
            raise forms.ValidationError("This phone number is already registered.")

        return phone

    def clean_aadhaar_number(self):
        aadhaar = self.cleaned_data.get("aadhaar_number")
        aadhaar = aadhaar.replace(" ", "")

        if not aadhaar.isdigit() or len(aadhaar) != 12:
            raise forms.ValidationError("Enter valid 12-digit Aadhaar number.")

        if UserProfile.objects.filter(aadhaar_number=aadhaar).exists():
            raise forms.ValidationError("This Aadhaar number is already registered.")

        return aadhaar

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]

        if commit:
            user.save()

            UserProfile.objects.create(
                user=user,
                phone=self.cleaned_data["phone"],
                aadhaar_number=self.cleaned_data["aadhaar_number"],
                id_proof=self.cleaned_data["id_proof"],
                role=self.cleaned_data["role"],   # ✅ owner/user saved here
                is_verified=False
            )

        return user


# ===============================
# LOGIN FORM
# ===============================
class LoginForm(forms.Form):
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            "placeholder": "Enter username or email"
        })
    )

    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            "placeholder": "Enter password"
        })
    )

    login_role = forms.ChoiceField(
        choices=[
            ("user", "User"),
            ("owner", "Owner"),
            ("admin", "Admin"),
        ],
        required=False
    )