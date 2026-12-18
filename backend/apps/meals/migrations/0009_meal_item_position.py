"""Read names from the food and serving descriptions from the recorded version."""

from django.db import migrations, models


def restore_display_fields(apps, schema_editor):
    # Reverse migration reconstructs the current catalog identity and pinned serving.
    db = schema_editor.connection.alias
    items = apps.get_model("meals", "MealItem").objects.using(db)
    evidence = apps.get_model("foods", "FoodVersionEvidence").objects.using(db)
    recorded = evidence.filter(pk=models.OuterRef("recorded_evidence_id"))

    def version_field(field):
        return models.Subquery(recorded.values(f"food_version__{field}")[:1])

    items.update(
        food_name=version_field("food_item__name"),
        producer=version_field("food_item__producer"),
        serving_quantity=version_field("serving_quantity"),
        serving_unit=version_field("serving_unit"),
        serving_label=version_field("serving_label"),
    )


class Migration(migrations.Migration):
    dependencies = [("meals", "0008_meal_item_adjustment")]

    operations = [
        migrations.RemoveConstraint("mealitem", "unique_meal_item_order"),
        migrations.RenameField("mealitem", "order", "position"),
        migrations.AlterModelOptions(
            "mealitem",
            options={
                "ordering": ["position", "id"],
                "verbose_name": "meal item",
                "verbose_name_plural": "meal items",
            },
        ),
        migrations.AddConstraint(
            "mealitem",
            models.UniqueConstraint(
                fields=["meal_entry", "position"], name="unique_meal_item_position"
            ),
        ),
        # On reversal, restore required columns as nullable until the backfill.
        # The two optional text fields already accept an empty string.
        migrations.AlterField(
            "mealitem", "food_name", models.CharField(max_length=200, null=True)
        ),
        migrations.AlterField(
            "mealitem", "serving_unit", models.CharField(max_length=16, null=True)
        ),
        migrations.AlterField(
            "mealitem",
            "serving_quantity",
            models.DecimalField(max_digits=10, decimal_places=3, null=True),
        ),
        migrations.RunPython(migrations.RunPython.noop, restore_display_fields),
        migrations.RemoveField("mealitem", "food_name"),
        migrations.RemoveField("mealitem", "producer"),
        migrations.RemoveField("mealitem", "serving_quantity"),
        migrations.RemoveField("mealitem", "serving_unit"),
        migrations.RemoveField("mealitem", "serving_label"),
    ]
