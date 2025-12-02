import uuid

from django.db import models


class Venue(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)

    def __str__(self):
        return self.name


class Event(models.Model):
    class EventStatus(models.TextChoices):
        OPEN = "open", "Open"
        CLOSED = "closed", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    event_time = models.DateTimeField()
    status = models.CharField(
        max_length=10, choices=EventStatus.choices, default=EventStatus.OPEN
    )
    venue = models.ForeignKey(Venue, on_delete=models.SET_NULL, null=True, blank=True)
    changed_at = models.DateTimeField(auto_now=True)

    registration_deadline = models.DateTimeField(null=True, blank=True)
    number_of_visitors = models.IntegerField(default=0)

    def __str__(self):
        return self.name


class EventRegistration(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="registrations"
    )
    full_name = models.CharField(max_length=128)
    email = models.EmailField()
    confirmation_code = models.CharField(max_length=50, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_confirmed = models.BooleanField(default=False)

    class Meta:
        unique_together = ["event", "email"]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.full_name} - {self.event.name}"
