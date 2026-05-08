from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

User = get_user_model()


class AdminOnlyTests(TestCase):
    def test_non_admin_is_forbidden(self):
        user = User.objects.create_user(
            email="r@x.com",
            password="password123",
            role="rider",
        )
        client = APIClient()
        client.force_authenticate(user)
        r = client.get("/api/rides/")
        self.assertEqual(r.status_code, 403)

    def test_admin_ok(self):
        user = User.objects.create_user(
            email="a@x.com",
            password="password123",
            role="admin",
        )
        client = APIClient()
        client.force_authenticate(user)
        r = client.get("/api/rides/")
        self.assertEqual(r.status_code, 200)
