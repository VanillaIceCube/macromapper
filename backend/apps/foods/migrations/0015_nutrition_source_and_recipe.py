"""Rename source and recipe fields in place, retaining every citation and link."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("foods", "0014_nutrient_provenance")]

    operations = [
        migrations.RemoveConstraint("foodingredient", "unique_ingredient_per_food"),
        migrations.RemoveConstraint(
            "foodingredient", "unique_ingredient_position_per_food"
        ),
        migrations.RemoveConstraint("foodingredient", "food_ingredient_not_self"),
        migrations.RenameField("foodingredient", "food", "recipe"),
        migrations.AddConstraint(
            "foodingredient",
            models.UniqueConstraint(
                fields=["recipe", "ingredient"], name="unique_ingredient_per_recipe"
            ),
        ),
        migrations.AddConstraint(
            "foodingredient",
            models.UniqueConstraint(
                fields=["recipe", "position"],
                name="unique_ingredient_position_per_recipe",
            ),
        ),
        migrations.AddConstraint(
            "foodingredient",
            models.CheckConstraint(
                condition=~models.Q(recipe=models.F("ingredient")),
                name="food_ingredient_not_self",
            ),
        ),
        migrations.RenameModel("SourceReference", "NutritionSource"),
        migrations.RemoveConstraint(
            "nutritionsource", "unique_source_url_per_observation"
        ),
        migrations.RenameField(
            "nutritionsource", "observation", "food_version_evidence"
        ),
        migrations.RenameField("nutritionsource", "provider", "publisher"),
        migrations.RenameField("nutritionsource", "evidence", "retrieved_facts"),
        migrations.AddConstraint(
            "nutritionsource",
            models.UniqueConstraint(
                fields=["food_version_evidence", "url"],
                name="unique_source_url_per_evidence",
            ),
        ),
    ]
