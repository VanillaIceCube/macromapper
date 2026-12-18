from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("foods", "0015_nutrition_source_and_recipe")]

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
