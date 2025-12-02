import logging
import uuid

import requests

from src.core.external_config import ExternalConfig

logger = logging.getLogger(__name__)


class NotificationService:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(ExternalConfig.get_notification_service_headers())

    def send_registration_confirmation(self, registration_data):
        """Отправка подтверждения регистрации через notification service"""
        try:
            notification_id = str(uuid.uuid4())

            payload = {
                "id": notification_id,
                "owner_id": ExternalConfig.NOTIFICATION_SERVICE_OWNER_ID,
                "email": registration_data["email"],
                "subject": f"Подтверждение регистрации: {registration_data['event_name']}",
                "message": self._build_confirmation_message(registration_data),
            }

            logger.info(f"Отправка уведомления для {registration_data['email']}")
            logger.debug(f"Payload: {payload}")

            response = self.session.post(
                ExternalConfig.NOTIFICATION_SERVICE_URL, json=payload, timeout=10
            )

            if response.status_code == 200:
                logger.info(
                    f"Уведомление успешно отправлено на {registration_data['email']}"
                )
                return True
            else:
                logger.error(
                    f"Ошибка notification service: {response.status_code} - {response.text}"
                )
                return False

        except requests.exceptions.RequestException as e:
            logger.error(f"Ошибка отправки уведомления: {e}")
            return False
        except Exception as e:
            logger.error(f"Неожиданная ошибка: {e}")
            return False

    def _build_confirmation_message(self, registration_data):
        """Создание сообщения для email"""
        return f"""
Уважаемый(ая) {registration_data["full_name"]},

Вы успешно зарегистрировались на мероприятие: {registration_data["event_name"]}

Дата и время мероприятия: {registration_data["event_time"]}
Ваш код подтверждения: {registration_data["confirmation_code"]}

Сохраните этот код для дальнейшей идентификации.

С уважением,
Команда Events-Face
"""
