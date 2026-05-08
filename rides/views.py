from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Prefetch
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.serializers import Serializer
from rest_framework.serializers import CharField
from rest_framework.serializers import EmailField

from rides.filters import RideFilter
from rides.geo import annotate_pickup_distance_km
from rides.models import Ride, RideEvent
from rides.permissions import IsAdminRole
from rides.serializers import (
    RideEventSerializer,
    RideEventWriteSerializer,
    RideSerializer,
    RideWriteSerializer,
    UserSerializer,
    UserWriteSerializer,
)

User = get_user_model()


class EmailAuthTokenSerializer(Serializer):
    email = EmailField()
    password = CharField(style={"input_type": "password"}, trim_whitespace=False)

    def validate(self, attrs):
        from django.contrib.auth import authenticate

        request = self.context.get("request")
        user = authenticate(
            request=request,
            username=attrs["email"],
            password=attrs["password"],
        )
        if not user:
            raise ValidationError({"detail": "Invalid email or password."})
        attrs["user"] = user
        return attrs


class AdminObtainAuthToken(ObtainAuthToken):
    permission_classes = [AllowAny]
    serializer_class = EmailAuthTokenSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.serializer_class(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        if getattr(user, "role", None) != "admin":
            raise PermissionDenied("Only users with role 'admin' may obtain an API token.")
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key})


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all().order_by("id_user")
    permission_classes = [IsAdminRole]

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return UserWriteSerializer
        return UserSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        return Response(UserSerializer(serializer.instance).data, status=status.HTTP_201_CREATED, headers=headers)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        serializer.instance.refresh_from_db()
        return Response(UserSerializer(serializer.instance).data)


class RideViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    filterset_class = RideFilter

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return RideWriteSerializer
        return RideSerializer

    def _rides_queryset_with_prefetch(self):
        since = timezone.now() - timedelta(hours=24)
        prefetch_today = Prefetch(
            "events",
            queryset=RideEvent.objects.filter(created_at__gte=since).order_by("created_at"),
            to_attr="todays_ride_events_list",
        )
        return Ride.objects.select_related("rider", "driver").prefetch_related(prefetch_today)

    def get_queryset(self):
        return self._rides_queryset_with_prefetch().all()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        refreshed = self._rides_queryset_with_prefetch().get(pk=serializer.instance.pk)
        return Response(RideSerializer(refreshed).data, status=status.HTTP_201_CREATED, headers=headers)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        refreshed = self._rides_queryset_with_prefetch().get(pk=serializer.instance.pk)
        return Response(RideSerializer(refreshed).data)

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        ordering = (self.request.query_params.get("ordering") or "").strip()
        if not ordering:
            return qs.order_by("-pickup_time")

        desc = ordering.startswith("-")
        key = ordering[1:] if desc else ordering

        if key == "pickup_time":
            field = "pickup_time"
            return qs.order_by(f"-{field}" if desc else field)

        if key == "distance":
            try:
                lat = float(self.request.query_params["lat"])
                lon = float(self.request.query_params["lon"])
            except (KeyError, TypeError, ValueError):
                raise ValidationError(
                    {"detail": "ordering=distance requires numeric `lat` and `lon` query parameters."},
                )
            qs = annotate_pickup_distance_km(qs, lat, lon)
            sort = "-distance_km" if desc else "distance_km"
            return qs.order_by(sort)

        raise ValidationError(
            {
                "ordering": (
                    f"Unsupported value {ordering!r}. "
                    "Use pickup_time, -pickup_time, distance, or -distance."
                ),
            },
        )


class RideEventViewSet(viewsets.ModelViewSet):
    queryset = RideEvent.objects.select_related("ride").all().order_by("-created_at")
    permission_classes = [IsAdminRole]

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return RideEventWriteSerializer
        return RideEventSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        instance = RideEvent.objects.select_related("ride").get(pk=serializer.instance.pk)
        return Response(RideEventSerializer(instance).data, status=status.HTTP_201_CREATED, headers=headers)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        instance = RideEvent.objects.select_related("ride").get(pk=serializer.instance.pk)
        return Response(RideEventSerializer(instance).data)
