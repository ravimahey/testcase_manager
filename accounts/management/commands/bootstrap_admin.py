"""Management command to bootstrap the initial organization administrator."""

import os
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from accounts.models import UserProfile
from core.permissions import ROLE_ADMIN
from organization.models import OrganizationSettings

User = get_user_model()


class Command(BaseCommand):
    help = "Create the initial organization administrator from arguments or environment variables."

    def add_arguments(self, parser):
        parser.add_argument("--username", default=os.environ.get("ADMIN_USERNAME", "admin"))
        parser.add_argument("--email", default=os.environ.get("ADMIN_EMAIL", "admin@example.com"))
        parser.add_argument("--password", default=os.environ.get("ADMIN_PASSWORD", ""))
        parser.add_argument("--org-name", default=os.environ.get("ORG_NAME", "QA Organization"))
        parser.add_argument(
            "--reset-password",
            action="store_true",
            default=os.environ.get("ADMIN_RESET_PASSWORD", "False").lower() in ("1", "true", "yes"),
        )

    def handle(self, *args, **options):
        username = options["username"]
        email = options["email"]
        password = options["password"]
        org_name = options["org_name"]
        reset_password = options["reset_password"]

        org = OrganizationSettings.get_solo()
        if org_name and org.name == "QA Organization":
            org.name = org_name
            org.save()

        existing = User.objects.filter(username=username).first()
        if existing:
            if reset_password and password:
                existing.set_password(password)
                existing.is_active = True
                existing.is_superuser = True
                existing.is_staff = True
                if email:
                    existing.email = email
                existing.save()
                profile, _ = UserProfile.objects.get_or_create(user=existing)
                profile.role = ROLE_ADMIN
                profile.save(update_fields=["role"])
                self.stdout.write(self.style.SUCCESS(f"Reset password for admin user '{username}'."))
                return
            self.stdout.write(self.style.WARNING(f"Admin user '{username}' already exists. Skipping."))
            return

        if not password:
            self.stderr.write(
                self.style.ERROR("ADMIN_PASSWORD env var or --password argument is required to create admin.")
            )
            return

        user = User.objects.create_superuser(username=username, email=email, password=password)
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.role = ROLE_ADMIN
        profile.save(update_fields=["role"])
        self.stdout.write(self.style.SUCCESS(f"Created admin user '{username}' for '{org.name}'."))
