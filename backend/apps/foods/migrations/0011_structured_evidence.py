"""Separate observations from definitions without deleting or renumbering versions."""

from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import migrations, models

PROVENANCE = [
    ("official", "Official"),
    ("community_estimate", "Community estimate"),
    ("ai_estimate", "AI estimate"),
    ("user_modified_estimate", "User-modified estimate"),
    ("user_entered", "User entered"),
]
ATTRIBUTION = ("estimation_provider", "estimation_model", "estimation_response_id")
SOURCE_FIELDS = ("url", "title", "provider", "accessed_on", "is_official", "evidence")


def migrate_observations(apps, schema_editor):
    from apps.foods.identity import digest, observation_signature

    db = schema_editor.connection.alias
    versions = apps.get_model("foods", "FoodItemVersion").objects.using(db)
    observations = apps.get_model("foods", "FoodVersionEvidence").objects.using(db)
    citations = apps.get_model("foods", "SourceReference").objects.using(db)
    for version in versions.order_by("pk").iterator():
        rows = list(
            observations.filter(food_version_id=version.pk).order_by(
                "-is_original", "pk"
            )
        )
        # 0009 identified AI responses. Manual and older versions may have
        # no original marker or even no observation at all.
        original = next((row for row in rows if row.is_original), None)
        if original is None:
            original = next(
                (
                    row
                    for row in rows
                    if not any(row.legacy_metadata.get(key) for key in ATTRIBUTION)
                    and row.legacy_metadata.get("provenance", version.provenance)
                    == version.provenance
                    and (row.legacy_metadata.get("confidence_score") or None)
                    in (None, str(version.confidence_score))
                    and row.legacy_metadata.get("nutrition_evidence", version.evidence)
                    == version.evidence
                ),
                None,
            )
        if original is None:
            original = observations.create(
                food_version_id=version.pk,
                signature=digest({"version": version.pk}),
                legacy_metadata={},
                is_original=True,
            )
            observations.filter(pk=original.pk).update(created_at=version.created_at)
            original.created_at = version.created_at
            rows.insert(0, original)

        # Match the old unique URL records to their exact retrievals first.
        # An additional retrieval of the same URL may contain different facts.
        remaining = {
            source.url: source
            for source in citations.filter(food_version_id=version.pk)
        }
        seen = set()
        for row in rows:
            data = dict(row.legacy_metadata)
            row.is_original = row.pk == original.pk
            row.is_current = row.is_original
            row.provenance = data.pop("provenance", "") or version.provenance
            confidence = data.pop("confidence_score", None)
            row.confidence_score = (
                Decimal(str(confidence)) if confidence not in ("", None) else None
            )
            row.nutrition_evidence = data.pop("nutrition_evidence", {})
            for key in ATTRIBUTION:
                setattr(row, key, data.pop(key, "") or "")
            if row.is_original:
                row.provenance = version.provenance
                row.confidence_score = version.confidence_score
                row.nutrition_evidence = version.evidence
                data["prior_version_signature"] = version.signature
            data["prior_observation_signature"] = row.signature
            sources = []
            for raw in data.pop("sources", []):
                values = {key: raw[key] for key in SOURCE_FIELDS if key in raw}
                existing = remaining.get(raw["url"])
                if existing and all(
                    str(getattr(existing, key)) == str(value)
                    for key, value in values.items()
                ):
                    source = remaining.pop(existing.url)
                    source.observation_id = row.pk
                    source.save(using=db, update_fields=["observation"])
                else:
                    source = citations.create(observation_id=row.pk, **values)
                sources.append(source)
            row.legacy_metadata = data
            row.signature = observation_signature(
                row,
                [
                    {key: getattr(source, key) for key in SOURCE_FIELDS}
                    for source in sources
                ],
                provenance=row.provenance,
                evidence=row.nutrition_evidence,
            )
            if row.signature in seen:
                # Preserve distinct historical IDs even for equivalent observations.
                row.signature = digest(
                    {
                        "prior": row.legacy_metadata["prior_observation_signature"],
                        "id": row.pk,
                    }
                )
            seen.add(row.signature)
            row.save(using=db)

        # An older version-level citation may disagree with every retrieval of
        # that URL. Keep it separately without changing the original attribution.
        conflicts = citations.filter(observation_id=original.pk, url__in=remaining)
        for url in conflicts.values_list("url", flat=True):
            source = remaining.pop(url)
            legacy = observations.create(
                food_version_id=version.pk,
                signature=digest({"legacy_source": source.pk}),
                provenance=version.provenance,
                confidence_score=version.confidence_score,
                legacy_metadata={"legacy_source": source.pk},
            )
            citations.filter(pk=source.pk).update(observation_id=legacy.pk)

        # Ordinary citations existed only on the version. Keep their primary keys.
        if remaining:
            citations.filter(pk__in=[s.pk for s in remaining.values()]).update(
                observation_id=original.pk
            )
            signature = observation_signature(
                original,
                citations.filter(observation_id=original.pk).values(*SOURCE_FIELDS),
                provenance=original.provenance,
                evidence=original.nutrition_evidence,
            )
            if (
                not observations.filter(food_version_id=version.pk, signature=signature)
                .exclude(pk=original.pk)
                .exists()
            ):
                observations.filter(pk=original.pk).update(signature=signature)

    reindex_versions(apps, db)


def reindex_versions(apps, db):
    from collections import defaultdict
    from importlib import import_module

    from apps.foods.identity import definition_signature

    version_definition = import_module(
        ".0007_food_visibility", __package__
    ).version_definition

    versions = apps.get_model("foods", "FoodItemVersion").objects.using(db)
    components = apps.get_model("foods", "FoodComponent").objects.using(db)
    pending = defaultdict(set)
    for parent, child in components.values_list(
        "parent_version_id", "child_version_id"
    ):
        pending[parent].add(child)
    # Hash ingredient versions first. Equal definitions retain separate historical IDs.
    ready = versions.exclude(pk__in=pending)
    while True:
        for version in ready.iterator():
            definition = version_definition(version)
            definition["evidence"] = version.evidence
            versions.filter(pk=version.pk).update(
                signature=definition_signature(definition)
            )
        if not pending:
            return
        ids = [pk for pk, children in pending.items() if children.isdisjoint(pending)]
        if not ids:
            raise ValueError("Cannot reindex a recipe containing a cycle.")
        for pk in ids:
            pending.pop(pk)
        ready = versions.filter(pk__in=ids)


def restore_observations(apps, schema_editor):
    from apps.foods.identity import digest

    db = schema_editor.connection.alias
    versions = apps.get_model("foods", "FoodItemVersion").objects.using(db)
    observations = apps.get_model("foods", "FoodVersionEvidence").objects.using(db)
    citations = apps.get_model("foods", "SourceReference").objects.using(db)
    for version in versions.order_by("pk").iterator():
        rows = observations.filter(food_version_id=version.pk).order_by(
            "-is_original", "pk"
        )
        for row in rows:
            data = dict(row.legacy_metadata)
            old_signature = data.pop("prior_observation_signature", None)
            prior_version = data.pop("prior_version_signature", "")
            if row.is_original:
                versions.filter(pk=version.pk).update(
                    provenance=row.provenance,
                    confidence_score=row.confidence_score,
                    evidence=row.nutrition_evidence,
                    signature=prior_version,
                )
            data.update({key: getattr(row, key) for key in ATTRIBUTION})
            data.update(
                provenance=row.provenance,
                confidence_score=str(row.confidence_score)
                if row.confidence_score is not None
                else "",
            )
            if row.nutrition_evidence:
                data["nutrition_evidence"] = row.nutrition_evidence
            sources = list(
                citations.filter(observation_id=row.pk).values(*SOURCE_FIELDS)
            )
            for source in sources:
                if source["accessed_on"]:
                    source["accessed_on"] = source["accessed_on"].isoformat()
            if sources:
                data["sources"] = sources
            observations.filter(pk=row.pk).update(
                legacy_metadata=data, signature=old_signature or digest(data)
            )
        # All retrievals are back in JSON. Restore the oldest citation per URL.
        seen = set()
        for source in citations.filter(
            observation__food_version_id=version.pk
        ).order_by("pk"):
            if source.url in seen:
                source.delete(using=db)
            else:
                seen.add(source.url)
                citations.filter(pk=source.pk).update(food_version_id=version.pk)


class Migration(migrations.Migration):
    dependencies = [("foods", "0010_food_version_signature")]
    operations = [
        migrations.RemoveConstraint("fooditemversion", "food_version_confidence_range"),
        migrations.RemoveConstraint(
            "foodversionevidence", "unique_food_version_evidence"
        ),
        migrations.RemoveConstraint(
            "sourcereference", "unique_source_url_per_food_version"
        ),
        migrations.RenameField("foodversionevidence", "fingerprint", "signature"),
        migrations.RenameField("foodversionevidence", "metadata", "legacy_metadata"),
        migrations.AlterModelOptions(
            "foodversionevidence", options={"ordering": ["id"]}
        ),
        migrations.AlterField(
            "foodversionevidence",
            "legacy_metadata",
            models.JSONField(default=dict, blank=True, editable=False),
        ),
        migrations.AlterField(
            "foodversionevidence",
            "signature",
            models.CharField(max_length=64, editable=False),
        ),
        migrations.AlterField(
            "foodversionevidence",
            "food_version",
            models.ForeignKey(
                "foods.FoodItemVersion",
                on_delete=models.CASCADE,
                related_name="observations",
            ),
        ),
        migrations.AddField(
            "foodversionevidence",
            "is_current",
            models.BooleanField(default=False, editable=False),
        ),
        migrations.AddField(
            "foodversionevidence",
            "provenance",
            models.CharField(max_length=24, choices=PROVENANCE, default=""),
            preserve_default=False,
        ),
        migrations.AddField(
            "foodversionevidence",
            "confidence_score",
            models.DecimalField(
                max_digits=4,
                decimal_places=3,
                null=True,
                blank=True,
                validators=[
                    MinValueValidator(Decimal("0")),
                    MaxValueValidator(Decimal("1")),
                ],
            ),
        ),
        migrations.AddField(
            "foodversionevidence",
            "nutrition_evidence",
            models.JSONField(default=dict, blank=True),
        ),
        migrations.AddField(
            "foodversionevidence",
            "estimation_provider",
            models.CharField(max_length=80, blank=True),
        ),
        migrations.AddField(
            "foodversionevidence",
            "estimation_model",
            models.CharField(max_length=120, blank=True),
        ),
        migrations.AddField(
            "foodversionevidence",
            "estimation_response_id",
            models.CharField(max_length=160, blank=True),
        ),
        migrations.AlterField(
            "sourcereference",
            "food_version",
            models.ForeignKey(
                "foods.FoodItemVersion",
                null=True,
                on_delete=models.CASCADE,
                related_name="sources",
            ),
        ),
        migrations.AddField(
            "sourcereference",
            "observation",
            models.ForeignKey(
                "foods.FoodVersionEvidence",
                null=True,
                on_delete=models.CASCADE,
                related_name="sources",
            ),
        ),
        migrations.AlterField(
            "fooditemversion",
            "provenance",
            models.CharField(max_length=24, choices=PROVENANCE, null=True),
        ),
        migrations.RunPython(migrate_observations, restore_observations),
        migrations.RemoveField("sourcereference", "food_version"),
        migrations.AlterField(
            "sourcereference",
            "observation",
            models.ForeignKey(
                "foods.FoodVersionEvidence",
                on_delete=models.CASCADE,
                related_name="sources",
            ),
        ),
        migrations.RemoveField("fooditemversion", "provenance"),
        migrations.RemoveField("fooditemversion", "confidence_score"),
        migrations.RemoveField("fooditemversion", "evidence"),
        migrations.AddConstraint(
            "foodversionevidence",
            models.UniqueConstraint(
                fields=["food_version", "signature"],
                name="unique_food_version_evidence",
            ),
        ),
        migrations.AddConstraint(
            "foodversionevidence",
            models.UniqueConstraint(
                fields=["food_version"],
                condition=models.Q(is_current=True),
                name="one_current_observation_per_version",
            ),
        ),
        migrations.AddConstraint(
            "foodversionevidence",
            models.CheckConstraint(
                condition=models.Q(confidence_score__isnull=True)
                | models.Q(confidence_score__range=(0, 1)),
                name="food_evidence_confidence_range",
            ),
        ),
        migrations.AddConstraint(
            "sourcereference",
            models.UniqueConstraint(
                fields=["observation", "url"], name="unique_source_url_per_observation"
            ),
        ),
    ]
