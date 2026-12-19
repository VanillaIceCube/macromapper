"""Per-nutrient verification, attribution and citation data."""

import re
from decimal import Decimal, InvalidOperation

from .nutrients import NUTRIENT_FIELDS

VERIFIED_TOTALS = {"official_verified", "source_backed_ai_ingredients"}


def normalized(value):
    return " ".join(re.findall(r"[a-z0-9]+", str(value).casefold()))


def usable_nutrition(nutrients):
    """Zero is meaningful; one finite nonnegative nutrient is sufficient."""
    for field in NUTRIENT_FIELDS:
        try:
            value = Decimal(str(nutrients.get(field)))
            if value.is_finite() and value >= 0:
                return True
        except (InvalidOperation, ValueError, TypeError):
            # Unknown or malformed fields cannot establish usable nutrition;
            # another independently valid nutrient may still make this partial food usable.
            continue
    return False


def has_retrieved_nutrition(facts):
    return (
        isinstance(facts, dict)
        and facts.get("retrieved") is True
        and isinstance(facts.get("nutrients"), dict)
        and usable_nutrition(facts["nutrients"])
    )


def source_matches(item, source):
    evidence = source.get("retrieved_facts") or {}
    return bool(
        has_retrieved_nutrition(evidence)
        and normalized(evidence.get("product_name")) == normalized(item.get("name"))
        and normalized(evidence.get("brand")) == normalized(item.get("producer"))
        and evidence.get("region")
        and normalized(evidence["region"]) == normalized(item.get("region"))
        and evidence.get("serving_quantity") is not None
        and Decimal(str(evidence["serving_quantity"]))
        == Decimal(str(item.get("serving_quantity", 1)))
        and evidence.get("serving_unit") == item.get("serving_unit")
        and normalized(evidence.get("serving_label"))
        == normalized(item.get("serving_label"))
        and evidence.get("serving_weight_grams") is not None
        and item.get("serving_weight_grams") is not None
        and Decimal(str(evidence["serving_weight_grams"]))
        == Decimal(str(item["serving_weight_grams"]))
    )


def verification_status(coverage, inferred_ingredients=False):
    verified = sum(
        field.get("status") == "official_verified" for field in coverage.values()
    )
    if not verified:
        return "internal_ai_estimate"
    if verified < len(coverage):
        return "partially_source_backed"
    if inferred_ingredients:
        return "source_backed_ai_ingredients"
    return "official_verified"


def estimate_evidence(item, *, research_status="not_attempted"):
    """Verification concerns exact displayed fields, never confidence or ancestry."""
    coverage = {}
    for field, value in item.get("nutrients", {}).items():
        if field not in NUTRIENT_FIELDS or value is None:
            continue
        urls = []
        for source in item.get("sources", []):
            if source.get("is_official") is not True or not source_matches(
                item, source
            ):
                continue
            source_value = source["retrieved_facts"].get("nutrients", {}).get(field)
            if source_value is not None and Decimal(str(value)) == Decimal(
                str(source_value)
            ):
                urls.append(source["url"])
        coverage[field] = {
            "status": "official_verified" if urls else "internal_ai_estimate",
            "source_urls": urls,
        }
    children = item.get("ingredients", [])
    inferred_ingredients = any(
        child.get("nutrient_provenance", {}).get("status") != "official_verified"
        for child in children
    )
    model_confidence = item.get("confidence_score")
    dependencies = [model_confidence] + [
        child.get("nutrient_provenance", {})
        .get("confidence", {})
        .get("combined", child.get("confidence_score"))
        for child in children
    ]
    combined = (
        min(float(value) for value in dependencies)
        if all(value is not None for value in dependencies)
        else None
    )
    return {
        "status": verification_status(coverage, inferred_ingredients),
        "research_status": research_status,
        "region": item.get("region", ""),
        "nutrients": coverage,
        "confidence": {
            "model": float(model_confidence) if model_confidence is not None else None,
            "evidence": None,
            "combined": combined,
        },
    }


def unverified_nutrients(nutrients, provenance):
    """Record known nutrient origins without treating a claim as verification."""
    status = "unverified" if provenance == "official" else provenance
    return {
        "status": "unverified",
        "research_status": "not_attempted",
        "nutrients": {
            key: {"status": status, "source_urls": []}
            for key, value in nutrients.items()
            if key in NUTRIENT_FIELDS and value is not None
        },
    }


def nutrient_provenance(evidence, confidence_score):
    """Keep only the facts needed to reproduce an estimate's evidence."""
    if not evidence.get("nutrients") or not isinstance(
        evidence.get("confidence"), dict
    ):
        return evidence
    facts = evidence.copy()
    facts["inferred_ingredients"] = (
        facts.pop("status", None) == "source_backed_ai_ingredients"
    )
    confidence = facts.pop("confidence")
    if confidence.get("combined") != confidence.get("model"):
        facts["combined_confidence"] = confidence.get("combined")
    # Earlier or external evidence records can include independent confidence
    # values. Keep them intact when we cannot reconstruct them exactly.
    if expand_nutrient_provenance(facts, confidence_score) != evidence:
        return evidence
    return facts


def expand_nutrient_provenance(facts, confidence_score):
    """Rebuild the public evidence format without changing stored facts."""
    if "inferred_ingredients" not in facts:
        return facts
    result = facts.copy()
    result["status"] = verification_status(
        facts["nutrients"], result.pop("inferred_ingredients")
    )
    model = float(confidence_score) if confidence_score is not None else None
    result["confidence"] = {
        "model": model,
        "combined": result.pop("combined_confidence", model),
        "evidence": None,
    }
    return result


def display_evidence(evidence_record):
    return expand_nutrient_provenance(
        evidence_record.nutrient_provenance, evidence_record.confidence_score
    )


def adjusted_evidence(evidence):
    """Keep the research context without claiming it verifies an edited portion."""
    return {
        **evidence,
        "status": "user_modified_estimate",
        "nutrients": {},
        "confidence": {"model": None, "evidence": None, "combined": None},
    }


def source_data(source):
    return {
        "title": source.title,
        "publisher": source.publisher,
        "url": source.url,
        "accessed_on": source.accessed_on.isoformat() if source.accessed_on else None,
        "is_official": source.is_official is True,
        "retrieved_facts": source.retrieved_facts,
    }


def source_signature_fields(source):
    """The original digest format distinguishes unknown from explicitly unofficial."""
    fields = source_data(source)
    fields["is_official"] = source.is_official
    fields["provider"] = fields.pop("publisher")
    fields["evidence"] = fields.pop("retrieved_facts")
    return fields
