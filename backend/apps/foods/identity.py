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


def provider_identity(value):
    return identity_text(value).replace(" ", "")


def product_name(value, provider=""):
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
    provider_key = provider_identity(provider)
    normalized_words = normalized.split()
    for end in range(1, len(normalized_words)):
        if provider_key and "".join(normalized_words[:end]) == provider_key:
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
            "producer": provider_identity(producer),
            # Restaurant/branded classification is presentation metadata for a named provider.
            "kind": "company" if producer and origin != "homemade" else origin,
            "product_code": str(product_code).strip().casefold(),
        }
    )


def number(value, places=4):
    if value is None:
        return None
    return str(Decimal(str(value)).quantize(Decimal(1).scaleb(-places)))


def definition_signature(definition):
    components = []
    for component in definition.get("components", []):
        version = (
            component.get("food_version") or component["food_item"].current_version
        )
        child = version.food_item
        components.append(
            {
                "food": child.signature
                or food_signature(
                    name=child.name,
                    producer=child.producer,
                    origin=child.origin,
                    product_code=child.product_code,
                ),
                "version": version_signature(version),
                "servings": number(component["servings"]),
                "order": component.get("order", 0),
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
            "components": components,
            # Verified parent values can replace a component sum. A change of
            # calculation is a new recipe, even if the raw columns match.
            "parent_overrides": sorted(
                field
                for field, coverage in definition.get("evidence", {})
                .get("nutrients", {})
                .items()
                if components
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
        "components": [
            {
                "food_item": component.ingredient.food_item,
                "food_version": component.ingredient,
                "servings": component.servings,
                "order": component.position,
            }
            for component in version.ingredients.select_related("ingredient__food_item")
        ],
    }


def version_signature(version):
    return version.signature or definition_signature(version_definition(version))


def observation_signature(observation, sources, *, provenance, evidence):
    """Hash the public evidence under the original key to preserve existing signatures."""
    return digest(
        {
            "provenance": provenance,
            "confidence_score": number(observation.confidence_score, 3),
            "nutrition_evidence": evidence,
            "estimation_provider": observation.estimation_provider,
            "estimation_model": observation.estimation_model,
            "estimation_response_id": observation.estimation_response_id,
            "sources": sorted(sources, key=lambda source: source["url"]),
        }
    )
