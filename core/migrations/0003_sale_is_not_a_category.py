from django.db import migrations


def forwards(apps, schema_editor):
    # "On sale" comes from regular_price; these products are sarees
    apps.get_model("core", "Product").objects.filter(category="ON SALE").update(category="Sharee")


class Migration(migrations.Migration):
    dependencies = [("core", "0002_alter_product_options_order_email_product_position")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
