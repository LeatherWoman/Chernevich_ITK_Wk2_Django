import json

from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient


class AuthenticationIntegrationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.register_url = reverse("register")
        self.login_url = reverse("login")
        self.events_url = reverse("events-list")

    def test_full_authentication_flow(self):
        """Полный тест потока аутентификации"""
        register_data = {
            "username": "integrationuser",
            "password": "integrationpass123",
        }

        register_response = self.client.post(
            self.register_url,
            data=json.dumps(register_data),
            content_type="application/json",
        )

        self.assertEqual(register_response.status_code, status.HTTP_201_CREATED)
        access_token = register_response.data["access_token"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        events_response = self.client.get(self.events_url)
        self.assertEqual(events_response.status_code, status.HTTP_200_OK)

        login_response = self.client.post(
            self.login_url,
            data=json.dumps(register_data),
            content_type="application/json",
        )

        self.assertEqual(login_response.status_code, status.HTTP_200_OK)
        self.assertIn("access_token", login_response.data)
