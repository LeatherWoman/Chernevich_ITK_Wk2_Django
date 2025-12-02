import logging

from src.events.services import NotificationService
from src.sync.outbox_service import OutboxService

logger = logging.getLogger(__name__)


class EventRegistrationConsumer:
    """Consumer для обработки сообщений о регистрации из Kafka"""

    def __init__(self, group_id="events-face-registration-consumer"):
        self.topic = "event_registration"
        self.group_id = group_id
        self.consumer = OutboxService.create_kafka_consumer_for_topic(
            self.topic, self.group_id
        )
        self.notification_service = NotificationService()
        self.running = False

    def start(self):
        """Запуск consumer"""
        if not self.consumer:
            logger.error("Failed to start consumer: Kafka consumer not initialized")
            return

        self.running = True
        logger.info(f"Starting Kafka consumer for topic {self.topic}")

        try:
            for message in self.consumer:
                if not self.running:
                    break

                try:
                    self._process_message(message)
                except Exception as e:
                    logger.error(f"Error processing message: {e}")

        except KeyboardInterrupt:
            logger.info("Consumer stopped by user")
        except Exception as e:
            logger.error(f"Consumer error: {e}")
        finally:
            self.stop()

    def _process_message(self, message):
        """Обработка одного сообщения"""
        try:
            value = message.value
            payload = value.get("payload", {})

            logger.info(
                f"Processing registration message: "
                f"topic={message.topic}, "
                f"partition={message.partition}, "
                f"offset={message.offset}, "
                f"registration_id={payload.get('registration_id')}"
            )

            success = self.notification_service.send_registration_confirmation(payload)

            if success:
                logger.info(
                    f"Email sent for registration {payload.get('registration_id')}"
                )
            else:
                logger.error(
                    f"Failed to send email for registration {payload.get('registration_id')}"
                )

        except Exception as e:
            logger.error(f"Failed to process message: {e}")

    def stop(self):
        """Остановка consumer"""
        self.running = False
        if self.consumer:
            self.consumer.close()
            logger.info("Kafka consumer closed")
