from django.db import migrations, models


class Migration(migrations.Migration):
    # Meal ingredient snapshots use the original evidence columns in both directions.
    dependencies = [
        ("foods", "0015_nutrition_source_and_recipe"),
        ("meals", "0010_meal_ingredient"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="foodversionevidence",
            name="one_current_observation_per_version",
        ),
        migrations.RenameField("foodversionevidence", "is_current", "is_preferred"),
        migrations.AddConstraint(
            model_name="foodversionevidence",
            constraint=models.UniqueConstraint(
                fields=["food_version"],
                condition=models.Q(is_preferred=True),
                name="one_preferred_observation_per_version",
            ),
        ),
    ]
