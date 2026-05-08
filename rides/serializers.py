from django.contrib.auth import get_user_model
from rest_framework import serializers

from rides.models import Ride, RideEvent

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id_user",
            "role",
            "first_name",
            "last_name",
            "email",
            "phone_number",
        ]
        read_only_fields = fields


class UserWriteSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        min_length=8,
        required=False,
        allow_null=True,
    )

    class Meta:
        model = User
        fields = [
            "id_user",
            "role",
            "first_name",
            "last_name",
            "email",
            "phone_number",
            "password",
        ]
        read_only_fields = ["id_user"]
        extra_kwargs = {"role": {"required": True}}

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        if not password:
            raise serializers.ValidationError({"password": "This field is required when creating a user."})
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for k, v in validated_data.items():
            setattr(instance, k, v)
        if password is not None:
            instance.set_password(password)
        instance.save()
        return instance


class RideEventSerializer(serializers.ModelSerializer):
    id_ride = serializers.IntegerField(source="ride_id", read_only=True)

    class Meta:
        model = RideEvent
        fields = ["id_ride_event", "id_ride", "description", "created_at"]
        read_only_fields = fields


class RideEventWriteSerializer(serializers.ModelSerializer):
    """Accept `ride` or schema-aligned `id_ride` (same FK)."""

    id_ride = serializers.PrimaryKeyRelatedField(
        queryset=Ride.objects.all(),
        source="ride",
        write_only=True,
        required=False,
    )

    class Meta:
        model = RideEvent
        fields = ["id_ride_event", "ride", "id_ride", "description", "created_at"]
        read_only_fields = ["id_ride_event"]
        extra_kwargs = {"ride": {"required": False}}

    def validate(self, attrs):
        if self.instance is not None:
            return attrs
        if attrs.get("ride") is None:
            raise serializers.ValidationError(
                {"ride": "Provide `ride` or `id_ride` (ride primary key)."},
            )
        return attrs


class RideSerializer(serializers.ModelSerializer):
    """Assessment shape: nested users plus explicit foreign-key ids."""

    id_rider = serializers.IntegerField(source="rider_id", read_only=True)
    id_driver = serializers.IntegerField(source="driver_id", read_only=True)
    rider = UserSerializer(read_only=True)
    driver = UserSerializer(read_only=True)
    todays_ride_events = RideEventSerializer(
        many=True,
        read_only=True,
        source="todays_ride_events_list",
    )

    class Meta:
        model = Ride
        fields = [
            "id_ride",
            "status",
            "id_rider",
            "id_driver",
            "rider",
            "driver",
            "pickup_latitude",
            "pickup_longitude",
            "dropoff_latitude",
            "dropoff_longitude",
            "pickup_time",
            "todays_ride_events",
        ]

    def to_representation(self, instance):
        if not hasattr(instance, "todays_ride_events_list"):
            instance.todays_ride_events_list = []
        return super().to_representation(instance)


class RideWriteSerializer(serializers.ModelSerializer):
    """POST/PATCH accept `rider`/`driver` or schema-aligned `id_rider`/`id_driver` (User PK)."""

    id_rider = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        source="rider",
        write_only=True,
        required=False,
    )
    id_driver = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        source="driver",
        write_only=True,
        required=False,
    )

    class Meta:
        model = Ride
        fields = [
            "id_ride",
            "status",
            "rider",
            "driver",
            "id_rider",
            "id_driver",
            "pickup_latitude",
            "pickup_longitude",
            "dropoff_latitude",
            "dropoff_longitude",
            "pickup_time",
        ]
        read_only_fields = ["id_ride"]
        extra_kwargs = {"rider": {"required": False}, "driver": {"required": False}}

    def validate(self, attrs):
        if self.instance is None:
            rider = attrs.get("rider")
            driver = attrs.get("driver")
            if rider is None or driver is None:
                raise serializers.ValidationError(
                    {
                        "detail": (
                            "Create requires rider and driver: use `rider`/`driver` "
                            "or `id_rider`/`id_driver` with User primary keys."
                        ),
                    },
                )
        return attrs
