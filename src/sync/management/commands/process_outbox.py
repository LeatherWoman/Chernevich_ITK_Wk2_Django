import logging
import time

from django.core.management.base import BaseCommand

from src.sync.outbox_service import OutboxService

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Обработка сообщений из outbox и отправка в Kafka"

    def add_arguments(self, parser):
        parser.add_argument(
            "--batch-size",
            type=int,
            default=50,
            help="Размер пачки для обработки (по умолчанию: 50)",
        )
        parser.add_argument(
            "--interval",
            type=int,
            default=2,
            help="Интервал между обработками в секундах (по умолчанию: 2)",
        )
        parser.add_argument(
            "--once",
            action="store_true",
            help="Обработать одну пачку и завершить работу",
        )
        parser.add_argument(
            "--max-retries",
            type=int,
            default=5,
            help="Максимальное количество попыток отправки (по умолчанию: 5)",
        )
        parser.add_argument(
            "--topic",
            type=str,
            help="Фильтр по топику (обрабатывать только сообщения для этого топика)",
        )

    def handle(self, *args, **options):
        batch_size = options["batch_size"]
        interval = options["interval"]
        max_retries = options["max_retries"]
        filter_topic = options["topic"]

        self.stdout.write(
            self.style.SUCCESS(
                f"🚀 Запуск outbox processor\n"
                f"   Размер пачки: {batch_size}\n"
                f"   Интервал: {interval}с\n"
                f"   Макс. попыток: {max_retries}"
            )
        )

        if filter_topic:
            self.stdout.write(f"   Фильтр по топику: {filter_topic}")

        iteration = 0

        while True:
            iteration += 1
            try:
                self.stdout.write(f"\n🎯 Итерация #{iteration}")

                # Получаем статистику перед обработкой
                from src.sync.models import OutboxMessage

                pending_count = OutboxMessage.objects.filter(sent=False).count()
                failed_count = OutboxMessage.objects.filter(
                    sent=False, retry_count__gte=1
                ).count()

                self.stdout.write(
                    f"📊 Статистика: {pending_count} в ожидании, {failed_count} с ошибками"
                )

                if pending_count == 0:
                    self.stdout.write("💤 Нет сообщений для обработки")
                    if options["once"]:
                        break
                    time.sleep(interval)
                    continue

                # Обрабатываем пачку
                processed, failed = OutboxService.process_outbox_batch(
                    batch_size, filter_topic
                )

                if processed > 0:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"✅ Успешно отправлено в Kafka: {processed}"
                        )
                    )

                if failed > 0:
                    self.stdout.write(
                        self.style.WARNING(f"⚠️  Не удалось отправить: {failed}")
                    )

                if processed == 0 and failed == 0:
                    self.stdout.write("📭 Пачка пустая или все сообщения заблокированы")

                # Проверяем наличие сообщений с большим количеством попыток
                stuck_messages = OutboxMessage.objects.filter(
                    sent=False, retry_count__gte=max_retries
                ).count()

                if stuck_messages > 0:
                    self.stdout.write(
                        self.style.ERROR(
                            f"🚨 ВНИМАНИЕ: {stuck_messages} сообщений достигли максимума попыток!"
                        )
                    )

                if options["once"]:
                    break

                time.sleep(interval)

            except KeyboardInterrupt:
                self.stdout.write(
                    self.style.WARNING("\n🛑 Outbox processor остановлен пользователем")
                )
                break
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f"❌ Критическая ошибка в outbox processor: {e}")
                )
                logger.exception("Critical error in outbox processor")
                time.sleep(interval)
