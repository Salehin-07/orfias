import re
from io import BytesIO
from pathlib import Path

from django import forms
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageOps
from .models import Coupon, Order, Product, SiteSettings


def shrink(upload):
    """Camera photos are far larger than the shop needs."""
    upload.seek(0)
    image = ImageOps.exif_transpose(Image.open(upload))
    image.thumbnail((1600, 1600))
    out = BytesIO()
    image.convert("RGB").save(out, "JPEG", quality=80, optimize=True, progressive=True)
    return SimpleUploadedFile(f"{Path(upload.name).stem}.jpg", out.getvalue(), "image/jpeg")


class CheckoutForm(forms.ModelForm):
    coupon = forms.CharField(max_length=30, required=False)

    def __init__(self, *args, site, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["area"].choices = [("", "---------"), ("inside", f"Inside Dhaka City (৳{site.delivery_inside})"),
                                       ("outside", f"Outside Dhaka City (৳{site.delivery_outside})")]

    def clean_coupon(self):
        return self.cleaned_data["coupon"].strip().upper()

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
    discount_type = forms.ChoiceField(label="Discount", required=False, choices=[
        ("", "No discount"), ("percent", "Percent off"), ("amount", "Taka off"), ("free", "Make it free")])
    discount_value = forms.IntegerField(label="Percent or taka off", required=False, min_value=0)
    field_order = ["name", "slug", "category", "price", "discount_type", "discount_value", "stock", "upload", "active"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["price"].label = "Normal price (৳)"
        p = self.instance
        if p.pk and p.regular_price and p.regular_price > p.price:
            self.initial.update(price=p.regular_price, discount_type="amount" if p.price else "free",
                                discount_value=p.regular_price - p.price if p.price else None)

    def clean(self):
        data = super().clean()
        base, kind, value = data.get("price"), data.get("discount_type"), data.get("discount_value") or 0
        if base is None:
            return data
        if kind == "percent" and not 0 < value <= 100:
            self.add_error("discount_value", "Enter a percent from 1 to 100.")
        elif kind == "amount" and not 0 < value <= base:
            self.add_error("discount_value", "Enter an amount up to the normal price.")
        else:
            off = base * value // 100 if kind == "percent" else value if kind == "amount" else base if kind == "free" else 0
            data["price"] = base - off
            self.instance.regular_price = base if off else None
        return data

    class Meta:
        model = Product
        fields = ["name", "slug", "category", "price", "stock", "upload", "active"]

    def clean_upload(self):
        upload = self.cleaned_data.get("upload")
        if upload and "upload" in self.changed_data and upload.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Image must be 5 MB or smaller.")
        if upload and "upload" in self.changed_data:
            return shrink(upload)
        return upload


class SettingsForm(forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = "__all__"
        widgets = {name: forms.TextInput(attrs={"type": "color"}) for name in SiteSettings.COLOURS}


class CouponForm(forms.ModelForm):
    class Meta:
        model = Coupon
        fields = ["code", "kind", "value", "min_subtotal", "max_uses", "expires", "active"]
        widgets = {"expires": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def clean_code(self):
        code = self.cleaned_data["code"].strip().upper()
        if Coupon.objects.filter(code=code).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This code already exists.")
        return code

    def clean(self):
        data = super().clean()
        kind, value = data.get("kind"), data.get("value") or 0
        if kind == "percent" and not 0 < value <= 100:
            self.add_error("value", "Enter a percent from 1 to 100.")
        if kind == "amount" and not value:
            self.add_error("value", "Enter the taka to take off.")
        return data
