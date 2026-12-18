"""Preserve observation IDs and signatures while removing redundant display data."""

from django.db import migrations, models

LEGACY = {
    "status": "legacy_unverified",
    "research_status": "not_recorded",
    "nutrients": {},
}


def transform(apps, schema_editor, convert):
    observations = apps.get_model("foods", "FoodVersionEvidence").objects.using(
        schema_editor.connection.alias
    )
    for row in observations.only("nutrient_provenance", "confidence_score").iterator():
        facts = convert(row.nutrient_provenance, row.confidence_score)
        if facts != row.nutrient_provenance:
            observations.filter(pk=row.pk).update(nutrient_provenance=facts)


def compact(apps, schema_editor):
    from apps.foods.evidence import nutrient_provenance

    def convert(facts, confidence):
        if not facts:
            return LEGACY
        if "nutrients" not in facts and "status" not in facts:
            return {**LEGACY, **facts}
        if facts.get("status") == "source_backed_ai_components":
            facts = {**facts, "status": "source_backed_ai_ingredients"}
        return nutrient_provenance(facts, confidence)

    transform(apps, schema_editor, convert)


def expand(apps, schema_editor):
    from apps.foods.evidence import expand_nutrient_provenance

    def convert(facts, confidence):
        if facts == LEGACY:
            return {}
        result = expand_nutrient_provenance(facts, confidence)
        if result.get("status") == "source_backed_ai_ingredients":
            return {**result, "status": "source_backed_ai_components"}
        return result

    transform(apps, schema_editor, convert)


class Migration(migrations.Migration):
    dependencies = [("foods", "0013_food_ingredient")]

    operations = [
        migrations.RenameField(
            "foodversionevidence", "provenance", "holistic_provenance"
        ),
        migrations.RenameField(
            "foodversionevidence", "nutrition_evidence", "nutrient_provenance"
        ),
        migrations.RunPython(compact, expand),
        migrations.AlterField(
            "foodversionevidence", "nutrient_provenance", models.JSONField()
        ),
        migrations.AddConstraint(
            "foodversionevidence",
            models.CheckConstraint(
                condition=models.Q(nutrient_provenance__has_key="nutrients")
                | models.Q(nutrient_provenance__has_key="status"),
                name="food_nutrient_provenance_required",
            ),
        ),
    ]
