"""Geospatial helpers for ride ordering (database-level, pagination-safe)."""

from django.db import connection
from django.db.models import FloatField
from django.db.models.expressions import RawSQL
from rides.exceptions import BadQueryParameters


def _validate_gps(lat: float, lon: float) -> None:
    if not (-90.0 <= lat <= 90.0):
        raise BadQueryParameters({"lat": "Latitude must be between -90 and 90."})
    if not (-180.0 <= lon <= 180.0):
        raise BadQueryParameters({"lon": "Longitude must be between -180 and 180."})


def annotate_pickup_distance_km(queryset, lat: float, lon: float):
    """
    Haversine distance in km from (lat, lon) to each ride's pickup point.
    Implemented with PostgreSQL for tractable performance on large tables.
    """
    _validate_gps(lat, lon)

    if connection.vendor != "postgresql":
        raise BadQueryParameters(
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
