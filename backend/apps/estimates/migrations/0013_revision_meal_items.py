"""Translate stored review trees in place without re-estimating or publishing food."""

from django.db import migrations

ITEM_KEYS = {
    "components": "ingredients",
    "selected_portion_key": "portion_key",
    "provenance": "holistic_provenance",
    "evidence": "nutrient_provenance",
}
EARLIER_IDENTITY_KEYS = {
    "origin_type": "origin",
    "provider_name": "producer",
    "product_identifier": "product_code",
}
SOURCE_KEYS = {"provider": "publisher", "evidence": "retrieved_facts"}


def rename(data, keys, reverse):
    result = dict(data)
    for old, new in keys.items():
        if reverse:
            old, new = new, old
        if old in result:
            if new in result and result[old] != result[new]:
                raise ValueError(f"Conflicting meal revision fields {old} and {new}.")
            result[new] = result.pop(old)
    return result


def pin_evidence(records, version_id, facts):
    """Resolve an older draft's evidence once, before removing runtime inference."""
    from apps.foods.evidence import display_evidence

    rows = records.filter(food_version_id=version_id).order_by("pk")
    original = None
    for row in rows:
        if display_evidence(row) == facts:
            return row.pk
        if row.is_original:
            original = row.pk
    return original


def transform(item, records, reverse=False):
    result = rename(item, ITEM_KEYS, reverse)
    if not reverse:
        result = rename(result, EARLIER_IDENTITY_KEYS, False)
    children = "components" if reverse else "ingredients"
    if children in result:
        result[children] = [
            transform(child, records, reverse) for child in result[children]
        ]
    if "sources" in result:
        result["sources"] = [
            rename(source, SOURCE_KEYS, reverse) for source in result["sources"]
        ]
    key = "evidence" if reverse else "nutrient_provenance"
    if isinstance(result.get(key), dict):
        facts = rename(
            result[key], {"observation_id": "food_version_evidence_id"}, reverse
        )
        old, new = ("source_backed_ai_components", "source_backed_ai_ingredients")
        if reverse:
            old, new = new, old
        if facts.get("status") == old:
            facts["status"] = new
        if (
            not reverse
            and facts
            and result.get("food_version_id")
            and "food_version_evidence_id" not in facts
        ):
            pinned = pin_evidence(records, result["food_version_id"], facts)
            if pinned is not None:
                facts["food_version_evidence_id"] = pinned
        if (
            not reverse
            and facts.get("status") == "unverified"
            and result.get("source_kind") == "official_verified"
        ):
            result["source_kind"] = "catalog_estimate"
        result[key] = facts
    return result


def translate(apps, schema_editor, reverse=False):
    revisions = apps.get_model("estimates", "MealProposalRevision").objects.using(
        schema_editor.connection.alias
    )
    records = apps.get_model("foods", "FoodVersionEvidence").objects.using(
        schema_editor.connection.alias
    )
    for pk, items in revisions.values_list("pk", "meal_items").iterator():
        converted = [transform(item, records, reverse) for item in items]
        if items != converted:
            revisions.filter(pk=pk).update(meal_items=converted)


def backwards(apps, schema_editor):
    translate(apps, schema_editor, reverse=True)


class Migration(migrations.Migration):
    dependencies = [
        ("estimates", "0012_align_model_fields"),
        ("foods", "0018_ingredient_status"),
    ]
    operations = [migrations.RunPython(translate, backwards)]
