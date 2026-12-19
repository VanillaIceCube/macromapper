"""Food admin privacy, immutable versions and display fields."""

from decimal import Decimal

from django.contrib.admin.sites import AdminSite
from django.test import RequestFactory, TestCase

from ..admin import (
    FoodIngredientAdmin,
    FoodIngredientInline,
    FoodItemAdmin,
    FoodItemVersionAdmin,
    FoodVersionEvidenceAdmin,
    FoodVersionEvidenceInline,
    NutritionSourceAdmin,
    NutritionSourceInline,
)
from ..models import (
    FoodIngredient,
    FoodItem,
    FoodItemVersion,
    FoodVersionEvidence,
    NutritionSource,
)
from ..services import (
    create_food_item,
)
from .helpers import User, food_definition


class FoodAdminTests(TestCase):
    def setUp(self):
        self.site = AdminSite()
        self.request = RequestFactory().get("/admin/")

    def test_food_privacy_fields_cannot_change_after_creation_in_admin(self):
        food_admin = FoodItemAdmin(FoodItem, self.site)
        existing_food = FoodItem(
            name="Private food",
            origin="homemade",
            visibility=FoodItem.Visibility.PRIVATE,
            owner_id=1,
        )

        add_readonly_fields = food_admin.get_readonly_fields(self.request)
        change_readonly_fields = food_admin.get_readonly_fields(
            self.request,
            existing_food,
        )

        self.assertIn("current_version", add_readonly_fields)
        self.assertNotIn("visibility", add_readonly_fields)
        self.assertNotIn("owner", add_readonly_fields)
        self.assertIn("current_version", change_readonly_fields)
        self.assertIn("visibility", change_readonly_fields)
        self.assertIn("owner", change_readonly_fields)
        self.assertNotIn(
            "current_version", food_admin.get_autocomplete_fields(self.request)
        )

    def test_version_and_related_records_are_immutable_in_admin(self):
        admin_classes = (
            (FoodItemVersionAdmin, FoodItemVersion),
            (FoodVersionEvidenceAdmin, FoodVersionEvidence),
            (FoodIngredientAdmin, FoodIngredient),
            (NutritionSourceAdmin, NutritionSource),
        )

        for admin_class, model in admin_classes:
            with self.subTest(model=model.__name__):
                model_admin = admin_class(model, self.site)
                self.assertFalse(model_admin.has_add_permission(self.request))
                self.assertFalse(model_admin.has_change_permission(self.request))
                self.assertFalse(model_admin.has_delete_permission(self.request))

    def test_version_related_inlines_are_immutable_in_admin(self):
        inline_classes = (
            (NutritionSourceInline, FoodVersionEvidence),
            (FoodVersionEvidenceInline, FoodItemVersion),
            (FoodIngredientInline, FoodItemVersion),
        )

        for inline_class, parent in inline_classes:
            with self.subTest(inline=inline_class.__name__):
                inline = inline_class(parent, self.site)
                self.assertFalse(inline.has_add_permission(self.request))
                self.assertFalse(inline.has_change_permission(self.request))
                self.assertFalse(inline.has_delete_permission(self.request))

    def test_food_lists_show_current_nutrition_and_related_counts(self):
        owner = User.objects.create_user(
            username="catalog-owner",
            email="catalog@example.com",
            password="owner-password",
        )
        food = create_food_item(
            name="Chocolate Shake",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="In-N-Out",
            owner=owner,
            definition={
                **food_definition(calories="610", confidence=None),
                "serving_quantity": Decimal("15"),
                "serving_unit": FoodItemVersion.ServingUnit.FLUID_OUNCE,
                "serving_label": "15 fl oz shake",
            },
            created_by=owner,
        )
        food_admin = FoodItemAdmin(FoodItem, self.site)

        listed_food = food_admin.get_queryset(self.request).get(pk=food.pk)
        summary = str(food_admin.current_version_summary(listed_food))

        self.assertIn("15 fl oz shake", summary)
        self.assertIn("610 kcal", summary)
        self.assertIn(
            f"/admin/foods/fooditemversion/{food.current_version_id}/change/",
            summary,
        )
        self.assertEqual(food_admin.version_count(listed_food), 1)
        self.assertEqual(food_admin.meal_log_count(listed_food), 0)

    def test_admin_can_follow_version_to_read_only_evidence_and_sources(self):
        admin_user = User.objects.create_superuser(
            username="reader", email="reader@example.test", password="example"
        )
        self.client.force_login(admin_user)
        food = create_food_item(
            name="Toast",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=admin_user,
            definition={
                **food_definition(calories="85", confidence=None),
                "sources": [
                    {
                        "url": "https://example.com/toast",
                        "title": "Toast label",
                        "retrieved_facts": {
                            "retrieved": True,
                            "nutrients": {"calories": "85"},
                        },
                    }
                ],
            },
            created_by=admin_user,
        )
        version = food.current_version
        evidence_record = version.preferred_evidence
        url = f"/admin/foods/foodversionevidence/{evidence_record.pk}/change/"
        detail = self.client.get(f"/admin/foods/fooditemversion/{version.pk}/change/")
        self.assertContains(detail, url)
        self.assertNotContains(detail, 'name="_save"')
        evidence = self.client.get(url)
        self.assertContains(evidence, "Toast label")
        self.assertNotContains(evidence, 'name="_save"')
        source = evidence_record.sources.get()
        citation = self.client.get(f"/admin/foods/nutritionsource/{source.pk}/change/")
        self.assertContains(citation, url)
        self.assertContains(citation, source.url)
        self.assertNotContains(citation, 'name="_save"')

    def test_food_add_page_renders_grouped_fields(self):
        admin_user = User.objects.create_superuser(
            username="catalog-admin",
            email="catalog-admin@example.com",
            password="admin-password",
        )
        self.client.force_login(admin_user)

        response = self.client.get("/admin/foods/fooditem/add/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Food identity")
        self.assertContains(response, "Ownership and visibility")
        self.assertContains(response, "Available after the food is created.")
