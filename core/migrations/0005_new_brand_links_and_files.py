"""Existing databases: drop the previous brand's social links and point products at the renamed photos."""
import re

from django.db import migrations


def rename(apps, schema_editor):
    Settings = apps.get_model("core", "SiteSettings")
    for field in ("facebook", "instagram"):
        Settings.objects.filter(**{f"{field}__icontains": "dipon"}).update(**{field: ""})
    for product in apps.get_model("core", "Product").objects.filter(image_url__contains="Dipont"):
        product.image_url = re.sub(r"Dipont[yi](?=[-.L])", "Orfias", product.image_url)
        product.save(update_fields=["image_url"])


class Migration(migrations.Migration):
    dependencies = [("core", "0004_settings_coupons")]
    operations = [migrations.RunPython(rename, migrations.RunPython.noop)]
