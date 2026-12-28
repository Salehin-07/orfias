import os

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.management import call_command
from django.core.management.base import BaseCommand

from core.models import Product


class Command(BaseCommand):
    help = "Idempotent first-deploy setup: seed products and create the admin user."

    def handle(self, *args, **options):
        if not Product.objects.exists():
            call_command("loaddata", "products")
        name, password = os.environ.get("ADMIN_USERNAME"), os.environ.get("ADMIN_PASSWORD")
        if name and password and not User.objects.filter(username=name).exists():
            validate_password(password)
            User.objects.create_superuser(name, "", password)
            self.stdout.write("Admin user created")
