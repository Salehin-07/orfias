import re
from django import forms
from .models import Order, Product


class CheckoutForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ["name", "phone", "email", "address", "area", "note"]

    def clean_phone(self):
        phone = re.sub(r"[\s-]", "", self.cleaned_data["phone"])
        m = re.fullmatch(r"(?:\+?88)?(01[3-9]\d{8})", phone)
        if not m:
            raise forms.ValidationError("Enter a valid Bangladeshi mobile number.")
        return m[1]


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "slug", "category", "price", "regular_price", "stock", "upload", "active"]

    def clean_upload(self):
        upload = self.cleaned_data.get("upload")
        if upload and "upload" in self.changed_data and upload.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Image must be 5 MB or smaller.")
        return upload
