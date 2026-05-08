from django.contrib import admin
from django.urls import include, path

from rides.views import AdminObtainAuthToken

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/token/", AdminObtainAuthToken.as_view(), name="api-token"),
    path("api/", include("rides.urls")),
]
