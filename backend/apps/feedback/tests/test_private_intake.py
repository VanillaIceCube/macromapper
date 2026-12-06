from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from ..models import Feedback, ReviewedHandoff


@override_settings(FEEDBACK_ENABLED=True, FEEDBACK_APP_VERSION="test-build")
class FeedbackTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = get_user_model().objects.create_user(
            username="author", email="author@example.com"
        )
        self.client.force_authenticate(self.user)
        self.url = reverse("feedback-intake")
        self.payload = {
            "submission_id": str(uuid4()),
            "kind": "bug",
            "description": "  The save confirmation disappears too quickly.  ",
            "page": "home",
        }

    def submit(self, **changes):
        return self.client.post(self.url, {**self.payload, **changes}, format="json")

    def test_only_entered_text_and_allowlisted_context_are_saved(self):
        response = self.submit(
            user=500, status="resolved", app_version="forged", route="/private?q=token"
        )
        self.assertEqual(response.status_code, 201)
        item = Feedback.objects.get()
        self.assertEqual(item.user, self.user)
        self.assertEqual(item.status, "new")
        self.assertEqual(item.description, self.payload["description"].strip())
        self.assertEqual(
            (item.kind, item.page, item.app_version), ("bug", "home", "test-build")
        )
        self.assertIsNotNone(item.created_at)
        self.assertFalse(response.content)

    @override_settings(FEEDBACK_REPOSITORY="example/demo")
    def test_only_explicitly_approved_text_is_available_for_handoff(self):
        self.submit(description="Private account and meal information")
        item = Feedback.objects.get()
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

    def test_retries_are_idempotent_per_user(self):
        self.assertEqual(self.submit().status_code, 201)
        self.assertEqual(self.submit().status_code, 200)
        self.assertEqual(self.submit(description="Different draft").status_code, 409)
        other = get_user_model().objects.create_user(
            username="other", email="other@example.com"
        )
        self.client.force_authenticate(other)
        self.assertEqual(self.submit(description="Different draft").status_code, 201)
        self.assertEqual(Feedback.objects.count(), 2)

    def test_only_authenticated_create_is_exposed(self):
        self.assertEqual(self.submit().status_code, 201)
        item = Feedback.objects.get()
        other = get_user_model().objects.create_user(
            username="other", email="other@example.com"
        )
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(self.client.get(f"{self.url}{item.pk}/").status_code, 404)
        self.assertEqual(
            self.client.patch(self.url, {"status": "resolved"}).status_code, 405
        )
        self.client.force_authenticate(None)
        self.assertEqual(self.submit().status_code, 401)

    def test_invalid_user_input_never_creates_a_record(self):
        for changes in (
            {"description": "  "},
            {"description": "x" * 2001},
            {"kind": "unknown"},
            {"page": "/board/123?token=private"},
            {"submission_id": "invalid"},
        ):
            with self.subTest(changes=list(changes)):
                self.assertEqual(self.submit(**changes).status_code, 400)
        self.assertFalse(Feedback.objects.exists())

    def test_rate_limit(self):
        for _ in range(10):
            self.assertEqual(self.submit(submission_id=str(uuid4())).status_code, 201)
        self.assertEqual(self.submit(submission_id=str(uuid4())).status_code, 429)
        self.assertEqual(Feedback.objects.count(), 10)

    @override_settings(FEEDBACK_ENABLED=False)
    def test_disabled_intake(self):
        self.assertEqual(self.submit().status_code, 404)
        malformed = self.client.post(self.url, "{", content_type="application/json")
        self.assertEqual(malformed.status_code, 404)
        self.assertFalse(Feedback.objects.exists())

    def test_admin_can_filter_and_review_but_original_text_is_preserved(self):
        self.submit()
        item = Feedback.objects.get()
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
        self.assertEqual(item.description, self.payload["description"].strip())
