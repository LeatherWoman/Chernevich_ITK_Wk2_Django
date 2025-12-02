import json

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient


class AuthenticationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.register_url = reverse("register")
        self.login_url = reverse("login")
        self.logout_url = reverse("logout")
        self.token_refresh_url = reverse("token_refresh")

        # Тестовые данные
        self.user_data = {"username": "testuser", "password": "testpass123"}

        # Создаем пользователя для тестов логина
        self.user = User.objects.create_user(
            username="existinguser", password="existingpass123"
        )

    def test_user_registration_success(self):
        """Тест успешной регистрации пользователя"""
        response = self.client.post(
            self.register_url,
            data=json.dumps(self.user_data),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("message", response.data)
        self.assertIn("access_token", response.data)
        self.assertIn("refresh_token", response.data)
        self.assertEqual(response.data["message"], "User created successfully")

        self.assertTrue(User.objects.filter(username="testuser").exists())

    def test_user_registration_duplicate_username(self):
        """Тест регистрации с существующим username"""
        self.client.post(
            self.register_url,
            data=json.dumps(self.user_data),
            content_type="application/json",
        )

        response = self.client.post(
            self.register_url,
            data=json.dumps(self.user_data),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)
        self.assertEqual(response.data["error"], "Username already exists")

    def test_user_registration_weak_password(self):
        """Тест регистрации со слабым паролем"""
        weak_password_data = {
            "username": "weakuser",
            "password": "123",
        }

        response = self.client.post(
            self.register_url,
            data=json.dumps(weak_password_data),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)

    def test_user_login_success(self):
        """Тест успешного входа пользователя"""
        login_data = {"username": "existinguser", "password": "existingpass123"}

        response = self.client.post(
            self.login_url, data=json.dumps(login_data), content_type="application/json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access_token", response.data)
        self.assertIn("refresh_token", response.data)

    def test_user_login_invalid_credentials(self):
        """Тест входа с неверными учетными данными"""
        invalid_data = {"username": "existinguser", "password": "wrongpassword"}

        response = self.client.post(
            self.login_url,
            data=json.dumps(invalid_data),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn("error", response.data)
        self.assertEqual(response.data["error"], "Invalid username or password")

    def test_user_login_nonexistent_user(self):
        """Тест входа несуществующего пользователя"""
        nonexistent_data = {"username": "nonexistent", "password": "somepassword"}

        response = self.client.post(
            self.login_url,
            data=json.dumps(nonexistent_data),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn("error", response.data)

    def test_token_refresh_success(self):
        """Тест успешного обновления токена"""
        login_data = {"username": "existinguser", "password": "existingpass123"}

        login_response = self.client.post(
            self.login_url, data=json.dumps(login_data), content_type="application/json"
        )

        refresh_token = login_response.data["refresh_token"]

        refresh_data = {"refresh": refresh_token}

        response = self.client.post(
            self.token_refresh_url,
            data=json.dumps(refresh_data),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)

    def test_token_refresh_invalid_token(self):
        """Тест обновления с невалидным токеном"""
        invalid_refresh_data = {"refresh": "invalid_token"}

        response = self.client.post(
            self.token_refresh_url,
            data=json.dumps(invalid_refresh_data),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_success(self):
        """Тест успешного выхода из системы"""
        login_data = {"username": "existinguser", "password": "existingpass123"}

        login_response = self.client.post(
            self.login_url, data=json.dumps(login_data), content_type="application/json"
        )

        refresh_token = login_response.data["refresh_token"]

        logout_data = {"refresh": refresh_token}

        response = self.client.post(
            self.logout_url,
            data=json.dumps(logout_data),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("message", response.data)
        self.assertEqual(response.data["message"], "Successfully logged out")

    def test_logout_invalid_token(self):
        """Тест выхода с невалидным токеном"""
        logout_data = {"refresh": "invalid_token"}

        response = self.client.post(
            self.logout_url,
            data=json.dumps(logout_data),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)

    def test_logout_missing_token(self):
        """Тест выхода без токена"""
        logout_data = {}

        response = self.client.post(
            self.logout_url,
            data=json.dumps(logout_data),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)
        self.assertEqual(response.data["error"], "Refresh token is required")
