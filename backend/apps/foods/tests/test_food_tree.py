"""Nested manual creation through the same REST endpoints used by the editor."""

from rest_framework.test import APITestCase

from apps.estimates.services import _catalog_food

from ..models import FoodItem, FoodItemVersion, FoodVersionEvidence
from .helpers import FoodApiFixtures


class FoodTreeTests(FoodApiFixtures, APITestCase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.owner)

    def recipe(self, name, child=None, servings="1", visibility="private"):
        data = self.private_food_payload(name=name, producer="", visibility=visibility)
        if child:
            data["definition"]["ingredients"] = [
                {"new_food": child, "position": 0, "servings": servings}
            ]
            data["definition"]["nutrients"] = {}
        return data

    def post_food(self, payload, expected=201):
        response = self.client.post("/api/food-items/", payload, format="json")
        self.assertEqual(response.status_code, expected, response.data)
        return response.data

    def test_logged_bowl_keeps_its_three_nested_levels_after_a_leaf_changes(self):
        blend = self.recipe("Seasoning blend")
        blend["definition"]["nutrients"] = {"calories": "10", "sodium": "50"}
        oil = self.recipe("Herb oil", blend, "0.5")
        rice = self.recipe("Rice", oil, "3")
        bowl = self.post_food(self.recipe("Bowl", rice, "2"))
        version = FoodItemVersion.objects.get(pk=bowl["current_version"]["id"])
        entry = self.client.post(
            "/api/meal-entries/drafts/",
            {
                "title": "Lunch",
                "entry_date": "2026-08-16",
                "meal_items": [_catalog_food(version, servings="2")],
            },
            format="json",
        )
        self.assertEqual(entry.status_code, 201, entry.data)
        (item,) = entry.data["meal_items"]
        self.assertEqual(item["name"], "Bowl")
        nutrients = {n["key"]: n["amount"] for n in item["nutrients"]}
        self.assertEqual(nutrients["calories"], "60.0000")
        self.assertEqual(nutrients["sodium"], "300.0000")
        (rice_row,) = item["ingredient_snapshot"]
        (oil_row,) = rice_row["ingredients"]
        (leaf,) = oil_row["ingredients"]
        self.assertEqual(
            [row["name"] for row in (rice_row, oil_row, leaf)],
            ["Rice", "Herb oil", "Seasoning blend"],
        )
        url = f"/api/food-items/{leaf['food_item_id']}/"
        blend["definition"]["nutrients"] = {"calories": "800"}
        changed = self.client.patch(
            url, {"definition": blend["definition"]}, format="json"
        )
        self.assertEqual(changed.status_code, 200, changed.data)
        self.assertNotEqual(
            changed.data["current_version"]["id"], leaf["food_version_id"]
        )
        diary_url = f"/api/meal-entries/{entry.data['id']}/"
        self.assertEqual(
            self.client.get(diary_url).data["meal_items"], entry.data["meal_items"]
        )
        self.client.force_authenticate(self.other_user)
        self.assertEqual(self.client.get(diary_url).status_code, 404)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_late_root_error_rolls_back_new_version_and_evidence_on_existing_food(self):
        oil = self.recipe("Herb oil", visibility="public")
        first = self.post_food(oil)
        before = [
            model.objects.count()
            for model in (FoodItem, FoodItemVersion, FoodVersionEvidence)
        ]
        oil["definition"]["nutrients"]["calories"] = "42"
        rice = self.recipe("Rice", oil, visibility="public")
        bowl = self.recipe("Bowl", rice, visibility="public")
        del bowl["visibility"]
        error = self.post_food(bowl, 400)
        self.assertIn("visibility", error)
        self.assertEqual(
            [
                model.objects.count()
                for model in (FoodItem, FoodItemVersion, FoodVersionEvidence)
            ],
            before,
        )
        self.assertEqual(
            FoodItem.objects.get(pk=first["id"]).current_version_id,
            first["current_version"]["id"],
        )

    def test_nested_catalog_reference_must_still_be_visible_and_current(self):
        for food, version_id in (
            (self.other_food, self.other_food.current_version_id),
            (self.public_food, self.private_food.current_version_id),
        ):
            with self.subTest(food=food.name):
                rice = self.recipe("Rice")
                rice["definition"]["ingredients"] = [
                    {
                        "food_item_id": food.pk,
                        "food_version_id": version_id,
                        "servings": "1",
                    }
                ]
                error = self.post_food(self.recipe("Bowl", rice), 400)
                self.assertNotIn(self.other_food.name, str(error))
                self.assertFalse(
                    FoodItem.objects.filter(name__in=["Rice", "Bowl"]).exists()
                )

    def test_missing_intent_on_a_grandchild_cannot_publish_any_food(self):
        leaf = self.recipe("Seasoning blend")
        del leaf["visibility"]
        oil = self.recipe("Herb oil", leaf, visibility="public")
        before = FoodItem.objects.count()
        error = self.post_food(self.recipe("Rice", oil, visibility="public"), 400)
        self.assertIn("visibility", error)
        self.assertEqual(FoodItem.objects.count(), before)

    def test_ten_levels_include_the_root_and_an_eleventh_is_rejected(self):
        tree = self.recipe("Leaf")
        for level in range(2, 11):
            tree = self.recipe(f"Level {level}", tree)
        before = FoodItem.objects.count()
        error = self.post_food(self.recipe("Too deep", tree), 400)
        self.assertIn("10 levels", str(error))
        self.assertEqual(FoodItem.objects.count(), before)
        self.post_food(tree)
        self.assertEqual(FoodItem.objects.count(), before + 10)
