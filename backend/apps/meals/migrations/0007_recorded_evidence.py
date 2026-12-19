from django.db import migrations, models


def pin_originals(apps, schema_editor):
    db = schema_editor.connection.alias
    items = apps.get_model("meals", "MealItem").objects.using(db)
    observations = apps.get_model("foods", "FoodVersionEvidence").objects.using(db)
    originals = observations.filter(
        food_version_id=models.OuterRef("food_version_id"), is_original=True
    )
    items.update(recorded_evidence_id=models.Subquery(originals.values("pk")[:1]))


def restore_versions(apps, schema_editor):
    db = schema_editor.connection.alias
    items = apps.get_model("meals", "MealItem").objects.using(db)
    observations = apps.get_model("foods", "FoodVersionEvidence").objects.using(db)
    recorded = observations.filter(pk=models.OuterRef("recorded_evidence_id"))
    items.update(
        food_version_id=models.Subquery(recorded.values("food_version_id")[:1])
    )


class Migration(migrations.Migration):
    dependencies = [
        ("meals", "0006_meal_food_fields"),
        ("foods", "0011_structured_evidence"),
    ]
    operations = [
        migrations.AddField(
            "mealitem",
            "recorded_evidence",
            models.ForeignKey(
                "foods.FoodVersionEvidence",
                on_delete=models.PROTECT,
                null=True,
                related_name="meal_items",
                editable=False,
            ),
        ),
        migrations.AlterField(
            "mealitem",
            "food_version",
            models.ForeignKey(
                "foods.FoodItemVersion",
                on_delete=models.PROTECT,
                related_name="meal_items",
                null=True,
            ),
        ),
        migrations.RunPython(pin_originals, restore_versions),
        migrations.RemoveField("mealitem", "food_version"),
        migrations.AlterField(
            "mealitem",
            "recorded_evidence",
            models.ForeignKey(
                "foods.FoodVersionEvidence",
                on_delete=models.PROTECT,
                related_name="meal_items",
                editable=False,
            ),
        ),
    ]
