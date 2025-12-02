import json
import logging
import os

from kafka import KafkaConsumer, KafkaProducer
from kafka.errors import KafkaError

logger = logging.getLogger(__name__)


class KafkaService:
    """Сервис для работы с Kafka"""

    def __init__(self):
        self.bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
        self.producer = None
        self._init_producer()

    def _init_producer(self):
        """Инициализация Kafka producer"""
        try:
            self.producer = KafkaProducer(
                bootstrap_servers=self.bootstrap_servers,
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
                acks="all",
                retries=3,
                max_in_flight_requests_per_connection=1,
                enable_idempotence=True,
            )
            logger.info(f"Kafka producer initialized for {self.bootstrap_servers}")
        except Exception as e:
            logger.error(f"Failed to initialize Kafka producer: {e}")
            self.producer = None

    def send_message(self, topic, payload, key=None):
        """Отправка сообщения в Kafka"""
        if not self.producer:
            logger.error("Kafka producer not initialized")
            return False

        try:
            message_with_metadata = {
                "payload": payload,
                "metadata": {
                    "topic": topic,
                    "timestamp": payload.get("timestamp")
                    if isinstance(payload, dict)
                    else None,
                },
            }

            future = self.producer.send(
                topic=topic,
                value=message_with_metadata,
                key=key.encode("utf-8") if key else None,
            )

            record_metadata = future.get(timeout=10)

            logger.info(
                f"Message sent to Kafka: "
                f"topic={record_metadata.topic}, "
                f"partition={record_metadata.partition}, "
                f"offset={record_metadata.offset}"
            )
            return True

        except KafkaError as e:
            logger.error(f"Kafka send error: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending to Kafka: {e}")
            return False

    def create_consumer(self, topic, group_id):
        """Создание Kafka consumer"""
        try:
            consumer = KafkaConsumer(
                topic,
                bootstrap_servers=self.bootstrap_servers,
                group_id=group_id,
                value_deserializer=lambda v: json.loads(v.decode("utf-8")),
                auto_offset_reset="earliest",
                enable_auto_commit=True,
                max_poll_records=100,
            )
            logger.info(f"Kafka consumer created for topic {topic}, group {group_id}")
            return consumer
        except Exception as e:
            logger.error(f"Failed to create Kafka consumer: {e}")
            return None

    def close(self):
        """Закрытие соединений"""
        if self.producer:
            self.producer.flush()
            self.producer.close()
            logger.info("Kafka producer closed")
