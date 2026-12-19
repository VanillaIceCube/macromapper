"""Recipient and preview-selected boundaries apply to direct notification calls."""

from types import SimpleNamespace

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.exceptions import PermissionDenied

from .. import services
from ..admin import NotificationAdmin
from ..models import Notification


class NotificationDomainServiceTests(TestCase):
    def test_admin_and_api_share_read_time_and_clear_it_on_unread(self):
        user = get_user_model().objects.create_user(
            "reader", email="reader@example.test"
        )
        row = Notification.objects.create(recipient=user, title="Read time")
        editor = NotificationAdmin(Notification, admin.site)
        form = SimpleNamespace(changed_data=["is_read"])
        row.is_read = True
        editor.save_model(None, row, form, change=True)
        row.refresh_from_db()
        self.assertIsNotNone(row.read_at)
        updated = services.update_notification(user, row, {"is_read": True})
        self.assertEqual(updated.read_at, row.read_at)
        updated.is_read = False
        editor.save_model(None, updated, form, change=True)
        updated.refresh_from_db()
        self.assertIsNone(updated.read_at)

    def test_foreign_and_new_notifications_are_excluded_from_selected_bulk_action(self):
        actor = get_user_model().objects.create_user(
            "domain-recipient", email="recipient@example.test"
        )
        other = get_user_model().objects.create_user(
            "other-recipient", email="other@example.test"
        )
        selected = Notification.objects.create(recipient=actor, title="Selected")
        later = Notification.objects.create(recipient=actor, title="Later")
        foreign = Notification.objects.create(recipient=other, title="Foreign")
        self.assertEqual(services.mark_all_read(actor, [selected.pk, foreign.pk]), 1)
        selected.refresh_from_db()
        self.assertTrue(selected.is_read)
        self.assertIsNotNone(selected.read_at)
        with self.assertRaises(PermissionDenied):
            services.update_notification(actor, foreign, {"is_read": True})
        self.assertEqual(services.clear_all(actor, [selected.pk, foreign.pk]), 1)
        self.assertEqual(
            set(Notification.objects.values_list("pk", flat=True)),
            {later.pk, foreign.pk},
        )
