from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Event, Venue


class EventTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.events_url = reverse("events-list")

        self.user = User.objects.create_user(
            username="testuser", password="testpass123"
        )

        self.venue = Venue.objects.create(name="Test Venue")

        self.event1 = Event.objects.create(
            name="Open Event 1",
            event_time=timezone.now() + timedelta(days=1),
            status=Event.EventStatus.OPEN,
            venue=self.venue,
        )

        self.event2 = Event.objects.create(
            name="Open Event 2",
            event_time=timezone.now() + timedelta(days=2),
            status=Event.EventStatus.OPEN,
        )

        self.closed_event = Event.objects.create(
            name="Closed Event",
            event_time=timezone.now() + timedelta(days=3),
            status=Event.EventStatus.CLOSED,
        )

        refresh = RefreshToken.for_user(self.user)
        self.access_token = str(refresh.access_token)

    def test_get_events_unauthenticated(self):
        """Тест доступа к событиям без аутентификации"""
        response = self.client.get(self.events_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_get_events_authenticated(self):
        """Тест успешного получения списка событий"""
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access_token}")
        response = self.client.get(self.events_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("results", response.data)

        events = response.data["results"]
        self.assertEqual(len(events), 2)

        event_names = [event["name"] for event in events]
        self.assertIn("Open Event 1", event_names)
        self.assertIn("Open Event 2", event_names)
        self.assertNotIn("Closed Event", event_names)

    def test_get_events_with_venue_name(self):
        """Тест что возвращается название площадки"""
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access_token}")
        response = self.client.get(self.events_url)

        events = response.data["results"]
        event_with_venue = next(
            (e for e in events if e["name"] == "Open Event 1"), None
        )

        self.assertIsNotNone(event_with_venue)
        self.assertEqual(event_with_venue["venue_name"], "Test Venue")

    def test_get_events_pagination(self):
        """Тест пагинации событий"""
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access_token}")
        response = self.client.get(self.events_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("count", response.data)
        self.assertIn("next", response.data)
        self.assertIn("previous", response.data)
        self.assertIn("results", response.data)

        self.assertLessEqual(len(response.data["results"]), 10)

    def test_search_events_by_name(self):
        """Тест поиска событий по названию"""
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access_token}")
        response = self.client.get(f"{self.events_url}?search=Open Event 1")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        events = response.data["results"]

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["name"], "Open Event 1")

    def test_order_events_by_event_time(self):
        """Тест сортировки событий по дате"""
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access_token}")
        response = self.client.get(f"{self.events_url}?ordering=event_time")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        events = response.data["results"]

        # Проверяем что события отсортированы по возрастанию даты
        dates = [event["event_time"] for event in events]
        self.assertEqual(dates, sorted(dates))

    def test_order_events_by_event_time_desc(self):
        """Тест сортировки событий по дате в обратном порядке"""
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access_token}")
        response = self.client.get(f"{self.events_url}?ordering=-event_time")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        events = response.data["results"]

        dates = [event["event_time"] for event in events]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_n_plus_1_problem_solved(self):
        """Тест что проблема N+1 решена (select_related)"""
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access_token}")

        with self.assertNumQueries(3):
            response = self.client.get(self.events_url)
            self.assertEqual(response.status_code, status.HTTP_200_OK)


class VenueModelTests(TestCase):
    def test_venue_creation(self):
        """Тест создания площадки"""
        venue = Venue.objects.create(name="Concert Hall")
        self.assertEqual(venue.name, "Concert Hall")
        self.assertIsNotNone(venue.id)
        self.assertEqual(str(venue), "Concert Hall")


class EventModelTests(TestCase):
    def setUp(self):
        self.venue = Venue.objects.create(name="Test Venue")

    def test_event_creation_open_status(self):
        """Тест создания события со статусом OPEN"""
        event = Event.objects.create(
            name="Test Event",
            event_time=timezone.now() + timedelta(days=1),
            status=Event.EventStatus.OPEN,
            venue=self.venue,
        )

        self.assertEqual(event.name, "Test Event")
        self.assertEqual(event.status, Event.EventStatus.OPEN)
        self.assertEqual(event.venue, self.venue)
        self.assertIsNotNone(event.id)
        self.assertEqual(str(event), "Test Event")

    def test_event_creation_closed_status(self):
        """Тест создания события со статусом CLOSED"""
        event = Event.objects.create(
            name="Closed Event",
            event_time=timezone.now() + timedelta(days=1),
            status=Event.EventStatus.CLOSED,
        )

        self.assertEqual(event.status, Event.EventStatus.CLOSED)
        self.assertIsNone(event.venue)

    def test_event_creation_default_status(self):
        """Тест создания события со статусом по умолчанию"""
        event = Event.objects.create(
            name="Default Event", event_time=timezone.now() + timedelta(days=1)
        )

        self.assertEqual(event.status, Event.EventStatus.OPEN)
