from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/events/", include("src.events.urls")),
    path("api/auth/", include("src.authentication.urls")),
]
