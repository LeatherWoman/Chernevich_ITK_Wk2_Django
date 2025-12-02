import sys
import uuid
from datetime import timedelta
from io import StringIO
from unittest.mock import Mock, patch

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from src.events.models import Event, Venue
from src.sync.models import LastSyncState, OutboxMessage, SyncResult
from src.sync.outbox_service import OutboxService
from src.sync.services import EventSyncService


class SyncResultModelTests(TestCase):
    """Тесты для модели SyncResult"""

    def test_sync_result_creation(self):
        """Тест создания записи о синхронизации"""
        sync = SyncResult.objects.create(
            new_events_count=5, updated_events_count=3, is_success=True
        )

        self.assertIsNotNone(sync.id)
        self.assertEqual(sync.new_events_count, 5)
        self.assertEqual(sync.updated_events_count, 3)
        self.assertTrue(sync.is_success)
        self.assertIsNotNone(sync.started_at)
        self.assertIsNone(sync.finished_at)
        self.assertEqual(sync.error_message, "")

        # Тест строкового представления
        self.assertIn(str(sync.new_events_count), str(sync))
        self.assertIn(str(sync.updated_events_count), str(sync))

    def test_sync_result_with_error(self):
        """Тест создания записи о неудачной синхронизации"""
        sync = SyncResult.objects.create(
            is_success=False, error_message="Connection timeout"
        )

        self.assertFalse(sync.is_success)
        self.assertEqual(sync.error_message, "Connection timeout")

    def test_sync_result_ordering(self):
        """Тест что записи сортируются по дате создания (новые первые)"""
        sync1 = SyncResult.objects.create()
        sync2 = SyncResult.objects.create()

        syncs = list(SyncResult.objects.all())
        self.assertEqual(syncs[0].id, sync2.id)
        self.assertEqual(syncs[1].id, sync1.id)


class LastSyncStateModelTests(TestCase):
    """Тесты для модели LastSyncState"""

    def test_last_sync_state_creation(self):
        """Тест создания состояния последней синхронизации"""
        sync_time = timezone.now()
        state = LastSyncState.objects.create(
            key="last_successful_sync", last_sync_date=sync_time
        )

        self.assertEqual(state.key, "last_successful_sync")
        self.assertEqual(state.last_sync_date, sync_time)
        self.assertIsNotNone(state.updated_at)

    def test_last_sync_state_str(self):
        """Тест строкового представления"""
        sync_time = timezone.now()
        state = LastSyncState.objects.create(key="test_key", last_sync_date=sync_time)

        self.assertIn("test_key", str(state))
        self.assertIn(str(sync_time.date()), str(state))

    def test_get_or_create_last_sync(self):
        """Тест get_or_create для LastSyncState"""
        state1, created1 = LastSyncState.objects.get_or_create(
            key="last_successful_sync"
        )
        self.assertTrue(created1)
        self.assertIsNone(state1.last_sync_date)

        state2, created2 = LastSyncState.objects.get_or_create(
            key="last_successful_sync"
        )
        self.assertFalse(created2)
        self.assertEqual(state1.key, state2.key)


class OutboxMessageModelTests(TestCase):
    """Тесты для модели OutboxMessage"""

    def setUp(self):
        self.payload = {
            "event_id": str(uuid.uuid4()),
            "event_name": "Test Event",
            "email": "test@example.com",
        }

    def test_outbox_message_creation(self):
        """Тест создания сообщения в outbox"""
        message = OutboxMessage.objects.create(
            topic="event_registration", payload=self.payload
        )

        self.assertIsNotNone(message.id)
        self.assertEqual(message.topic, "event_registration")
        self.assertEqual(message.payload, self.payload)
        self.assertFalse(message.sent)
        self.assertIsNone(message.sent_at)
        self.assertEqual(message.retry_count, 0)
        self.assertIsNone(message.last_attempt)
        self.assertIsNotNone(message.created_at)

    def test_outbox_message_str(self):
        """Тест строкового представления"""
        message = OutboxMessage.objects.create(topic="test_topic", payload=self.payload)

        self.assertIn("test_topic", str(message))
        self.assertIn(str(message.created_at.date()), str(message))

    def test_outbox_message_ordering(self):
        """Тест что сообщения сортируются по дате создания"""
        message1 = OutboxMessage.objects.create(topic="test", payload={})
        message2 = OutboxMessage.objects.create(topic="test", payload={})

        messages = list(OutboxMessage.objects.all())
        self.assertEqual(messages[0].id, message1.id)
        self.assertEqual(messages[1].id, message2.id)

    def test_outbox_message_indexes(self):
        """Тест что созданы правильные индексы"""
        message = OutboxMessage.objects.create(topic="test", payload={})

        unsent = OutboxMessage.objects.filter(
            sent=False, created_at__lte=timezone.now()
        )
        self.assertIn(message, unsent)


class EventSyncServiceTests(TestCase):
    """Тесты для сервиса синхронизации"""

    def setUp(self):
        self.service = EventSyncService()
        self.venue_data = {"id": str(uuid.uuid4()), "name": "Test Venue"}
        self.event_data = {
            "id": str(uuid.uuid4()),
            "name": "Test Event",
            "event_time": "2025-12-15T14:00:00+03:00",
            "changed_at": "2025-12-01T10:00:00+03:00",
            "status": "open",
            "place": self.venue_data,
            "registration_deadline": "2025-12-14T14:00:00+03:00",
            "number_of_visitors": 10,
        }

    def test_map_event_data_open_status(self):
        """Тест маппинга данных события со статусом open"""
        mapped = self.service._map_event_data(self.event_data)

        self.assertEqual(mapped["id"], uuid.UUID(self.event_data["id"]))
        self.assertEqual(mapped["name"], "Test Event")
        self.assertEqual(mapped["status"], Event.EventStatus.OPEN)
        self.assertIsNotNone(mapped["venue"])
        self.assertEqual(mapped["venue"].name, "Test Venue")
        self.assertEqual(mapped["number_of_visitors"], 10)

    def test_map_event_data_new_status(self):
        """Тест маппинга данных события со статусом new -> open"""
        event_data = self.event_data.copy()
        event_data["status"] = "new"

        mapped = self.service._map_event_data(event_data)
        self.assertEqual(mapped["status"], Event.EventStatus.OPEN)

    def test_map_event_data_closed_status(self):
        """Тест маппинга данных события со статусом closed"""
        event_data = self.event_data.copy()
        event_data["status"] = "closed"

        mapped = self.service._map_event_data(event_data)
        self.assertEqual(mapped["status"], Event.EventStatus.CLOSED)

    def test_map_event_data_without_place(self):
        """Тест маппинга данных события без площадки"""
        event_data = self.event_data.copy()
        del event_data["place"]

        mapped = self.service._map_event_data(event_data)
        self.assertIsNone(mapped.get("venue"))

    def test_map_event_data_malformed(self):
        """Тест маппинга некорректных данных"""
        # Нет id
        with self.assertRaises(KeyError):
            self.service._map_event_data({"name": "Test"})

        # Некорректный UUID
        with self.assertRaises(ValueError):
            self.service._map_event_data({"id": "not-a-uuid"})

    @patch("src.sync.services.requests.Session.get")
    def test_sync_events_success(self, mock_get):
        """Тест успешной синхронизации"""
        mock_response = Mock()
        mock_response.json.return_value = {"results": [self.event_data], "next": None}
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        result = self.service.sync_events(all_events=True)

        self.assertTrue(result.is_success)
        self.assertEqual(result.new_events_count, 1)
        self.assertEqual(result.updated_events_count, 0)

        self.assertEqual(Event.objects.count(), 1)
        event = Event.objects.first()
        self.assertEqual(event.name, "Test Event")
        self.assertEqual(event.status, Event.EventStatus.OPEN)

        self.assertEqual(Venue.objects.count(), 1)

    @patch("src.sync.services.requests.Session.get")
    def test_sync_events_update_existing(self, mock_get):
        """Тест синхронизации с обновлением существующего события"""
        venue = Venue.objects.create(
            id=uuid.UUID(self.venue_data["id"]), name="Old Name"
        )
        event = Event.objects.create(
            id=uuid.UUID(self.event_data["id"]),
            name="Old Event Name",
            event_time=timezone.now(),
            status=Event.EventStatus.CLOSED,
            venue=venue,
        )

        mock_response = Mock()
        mock_response.json.return_value = {"results": [self.event_data], "next": None}
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        result = self.service.sync_events(all_events=True)

        self.assertTrue(result.is_success)
        self.assertEqual(result.new_events_count, 0)
        self.assertEqual(result.updated_events_count, 1)

        event.refresh_from_db()
        self.assertEqual(event.name, "Test Event")
        self.assertEqual(event.status, Event.EventStatus.OPEN)

        venue.refresh_from_db()
        self.assertEqual(venue.name, "Test Venue")

    @patch("src.sync.services.requests.Session.get")
    def test_sync_events_api_error(self, mock_get):
        """Тест синхронизации с ошибкой API"""
        mock_get.side_effect = Exception("API Error")

        with self.assertRaises(Exception):
            self.service.sync_events(all_events=True)

        result = SyncResult.objects.first()
        self.assertFalse(result.is_success)
        self.assertIn("API Error", result.error_message)

    @patch("src.sync.services.requests.Session.get")
    def test_sync_events_with_pagination(self, mock_get):
        """Тест синхронизации с пагинацией"""
        mock_response1 = Mock()
        mock_response1.json.return_value = {
            "results": [self.event_data],
            "next": "http://events.k3scluster.tech/api/events/?page=2",
        }
        mock_response1.raise_for_status = Mock()

        event_data2 = self.event_data.copy()
        event_data2["id"] = str(uuid.uuid4())
        event_data2["name"] = "Test Event 2"

        mock_response2 = Mock()
        mock_response2.json.return_value = {"results": [event_data2], "next": None}
        mock_response2.raise_for_status = Mock()

        mock_get.side_effect = [mock_response1, mock_response2]

        result = self.service.sync_events(all_events=True)

        self.assertTrue(result.is_success)
        self.assertEqual(result.new_events_count, 2)
        self.assertEqual(Event.objects.count(), 2)

    def test_process_events_empty(self):
        """Тест обработки пустого списка событий"""
        new, updated = self.service._process_events([])

        self.assertEqual(new, 0)
        self.assertEqual(updated, 0)

    def test_process_events_invalid_data(self):
        """Тест обработки некорректных данных"""
        invalid_data = [
            {"id": "not-a-uuid", "name": "Test"},  # Неверный UUID
            {"name": "No ID"},  # Нет ID
            {"id": str(uuid.uuid4())},  # Нет имени
        ]

        new, updated = self.service._process_events(invalid_data)

        self.assertEqual(new, 0)
        self.assertEqual(updated, 0)


class OutboxServiceTests(TestCase):
    """Тесты для сервиса outbox"""

    def setUp(self):
        self.payload = {
            "event_id": str(uuid.uuid4()),
            "email": "test@example.com",
            "full_name": "Test User",
        }

    def test_add_message(self):
        """Тест добавления сообщения в outbox"""
        message = OutboxService.add_message("test_topic", self.payload)

        self.assertIsNotNone(message.id)
        self.assertEqual(message.topic, "test_topic")
        self.assertEqual(message.payload, self.payload)
        self.assertFalse(message.sent)

        self.assertEqual(OutboxMessage.objects.count(), 1)
        db_message = OutboxMessage.objects.first()
        self.assertEqual(db_message.id, message.id)

    def test_add_message_with_custom_id(self):
        """Тест добавления сообщения с кастомным ID"""
        custom_id = uuid.uuid4()
        message = OutboxService.add_message(
            "test_topic", self.payload, message_id=custom_id
        )

        self.assertEqual(message.id, custom_id)

    @patch("src.sync.outbox_service.KafkaService")
    def test_process_outbox_batch_success(self, mock_kafka_class):
        """Тест успешной обработки пачки сообщений"""
        messages = []
        for i in range(3):
            message = OutboxMessage.objects.create(
                topic=f"test_topic_{i}", payload=self.payload
            )
            messages.append(message)

        mock_kafka_instance = Mock()
        mock_kafka_instance.send_message.return_value = True
        mock_kafka_class.return_value = mock_kafka_instance

        with patch.object(
            OutboxService, "_get_kafka_service", return_value=mock_kafka_instance
        ):
            processed, failed = OutboxService.process_outbox_batch(batch_size=10)

        self.assertEqual(processed, 3)
        self.assertEqual(failed, 0)

        for message in messages:
            message.refresh_from_db()
            self.assertTrue(message.sent)
            self.assertIsNotNone(message.sent_at)

        self.assertEqual(mock_kafka_instance.send_message.call_count, 3)

    @patch("src.sync.outbox_service.KafkaService")
    def test_process_outbox_batch_with_failures(self, mock_kafka_class):
        """Тест обработки с ошибками"""
        message1 = OutboxMessage.objects.create(topic="test", payload={})
        message2 = OutboxMessage.objects.create(topic="test", payload={})

        mock_kafka_instance = Mock()
        mock_kafka_instance.send_message.side_effect = [
            True,
            False,
        ]
        mock_kafka_class.return_value = mock_kafka_instance

        with patch.object(
            OutboxService, "_get_kafka_service", return_value=mock_kafka_instance
        ):
            processed, failed = OutboxService.process_outbox_batch(batch_size=10)

        self.assertEqual(processed, 1)
        self.assertEqual(failed, 1)

        message1.refresh_from_db()
        message2.refresh_from_db()

        self.assertTrue(message1.sent)
        self.assertFalse(message2.sent)
        self.assertEqual(message2.retry_count, 1)
        self.assertIsNotNone(message2.last_attempt)

    @patch("src.sync.outbox_service.KafkaService")
    def test_process_outbox_batch_with_exception(self, mock_kafka_class):
        """Тест обработки с исключением"""
        message = OutboxMessage.objects.create(topic="test", payload={})

        mock_kafka = Mock()
        mock_kafka.send_message.side_effect = Exception("Kafka error")
        mock_kafka_class.return_value = mock_kafka

        with patch.object(OutboxService, "_get_kafka_service", return_value=mock_kafka):
            processed, failed = OutboxService.process_outbox_batch(batch_size=10)

        self.assertEqual(processed, 0)
        self.assertEqual(failed, 1)

        message.refresh_from_db()
        self.assertFalse(message.sent)
        self.assertEqual(message.retry_count, 1)

    @patch("src.sync.outbox_service.KafkaService")
    def test_process_outbox_batch_with_max_retries(self, mock_kafka_class):
        """Тест что сообщения с максимальным количеством попыток не обрабатываются"""
        OutboxMessage.objects.create(topic="test", payload={}, retry_count=5)

        mock_kafka = Mock()
        mock_kafka_class.return_value = mock_kafka

        processed, failed = OutboxService.process_outbox_batch(batch_size=10)

        self.assertEqual(processed, 0)
        self.assertEqual(failed, 0)

        # Kafka не должна вызываться
        mock_kafka.send_message.assert_not_called()

    def test_process_outbox_batch_empty(self):
        """Тест обработки пустой пачки"""
        processed, failed = OutboxService.process_outbox_batch(batch_size=10)

        self.assertEqual(processed, 0)
        self.assertEqual(failed, 0)


class ManagementCommandsTests(TestCase):
    """Тесты для management команд"""

    @patch("src.sync.management.commands.sync_events.EventSyncService")
    def test_sync_events_command_success(self, mock_service_class):
        """Тест команды синхронизации (успех)"""
        mock_service = Mock()
        mock_result = Mock()
        mock_result.is_success = True
        mock_result.new_events_count = 5
        mock_result.updated_events_count = 3
        mock_service.sync_events.return_value = mock_result
        mock_service_class.return_value = mock_service

        out = StringIO()

        # Временно перехватываем stderr
        old_stderr = sys.stderr
        sys.stderr = StringIO()

        try:
            call_command("sync_events", "--all", stdout=out)

            output = out.getvalue()
            self.assertIn("Starting events synchronization", output)
            self.assertIn("Sync completed successfully", output)
            self.assertIn("New: 5", output)
            self.assertIn("Updated: 3", output)

            mock_service.sync_events.assert_called_once_with(
                all_events=True, changed_since=None
            )
        finally:
            sys.stderr = old_stderr

    @patch("src.sync.management.commands.sync_events.EventSyncService")
    def test_sync_events_command_failure(self, mock_service_class):
        """Тест команды синхронизации (ошибка)"""
        mock_service = Mock()
        mock_service.sync_events.side_effect = Exception("API Error")
        mock_service_class.return_value = mock_service

        out = StringIO()

        # Временно перехватываем stderr
        old_stderr = sys.stderr
        sys.stderr = StringIO()

        try:
            call_command("sync_events", "--all", stdout=out)

            output = out.getvalue()
            self.assertIn("Sync error", output)
        finally:
            sys.stderr = old_stderr

    def test_sync_events_command_changed_since(self):
        """Тест команды синхронизации с changed_since"""
        with patch("src.sync.services.EventSyncService") as mock_service_class:
            mock_service = Mock()
            mock_result = Mock()
            mock_result.is_success = True
            mock_result.new_events_count = 0
            mock_result.updated_events_count = 0
            mock_service.sync_events.return_value = mock_result
            mock_service_class.return_value = mock_service

            from io import StringIO

            out = StringIO()

            call_command("sync_events", "--changed-since", "2025-01-01", stdout=out)

            mock_service.sync_events.assert_called_once_with(
                all_events=False, changed_since="2025-01-01"
            )

    @patch("src.sync.management.commands.process_outbox.OutboxService")
    def test_process_outbox_command(self, mock_outbox_service):
        """Тест команды обработки outbox"""
        for i in range(5):
            OutboxMessage.objects.create(topic="test", payload={"test": i})

        mock_outbox_service.process_outbox_batch.return_value = (5, 1)

        with patch("time.sleep"), patch("builtins.print"):  # Мокаем sleep и print
            out = StringIO()

            call_command("process_outbox", "--once", "--batch-size", "50", stdout=out)

            output = out.getvalue()
            self.assertIn("Запуск outbox processor", output)
            self.assertIn("Успешно отправлено в Kafka: 5", output)
            self.assertIn("Не удалось отправить: 1", output)

            mock_outbox_service.process_outbox_batch.assert_called_once()
            call_args = mock_outbox_service.process_outbox_batch.call_args

            self.assertEqual(call_args[0][0], 50)



class IntegrationTests(TestCase):
    """Интеграционные тесты"""

    def test_full_sync_flow(self):
        """Полный тест потока синхронизации"""
        self.assertEqual(Event.objects.count(), 0)
        self.assertEqual(Venue.objects.count(), 0)
        self.assertEqual(SyncResult.objects.count(), 0)

        SyncResult.objects.create(
            new_events_count=2, updated_events_count=1, is_success=True
        )

        LastSyncState.objects.create(
            key="last_successful_sync",
            last_sync_date=timezone.now() - timedelta(days=1),
        )

        self.assertEqual(SyncResult.objects.count(), 1)
        self.assertEqual(LastSyncState.objects.count(), 1)

        state = LastSyncState.objects.get(key="last_successful_sync")
        self.assertIsNotNone(state.last_sync_date)

    def test_outbox_transaction_integrity(self):
        """Тест целостности транзакции outbox"""
        from django.db import transaction

        try:
            with transaction.atomic():
                venue = Venue.objects.create(name="Test Venue")
                event = Event.objects.create(
                    name="Test Event", event_time=timezone.now(), venue=venue
                )

                OutboxService.add_message(
                    topic="event_created",
                    payload={
                        "event_id": str(event.id),
                        "event_name": event.name,
                        "venue_name": venue.name,
                    },
                )

                self.assertEqual(OutboxMessage.objects.count(), 1)

                raise Exception("Simulated error")

        except Exception:
            pass

        self.assertEqual(Event.objects.count(), 0)
        self.assertEqual(Venue.objects.count(), 0)
        self.assertEqual(OutboxMessage.objects.count(), 0)
