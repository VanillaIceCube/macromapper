from django.db import migrations, models


def use_ai_method(apps, schema_editor):
    proposals = apps.get_model("estimates", "MealProposal").objects.using(
        schema_editor.connection.alias
    )
    proposals.filter(estimation_method="openai").update(estimation_method="ai")


def restore_generator(apps, schema_editor):
    proposals = apps.get_model("estimates", "MealProposal").objects.using(
        schema_editor.connection.alias
    )
    proposals.filter(estimation_method="ai").update(estimation_method="openai")


class Migration(migrations.Migration):
    dependencies = [("estimates", "0009_proposal_history")]

    operations = [
        migrations.RenameField("mealproposal", "generator", "estimation_method"),
        migrations.AlterField(
            "mealproposal",
            "estimation_method",
            models.CharField(
                max_length=16, choices=[("catalog", "Catalog"), ("ai", "AI")]
            ),
        ),
        migrations.RunPython(use_ai_method, restore_generator),
    ]
