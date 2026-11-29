import json

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.settings.models import Settings


class AccountSettingsTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.user = users.create_user("settings-first", email="first@example.test")
        cls.other = users.create_user("settings-second", email="second@example.test")
        cls.url = reverse("account-settings")

    def test_authentication_required(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.assertEqual(
            self.client.patch(self.url, {}, format="json").status_code, 401
        )

    def test_read_without_write_and_account_owned_update(self):
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get(self.url).data, {})
        self.assertFalse(Settings.objects.exists())
        for _ in range(2):
            response = self.client.patch(self.url, {}, format="json")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data, {})
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(self.url).data, {})
        self.assertEqual(
            list(Settings.objects.values_list("user_id", flat=True)), [self.user.pk]
        )

    def test_unsupported_fields_and_nonobjects_are_rejected(self):
        self.client.force_authenticate(self.user)
        for payload in (
            {"user": self.other.pk},
            {"invented": True},
            [],
            "invalid",
            None,
        ):
            with self.subTest(payload=payload):
                response = self.client.generic(
                    "PATCH",
                    self.url,
                    json.dumps(payload),
                    content_type="application/json",
                )
                self.assertEqual(response.status_code, 400)
        self.assertFalse(Settings.objects.exists())
