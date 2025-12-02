from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from src.events.models import Event, Venue


class Command(BaseCommand):
    help = "Create test data for events"

    def handle(self, *args, **options):
        # Создаем площадки
        venue1 = Venue.objects.create(name="Концертный зал")
        venue2 = Venue.objects.create(name="Выставочный центр")

        # Создаем мероприятия
        Event.objects.create(
            name="Рок-концерт",
            event_time=timezone.now() + timedelta(days=5),
            status=Event.EventStatus.OPEN,
            venue=venue1,
        )

        Event.objects.create(
            name="Выставка искусств",
            event_time=timezone.now() + timedelta(days=3),
            status=Event.EventStatus.OPEN,
            venue=venue2,
        )

        Event.objects.create(
            name="Закрытое мероприятие",
            event_time=timezone.now() + timedelta(days=1),
            status=Event.EventStatus.CLOSED,
            venue=venue1,
        )

        self.stdout.write(self.style.SUCCESS("Тестовые данные созданы!"))
