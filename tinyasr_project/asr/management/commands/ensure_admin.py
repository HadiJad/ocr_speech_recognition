import os
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = (
        "Ensure the default admin user exists (admin / admin123 unless overridden by "
        "TINYASR_ADMIN_USER and TINYASR_ADMIN_PASSWORD). Use --reset-password to reset it."
    )

    def add_arguments(self, parser):
        parser.add_argument("--username", default=os.environ.get("TINYASR_ADMIN_USER", "admin"))
        parser.add_argument("--password", default=os.environ.get("TINYASR_ADMIN_PASSWORD", "admin123"))
        parser.add_argument("--reset-password", action="store_true", help="Reset password if the user already exists.")

    def handle(self, *args, **options):
        User = get_user_model()
        username = options["username"]
        password = options["password"]
        user = User.objects.filter(username=username).first()
        if user is None:
            User.objects.create_superuser(username=username, email="", password=password)
            self.stdout.write(self.style.SUCCESS(f"Created superuser «{username}»."))
            return
        changed = False
        if not (user.is_staff and user.is_superuser and user.is_active):
            user.is_staff = True
            user.is_superuser = True
            user.is_active = True
            changed = True
        if options["reset_password"]:
            user.set_password(password)
            changed = True
        if changed:
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Updated superuser «{username}»."))
        else:
            self.stdout.write(f"Superuser «{username}» already exists.")
