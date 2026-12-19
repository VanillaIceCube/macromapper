"""Rename the ingredient links in place, keeping their versions and quantities."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("foods", "0012_remove_retired_food_fields")]

    operations = [
        migrations.RenameModel("FoodComponent", "FoodIngredient"),
        migrations.RemoveConstraint(
            "foodingredient", "unique_component_per_parent_version"
        ),
        migrations.RemoveConstraint(
            "foodingredient", "unique_component_order_per_parent"
        ),
        migrations.RemoveConstraint(
            "foodingredient", "food_component_servings_positive"
        ),
        migrations.RemoveConstraint("foodingredient", "food_component_not_self"),
        migrations.RenameField("foodingredient", "parent_version", "food"),
        migrations.RenameField("foodingredient", "child_version", "ingredient"),
        migrations.RenameField("foodingredient", "order", "position"),
        migrations.AlterModelOptions(
            "foodingredient", options={"ordering": ["position", "id"]}
        ),
        migrations.AlterField(
            "foodingredient",
            "food",
            models.ForeignKey(
                "foods.fooditemversion",
                on_delete=models.CASCADE,
                related_name="ingredients",
            ),
        ),
        migrations.AlterField(
            "foodingredient",
            "ingredient",
            models.ForeignKey(
                "foods.fooditemversion",
                on_delete=models.PROTECT,
                related_name="used_as_ingredient",
            ),
        ),
        migrations.AddConstraint(
            "foodingredient",
            models.UniqueConstraint(
                fields=["food", "ingredient"], name="unique_ingredient_per_food"
            ),
        ),
        migrations.AddConstraint(
            "foodingredient",
            models.UniqueConstraint(
                fields=["food", "position"], name="unique_ingredient_position_per_food"
            ),
        ),
        migrations.AddConstraint(
            "foodingredient",
            models.CheckConstraint(
                condition=models.Q(servings__gt=0),
                name="food_ingredient_servings_positive",
            ),
        ),
        migrations.AddConstraint(
            "foodingredient",
            models.CheckConstraint(
                condition=~models.Q(food=models.F("ingredient")),
                name="food_ingredient_not_self",
            ),
        ),
    ]
