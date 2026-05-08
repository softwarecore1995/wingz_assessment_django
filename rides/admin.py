from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from rides.models import Ride, RideEvent, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("email",)
    list_display = ("email", "first_name", "last_name", "role", "is_staff")
    search_fields = ("email", "first_name", "last_name")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal info", {"fields": ("first_name", "last_name", "phone_number", "role")}),
        (
            "Permissions",
            {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "password1",
                    "password2",
                    "role",
                    "first_name",
                    "last_name",
                    "phone_number",
                ),
            },
        ),
    )


@admin.register(Ride)
class RideAdmin(admin.ModelAdmin):
    list_display = ("id_ride", "status", "pickup_time", "rider", "driver")
    search_fields = ("status", "rider__email", "driver__email")
    autocomplete_fields = ("rider", "driver")


@admin.register(RideEvent)
class RideEventAdmin(admin.ModelAdmin):
    """Ride FK appears as 'Ride'; datetime widget shows Date + Time (still one field)."""

    list_display = ("id_ride_event", "ride", "description", "created_at")
    list_filter = ("description",)
    search_fields = ("description",)
    autocomplete_fields = ("ride",)
    fields = ("ride", "description", "created_at")
