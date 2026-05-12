from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from rides.models import Ride, RideEvent

User = get_user_model()


@override_settings(DEBUG=True)
class RideListQueryCountTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin@test.com",
            password="secret12345",
            role="admin",
            first_name="A",
            last_name="B",
        )
        self.rider = User.objects.create_user(
            email="rider@test.com",
            password="secret12345",
            role="rider",
            first_name="R",
            last_name="R",
        )
        self.driver = User.objects.create_user(
            email="driver@test.com",
            password="rider",
            role="driver",
            first_name="D",
            last_name="D",
        )
        now = timezone.now()
        for i in range(3):
            ride = Ride.objects.create(
                status="pickup",
                rider=self.rider,
                driver=self.driver,
                pickup_latitude=37.0 + i * 0.01,
                pickup_longitude=-122.0,
                dropoff_latitude=37.1,
                dropoff_longitude=-122.1,
                pickup_time=now - timedelta(hours=i),
            )
            RideEvent.objects.create(
                ride=ride,
                description="Status changed to pickup",
                created_at=now - timedelta(hours=i),
            )
            RideEvent.objects.create(
                ride=ride,
                description="old",
                created_at=now - timedelta(days=400),
            )

        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def test_list_uses_two_selects_plus_count(self):
        connection.queries_log.clear()
        response = self.client.get("/api/rides/")
        self.assertEqual(response.status_code, 200)
        selects = [q for q in connection.queries if q["sql"].lstrip().upper().startswith("SELECT")]
        self.assertEqual(
            len(selects),
            3,
            msg="Expected COUNT + rides JOIN riders/drivers + prefetched events (not N+1).",
        )

    def test_distance_ordering_requires_lat_and_lon(self):
        response = self.client.get("/api/rides/?ordering=distance")
        self.assertEqual(response.status_code, 400)

    def test_distance_ordering_on_sqlite_returns_clear_error(self):
        if connection.vendor == "postgresql":
            self.skipTest("SQLite-only assertion: distance sort uses PostgreSQL.")
        response = self.client.get(
            "/api/rides/?ordering=distance&lat=37.77&lon=-122.42",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("postgresql", str(response.data).lower())
