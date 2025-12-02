from django.contrib import admin

from .models import Event, Venue


@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ["name"]
    search_fields = ["name"]


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ["name", "event_time", "status", "venue"]
    list_filter = ["status", "event_time"]
    search_fields = ["name"]
    list_select_related = ["venue"]  # Избегаем N+1 проблему
