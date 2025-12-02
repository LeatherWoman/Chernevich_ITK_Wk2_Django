from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import Case, Count, IntegerField, When
from django.utils import timezone

from src.sync.models import OutboxMessage


class Command(BaseCommand):
    help = "Статус outbox сообщений"

    def handle(self, *args, **options):
        now = timezone.now()
        hour_ago = now - timedelta(hours=1)

        stats = (
            OutboxMessage.objects.values("topic")
            .annotate(
                total=Count("id"),
                sent=Count(Case(When(sent=True, then=1), output_field=IntegerField())),
                pending=Count(
                    Case(When(sent=False, then=1), output_field=IntegerField())
                ),
                failed=Count(
                    Case(
                        When(sent=False, retry_count__gte=1, then=1),
                        output_field=IntegerField(),
                    )
                ),
            )
            .order_by("topic")
        )

        self.stdout.write(self.style.SUCCESS("📊 Статус Outbox сообщений"))
        self.stdout.write("=" * 60)

        for stat in stats:
            self.stdout.write(
                f"\n📨 Топик: {stat['topic']}\n"
                f"   Всего: {stat['total']}\n"
                f"   Отправлено: {stat['sent']}\n"
                f"   В ожидании: {stat['pending']}\n"
                f"   С ошибками: {stat['failed']}"
            )

        stuck = OutboxMessage.objects.filter(sent=False, retry_count__gte=3).count()

        if stuck > 0:
            self.stdout.write(
                self.style.ERROR(f"\n🚨 ВНИМАНИЕ: {stuck} сообщений с 3+ попытками!")
            )

        old = OutboxMessage.objects.filter(sent=False, created_at__lt=hour_ago).count()

        if old > 0:
            self.stdout.write(
                self.style.WARNING(f"\n⏰ {old} сообщений старше часа в ожидании")
            )

        self.stdout.write("\n" + "=" * 60)
