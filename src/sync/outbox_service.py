import logging

from django.db import transaction
from django.utils import timezone

from .kafka_service import KafkaService
from .models import OutboxMessage

logger = logging.getLogger(__name__)


class OutboxService:
    _kafka_service = None

    @classmethod
    def _get_kafka_service(cls):
        """Ленивая инициализация Kafka service"""
        if cls._kafka_service is None:
            cls._kafka_service = KafkaService()
        return cls._kafka_service

    @staticmethod
    @transaction.atomic
    def add_message(topic, payload, message_id=None):
        """Добавление сообщения в outbox в рамках транзакции"""
        if message_id is None:
            import uuid

            message_id = uuid.uuid4()

        message = OutboxMessage.objects.create(
            id=message_id, topic=topic, payload=payload
        )
        logger.debug(f"Message added to outbox: {message.id} for topic {topic}")
        return message

    @staticmethod
    def process_outbox_batch(batch_size=100, topic_filter=None):
        """Обработка пачки неотправленных сообщений из outbox"""
        kafka_service = OutboxService._get_kafka_service()

        # Базовый запрос
        query = OutboxMessage.objects.filter(
            sent=False,
            retry_count__lt=5,
        )

        if topic_filter:
            query = query.filter(topic=topic_filter)

        messages = query.select_for_update(skip_locked=True).order_by("created_at")[
            :batch_size
        ]

        if not messages:
            return 0, 0

        processed_count = 0
        failed_count = 0

        for message in messages:
            try:
                kafka_key = f"{message.topic}_{message.id}"
                kafka_success = kafka_service.send_message(
                    topic=message.topic, payload=message.payload, key=kafka_key
                )

                if kafka_success:
                    message.sent = True
                    message.sent_at = timezone.now()
                    message.save()

                    processed_count += 1
                    logger.info(
                        f"Message {message.id} sent to Kafka topic '{message.topic}'"
                    )
                else:
                    message.retry_count += 1
                    message.last_attempt = timezone.now()
                    message.save()
                    failed_count += 1
                    logger.warning(
                        f"Failed to send message {message.id} to Kafka, attempt {message.retry_count}"
                    )

            except Exception as e:
                logger.error(f"Error processing outbox message {message.id}: {e}")
                message.retry_count += 1
                message.last_attempt = timezone.now()
                message.save()
                failed_count += 1

        return processed_count, failed_count

    @staticmethod
    def create_kafka_consumer_for_topic(topic, group_id):
        """Создание consumer для чтения из Kafka"""
        kafka_service = OutboxService._get_kafka_service()
        return kafka_service.create_consumer(topic, group_id)
