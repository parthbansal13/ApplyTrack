from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient
from .models import Application


class ApplicationOwnershipTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user1 = User.objects.create_user(username="user1", password="Testpass123!")
        self.user2 = User.objects.create_user(username="user2", password="Testpass123!")
        self.application = Application.objects.create(
            user=self.user1,
            company_name="Acme",
            job_role="Developer",
            application_date="2026-01-01",
        )

    def test_user_cannot_read_another_users_application(self):
        self.client.force_authenticate(user=self.user2)
        response = self.client.get(f"/api/applications/{self.application.id}/")
        self.assertEqual(response.status_code, 404)

    def test_list_only_returns_current_users_records(self):
        self.client.force_authenticate(user=self.user2)
        response = self.client.get("/api/applications/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])
