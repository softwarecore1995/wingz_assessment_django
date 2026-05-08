"""Geospatial helpers for ride ordering (database-level, pagination-safe)."""

from django.db import connection
from django.db.models import FloatField
from django.db.models.expressions import RawSQL
from rest_framework.exceptions import ValidationError


def annotate_pickup_distance_km(queryset, lat: float, lon: float):
    """
    Haversine distance in km from (lat, lon) to each ride's pickup point.
    Implemented with PostgreSQL for tractable performance on large tables.
    """
    if connection.vendor != "postgresql":
        raise ValidationError(
            {
                "detail": (
                    "Distance ordering requires PostgreSQL. "
                    "Set DATABASE_URL (see README); SQLite is for quick local runs without distance sort."
                )
            }
        )

    sql = (
        "(6371 * acos(least(1.0::float, greatest(-1.0::float, "
        "cos(radians(%s)) * cos(radians(\"rides_ride\".\"pickup_latitude\")) * "
        "cos(radians(\"rides_ride\".\"pickup_longitude\") - radians(%s)) + "
        "sin(radians(%s)) * sin(radians(\"rides_ride\".\"pickup_latitude\")) "
        "))))"
    )
    return queryset.annotate(
        distance_km=RawSQL(sql, (lat, lon, lat), output_field=FloatField()),
    )
