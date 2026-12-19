"""Food and version signatures, plus evidence metadata."""

import hashlib
import json
import re
import unicodedata
from decimal import Decimal

from .nutrients import NUTRIENT_FIELDS


def digest(payload):
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


def identity_text(value):
    value = unicodedata.normalize("NFKD", str(value)).casefold()
    return " ".join(re.findall(r"[^\W_]+", value, re.UNICODE))


def producer_identity(value):
    return identity_text(value).replace(" ", "")


def product_name(value, producer=""):
    words = identity_text(value).split()
    # Conservative known food plurals; do not stem arbitrary product/SKU words.
    plurals = {
        "apples": "apple",
        "eggs": "egg",
        "browns": "brown",
        "tomatoes": "tomato",
        "carrots": "carrot",
        "bananas": "banana",
        "breasts": "breast",
    }
    normalized = " ".join(plurals.get(word, word) for word in words)
    producer_key = producer_identity(producer)
    normalized_words = normalized.split()
    for end in range(1, len(normalized_words)):
        if producer_key and "".join(normalized_words[:end]) == producer_key:
            normalized = " ".join(normalized_words[end:])
            break
    return normalized


def food_signature(
    *,
    name,
    producer="",
    origin="generic",
    product_code="",
):
    if origin == "generic" and not producer:
        from .portions import canonical_generic_name

        name = canonical_generic_name(name)
    return digest(
        {
            "name": product_name(name, producer),
            "producer": producer_identity(producer),
            # Restaurant/branded classification is presentation metadata for a named producer.
            "kind": "company" if producer and origin != "homemade" else origin,
            "product_code": str(product_code).strip().casefold(),
        }
    )


def number(value, places=4):
    if value is None:
        return None
    return str(Decimal(str(value)).quantize(Decimal(1).scaleb(-places)))


def definition_signature(definition):
    # Hash keys belong to the immutable signature format. Inputs use current field names.
    ingredients = []
    for ingredient in definition.get("ingredients", []):
        version = (
            ingredient.get("food_version") or ingredient["food_item"].current_version
        )
        child = version.food_item
        ingredients.append(
            {
                "food": child.signature
                or food_signature(
                    name=child.name,
                    producer=child.producer,
                    origin=child.origin,
                    product_code=child.product_code,
                ),
                "version": version_signature(version),
                "servings": number(ingredient["servings"]),
                "order": ingredient.get("position", 0),
            }
        )
    return digest(
        {
            **{
                key: number(definition.get(key), 3)
                for key in (
                    "serving_quantity",
                    "serving_weight_grams",
                    "serving_volume_ml",
                )
            },
            "serving_unit": definition["serving_unit"],
            "serving_label": identity_text(definition.get("serving_label", "")),
            "natural_servings": sorted(
                (
                    {
                        "key": option["key"],
                        "label": identity_text(option["label"]),
                        "weight_grams": number(option["weight_grams"], 3),
                    }
                    for option in definition.get("natural_servings", [])
                ),
                key=lambda option: option["key"],
            ),
            "nutrients": {
                key: number(definition.get("nutrients", {}).get(key))
                for key in NUTRIENT_FIELDS
            },
            "components": ingredients,
            # Verified parent values can replace an ingredient sum. A change of
            # calculation is a new recipe, even if the raw columns match.
            "parent_overrides": sorted(
                field
                for field, coverage in definition.get("nutrient_provenance", {})
                .get("nutrients", {})
                .items()
                if ingredients
                and field in NUTRIENT_FIELDS
                and coverage.get("status") == "official_verified"
                and definition.get("nutrients", {}).get(field) is not None
            ),
        }
    )


def version_definition(version):
    return {
        **{
            key: getattr(version, key)
            for key in (
                "serving_quantity",
                "serving_unit",
                "serving_label",
                "serving_weight_grams",
                "serving_volume_ml",
                "natural_servings",
            )
        },
        "nutrients": {key: getattr(version, key) for key in NUTRIENT_FIELDS},
        "ingredients": [
            {
                "food_item": ingredient.ingredient.food_item,
                "food_version": ingredient.ingredient,
                "servings": ingredient.servings,
                "position": ingredient.position,
            }
            for ingredient in version.ingredients.select_related(
                "ingredient__food_item"
            )
        ],
    }


def version_signature(version):
    return version.signature or definition_signature(version_definition(version))


def evidence_signature(evidence_record, sources, *, provenance, evidence):
    """Use a stable byte representation across changes to API and model names."""
    # These tokens are part of the existing digest format only. Keep unlabelled
    # external estimates distinct from manual submissions of the same nutrition.
    if provenance == "internal_ai_estimate":
        provenance = "ai_estimate"
        evidence = dict(evidence)
        if evidence.get("status") == "internal_ai_estimate":
            evidence["status"] = "ai_estimate"
        if "nutrients" in evidence:
            evidence["nutrients"] = {
                key: {**field, "status": "ai_estimate"}
                if field.get("status") == "internal_ai_estimate"
                else field
                for key, field in evidence["nutrients"].items()
            }
    elif provenance == "external_ai_estimate" and (
        evidence_record.client_reported_provider
        or evidence_record.client_reported_model
    ):
        provenance = "community_estimate"
    elif (
        provenance == "user_entered"
        and evidence_record.food_version.food_item.visibility == "public"
    ):
        provenance = "community_estimate"
    if evidence.get("status") == "source_backed_ai_ingredients":
        evidence = {**evidence, "status": "source_backed_ai_components"}
    payload = {
        "provenance": provenance,
        "confidence_score": number(evidence_record.confidence_score, 3),
        "nutrition_evidence": evidence,
        "estimation_provider": evidence_record.estimation_provider,
        "estimation_model": evidence_record.estimation_model,
        "estimation_response_id": evidence_record.estimation_response_id,
        "sources": sorted(sources, key=lambda source: source["url"]),
    }
    # Migration 0011 also signs evidence that predates client attribution.
    for key in ("client_reported_provider", "client_reported_model"):
        if value := getattr(evidence_record, key, ""):
            payload[key] = value
    return digest(payload)
