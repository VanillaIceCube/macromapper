from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from ..models import Feedback, ReviewedHandoff


class PrivateFeedbackAdminTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="author", email="author@example.com"
        )
        self.item = Feedback.objects.create(
            user=self.user,
            submission_id=uuid4(),
            kind="bug",
            description="Private account information",
            page="home",
        )

    @override_settings(FEEDBACK_REPOSITORY="example/demo")
    def test_only_explicitly_approved_text_is_available_for_handoff(self):
        item = self.item
        form = {
            "feedback": item.pk,
            "summary": "Save confirmation",
            "area": "Navigation",
            "impact": "Confirmation disappears before it can be read.",
        }
        add = reverse("admin:feedback_reviewedhandoff_add")
        staff = get_user_model().objects.create_user(
            username="staff", email="staff@example.com", is_staff=True
        )
        self.client.force_login(staff)
        self.assertEqual(
            self.client.post(add, {**form, "approve": "on"}).status_code, 403
        )
        reviewer = get_user_model().objects.create_superuser(
            username="reviewer", email="staff2@example.com"
        )
        self.client.force_login(reviewer)
        self.assertContains(self.client.get(add), "example/demo")
        self.assertEqual(self.client.post(add, form).status_code, 200)
        with self.settings(FEEDBACK_REPOSITORY=""):
            self.assertEqual(
                self.client.post(add, {**form, "approve": "on"}).status_code, 200
            )
        self.assertFalse(ReviewedHandoff.objects.exists())
        self.assertEqual(
            self.client.post(add, {**form, "approve": "on"}).status_code, 302
        )
        packet = ReviewedHandoff.objects.get()
        self.assertEqual(
            (packet.approved_by, packet.repository), (reviewer, "example/demo")
        )
        self.assertIn(str(packet.reference), packet.approved_text)
        self.assertIn(form["impact"], packet.approved_text)
        self.assertNotIn(item.description, packet.approved_text)
        detail = reverse("admin:feedback_reviewedhandoff_change", args=[packet.pk])
        self.assertContains(self.client.get(detail), str(packet.reference))
        self.assertEqual(
            self.client.post(detail, {"summary": "Edited after approval"}).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(add, {**form, "approve": "on"}).status_code, 200
        )
        self.assertEqual(ReviewedHandoff.objects.count(), 1)

    def test_admin_can_filter_and_review_but_original_text_is_preserved(self):
        item = self.item
        original_text = item.description
        self.client.force_login(self.user)
        admin_url = reverse("admin:feedback_feedback_change", args=[item.pk])
        self.assertEqual(self.client.get(admin_url).status_code, 302)
        reviewer = get_user_model().objects.create_superuser(
            username="reviewer", email="staff@example.com"
        )
        self.client.force_login(reviewer)
        listing = self.client.get(
            reverse("admin:feedback_feedback_changelist"),
            {"kind__exact": "bug", "status__exact": "new"},
        )
        self.assertContains(listing, admin_url)
        response = self.client.post(
            admin_url, {"status": "reviewed", "description": "replacement"}
        )
        self.assertEqual(response.status_code, 302)
        item.refresh_from_db()
        self.assertEqual(item.status, "reviewed")
        self.assertEqual(item.description, original_text)
