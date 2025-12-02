import json
import logging

import requests
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from src.core.external_config import ExternalConfig
from src.events.models import Event, Venue

from .models import LastSyncState, SyncResult

logger = logging.getLogger(__name__)


class EventSyncService:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(ExternalConfig.get_events_provider_headers())

    def sync_events(self, all_events=False, changed_since=None):
        """Синхронизация мероприятий с events-provider"""
        sync_result = SyncResult.objects.create()

        try:
            params = {}
            if not all_events and not changed_since:
                last_sync_state, _ = LastSyncState.objects.get_or_create(
                    key="last_successful_sync"
                )
                if last_sync_state.last_sync_date:
                    params["changed_at"] = (
                        last_sync_state.last_sync_date.date().isoformat()
                    )

            elif changed_since:
                if isinstance(changed_since, str):
                    date_obj = parse_date(changed_since)
                    if date_obj:
                        params["changed_at"] = date_obj.isoformat()
                else:
                    params["changed_at"] = changed_since.date().isoformat()

            logger.info(f"Синхронизация с events-provider, параметры: {params}")

            all_events_data = []
            next_url = ExternalConfig.EVENTS_PROVIDER_URL

            page_count = 0
            while next_url:
                page_count += 1
                logger.info(f"Получение страницы {page_count}: {next_url}")

                response = self.session.get(
                    next_url, params=params if page_count == 1 else None, timeout=30
                )
                response.raise_for_status()

                try:
                    page_data = response.json()
                except json.JSONDecodeError as e:
                    logger.error(f"Ошибка парсинга JSON: {e}")
                    raise

                if "results" in page_data and isinstance(page_data["results"], list):
                    events_on_page = page_data["results"]
                    all_events_data.extend(events_on_page)
                    logger.info(
                        f"Страница {page_count}: получено {len(events_on_page)} мероприятий"
                    )
                else:
                    logger.error(f"Неожиданный формат ответа: {page_data}")
                    break

                next_url = page_data.get("next")

            logger.info(
                f"Всего получено {len(all_events_data)} мероприятий с {page_count} страниц"
            )

            with transaction.atomic():
                new_count, updated_count = self._process_events(all_events_data)

                sync_result.new_events_count = new_count
                sync_result.updated_events_count = updated_count
                sync_result.is_success = True
                sync_result.finished_at = timezone.now()
                sync_result.save()

                LastSyncState.objects.update_or_create(
                    key="last_successful_sync",
                    defaults={"last_sync_date": timezone.now()},
                )

            logger.info(
                f"Синхронизация завершена: {new_count} новых, {updated_count} обновленных"
            )
            return sync_result

        except requests.exceptions.RequestException as e:
            error_msg = f"HTTP ошибка: {str(e)}"
            if hasattr(e, "response") and e.response is not None:
                error_msg += f" - Статус: {e.response.status_code}"
                try:
                    error_detail = e.response.json()
                    error_msg += f" - Детали: {error_detail}"
                except (ValueError, json.JSONDecodeError):
                    error_msg += f" - Ответ: {e.response.text[:200]}"
            sync_result.is_success = False
            sync_result.error_message = error_msg
            sync_result.finished_at = timezone.now()
            sync_result.save()
            logger.error(error_msg)
            raise
        except Exception as e:
            sync_result.is_success = False
            sync_result.error_message = str(e)
            sync_result.finished_at = timezone.now()
            sync_result.save()
            logger.error(f"Ошибка синхронизации: {e}", exc_info=True)
            raise

    def _process_events(self, events_data):
        """Обработка и сохранение мероприятий с маппингом полей"""
        new_count = 0
        updated_count = 0

        if not events_data:
            logger.info("Нет мероприятий для обработки")
            return new_count, updated_count

        logger.info(f"Обработка {len(events_data)} мероприятий")

        for event_data in events_data:
            try:
                processed_event = self._map_event_data(event_data)

                event_id = processed_event["id"]

                try:
                    event = Event.objects.get(id=event_id)
                    for field, value in processed_event.items():
                        if hasattr(event, field):
                            setattr(event, field, value)
                    event.save()
                    updated_count += 1
                    logger.debug(f"Обновлено мероприятие: {event_id}")

                except Event.DoesNotExist:
                    Event.objects.create(**processed_event)
                    new_count += 1
                    logger.debug(f"Создано новое мероприятие: {event_id}")

            except Exception as e:
                logger.error(f"Ошибка обработки мероприятия: {e}")
                logger.debug(f"Данные мероприятия: {event_data}")
                continue

        logger.info(f"Обработано: {new_count} новых, {updated_count} обновленных")
        return new_count, updated_count

    def _map_event_data(self, provider_event):
        """Маппинг данных от events-provider в нашу модель"""
        import uuid

        # Базовые поля
        mapped = {
            "id": uuid.UUID(provider_event["id"]),
            "name": provider_event.get("name", ""),
            "event_time": parse_datetime(provider_event["event_time"]),
            "changed_at": parse_datetime(provider_event["changed_at"]),
        }

        status = provider_event.get("status", "").lower()
        if status == "new" or status == "open":
            mapped["status"] = Event.EventStatus.OPEN
        elif status == "closed":
            mapped["status"] = Event.EventStatus.CLOSED
        else:
            mapped["status"] = Event.EventStatus.OPEN  # По умолчанию

        if provider_event.get("place"):
            place_data = provider_event["place"]
            venue_id = uuid.UUID(place_data["id"])
            venue_name = place_data.get("name", "Неизвестная площадка")

            venue, created = Venue.objects.get_or_create(
                id=venue_id, defaults={"name": venue_name}
            )

            if not created and venue.name != venue_name:
                venue.name = venue_name
                venue.save()

            mapped["venue"] = venue

        if "registration_deadline" in provider_event:
            mapped["registration_deadline"] = parse_datetime(
                provider_event["registration_deadline"]
            )

        if "number_of_visitors" in provider_event:
            mapped["number_of_visitors"] = provider_event["number_of_visitors"]

        return mapped
