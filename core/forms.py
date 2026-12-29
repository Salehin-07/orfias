import re
from io import BytesIO
from pathlib import Path

from django import forms
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageOps
from .models import Order, Product


def shrink(upload):
    """Camera photos are far larger than the shop needs."""
    upload.seek(0)
    image = ImageOps.exif_transpose(Image.open(upload))
    image.thumbnail((1600, 1600))
    out = BytesIO()
    image.convert("RGB").save(out, "JPEG", quality=80, optimize=True, progressive=True)
    return SimpleUploadedFile(f"{Path(upload.name).stem}.jpg", out.getvalue(), "image/jpeg")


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
        if upload and "upload" in self.changed_data:
            return shrink(upload)
        return upload
