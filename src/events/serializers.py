import uuid

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from src.sync.outbox_service import OutboxService

from .models import Event, EventRegistration


class EventSerializer(serializers.ModelSerializer):
    venue_name = serializers.CharField(source="venue.name", read_only=True)

    class Meta:
        model = Event
        fields = ["id", "name", "event_time", "status", "venue", "venue_name"]


class EventRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = EventRegistration
        fields = [
            "id",
            "event",
            "full_name",
            "email",
            "confirmation_code",
            "created_at",
            "is_confirmed",
        ]
        read_only_fields = ["id", "confirmation_code", "created_at", "is_confirmed"]

    def validate_full_name(self, value):
        if len(value) > 128:
            raise serializers.ValidationError(
                "Full name must not exceed 128 characters"
            )
        return value

    def validate(self, data):
        event = data["event"]

        # Проверяем что мероприятие открыто
        if event.status != event.EventStatus.OPEN:
            raise serializers.ValidationError("Event is not open for registration")

        # Проверяем что пользователь не регистрировался ранее
        if EventRegistration.objects.filter(event=event, email=data["email"]).exists():
            raise serializers.ValidationError(
                "You are already registered for this event"
            )

        return data

    def create(self, validated_data):
        validated_data["confirmation_code"] = str(uuid.uuid4())[:20]

        with transaction.atomic():
            registration = super().create(validated_data)

            message_id = uuid.uuid4()

            kafka_payload = {
                "message_id": str(message_id),
                "registration_id": str(registration.id),
                "event_id": str(registration.event.id),
                "event_name": registration.event.name,
                "full_name": registration.full_name,
                "email": registration.email,
                "confirmation_code": registration.confirmation_code,
                "event_time": registration.event.event_time.isoformat(),
                "registration_time": registration.created_at.isoformat(),
                "timestamp": timezone.now().isoformat(),
            }

            OutboxService.add_message(
                topic="event_registration", payload=kafka_payload, message_id=message_id
            )

        return registration
