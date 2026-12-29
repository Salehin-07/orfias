import os

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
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
            try:
                validate_password(password, User(username=name))
            except ValidationError as error:
                # Never create a weak admin, but do not take the shop down either.
                self.stderr.write("Admin NOT created. Fix ADMIN_PASSWORD and redeploy: " + " ".join(error.messages))
            else:
                User.objects.create_superuser(name, "", password)
                self.stdout.write("Admin user created")
