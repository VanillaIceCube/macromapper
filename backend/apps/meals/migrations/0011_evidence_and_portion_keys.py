from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("foods", "0016_preferred_evidence"),
        ("meals", "0010_meal_ingredient"),
    ]

    operations = [
        migrations.RenameField(
            "mealitem", "recorded_evidence", "food_version_evidence"
        ),
        migrations.RenameField("mealitem", "selected_portion_key", "portion_key"),
        migrations.RenameField("mealingredient", "selected_portion_key", "portion_key"),
    ]
