from django.core.management.base import BaseCommand

from rides.models import User


class Command(BaseCommand):
    help = "Create or update a local admin user (role=admin) for API testing."

    def add_arguments(self, parser):
        parser.add_argument("--email", default="admin@example.com")
        parser.add_argument("--password", default="adminpass123")

    def handle(self, *args, **options):
        email = options["email"]
        password = options["password"]
        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "role": "admin",
                "first_name": "Admin",
                "last_name": "User",
            },
        )
        user.role = "admin"
        user.is_staff = True
        user.is_superuser = True
        user.set_password(password)
        user.save()
        action = "Created" if created else "Updated"
        self.stdout.write(self.style.SUCCESS(f"{action} admin user {email}"))
