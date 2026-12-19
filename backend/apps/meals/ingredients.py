"""Rebuild the public ingredient tree from ordered, pinned meal rows."""

from collections import defaultdict
from decimal import Decimal

from apps.foods.evidence import adjusted_evidence, display_evidence, source_data
from apps.foods.nutrients import NUTRIENT_FIELDS, NUTRIENT_METADATA
from apps.foods.portions import portion_options_for_version


def serving_nutrients(version, evidence_record, children):
    """Containers roll up known child amounts unless a verified total takes priority."""
    if not children:
        return {key: getattr(version, key) for key in NUTRIENT_FIELDS}
    coverage = evidence_record.nutrient_provenance.get("nutrients", {})
    result = {}
    for key in NUTRIENT_FIELDS:
        direct = getattr(version, key)
        if (
            direct is not None
            and coverage.get(key, {}).get("status") == "official_verified"
        ):
            result[key] = direct
            continue
        known = [
            serving * amounts[key]
            for serving, amounts in children
            if amounts.get(key) is not None
        ]
        result[key] = sum(known) if known else None
    return result


def ingredient_nutrients(row, children, requested=None):
    """Record only differences from a pinned serving, including explicit unknowns."""
    amounts = serving_nutrients(
        row.food_version_evidence.food_version, row.food_version_evidence, children
    )
    if requested is not None:
        for key, original in amounts.items():
            value = requested.get(key)
            if value != (round(original, 4) if original is not None else None):
                row.nutrient_overrides[key] = str(value) if value is not None else None
    for key, value in row.nutrient_overrides.items():
        amounts[key] = Decimal(value) if value is not None else None
    return row.servings, amounts


def ingredient_snapshot(rows, *, include_food_version_evidence_id=False):
    by_parent = defaultdict(list)
    for row in rows:
        by_parent[row.parent_id].append(row)

    def build(parent_id):
        ingredients = []
        portions = []
        for row in by_parent[parent_id]:
            children, child_portions = build(row.pk)
            serving = ingredient_nutrients(row, child_portions)
            portions.append(serving)
            ingredient = _ingredient(row, serving[1], children)
            if include_food_version_evidence_id:
                ingredient["nutrient_provenance"] = {
                    **ingredient["nutrient_provenance"],
                    "food_version_evidence_id": row.food_version_evidence.pk,
                }
            ingredients.append(ingredient)
        return ingredients, portions

    return build(None)[0]


def _ingredient(row, child_nutrients, children):
    evidence_record = row.food_version_evidence
    child = evidence_record.food_version
    modified = row.is_user_modified
    overrides = row.evidence_overrides or {}
    provenance = display_evidence(evidence_record)
    if modified and "nutrient_provenance" not in overrides:
        provenance = adjusted_evidence(provenance)
    sources = []
    for source in evidence_record.sources.all():
        citation = source_data(source)
        if source.pk in overrides.get("official_source_ids", ()):
            citation["is_official"] = True
        sources.append(citation)
    return {
        "food_item_id": child.food_item_id,
        "food_version_id": child.id,
        "name": child.food_item.name,
        "producer": child.food_item.producer,
        "origin": child.food_item.origin,
        "servings": str(row.servings),
        "portion_key": row.portion_key,
        "serving_quantity": str(child.serving_quantity),
        "serving_unit": child.serving_unit,
        "serving_label": child.serving_label,
        "serving_weight_grams": (
            str(child.serving_weight_grams)
            if child.serving_weight_grams is not None
            else None
        ),
        "serving_volume_ml": (
            str(child.serving_volume_ml)
            if child.serving_volume_ml is not None
            else None
        ),
        "portion_options": portion_options_for_version(child),
        "holistic_provenance": "user_modified_estimate"
        if modified
        else evidence_record.holistic_provenance,
        "nutrient_provenance": overrides.get("nutrient_provenance", provenance),
        "confidence_score": (
            str(evidence_record.confidence_score)
            if not modified and evidence_record.confidence_score is not None
            else None
        ),
        "nutrients": [
            {
                "key": key,
                "name": NUTRIENT_METADATA[key]["name"],
                "unit": NUTRIENT_METADATA[key]["unit"],
                "amount": f"{amount:.4f}",
            }
            for key, amount in child_nutrients.items()
            if amount is not None
        ],
        "sources": sources,
        "ingredients": children,
    }
