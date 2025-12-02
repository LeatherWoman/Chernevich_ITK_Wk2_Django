import uuid

from django.utils.dateparse import parse_datetime
from rest_framework import serializers

from src.events.models import Event, Venue


class VenueSyncSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField()

    class Meta:
        model = Venue
        fields = ["id", "name"]

    def validate_id(self, value):
        """Преобразуем строку в UUID если нужно"""
        if isinstance(value, str):
            try:
                return uuid.UUID(value)
            except ValueError:
                raise serializers.ValidationError("Invalid UUID format")
        return value


class EventSyncSerializer(serializers.ModelSerializer):
    venue = VenueSyncSerializer(required=False, allow_null=True)
    id = serializers.UUIDField()
    event_time = serializers.DateTimeField()

    class Meta:
        model = Event
        fields = ["id", "name", "event_time", "status", "venue"]

    def validate_id(self, value):
        """Преобразуем строку в UUID если нужно"""
        if isinstance(value, str):
            try:
                return uuid.UUID(value)
            except ValueError:
                raise serializers.ValidationError("Invalid UUID format")
        return value

    def validate_event_time(self, value):
        """Обрабатываем строковые даты"""
        if isinstance(value, str):
            parsed = parse_datetime(value)
            if parsed is None:
                raise serializers.ValidationError("Invalid datetime format")
            return parsed
        return value

    def validate_status(self, value):
        """Приводим статус к нижнему регистру"""
        if isinstance(value, str):
            value = value.lower()
            if value not in ["open", "closed"]:
                raise serializers.ValidationError("Status must be 'open' or 'closed'")
        return value

    def create(self, validated_data):
        venue_data = validated_data.pop("venue", None)
        venue = None

        if venue_data:
            venue_id = venue_data["id"]
            venue_name = venue_data.get("name", "Unknown Venue")
            venue, _ = Venue.objects.get_or_create(
                id=venue_id, defaults={"name": venue_name}
            )

        return Event.objects.create(venue=venue, **validated_data)

    def update(self, instance, validated_data):
        venue_data = validated_data.pop("venue", None)

        if venue_data:
            venue_id = venue_data["id"]
            venue_name = venue_data.get("name", "Unknown Venue")
            venue, _ = Venue.objects.get_or_create(
                id=venue_id, defaults={"name": venue_name}
            )
            instance.venue = venue
        elif venue_data is None:
            instance.venue = None

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        instance.save()
        return instance
