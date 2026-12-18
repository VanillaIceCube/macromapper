import hashlib
import json

from django.db import migrations, models

FIELDS = ("estimation_provider", "estimation_model", "estimation_response_id")


def mark_original_estimates(apps, schema_editor):
    db = schema_editor.connection.alias
    versions = apps.get_model("foods", "FoodItemVersion").objects.using(db)
    observations = apps.get_model("foods", "FoodVersionEvidence").objects.using(db)
    for version in versions.order_by("pk").iterator():
        original = {field: getattr(version, field) for field in FIELDS}
        if not any(original.values()):
            continue
        # Keep the exact original response, even if later observations rank higher.
        candidates = observations.filter(food_version_id=version.pk).order_by("pk")
        match = next(
            (
                row
                for row in candidates
                if all(
                    row.metadata.get(k, "") == value for k, value in original.items()
                )
            ),
            None,
        )
        if match:
            observations.filter(pk=match.pk).update(is_original=True)
        else:
            encoded = json.dumps(
                original, sort_keys=True, separators=(",", ":")
            ).encode()
            observations.create(
                food_version_id=version.pk,
                metadata=original,
                fingerprint=hashlib.sha256(encoded).hexdigest(),
                is_original=True,
            )


def restore_estimates(apps, schema_editor):
    db = schema_editor.connection.alias
    versions = apps.get_model("foods", "FoodItemVersion").objects.using(db)
    observations = apps.get_model("foods", "FoodVersionEvidence").objects.using(db)
    for row in observations.filter(is_original=True).iterator():
        versions.filter(pk=row.food_version_id).update(
            **{field: row.metadata.get(field, "") for field in FIELDS}
        )


class Migration(migrations.Migration):
    dependencies = [("foods", "0008_food_constraints")]
    operations = [
        migrations.AddField(
            "foodversionevidence",
            "is_original",
            models.BooleanField(default=False, editable=False),
        ),
        migrations.AddConstraint(
            "foodversionevidence",
            models.UniqueConstraint(
                fields=["food_version"],
                condition=models.Q(is_original=True),
                name="one_original_observation_per_version",
            ),
        ),
        migrations.RunPython(mark_original_estimates, restore_estimates),
        migrations.RemoveField("fooditemversion", "estimation_provider"),
        migrations.RemoveField("fooditemversion", "estimation_model"),
        migrations.RemoveField("fooditemversion", "estimation_response_id"),
    ]
