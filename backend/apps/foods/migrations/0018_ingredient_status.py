"""Upgrade stored verification labels. Compact records derive the label at read time."""

from django.db import migrations


def rename(apps, schema_editor, previous, current):
    records = apps.get_model("foods", "FoodVersionEvidence").objects.using(
        schema_editor.connection.alias
    )
    rows = records.filter(nutrient_provenance__status=previous).values_list(
        "pk", "nutrient_provenance"
    )
    for pk, facts in rows.iterator():
        records.filter(pk=pk).update(nutrient_provenance={**facts, "status": current})


def forwards(apps, schema_editor):
    rename(
        apps,
        schema_editor,
        "source_backed_ai_components",
        "source_backed_ai_ingredients",
    )


def backwards(apps, schema_editor):
    rename(
        apps,
        schema_editor,
        "source_backed_ai_ingredients",
        "source_backed_ai_components",
    )


class Migration(migrations.Migration):
    dependencies = [("foods", "0017_align_model_fields")]
    operations = [migrations.RunPython(forwards, backwards)]
