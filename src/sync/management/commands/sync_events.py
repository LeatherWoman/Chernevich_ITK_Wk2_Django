import time

from django.core.management.base import BaseCommand

from src.sync.services import EventSyncService


class Command(BaseCommand):
    help = "Синхронизация мероприятий с events-provider"

    def add_arguments(self, parser):
        parser.add_argument(
            "--all", action="store_true", help="Полная синхронизация всех мероприятий"
        )
        parser.add_argument(
            "--changed-since",
            type=str,
            help="Синхронизация мероприятий измененных после указанной даты (YYYY-MM-DD)",
        )

    def handle(self, *args, **options):
        self.stdout.write("🚀 Starting events synchronization...")
        self.stdout.write(
            f"Options: all={options['all']}, changed_since={options['changed_since']}"
        )

        start_time = time.time()
        sync_service = EventSyncService()

        try:
            result = sync_service.sync_events(
                all_events=options["all"], changed_since=options["changed_since"]
            )

            elapsed_time = time.time() - start_time

            if result.is_success:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"✅ Sync completed successfully in {elapsed_time:.2f}s! "
                        f"New: {result.new_events_count}, "
                        f"Updated: {result.updated_events_count}"
                    )
                )
            else:
                self.stdout.write(
                    self.style.ERROR(f"❌ Sync failed: {result.error_message}")
                )

        except Exception as e:
            elapsed_time = time.time() - start_time
            self.stdout.write(
                self.style.ERROR(f"❌ Sync error after {elapsed_time:.2f}s: {str(e)}")
            )
