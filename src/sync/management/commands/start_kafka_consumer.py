import signal

from django.core.management.base import BaseCommand

from src.sync.consumers.event_registration_consumer import EventRegistrationConsumer


class Command(BaseCommand):
    help = "Запуск Kafka consumer для обработки сообщений"

    def add_arguments(self, parser):
        parser.add_argument(
            "--group-id",
            type=str,
            default="events-face-registration-consumer",
            help="ID группы consumer",
        )

    def handle(self, *args, **options):
        consumer = EventRegistrationConsumer(group_id=options["group_id"])

        def signal_handler(signum, frame):
            self.stdout.write(self.style.WARNING("Received shutdown signal"))
            consumer.stop()

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

        self.stdout.write(
            self.style.SUCCESS(
                f"Starting Kafka consumer with group ID: {options['group_id']}"
            )
        )

        try:
            consumer.start()
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Consumer error: {e}"))
