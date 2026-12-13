"""Catalog interpretation, proposal lifecycle and actor-scoped estimation services."""

from __future__ import annotations

import ipaddress
import re
import unicodedata
from contextlib import contextmanager
from copy import deepcopy
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from difflib import SequenceMatcher
from types import SimpleNamespace
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied
from rest_framework.exceptions import ValidationError as APIValidationError

from apps.foods.evidence import (
    nutrition_evidence,
    source_data,
    usable_nutrition,
    version_evidence,
)
from apps.foods.models import FoodItem, FoodItemVersion
from apps.foods.nutrients import NUTRIENT_FIELDS
from apps.foods.portions import (
    canonical_generic_name,
    clean_natural_servings,
    portion_options_for_serving,
    portion_options_for_version,
)
from apps.foods.services import build_component_map, create_food_item
from apps.meals.models import MealEntry
from apps.meals.services import (
    _effective_nutrients,
    default_meal_name,
    replace_meal_items,
    require_meal_owner,
)

from .models import MealProposal, MealProposalRevision
from .provider import EstimationProviderError, get_estimation_provider

STOP_WORDS = {
    "a",
    "an",
    "and",
    "at",
    "for",
    "from",
    "in",
    "of",
    "the",
    "to",
    "with",
}

QUERY_IGNORED_WORDS = STOP_WORDS | {
    "ate",
    "eat",
    "eating",
    "got",
    "had",
    "meal",
    "oar",
    "or",
    "order",
    "ordered",
    "please",
    "plus",
}

QUANTITY_WORDS = {
    "single": Decimal("1"),
    "one": Decimal("1"),
    "two": Decimal("2"),
    "three": Decimal("3"),
    "four": Decimal("4"),
    "five": Decimal("5"),
    "six": Decimal("6"),
    "seven": Decimal("7"),
    "eight": Decimal("8"),
    "nine": Decimal("9"),
    "ten": Decimal("10"),
    "eleven": Decimal("11"),
    "twelve": Decimal("12"),
}

QUERY_TOKEN_PATTERN = re.compile(
    r"\d+(?:\.\d+)?x?|[^\W\d_]+(?:['’][^\W\d_]+)*",
    re.UNICODE,
)

QUANTITY_BOUNDARY_PATTERN = "|".join(
    [r"\d+(?:\.\d+)?x?", *sorted(QUANTITY_WORDS, key=len, reverse=True)]
)

FOOD_CLAUSE_SEPARATOR_PATTERN = re.compile(
    rf"\s*(?:\+|;|\r?\n|,\s*(?:and|plus)\b|"
    rf"\b(?:and|plus)\b(?=\s+(?:{QUANTITY_BOUNDARY_PATTERN})\b))\s*",
    re.IGNORECASE,
)

FOOD_ITEM_BOUNDARY_PATTERN = re.compile(
    r"(?:\+|;|,|\b(?:and|plus)\b)",
    re.IGNORECASE,
)

UNSAFE_CATALOG_TEXT_PATTERN = re.compile(
    r"(?:[\x00-\x1f\x7f]|<[^>]*>|https?://|www\.|\b(?:ignore|override)\b.{0,40}"
    r"\b(?:instruction|prompt|system|developer)\b|\b(?:system|developer|assistant|user)"
    r"\s*:|\b(?:private|personal)\s+(?:meal|note|data|information)\b)",
    re.IGNORECASE,
)
EMAIL_PATTERN = re.compile(r"\b[^\s@]+@[^\s@]+\.[^\s@]+\b")


def _normalize_search_token(value):
    normalized = unicodedata.normalize("NFKD", value).casefold()
    return "".join(character for character in normalized if character.isalnum())


def _quantity(value):
    normalized = _normalize_search_token(value)
    if normalized in QUANTITY_WORDS:
        return QUANTITY_WORDS[normalized]
    numeric_match = re.fullmatch(r"(\d+(?:\.\d+)?)(?:x)?", value.casefold())
    if numeric_match is None:
        return None
    quantity = Decimal(numeric_match.group(1))
    return quantity if quantity > 0 else None


def _query_tokens(value):
    return [
        {
            "index": index,
            "raw": match.group(0),
            "normalized": _normalize_search_token(match.group(0)),
            "quantity": _quantity(match.group(0)),
            "char_start": match.start(),
            "char_end": match.end(),
        }
        for index, match in enumerate(QUERY_TOKEN_PATTERN.finditer(value))
    ]


def _identity_tokens(value):
    return [
        token["normalized"]
        for token in _query_tokens(value)
        if token["normalized"] not in QUERY_IGNORED_WORDS and token["quantity"] is None
    ]


def _best_phrase_span(*, phrase_tokens, query_tokens):
    if not phrase_tokens or not query_tokens:
        return None
    target = "".join(phrase_tokens)
    best = None
    maximum_window = min(len(query_tokens), len(phrase_tokens) + 1)
    for window_size in range(1, maximum_window + 1):
        for start in range(len(query_tokens) - window_size + 1):
            window = query_tokens[start : start + window_size]
            candidate = "".join(token["normalized"] for token in window)
            score = SequenceMatcher(None, target, candidate).ratio()
            if best is None or score > best["score"]:
                best = {
                    "score": score,
                    "indexes": {token["index"] for token in window},
                    "start": window[0]["index"],
                    "end": window[-1]["index"],
                }
    return best


def _catalog_food_rank(food, *, user):
    from apps.foods.identity import product_name, provider_identity, version_fingerprint

    provenance_rank = {
        FoodItemVersion.Provenance.OFFICIAL: 5,
        FoodItemVersion.Provenance.USER_ENTERED: 4,
        FoodItemVersion.Provenance.USER_MODIFIED_ESTIMATE: 3,
        FoodItemVersion.Provenance.COMMUNITY_ESTIMATE: 2,
        FoodItemVersion.Provenance.AI_ESTIMATE: 1,
    }
    version = food.current_version
    owner_priority = int(food.owner_id == user.pk)
    if owner_priority and version.derived_from_id:
        base = version.derived_from
        if (
            base.food_item.scope == FoodItem.Scope.SHARED
            and product_name(food.name, food.provider_name)
            == product_name(base.food_item.name, base.food_item.provider_name)
            and provider_identity(food.provider_name)
            == provider_identity(base.food_item.provider_name)
            and food.market == base.food_item.market
            and food.product_identifier == base.food_item.product_identifier
            and (version.content_fingerprint or version_fingerprint(version))
            == (base.content_fingerprint or version_fingerprint(base))
        ):
            # Legacy no-op private copies must not shadow the canonical shared estimate.
            owner_priority = -1
    return (
        owner_priority,
        provenance_rank.get(version.provenance, 0),
        len(version.sources.all()),
        version.confidence_score or Decimal("-1"),
        food.pk,
    )


def _description_clauses(description):
    clauses = [
        clause.strip()
        for clause in FOOD_CLAUSE_SEPARATOR_PATTERN.split(description)
        if clause.strip()
    ]
    return clauses or [description.strip()]


def _shared_provider_context(*, description, foods, user):
    query_tokens = [
        token
        for token in _query_tokens(description)
        if token["quantity"] is None and token["normalized"] not in QUERY_IGNORED_WORDS
    ]
    providers = {}
    for food in foods:
        provider_tokens = _identity_tokens(food.provider_name)
        if not provider_tokens:
            continue
        match = _best_phrase_span(
            phrase_tokens=provider_tokens,
            query_tokens=query_tokens,
        )
        if match is None or match["score"] < 0.78:
            continue
        identity = "".join(provider_tokens)
        candidate = (
            match["score"],
            len(provider_tokens),
            len(identity),
            _catalog_food_rank(food, user=user),
            food.provider_name,
        )
        if identity not in providers or candidate > providers[identity]:
            providers[identity] = candidate
    if len(providers) != 1:
        return ""
    return next(iter(providers.values()))[-1]


def _append_provider_context(description, provider_name):
    if not description or not provider_name:
        return description
    provider_match = _best_phrase_span(
        phrase_tokens=_identity_tokens(provider_name),
        query_tokens=[
            token
            for token in _query_tokens(description)
            if token["quantity"] is None
            and token["normalized"] not in QUERY_IGNORED_WORDS
        ],
    )
    if provider_match is not None and provider_match["score"] >= 0.78:
        return description
    return f"{description} {provider_name}"


def _has_partial_catalog_conflict(*, description, matches, unmatched_tokens):
    if not matches or not unmatched_tokens:
        return False
    tokens_by_index = {token["index"]: token for token in _query_tokens(description)}
    for match in matches:
        start_token = tokens_by_index[match["start"]]
        end_token = tokens_by_index[match["end"]]
        before = [
            token for token in unmatched_tokens if token["index"] < start_token["index"]
        ]
        after = [
            token for token in unmatched_tokens if token["index"] > end_token["index"]
        ]
        neighboring_tokens = []
        if before:
            neighboring_tokens.append(max(before, key=lambda token: token["index"]))
        if after:
            neighboring_tokens.append(min(after, key=lambda token: token["index"]))
        for token in neighboring_tokens:
            if token["index"] < start_token["index"]:
                gap = description[token["char_end"] : start_token["char_start"]]
            else:
                gap = description[end_token["char_end"] : token["char_start"]]
            if not FOOD_ITEM_BOUNDARY_PATTERN.search(gap):
                return True
    return False


def _quantity_for_match(*, match, all_tokens, used_quantity_indexes):
    food = match["food"]
    natural_sizes = (
        {option["key"] for option in food.current_version.natural_servings}
        if food.origin_type == FoodItem.OriginType.GENERIC
        else set()
    )
    if food.origin_type == FoodItem.OriginType.GENERIC and not food.provider_name:
        declared_size = _size_key(food.current_version.serving_label)
        if declared_size:
            natural_sizes.add(declared_size)
    for index in range(match["start"] - 1, max(match["start"] - 4, -1), -1):
        token = all_tokens[index]
        if token["index"] in used_quantity_indexes:
            continue
        if token["quantity"] is not None:
            used_quantity_indexes.add(token["index"])
            return token["quantity"]
        if (
            token["index"] in match["provider_indexes"]
            or token["normalized"] in QUERY_IGNORED_WORDS
            or ("small" if token["normalized"] == "smallish" else token["normalized"])
            in natural_sizes
        ):
            continue
        break
    next_index = match["end"] + 1
    if next_index < len(all_tokens):
        token = all_tokens[next_index]
        if (
            token["quantity"] is not None
            and token["index"] not in used_quantity_indexes
        ):
            used_quantity_indexes.add(token["index"])
            return token["quantity"]
    return Decimal("1")


def _decimal(value, *, default="0"):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal(default)


def _storage_decimal(value, *, decimal_places, default="0"):
    quantum = Decimal("1").scaleb(-decimal_places)
    return _decimal(value, default=default).quantize(quantum, rounding=ROUND_HALF_UP)


def _decimal_string(value):
    return format(Decimal(value).normalize(), "f")


def _source_kind(provenance):
    if provenance == FoodItemVersion.Provenance.OFFICIAL:
        return "official_verified"
    if provenance == FoodItemVersion.Provenance.AI_ESTIMATE:
        return "ai_estimate"
    if provenance == FoodItemVersion.Provenance.USER_MODIFIED_ESTIMATE:
        return "user_modified_estimate"
    if provenance == FoodItemVersion.Provenance.USER_ENTERED:
        return "user_entered"
    return "catalog_estimate"


def _sources(version):
    return [source_data(source) for source in version.sources.all()]


def _portion_options(item):
    return item.get("portion_options") or portion_options_for_serving(
        quantity=item.get("serving_quantity", "1"),
        unit=item.get("serving_unit", FoodItemVersion.ServingUnit.SERVING),
        label=item.get("serving_label", ""),
        weight_grams=item.get("serving_weight_grams"),
        volume_milliliters=item.get("serving_volume_ml"),
        natural_servings=item.get("natural_servings", []),
    )


def _catalog_food(
    version,
    *,
    servings="1",
    key=None,
    depth=0,
    component_map=None,
    nutrient_cache=None,
    visited=None,
):
    visited = set(visited or ())
    if component_map is None:
        component_map = build_component_map([version.pk])
    if nutrient_cache is None:
        nutrient_cache = {}
    food = version.food_item
    item_key = key or f"catalog-{food.pk}"
    nutrients = _effective_nutrients(
        version,
        visited,
        component_map=component_map,
        nutrient_cache=nutrient_cache,
    )
    path = visited | {version.pk}
    portion_options = portion_options_for_version(version)
    option_keys = {option["key"] for option in portion_options}
    if depth and "fl_oz" in option_keys:
        selected_portion_key = "fl_oz"
    elif depth and "g" in option_keys:
        selected_portion_key = "g"
    else:
        selected_portion_key = (
            version.serving_unit if version.serving_unit in option_keys else "base"
        )
        for natural in version.natural_servings:
            if (
                version.serving_weight_grams is not None
                and Decimal(str(natural["weight_grams"]))
                == version.serving_weight_grams
            ):
                selected_portion_key = f"size:{natural['key']}"
                break
    return {
        "key": item_key,
        "food_item_id": food.pk,
        "food_version_id": version.pk,
        "name": food.name,
        "provider_name": food.provider_name,
        "origin_type": food.origin_type,
        "market": food.market,
        "product_identifier": food.product_identifier,
        "identity_url": food.identity_url,
        "servings": str(servings),
        "serving_quantity": str(version.serving_quantity),
        "serving_unit": version.serving_unit,
        "serving_label": version.serving_label,
        "serving_weight_grams": (
            str(version.serving_weight_grams)
            if version.serving_weight_grams is not None
            else None
        ),
        "serving_volume_ml": (
            str(version.serving_volume_ml)
            if version.serving_volume_ml is not None
            else None
        ),
        "natural_servings": version.natural_servings,
        "portion_options": portion_options,
        "selected_portion_key": selected_portion_key,
        "provenance": version.provenance,
        "evidence": version_evidence(version),
        "source_kind": _source_kind(version.provenance),
        "confidence_score": (
            str(version.confidence_score)
            if version.confidence_score is not None
            else None
        ),
        "is_user_modified": (
            version.provenance == FoodItemVersion.Provenance.USER_MODIFIED_ESTIMATE
        ),
        "nutrients": {
            field: _decimal_string(amount) if amount is not None else None
            for field, amount in nutrients.items()
        },
        "sources": _sources(version),
        "components": [
            _catalog_food(
                component.child_version,
                servings=component.servings,
                key=f"{item_key}.{index}",
                depth=depth + 1,
                component_map=component_map,
                nutrient_cache=nutrient_cache,
                visited=path,
            )
            for index, component in enumerate(component_map.get(version.pk, ()))
            if component.child_version_id not in path
        ],
    }


def _visible_catalog_foods(user):
    return list(
        FoodItem.objects.active()
        .visible_to(user)
        .filter(current_version__isnull=False)
        .select_related("current_version")
        .prefetch_related("current_version__sources")
    )


def _token_similarity(left, right):
    if left == right:
        return 1.0
    return SequenceMatcher(None, left, right).ratio()


def _tokens_are_covered(required_tokens, candidate_tokens, *, threshold=0.86):
    return bool(required_tokens) and all(
        any(
            _token_similarity(required, candidate) >= threshold
            for candidate in candidate_tokens
        )
        for required in required_tokens
    )


def _intent_search_tokens(intent):
    provider_tokens = set(_identity_tokens(intent.get("provider_name", "")))
    return [
        token
        for token in _identity_tokens(intent.get("search_name", ""))
        if token not in provider_tokens
    ]


def _intent_defining_tokens(intent):
    explicit = [
        token
        for term in intent.get("defining_terms", [])
        for token in _identity_tokens(term)
    ]
    return explicit or _intent_search_tokens(intent)


def _intent_queries(intent):
    values = [intent.get("search_name", ""), *intent.get("aliases", [])]
    provider_tokens = set(_identity_tokens(intent.get("provider_name", "")))
    queries = []
    seen = set()
    for value in values:
        tokens = [
            token for token in _identity_tokens(value) if token not in provider_tokens
        ]
        identity = "".join(tokens)
        if tokens and identity not in seen:
            seen.add(identity)
            queries.append(tokens)
    return queries


def _size_key(text):
    match = re.search(r"\b(smallish|small|medium|large|tiny|jumbo)\b", text, re.I)
    return (
        ("small" if match[1].casefold() == "smallish" else match[1].casefold())
        if match
        else ""
    )


def _catalog_supports_size(food, size_key):
    if not size_key:
        return True
    version = food.current_version
    options = portion_options_for_version(version)
    return any(option["key"] == f"size:{size_key}" for option in options) or (
        version.serving_unit in {"item", "serving"}
        and version.serving_quantity == 1
        and _size_key(version.serving_label) == size_key
    )


def _resolve_catalog_intent(*, intent, user, foods):
    intent = deepcopy(intent)
    requested_size = intent.get("requested_size_key") or _size_key(
        " ".join(
            [
                intent.get("raw_text", ""),
                intent.get("search_name", ""),
                *intent.get("defining_terms", []),
            ]
        )
    )
    if not intent.get("provider_name"):
        intent["search_name"] = canonical_generic_name(intent.get("search_name", ""))
        intent["defining_terms"] = [
            canonical_generic_name(term + " food").removesuffix(" food")
            for term in intent.get("defining_terms", [])
            if term.casefold()
            not in {"small", "smallish", "medium", "large", "tiny", "jumbo"}
        ]
        intent["aliases"] = [
            canonical_generic_name(alias) for alias in intent.get("aliases", [])
        ]
    provider_tokens = _identity_tokens(intent.get("provider_name", ""))
    provider_identity = "".join(provider_tokens)
    defining_tokens = _intent_defining_tokens(intent)
    queries = _intent_queries(intent)
    if not defining_tokens or not queries:
        return None

    candidates = []
    for food in foods:
        if food.origin_type == FoodItem.OriginType.GENERIC and not food.provider_name:
            if not _catalog_supports_size(food, requested_size):
                continue
            requested_weight = intent.get("requested_serving_weight_grams")
            if (
                not requested_size
                and requested_weight is not None
                and (
                    food.current_version.serving_weight_grams is None
                    or Decimal(requested_weight)
                    != food.current_version.serving_weight_grams
                )
            ):
                continue
        food_provider_tokens = _identity_tokens(food.provider_name)
        food_provider_identity = "".join(food_provider_tokens)
        if provider_identity:
            provider_score = _token_similarity(
                provider_identity,
                food_provider_identity,
            )
            if provider_score < 0.78:
                continue
        else:
            provider_score = 0
            if food.origin_type in {
                FoodItem.OriginType.BRANDED,
                FoodItem.OriginType.RESTAURANT,
            }:
                continue

        food_name_tokens = _identity_tokens(food.name)
        food_definition_tokens = [
            *food_name_tokens,
            *_identity_tokens(food.current_version.serving_label),
        ]
        if not _tokens_are_covered(defining_tokens, food_definition_tokens):
            continue
        if not provider_identity and not any(
            _tokens_are_covered(food_name_tokens, query_tokens)
            for query_tokens in queries
        ):
            continue

        query_scores = []
        for query_tokens in queries:
            coverage_score = sum(
                max(
                    (
                        _token_similarity(query_token, food_token)
                        for food_token in food_name_tokens
                    ),
                    default=0,
                )
                for query_token in query_tokens
            ) / len(query_tokens)
            sequence_score = _token_similarity(
                "".join(query_tokens),
                "".join(food_name_tokens),
            )
            query_scores.append(max(coverage_score, sequence_score))
        name_score = max(query_scores)
        if name_score < 0.78:
            continue

        shortest_query = min(len(query) for query in queries)
        extra_name_tokens = max(len(food_name_tokens) - shortest_query, 0)
        candidates.append(
            {
                "food": food,
                "score": name_score,
                "provider_score": provider_score,
                "extra_name_tokens": extra_name_tokens,
                "food_rank": _catalog_food_rank(food, user=user),
            }
        )

    if not candidates:
        return None
    candidates.sort(
        key=lambda candidate: (
            candidate["provider_score"],
            candidate["score"],
            -candidate["extra_name_tokens"],
            candidate["food_rank"],
        ),
        reverse=True,
    )
    selected = candidates[0]
    selected["servings"] = _decimal(intent.get("quantity"), default="1")
    selected["raw_text"] = intent.get("raw_text", "")
    return selected


def _validated_search_intents(result):
    if not isinstance(result, dict) or not isinstance(result.get("items"), list):
        return []
    intents = []
    for item in result["items"][:20]:
        if not isinstance(item, dict):
            return []
        raw_text = str(item.get("raw_text", "")).strip()
        search_name = str(item.get("search_name", "")).strip()
        quantity = _decimal(item.get("quantity"), default="0")
        if not raw_text or not search_name or quantity <= 0:
            return []
        intents.append(
            {
                "raw_text": raw_text[:300],
                "search_name": search_name[:200],
                "provider_name": str(item.get("provider_name", "")).strip()[:160],
                "quantity": quantity,
                "defining_terms": [
                    str(term).strip()[:80]
                    for term in item.get("defining_terms", [])[:12]
                    if str(term).strip()
                ],
                "aliases": [
                    str(alias).strip()[:200]
                    for alias in item.get("aliases", [])[:10]
                    if str(alias).strip()
                ],
            }
        )
    return intents


def _brief_generated_meal_name(value):
    name = re.sub(r"\s+", " ", str(value or "")).strip()
    if len(name) <= 80:
        return name
    shortened = name[:80].rsplit(" ", 1)[0].rstrip(" ,&-/")
    return shortened or name[:80]


def resolve_catalog_intents(*, intents, user):
    foods = _visible_catalog_foods(user)
    matches = []
    matches_by_portion = {}
    unmatched_descriptions = []
    for intent in intents:
        match = _resolve_catalog_intent(intent=intent, user=user, foods=foods)
        if match is None:
            unmatched_descriptions.append(intent["raw_text"])
            continue
        food = match["food"]
        size_key = (
            _size_key(match["raw_text"])
            if food.origin_type == FoodItem.OriginType.GENERIC
            and not food.provider_name
            else ""
        )
        portion_identity = (food.pk, size_key)
        if portion_identity in matches_by_portion:
            matches_by_portion[portion_identity]["servings"] += match["servings"]
            continue
        matches.append(match)
        matches_by_portion[portion_identity] = match
    return {
        "matches": matches,
        "unmatched_description": " + ".join(unmatched_descriptions),
        "unmatched_descriptions": unmatched_descriptions,
    }


def _resolve_catalog_clause(*, description, user, foods):
    all_tokens = _query_tokens(description)
    query_tokens = [
        token
        for token in all_tokens
        if token["quantity"] is None and token["normalized"] not in QUERY_IGNORED_WORDS
    ]
    if not query_tokens:
        return {
            "matches": [],
            "unmatched_description": description,
            "unmatched_tokens": all_tokens,
        }

    best_identity_foods = {}
    for food in foods:
        identity = (
            "".join(_identity_tokens(food.provider_name)),
            "".join(_identity_tokens(food.name)),
        )
        existing = best_identity_foods.get(identity)
        if existing is None or _catalog_food_rank(food, user=user) > _catalog_food_rank(
            existing, user=user
        ):
            best_identity_foods[identity] = food

    candidates = []
    for food in best_identity_foods.values():
        name_tokens = _identity_tokens(food.name)
        name_match = _best_phrase_span(
            phrase_tokens=name_tokens,
            query_tokens=query_tokens,
        )
        minimum_score = 0.86 if len("".join(name_tokens)) <= 6 else 0.78
        if name_match is None or name_match["score"] < minimum_score:
            continue
        start = all_tokens[name_match["start"]]["char_start"]
        end = all_tokens[name_match["end"]]["char_end"]
        match_context = (
            FOOD_ITEM_BOUNDARY_PATTERN.split(description[:start])[-1]
            + description[start:end]
            + FOOD_ITEM_BOUNDARY_PATTERN.split(description[end:])[0]
        )
        if (
            food.origin_type == FoodItem.OriginType.GENERIC
            and not food.provider_name
            and not _catalog_supports_size(food, _size_key(match_context))
        ):
            continue
        provider_match = _best_phrase_span(
            phrase_tokens=_identity_tokens(food.provider_name),
            query_tokens=query_tokens,
        )
        provider_indexes = (
            provider_match["indexes"]
            if provider_match is not None and provider_match["score"] >= 0.78
            else set()
        )
        candidates.append(
            {
                "food": food,
                "score": name_match["score"],
                "raw_text": match_context,
                "name_indexes": name_match["indexes"],
                "provider_indexes": provider_indexes,
                "provider_score": provider_match["score"] if provider_match else 0,
                "start": name_match["start"],
                "end": name_match["end"],
                "name_token_count": len(name_tokens),
                "name_character_count": len("".join(name_tokens)),
                "selection_score": name_match["score"]
                + min(len(name_tokens), 4) * 0.04,
                "food_rank": _catalog_food_rank(food, user=user),
            }
        )

    candidates.sort(
        key=lambda candidate: (
            candidate["selection_score"],
            candidate["name_token_count"],
            candidate["name_character_count"],
            candidate["score"],
            candidate["provider_score"],
            candidate["food_rank"],
        ),
        reverse=True,
    )
    selected = []
    claimed_name_indexes = set()
    for candidate in candidates:
        if candidate["name_indexes"] & claimed_name_indexes:
            continue
        selected.append(candidate)
        claimed_name_indexes.update(candidate["name_indexes"])
        if len(selected) == 20:
            break

    used_quantity_indexes = set()
    for match in selected:
        match["servings"] = _quantity_for_match(
            match=match,
            all_tokens=all_tokens,
            used_quantity_indexes=used_quantity_indexes,
        )
    selected.sort(key=lambda match: match["start"])

    covered_indexes = claimed_name_indexes | used_quantity_indexes
    for match in selected:
        covered_indexes.update(match["provider_indexes"])
        if match["food"].origin_type == FoodItem.OriginType.GENERIC:
            available = {
                option["key"]
                for option in match["food"].current_version.natural_servings
            }
            declared_size = _size_key(match["food"].current_version.serving_label)
            if declared_size:
                available.add(declared_size)
            for token in all_tokens:
                size = (
                    "small"
                    if token["normalized"] == "smallish"
                    else token["normalized"]
                )
                if size in available:
                    covered_indexes.add(token["index"])
    unmatched_tokens = [
        token
        for token in all_tokens
        if token["index"] not in covered_indexes
        and token["normalized"] not in QUERY_IGNORED_WORDS
    ]
    if _has_partial_catalog_conflict(
        description=description,
        matches=selected,
        unmatched_tokens=unmatched_tokens,
    ):
        return {
            "matches": [],
            "unmatched_description": description.strip(),
            "unmatched_tokens": all_tokens,
        }
    return {
        "matches": selected,
        "unmatched_description": " ".join(token["raw"] for token in unmatched_tokens),
        "unmatched_tokens": unmatched_tokens,
    }


def resolve_catalog_matches(*, description, user):
    foods = _visible_catalog_foods(user)
    provider_context = _shared_provider_context(
        description=description,
        foods=foods,
        user=user,
    )
    matches = []
    unmatched_descriptions = []
    for clause in _description_clauses(description):
        resolution = _resolve_catalog_clause(
            description=clause,
            user=user,
            foods=foods,
        )
        for match in resolution["matches"]:
            match.setdefault("raw_text", clause)
        matches.extend(resolution["matches"])
        unmatched_description = resolution["unmatched_description"]
        if unmatched_description:
            unmatched_descriptions.append(
                _append_provider_context(unmatched_description, provider_context)
            )
    return {
        "matches": matches,
        "unmatched_description": " + ".join(unmatched_descriptions),
        "unmatched_descriptions": unmatched_descriptions,
    }


def _recalculate_item(item):
    item = dict(item)
    item["servings"] = str(_decimal(item.get("servings"), default="1"))
    item["portion_options"] = _portion_options(item)
    option_keys = {option["key"] for option in item["portion_options"]}
    if item.get("selected_portion_key") not in option_keys:
        item["selected_portion_key"] = item["portion_options"][0]["key"]
    components = [
        _recalculate_item(component) for component in item.get("components", [])
    ]
    item["components"] = components
    if components:
        nutrients = {}
        for field in NUTRIENT_FIELDS:
            known_components = [
                component
                for component in components
                if component.get("nutrients", {}).get(field) is not None
            ]
            if not known_components:
                nutrients[field] = None
            else:
                nutrients[field] = _decimal_string(
                    sum(
                        (
                            _decimal(component["nutrients"][field])
                            * _decimal(component["servings"], default="1")
                            for component in known_components
                        ),
                        Decimal("0"),
                    )
                )
        for field, coverage in item.get("evidence", {}).get("nutrients", {}).items():
            if (
                coverage.get("status") == "official_verified"
                and item.get("nutrients", {}).get(field) is not None
            ):
                nutrients[field] = item["nutrients"][field]
        item["nutrients"] = nutrients
    return item


def normalize_items(items):
    return [_recalculate_item(item) for item in items]


def _items_by_key(items):
    indexed = {}
    for item in items:
        indexed[item["key"]] = item
        indexed.update(_items_by_key(item.get("components", [])))
    return indexed


@transaction.atomic
def create_proposal_revision(*, proposal, kind, created_by, follow_up="", message=""):
    locked_proposal = MealProposal.objects.select_for_update().get(pk=proposal.pk)
    parent = locked_proposal.revisions.order_by("-revision_number", "-id").first()
    revision = MealProposalRevision(
        proposal=locked_proposal,
        revision_number=(parent.revision_number + 1 if parent else 1),
        kind=kind,
        name=locked_proposal.name,
        notes=locked_proposal.notes,
        items=deepcopy(locked_proposal.items),
        follow_up=follow_up,
        message=message,
        parent_revision=parent,
        created_by=created_by,
    )
    revision.full_clean()
    revision.save()
    return revision


def _catalog_publication_error():
    return EstimationProviderError(
        "The meal estimation provider returned catalog data that could not be published safely."
    )


def _published_text(value, *, max_length, allow_blank=False):
    if not isinstance(value, str):
        raise _catalog_publication_error()
    if UNSAFE_CATALOG_TEXT_PATTERN.search(value) or EMAIL_PATTERN.search(value):
        raise _catalog_publication_error()
    normalized = " ".join(unicodedata.normalize("NFKC", value).split())
    if (not normalized and not allow_blank) or len(normalized) > max_length:
        raise _catalog_publication_error()
    return normalized


def _published_decimal(
    value,
    *,
    allow_null=False,
    positive=False,
    maximum=None,
):
    if value is None and allow_null:
        return None
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise _catalog_publication_error() from error
    if not parsed.is_finite() or parsed < 0 or (positive and parsed <= 0):
        raise _catalog_publication_error()
    if maximum is not None and parsed > Decimal(str(maximum)):
        raise _catalog_publication_error()
    return str(parsed)


def _published_source(source):
    if not isinstance(source, dict):
        raise _catalog_publication_error()
    title = _published_text(source.get("title"), max_length=200)
    provider = _published_text(
        source.get("provider", ""),
        max_length=160,
        allow_blank=True,
    )
    url = source.get("url")
    if (
        not isinstance(url, str)
        or len(url) > 500
        or any(character.isspace() or ord(character) < 32 for character in url)
    ):
        raise _catalog_publication_error()
    parsed_url = urlsplit(url)
    if (
        parsed_url.scheme not in {"http", "https"}
        or not parsed_url.hostname
        or parsed_url.username
        or parsed_url.password
    ):
        raise _catalog_publication_error()
    hostname = parsed_url.hostname.casefold()
    if hostname == "localhost" or hostname.endswith(
        (".localhost", ".local", ".internal")
    ):
        raise _catalog_publication_error()
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        address = None
    if address is not None and not address.is_global:
        raise _catalog_publication_error()
    raw_evidence = source.get("evidence") or {}
    if not isinstance(raw_evidence, dict):
        raise _catalog_publication_error()
    evidence = {}
    if raw_evidence:
        for field, limit in (
            ("product_name", 200),
            ("brand", 160),
            ("region", 80),
            ("serving_label", 120),
            ("serving_unit", 16),
            ("published_on", 40),
            ("retrieval_response_id", 160),
        ):
            evidence[field] = _published_text(
                raw_evidence.get(field, ""), max_length=limit, allow_blank=True
            )
        evidence["retrieved"] = raw_evidence.get("retrieved") is True
        evidence["serving_quantity"] = _published_decimal(
            raw_evidence.get("serving_quantity", 1), positive=True, maximum=100000
        )
        evidence["serving_weight_grams"] = _published_decimal(
            raw_evidence.get("serving_weight_grams"),
            allow_null=True,
            positive=True,
            maximum=100000,
        )
        raw_nutrients = raw_evidence.get("nutrients") or {}
        if not isinstance(raw_nutrients, dict) or set(raw_nutrients) - set(
            NUTRIENT_FIELDS
        ):
            raise _catalog_publication_error()
        evidence["nutrients"] = {
            field: _published_decimal(
                raw_nutrients.get(field), allow_null=True, maximum=100000
            )
            for field in NUTRIENT_FIELDS
        }
    return {
        "is_official": source.get("is_official") is True,
        "evidence": evidence,
        "title": title,
        "provider": provider,
        "url": url,
        "accessed_on": source.get("accessed_on"),
    }


def _published_provider_item(item, *, depth=0):
    if not isinstance(item, dict) or depth > 8:
        raise _catalog_publication_error()
    components = item.get("components", [])
    sources = item.get("sources", [])
    nutrients = item.get("nutrients", {})
    if not isinstance(components, list) or len(components) > 30:
        raise _catalog_publication_error()
    if not isinstance(sources, list) or len(sources) > 20:
        raise _catalog_publication_error()
    if not isinstance(nutrients, dict) or set(nutrients) - set(NUTRIENT_FIELDS):
        raise _catalog_publication_error()

    origin_type = item.get("origin_type") or FoodItem.OriginType.GENERIC
    serving_unit = item.get("serving_unit") or FoodItemVersion.ServingUnit.SERVING
    provenance = item.get("provenance") or FoodItemVersion.Provenance.AI_ESTIMATE
    if origin_type not in FoodItem.OriginType.values:
        raise _catalog_publication_error()
    if serving_unit not in FoodItemVersion.ServingUnit.values:
        raise _catalog_publication_error()
    if provenance not in {
        FoodItemVersion.Provenance.OFFICIAL,
        FoodItemVersion.Provenance.AI_ESTIMATE,
    }:
        raise _catalog_publication_error()

    provider_name = _published_text(
        item.get("provider_name", ""),
        max_length=160,
        allow_blank=True,
    )
    if (
        origin_type in {FoodItem.OriginType.BRANDED, FoodItem.OriginType.RESTAURANT}
        and not provider_name
    ):
        raise _catalog_publication_error()

    nutrient_limits = {
        "calories": 10000,
        "protein": 2000,
        "carbohydrates": 2000,
        "fat": 2000,
        "fiber": 2000,
        "sugar": 2000,
        "sodium": 100000,
        "cholesterol": 100000,
    }
    safe_nutrients = {
        field: _published_decimal(
            nutrients.get(field),
            allow_null=True,
            maximum=nutrient_limits[field],
        )
        for field in NUTRIENT_FIELDS
    }
    if not usable_nutrition(safe_nutrients) and not components:
        raise EstimationProviderError(
            "A proposed food has no usable nutrition. No catalog foods were published; try again or enter nutrition manually."
        )
    confidence = _published_decimal(
        item.get("confidence_score"),
        allow_null=True,
        maximum=1,
    )
    key = item.get("key")
    if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,160}", key):
        raise _catalog_publication_error()
    safe_name = _published_text(item.get("name"), max_length=200)
    if origin_type == "generic" and not provider_name:
        safe_name = _published_text(canonical_generic_name(safe_name), max_length=200)
    try:
        natural_servings = clean_natural_servings(item.get("natural_servings", []))
    except ValidationError as error:
        raise _catalog_publication_error() from error
    for natural in natural_servings:
        _published_text(natural["label"], max_length=80)
    safe_sources = [_published_source(source) for source in sources]
    source_urls = [source["url"] for source in safe_sources]
    if len(source_urls) != len(set(source_urls)):
        raise _catalog_publication_error()

    region = _published_text(
        item.get("region") or item.get("evidence", {}).get("region", ""),
        max_length=80,
        allow_blank=True,
    )
    market = _published_text(item.get("market", ""), max_length=80, allow_blank=True)
    if (
        region
        and market
        and _normalize_search_token(region) != _normalize_search_token(market)
    ):
        raise _catalog_publication_error()
    # The identity's market and source verification's region describe the same
    # explicitly supplied context; neither may contradict the other.
    region, market = region or market, market or region
    result = {
        "region": region,
        "key": key,
        "name": safe_name,
        "natural_servings": natural_servings,
        "market": market,
        "product_identifier": _published_text(
            item.get("product_identifier", ""), max_length=160, allow_blank=True
        ),
        "identity_url": _published_source(
            {"title": "Product identity", "url": item["identity_url"]}
        )["url"]
        if item.get("identity_url")
        else "",
        "provider_name": provider_name,
        "origin_type": origin_type,
        "servings": _published_decimal(
            item.get("servings", "1"),
            positive=True,
            maximum=1000,
        ),
        "serving_quantity": _published_decimal(
            item.get("serving_quantity", "1"),
            positive=True,
            maximum=100000,
        ),
        "serving_unit": serving_unit,
        "serving_label": _published_text(
            item.get("serving_label") or "one serving",
            max_length=120,
        ),
        "serving_weight_grams": _published_decimal(
            item.get("serving_weight_grams"),
            allow_null=True,
            positive=True,
            maximum=100000,
        ),
        "serving_volume_ml": _published_decimal(
            item.get("serving_volume_ml"),
            allow_null=True,
            positive=True,
            maximum=100000,
        ),
        "provenance": provenance,
        "confidence_score": confidence,
        "nutrients": safe_nutrients,
        "sources": safe_sources,
        "components": [
            _published_provider_item(component, depth=depth + 1)
            for component in components
        ],
    }

    research_status = item.get("evidence", {}).get("research_status", "not_recorded")
    if research_status not in {
        "found",
        "no_source_found",
        "failed",
        "not_attempted",
        "not_recorded",
    }:
        research_status = "not_recorded"
    result["evidence"] = nutrition_evidence(result, research_status=research_status)
    result["provenance"] = (
        "official"
        if result["evidence"]["status"]
        in {"official_verified", "source_backed_ai_components"}
        else "ai_estimate"
    )
    return result


def _shared_definition(*, item, components, estimate):
    definition = _definition(item, components)
    definition.update(
        {
            "estimation_provider": estimate["provider_name"],
            "estimation_model": estimate["provider_model"],
            "estimation_response_id": estimate["provider_response_id"],
        }
    )
    return definition


def _materialize_shared_item(*, item, estimate):
    components = []
    for order, component_item in enumerate(item.get("components", [])):
        child_food, child_version = _materialize_shared_item(
            item=component_item,
            estimate=estimate,
        )
        components.append(
            {
                "food_item": child_food,
                "food_version": child_version,
                "servings": _storage_decimal(
                    component_item.get("servings"),
                    decimal_places=4,
                    default="1",
                ),
                "order": order,
            }
        )

    from apps.foods.services import publish_shared_food

    return publish_shared_food(
        item=item,
        definition=_shared_definition(
            item=item, components=components, estimate=estimate
        ),
    )


def _shared_estimate_items(estimate):
    if (
        not isinstance(estimate.get("items"), list)
        or not estimate["items"]
        or len(estimate["items"]) > 20
    ):
        raise _catalog_publication_error()
    normalized = normalize_items(
        [_published_provider_item(item) for item in estimate["items"]]
    )
    index_tree(normalized)
    result = []
    for item in normalized:
        food, version = _materialize_shared_item(item=item, estimate=estimate)
        result.append(
            _catalog_food(
                version,
                servings=item.get("servings", "1"),
                key=item["key"],
            )
        )
    return result


def _semantic_food_identity(item):
    return (
        "".join(_identity_tokens(item.get("provider_name", ""))),
        "".join(_identity_tokens(item.get("name", ""))),
        item.get("origin_type") or FoodItem.OriginType.GENERIC,
    )


def _select_described_size(item, description):
    if item.get("origin_type") != FoodItem.OriginType.GENERIC:
        return
    # Require the size and food name in the same clause. Do not borrow the size
    # of another meal item, or reinterpret a branded marketed size.
    name_tokens = _identity_tokens(item.get("name", ""))
    for clause in re.split(r"[+;,.]|\band\b|\bplus\b", description, flags=re.I):
        tokens = _identity_tokens(clause)
        if not all(
            any(_token_similarity(token, candidate) >= 0.86 for candidate in tokens)
            for token in name_tokens
        ):
            continue
        size_key = _size_key(clause)
        if not size_key:
            continue
        option = next(
            (
                option
                for option in item.get("portion_options", [])
                if option["key"] == f"size:{size_key}"
            ),
            None,
        )
        if option:
            item["servings"] = _decimal_string(
                _decimal(item["servings"], default="1")
                * Decimal(option["serving_multiplier"])
            )
            item["selected_portion_key"] = option["key"]
        return


def create_proposal(
    *, owner, description, entry_date, before_apply=None, after_apply=None
):
    description = description.strip()
    resolution = resolve_catalog_matches(description=description, user=owner)
    holistic = bool(
        re.search(
            r"\b(?:ingredients|recipe|batch|made with|made of)\b|\d+\s*%",
            description,
            re.I,
        )
    )
    if holistic:
        resolution = {"matches": [], "unmatched_description": description}
    provider = None
    intent_name = ""
    if resolution["unmatched_description"]:
        provider = get_estimation_provider(owner)
        try:
            search_plan = None if holistic else provider.extract_intents(description)
        except (AttributeError, EstimationProviderError):
            search_plan = None
        if isinstance(search_plan, dict):
            intent_name = _brief_generated_meal_name(search_plan.get("name"))
        intents = _validated_search_intents(search_plan)
        if intents:
            resolution = resolve_catalog_intents(intents=intents, user=owner)
    matches = resolution["matches"]
    component_map = build_component_map(
        [match["food"].current_version_id for match in matches]
    )
    nutrient_cache = {}
    catalog_items = []
    used_catalog_keys = set()
    for match in matches:
        key = f"catalog-{match['food'].pk}"
        if key in used_catalog_keys:
            key = f"{key}-instance-{len(catalog_items)}"
        used_catalog_keys.add(key)
        catalog_items.append(
            _catalog_food(
                match["food"].current_version,
                servings=match["servings"],
                key=key,
                component_map=component_map,
                nutrient_cache=nutrient_cache,
            )
        )
    for match, item in zip(matches, catalog_items, strict=True):
        _select_described_size(item, match.get("raw_text") or description)
    if matches and not resolution["unmatched_description"]:
        confidence_values = [
            match["food"].current_version.confidence_score
            for match in matches
            if match["food"].current_version.confidence_score is not None
        ]
        with transaction.atomic():
            if before_apply is not None:
                before_apply()
            proposal = MealProposal.objects.create(
                owner=owner,
                description=description,
                entry_date=entry_date,
                name=(
                    intent_name
                    or (
                        matches[0]["food"].name
                        if len(matches) == 1
                        else description[:120]
                    )
                ),
                generator=MealProposal.Generator.CATALOG,
                provider_name="MacroMapper catalog",
                confidence_score=(
                    min(confidence_values) if confidence_values else None
                ),
                items=catalog_items,
            )
            create_proposal_revision(
                proposal=proposal,
                kind=MealProposalRevision.Kind.GENERATED,
                created_by=None,
            )
            if after_apply is not None:
                after_apply(proposal)
            return proposal

    provider = provider or get_estimation_provider(owner)
    estimate = provider.estimate(resolution["unmatched_description"] or description)
    with transaction.atomic():
        if before_apply is not None:
            before_apply()
        estimated_items = _shared_estimate_items(estimate)
        catalog_identities = {_semantic_food_identity(item) for item in catalog_items}
        estimated_items = [
            item
            for item in estimated_items
            if _semantic_food_identity(item) not in catalog_identities
        ]
        items = [*catalog_items, *estimated_items]
        confidence_values = [
            *[
                match["food"].current_version.confidence_score
                for match in matches
                if match["food"].current_version.confidence_score is not None
            ],
            estimate["confidence_score"],
        ]
        proposal = MealProposal.objects.create(
            owner=owner,
            description=description,
            entry_date=entry_date,
            name=intent_name or _brief_generated_meal_name(estimate["name"]),
            generator=MealProposal.Generator.OPENAI,
            provider_name=(
                f"MacroMapper catalog + {estimate['provider_name']}"
                if catalog_items
                else estimate["provider_name"]
            ),
            provider_model=estimate["provider_model"],
            provider_response_id=estimate["provider_response_id"],
            confidence_score=min(confidence_values),
            items=items,
        )
        create_proposal_revision(
            proposal=proposal,
            kind=MealProposalRevision.Kind.GENERATED,
            created_by=None,
        )
        if after_apply is not None:
            after_apply(proposal)
        return proposal


def positive_decimal(value, *, maximum=None):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as error:
        raise ValidationError("Supply a valid positive portion.") from error
    if (
        not number.is_finite()
        or number < Decimal("0.0001")
        or (maximum and number > maximum)
    ):
        raise ValidationError(
            "Supply a valid positive portion within the allowed range."
        )
    if number > Decimal("999999.9999"):
        raise ValidationError("The portion is too large.")
    return number


def index_tree(items):
    indexed = {}

    def visit(nodes, depth):
        if not nodes:
            return
        if depth > 4 or len(nodes) > (20 if depth == 0 else 30):
            raise ValidationError("Meal hierarchy exceeds its depth or item limit.")
        for node in nodes:
            key = node["key"]
            if key in indexed:
                raise ValidationError("Each meal ingredient must occur exactly once.")
            indexed[key] = (node, nodes)
            visit(node.get("components", []), depth + 1)

    visit(items, 0)
    return indexed


def apply_tree_operations(items, result):
    """Apply absolute edits, preserving stable keys and per-recipe child quantities."""
    indexed = index_tree(items)
    moves = result.get("reparentings") or []
    changed = False
    moved = set()
    for move in moves:
        key, parent_key = move.get("key"), move.get("parent_key")
        if key not in indexed or (parent_key is not None and parent_key not in indexed):
            raise ValidationError("Choose an existing ingredient and destination food.")
        if key in moved:
            raise ValidationError("Move each ingredient only once per correction.")
        moved.add(key)
        node, siblings = indexed[key]
        if parent_key in index_tree([node]):
            raise ValidationError("An ingredient cannot contain itself or its parent.")
        if parent_key is not None and not indexed[parent_key][0].get("components"):
            raise ValidationError(
                "Choose a composite food as the ingredient destination."
            )
        destination = (
            items
            if parent_key is None
            else indexed[parent_key][0].setdefault("components", [])
        )
        if destination is not siblings:
            if any(
                (
                    node.get("food_item_id")
                    and child.get("food_item_id") == node["food_item_id"]
                )
                or (
                    node.get("food_version_id")
                    and child.get("food_version_id") == node["food_version_id"]
                )
                for child in destination
            ):
                raise ValidationError(
                    "That ingredient already exists at the destination. Adjust its quantity or remove the duplicate first."
                )
            siblings.remove(node)
            destination.append(node)
            changed = True
            indexed = index_tree(items)

    excluded = set()
    fraction_targets = set()
    fraction_children = set()
    fractions = result.get("fraction_updates") or []
    for update in fractions:
        key = update.get("key")
        if key not in indexed or not indexed[key][0].get("components"):
            raise ValidationError("Choose an existing recipe for a consumed fraction.")
        if key in fraction_targets or key in fraction_children:
            raise ValidationError(
                "Supply one consumed fraction per recipe, without scaling its children."
            )
        fraction_targets.add(key)
        fraction = positive_decimal(update.get("fraction"), maximum=Decimal("1"))
        exemptions = set(update.get("excluded_keys") or [])
        if not exemptions.issubset(indexed) or key in exemptions:
            raise ValidationError(
                "Choose existing separate foods to exclude from the fraction."
            )
        descendants = set(index_tree(indexed[key][0]["components"]))
        if descendants & fraction_targets:
            raise ValidationError(
                "Apply a consumed fraction only once along an ingredient path."
            )
        fraction_children.update(descendants)
        if exemptions & descendants:
            raise ValidationError(
                "Move excluded ingredients outside the recipe before scaling it."
            )
        excluded.update(exemptions)
        indexed[key][0]["servings"] = str(fraction)
        changed = True

    updates = result.get("serving_updates") or []
    seen = set()
    for update in updates:
        key = update.get("key")
        if key in excluded:
            continue
        if key in fraction_targets or key in fraction_children:
            raise ValidationError(
                "Keep recipe quantities separate from its consumed fraction."
            )
        if key not in indexed:
            raise ValidationError("Choose an existing food for a quantity correction.")
        if key in seen:
            raise ValidationError("Supply one quantity correction per food.")
        seen.add(key)
        indexed[key][0]["servings"] = str(positive_decimal(update.get("servings")))
        changed = True

    for update in result.get("portion_updates") or []:
        key = update.get("key")
        if key in excluded:
            continue
        if key in fraction_targets or key in fraction_children:
            raise ValidationError(
                "Keep serving-size edits separate from a recipe fraction correction."
            )
        if key not in indexed:
            raise ValidationError(
                "Choose an existing food for a serving-size correction."
            )
        node = indexed[key][0]
        options = {option["key"]: option for option in node.get("portion_options", [])}
        selected = update.get("portion_key")
        if selected not in options:
            raise ValidationError("Choose an available portion option.")
        previous = node.get("selected_portion_key", "base")
        if selected.startswith("size:") and (
            previous.startswith("size:")
            or (
                previous == "base"
                and node.get("serving_unit")
                not in {"g", "oz", "ml", "fl_oz", "cup", "tbsp", "tsp"}
            )
        ):
            old = options.get(previous, {"serving_multiplier": "1"})
            count = positive_decimal(node["servings"]) / positive_decimal(
                old["serving_multiplier"]
            )
            node["servings"] = str(
                count * positive_decimal(options[selected]["serving_multiplier"])
            )
        node["selected_portion_key"] = selected
        changed = True

    # Remove descendants through their owning list, without leaving stale totals
    # when the last child of an existing composite was removed or moved.
    for key in result.get("remove_keys") or []:
        indexed = index_tree(items)
        if key not in indexed:
            raise ValidationError("Choose an existing ingredient to remove.")
        node, siblings = indexed[key]
        siblings.remove(node)
        changed = True
    index_tree(items)
    return changed


def _follow_up_identity(item):
    if item.get("food_item_id"):
        portion_key = item.get("selected_portion_key", "")
        return (
            "food_item",
            str(item["food_item_id"]),
            str(item.get("food_version_id")),
            portion_key if portion_key.startswith("size:") else "",
        )
    return _semantic_food_identity(item)


def _rekey_follow_up_item(item, *, key):
    item = deepcopy(item)
    item["key"] = key
    item["components"] = [
        _rekey_follow_up_item(component, key=f"{key}.{index}")
        for index, component in enumerate(item.get("components", []))
    ]
    return item


def _follow_up_search_intent(item):
    search = item.get("_catalog_search")
    if not isinstance(search, dict):
        search = {}
    provider_name = str(
        search.get("provider_name") or item.get("provider_name", "")
    ).strip()
    search_name = str(search.get("search_name") or item.get("name", "")).strip()
    raw_text = " ".join(
        value
        for value in (search_name, provider_name, item.get("serving_label", ""))
        if value
    )
    intents = _validated_search_intents(
        {
            "items": [
                {
                    "raw_text": raw_text,
                    "search_name": search_name,
                    "provider_name": provider_name,
                    "quantity": item.get("servings", search.get("quantity", 1)),
                    "defining_terms": search.get("defining_terms", []),
                    "aliases": search.get("aliases", []),
                }
            ]
        }
    )
    if not intents:
        return None
    intent = intents[0]
    selected = item.get("selected_portion_key", "")
    if selected.startswith("size:"):
        intent["requested_size_key"] = selected.removeprefix("size:")
    if (
        item.get("serving_unit") in {"item", "serving"}
        and item.get("serving_weight_grams") is not None
    ):
        intent["requested_serving_weight_grams"] = _published_decimal(
            item["serving_weight_grams"], positive=True, maximum=100000
        )
    return intent


@transaction.atomic
def apply_proposal_follow_up(
    *, proposal, owner, follow_up, items, result, entry_date=None, notes=None
):
    proposal = (
        MealProposal.objects.select_for_update()
        .prefetch_related("revisions")
        .get(pk=proposal.pk, owner=owner)
    )
    if proposal.status != MealProposal.Status.DRAFT:
        raise ValidationError("Accepted proposals cannot receive follow-up changes.")

    current_items = deepcopy(items)
    original_composites = {
        key
        for key, (node, _) in index_tree(current_items).items()
        if node.get("components")
    }
    operations_applied = apply_tree_operations(current_items, result)
    for key, (node, _) in index_tree(current_items).items():
        if key in original_composites and not node.get("components"):
            node["nutrients"] = {field: None for field in NUTRIENT_FIELDS}
    remove_keys = set(result.get("remove_keys") or [])
    serving_updates = result.get("serving_updates") or []
    retained_items = current_items

    # A newly added food is separately consumed at meal level. A matching
    # recipe ingredient must retain its full-recipe quantity and parent scope.
    retained_by_identity = {_follow_up_identity(item): item for item in retained_items}
    existing_identities = set(retained_by_identity)
    items_by_identity = dict(retained_by_identity)
    next_revision_number = len(proposal.revisions.all()) + 1
    foods = _visible_catalog_foods(owner)
    pending_additions = []
    merged_addition = False
    for index, item in enumerate(result.get("items_to_add") or []):
        intent = _follow_up_search_intent(item)
        catalog_match = (
            _resolve_catalog_intent(intent=intent, user=owner, foods=foods)
            if intent
            else None
        )
        if catalog_match:
            candidate_item = _catalog_food(
                catalog_match["food"].current_version,
                servings=item.get("servings", "1"),
            )
            requested_portion = item.get("selected_portion_key", "")
            natural_option = next(
                (
                    option
                    for option in candidate_item["portion_options"]
                    if option["key"] == requested_portion
                    and requested_portion.startswith("size:")
                ),
                None,
            )
            if natural_option is not None:
                # Provider servings count its declared natural size. Transfer that
                # count to the immutable catalog base without relying on wording
                # that canonical name normalization has already removed.
                candidate_item["servings"] = _decimal_string(
                    _decimal(item.get("servings"), default="1")
                    * Decimal(natural_option["serving_multiplier"])
                )
                candidate_item["selected_portion_key"] = requested_portion
            else:
                _select_described_size(
                    candidate_item,
                    f"{item.get('name', '')} {item.get('serving_label', '')}",
                )
            is_catalog_item = True
        else:
            candidate_item = deepcopy(item)
            candidate_item.pop("_catalog_search", None)
            is_catalog_item = False

        identity = _follow_up_identity(candidate_item)
        if identity in existing_identities:
            existing_item = items_by_identity[identity]
            existing_item["servings"] = str(
                _storage_decimal(
                    _decimal(existing_item["servings"], default="1")
                    + _decimal(candidate_item.get("servings"), default="1"),
                    decimal_places=4,
                    default="1",
                )
            )
            merged_addition = True
            continue
        existing_identities.add(identity)
        added_item = _rekey_follow_up_item(
            candidate_item,
            key=f"follow-up-{next_revision_number}-{index}",
        )
        pending_additions.append((is_catalog_item, added_item))
        items_by_identity[identity] = added_item

    if len(retained_items) + len(pending_additions) > 20:
        raise ValidationError("A proposal may contain at most 20 foods.")
    if not retained_items and not pending_additions:
        raise ValidationError("Keep at least one food in the proposal.")

    raw_additions = [item for is_catalog, item in pending_additions if not is_catalog]
    materialized_raw_additions = []
    if raw_additions:
        materialized_raw_additions = _shared_estimate_items(
            {
                "items": raw_additions,
                "provider_name": result.get("provider_name") or "",
                "provider_model": result.get("provider_model") or "",
                "provider_response_id": result.get("provider_response_id") or "",
            }
        )
    materialized_raw = iter(materialized_raw_additions)
    added_items = [
        item if is_catalog else next(materialized_raw)
        for is_catalog, item in pending_additions
    ]

    if (
        not operations_applied
        and not remove_keys
        and not serving_updates
        and not added_items
        and not merged_addition
    ):
        reviewed_fields = []
        if entry_date is not None and proposal.entry_date != entry_date:
            proposal.entry_date = entry_date
            reviewed_fields.append("entry_date")
        if notes is not None and proposal.notes != notes:
            proposal.notes = notes
            reviewed_fields.append("notes")
        if reviewed_fields:
            proposal.save(update_fields=[*reviewed_fields, "updated_at"])
        return {
            "applied": False,
            "message": "AI could not produce an applicable meal change from that request.",
            "proposal": proposal,
        }

    proposal.name = _brief_generated_meal_name(result.get("name") or proposal.name)
    if entry_date is not None:
        proposal.entry_date = entry_date
    if notes is not None:
        proposal.notes = notes
    # Restore or invalidate verification against the immutable definitions before
    # normalization can preserve direct verified parent values. Recipe fraction
    # changes alone keep evidence; ingredient/quantity changes clear it first.
    proposal.items = normalize_items(
        _apply_review_attribution(items=[*retained_items, *added_items], owner=owner)
    )
    proposal.generator = MealProposal.Generator.OPENAI
    provider_name = result.get("provider_name") or ""
    if (
        proposal.provider_name
        and provider_name
        and provider_name not in proposal.provider_name
    ):
        proposal.provider_name = f"{proposal.provider_name} + {provider_name}"[:80]
    elif not proposal.provider_name:
        proposal.provider_name = provider_name
    proposal.provider_model = result.get("provider_model") or proposal.provider_model
    proposal.provider_response_id = (
        result.get("provider_response_id") or proposal.provider_response_id
    )
    raw_confidence = result.get("confidence_score")
    if raw_confidence is not None:
        follow_up_confidence = _storage_decimal(
            raw_confidence,
            decimal_places=3,
        )
        proposal.confidence_score = (
            min(proposal.confidence_score, follow_up_confidence)
            if proposal.confidence_score is not None
            else follow_up_confidence
        )
    proposal.save(
        update_fields=[
            "name",
            "entry_date",
            "notes",
            "items",
            "generator",
            "provider_name",
            "provider_model",
            "provider_response_id",
            "confidence_score",
            "updated_at",
        ]
    )
    create_proposal_revision(
        proposal=proposal,
        kind=MealProposalRevision.Kind.AI_FOLLOW_UP,
        created_by=owner,
        follow_up=follow_up,
        message=result.get("message") or "",
    )
    return {
        "applied": True,
        "message": result.get("message") or "",
        "proposal": proposal,
    }


def _collect_catalog_pairs(items, pairs=None):
    pairs = pairs if pairs is not None else set()
    for item in items:
        if not isinstance(item, dict):
            continue
        food_item_id = item.get("food_item_id")
        version_id = item.get("food_version_id")
        if food_item_id and version_id:
            pairs.add((food_item_id, version_id))
        _collect_catalog_pairs(item.get("components", []), pairs=pairs)
    return pairs


def _visible_catalog_versions_map(*, owner, pairs, allowed_version_ids=()):
    if not pairs:
        return {}
    query = Q()
    for food_item_id, version_id in pairs:
        query |= Q(pk=version_id, food_item_id=food_item_id)
    visible = (
        Q(food_item__archived_at__isnull=True)
        | Q(
            food_item__scope=FoodItem.Scope.SHARED,
            food_item__merged_into__scope=FoodItem.Scope.SHARED,
            food_item__merged_into__archived_at__isnull=True,
            food_item__merged_into__isnull=False,
        )
    ) & (Q(food_item__scope=FoodItem.Scope.SHARED) | Q(food_item__owner=owner))
    if allowed_version_ids:
        visible |= Q(pk__in=allowed_version_ids)
    versions = (
        FoodItemVersion.objects.filter(query & visible)
        .select_related("food_item")
        .prefetch_related("sources")
    )
    return {(v.food_item_id, v.pk): v for v in versions}


def _visible_catalog_version(
    *, owner, item, allowed_version_ids=(), catalog_versions_map=None
):
    food_item_id = item.get("food_item_id")
    version_id = item.get("food_version_id")
    if not food_item_id or not version_id:
        return None
    if catalog_versions_map is not None:
        version = catalog_versions_map.get((food_item_id, version_id))
        if version is not None:
            return version
    queryset = FoodItemVersion.objects.filter(
        pk=version_id,
        food_item_id=food_item_id,
    )
    visible = (
        Q(food_item__archived_at__isnull=True)
        | Q(
            food_item__scope=FoodItem.Scope.SHARED,
            food_item__merged_into__scope=FoodItem.Scope.SHARED,
            food_item__merged_into__archived_at__isnull=True,
            food_item__merged_into__isnull=False,
        )
    ) & (Q(food_item__scope=FoodItem.Scope.SHARED) | Q(food_item__owner=owner))
    if version_id in allowed_version_ids:
        visible |= Q(pk=version_id)
    return queryset.filter(visible).select_related("food_item").first()


def _review_definition_changed(item, original):
    if any(
        not _matches_catalog_value(
            item.get("nutrients", {}).get(field),
            original.get("nutrients", {}).get(field),
            decimal_places=4,
        )
        for field in NUTRIENT_FIELDS
    ):
        return True
    children, previous = item.get("components", []), original.get("components", [])
    return len(children) != len(previous) or any(
        child["key"] != old["key"]
        or not _matches_catalog_value(
            child.get("servings"), old.get("servings"), decimal_places=4
        )
        or _review_definition_changed(child, old)
        for child, old in zip(children, previous)
    )


def secure_review_items(
    *,
    proposal,
    owner,
    items,
    allowed_version_ids=(),
    catalog_versions_map=None,
    component_map=None,
    nutrient_cache=None,
):
    """Keep provenance immutable while accepting quantity and nutrient edits."""

    if catalog_versions_map is None:
        pairs = _collect_catalog_pairs(proposal.items) | _collect_catalog_pairs(items)
        catalog_versions_map = _visible_catalog_versions_map(
            owner=owner,
            pairs=pairs,
            allowed_version_ids=allowed_version_ids,
        )

    if component_map is None:
        component_map = build_component_map(
            [version.pk for version in catalog_versions_map.values()]
        )
    if nutrient_cache is None:
        nutrient_cache = {}
    index_tree(items)
    existing = _items_by_key(proposal.items)

    def secure(item, *, depth=0):
        original = existing.get(item["key"])
        if original is None:
            if depth:
                raise ValidationError(
                    "New ingredients must be added as top-level catalog foods."
                )
            version = _visible_catalog_version(
                owner=owner,
                item=item,
                allowed_version_ids=allowed_version_ids,
                catalog_versions_map=catalog_versions_map,
            )
            if version is None:
                raise ValidationError(
                    "New proposal foods must come from your visible catalog."
                )
            result = _catalog_food(
                version,
                servings=item["servings"],
                key=item["key"],
                component_map=component_map,
                nutrient_cache=nutrient_cache,
            )
            aligned = _align_builder_item_keys(item, result)
            return secure_review_items(
                proposal=SimpleNamespace(items=[result]),
                owner=owner,
                items=[aligned],
                allowed_version_ids=allowed_version_ids,
                catalog_versions_map=catalog_versions_map,
                component_map=component_map,
                nutrient_cache=nutrient_cache,
            )[0]

        result = dict(original)
        result["portion_options"] = _portion_options(original)
        selected_portion_key = item["selected_portion_key"]
        if selected_portion_key not in {
            option["key"] for option in result["portion_options"]
        }:
            raise ValidationError("Choose an available portion option.")
        result["selected_portion_key"] = selected_portion_key
        result["servings"] = item["servings"]
        result["nutrients"] = item["nutrients"]
        requested_components = item.get("components", [])
        original_component_keys = set(existing)
        if any(
            component["key"] not in original_component_keys
            for component in requested_components
        ):
            raise ValidationError(
                "New ingredients must be added from the catalog, not inserted into a component tree."
            )
        result["components"] = [
            secure(component, depth=depth + 1) for component in requested_components
        ]
        if _review_definition_changed(result, original):
            result["evidence"] = {
                **original.get("evidence", {}),
                "status": "user_modified_estimate",
                "nutrients": {},
            }

        if original.get("components") and not result["components"]:
            result["nutrients"] = {field: None for field in NUTRIENT_FIELDS}
        return result

    reviewed = normalize_items([secure(item) for item in items])
    return _apply_review_attribution(
        items=reviewed,
        owner=owner,
        allowed_version_ids=allowed_version_ids,
        catalog_versions_map=catalog_versions_map,
        component_map=component_map,
        nutrient_cache=nutrient_cache,
    )


def _align_builder_item_keys(requested, canonical):
    if requested.get("food_version_id") != canonical.get("food_version_id"):
        raise ValidationError("Meal foods must come from your visible catalog.")
    requested_components = requested.get("components", [])
    canonical_components = canonical.get("components", [])
    aligned = deepcopy(requested)
    aligned["key"] = canonical["key"]
    aligned_components = []
    canonical_index = 0
    for requested_component in requested_components:
        while canonical_index < len(canonical_components):
            canonical_component = canonical_components[canonical_index]
            canonical_index += 1
            if requested_component.get("food_version_id") == canonical_component.get(
                "food_version_id"
            ):
                aligned_components.append(
                    _align_builder_item_keys(requested_component, canonical_component)
                )
                break
        else:
            raise ValidationError("Meal components no longer match the catalog.")
    aligned["components"] = aligned_components
    return aligned


def secure_builder_items(
    *, owner, items, allowed_version_ids=(), catalog_versions_map=None
):
    if catalog_versions_map is None:
        pairs = _collect_catalog_pairs(items)
        catalog_versions_map = _visible_catalog_versions_map(
            owner=owner,
            pairs=pairs,
            allowed_version_ids=allowed_version_ids,
        )

    canonical_items = []
    aligned_items = []
    component_map = build_component_map(
        [version.pk for version in catalog_versions_map.values()]
    )
    nutrient_cache = {}
    for item in items:
        version = _visible_catalog_version(
            owner=owner,
            item=item,
            allowed_version_ids=allowed_version_ids,
            catalog_versions_map=catalog_versions_map,
        )
        if version is None:
            raise ValidationError("Meal foods must come from your visible catalog.")
        canonical = _catalog_food(
            version,
            servings=item["servings"],
            key=item["key"],
            component_map=component_map,
            nutrient_cache=nutrient_cache,
        )
        canonical_items.append(canonical)
        aligned_items.append(_align_builder_item_keys(item, canonical))
    return secure_review_items(
        proposal=SimpleNamespace(items=canonical_items),
        owner=owner,
        items=aligned_items,
        allowed_version_ids=allowed_version_ids,
        catalog_versions_map=catalog_versions_map,
        component_map=component_map,
        nutrient_cache=nutrient_cache,
    )


def prepare_builder_proposal(
    *, owner, entry_date, name, notes, items, allowed_version_ids=()
):
    secured_items = secure_builder_items(
        owner=owner,
        items=items,
        allowed_version_ids=allowed_version_ids,
    )
    default_name = " & ".join(item["name"] for item in secured_items[:3])
    return dict(
        owner=owner,
        description="",
        entry_date=entry_date,
        name=_brief_generated_meal_name(name or default_name or "Meal"),
        notes=notes,
        generator=MealProposal.Generator.CATALOG,
        provider_name="MacroMapper catalog",
        items=secured_items,
    )


@transaction.atomic
def create_builder_proposal(
    *, owner, entry_date, name, notes, items, allowed_version_ids=()
):
    proposal = MealProposal.objects.create(
        **prepare_builder_proposal(
            owner=owner,
            entry_date=entry_date,
            name=name,
            notes=notes,
            items=items,
            allowed_version_ids=allowed_version_ids,
        )
    )
    if proposal.items:
        create_proposal_revision(
            proposal=proposal,
            kind=MealProposalRevision.Kind.GENERATED,
            created_by=owner,
        )
    return proposal


def _definition(item, components):
    nutrients = {
        field: _storage_decimal(value, decimal_places=4)
        for field in NUTRIENT_FIELDS
        if (value := item.get("nutrients", {}).get(field)) is not None
    }
    confidence = item.get("confidence_score")
    return {
        "serving_quantity": _storage_decimal(
            item.get("serving_quantity"), decimal_places=3, default="1"
        ),
        "serving_unit": item.get("serving_unit") or "serving",
        "serving_label": item.get("serving_label") or "one serving",
        "natural_servings": item.get("natural_servings", []),
        "serving_weight_grams": (
            _storage_decimal(item.get("serving_weight_grams"), decimal_places=3)
            if item.get("serving_weight_grams") is not None
            else None
        ),
        "serving_volume_ml": (
            _storage_decimal(item.get("serving_volume_ml"), decimal_places=3)
            if item.get("serving_volume_ml") is not None
            else None
        ),
        "provenance": item.get("provenance") or FoodItemVersion.Provenance.AI_ESTIMATE,
        "confidence_score": (
            _storage_decimal(confidence, decimal_places=3)
            if confidence is not None
            else None
        ),
        "nutrients": nutrients,
        "evidence": item.get("evidence", {}),
        "sources": [
            {
                "title": source["title"],
                "provider": source.get("provider", ""),
                "url": source["url"],
                "accessed_on": source.get("accessed_on"),
                "is_official": source.get("is_official"),
                "evidence": source.get("evidence", {}),
            }
            for source in item.get("sources", [])
        ],
        "components": components,
    }


def _matches_catalog_nutrients(
    item, version, *, component_map=None, nutrient_cache=None
):
    catalog_nutrients = _effective_nutrients(
        version,
        component_map=component_map,
        nutrient_cache=nutrient_cache,
    )
    requested_nutrients = item.get("nutrients", {})
    for field in NUTRIENT_FIELDS:
        catalog_value = catalog_nutrients.get(field)
        requested_value = requested_nutrients.get(field)
        if catalog_value is None or requested_value is None:
            if catalog_value is not None or requested_value is not None:
                return False
            continue
        if _storage_decimal(catalog_value, decimal_places=4) != _storage_decimal(
            requested_value, decimal_places=4
        ):
            return False
    return True


def _matches_catalog_value(value, stored, *, decimal_places):
    if value is None or stored is None:
        return value is None and stored is None
    return _storage_decimal(value, decimal_places=decimal_places) == _storage_decimal(
        stored, decimal_places=decimal_places
    )


def _matches_catalog_tree(item, version, *, component_map=None, nutrient_cache=None):
    if component_map is None:
        component_map = build_component_map([version.pk])
    if nutrient_cache is None:
        nutrient_cache = {}
    if not _matches_catalog_nutrients(
        item,
        version,
        component_map=component_map,
        nutrient_cache=nutrient_cache,
    ):
        return False
    if not _matches_catalog_value(
        item.get("serving_quantity"),
        version.serving_quantity,
        decimal_places=3,
    ):
        return False
    if item.get("serving_unit") != version.serving_unit:
        return False
    if item.get("serving_label", "") != version.serving_label:
        return False
    if not _matches_catalog_value(
        item.get("serving_weight_grams"),
        version.serving_weight_grams,
        decimal_places=3,
    ):
        return False
    if not _matches_catalog_value(
        item.get("serving_volume_ml"),
        version.serving_volume_ml,
        decimal_places=3,
    ):
        return False

    if clean_natural_servings(
        item.get("natural_servings", [])
    ) != clean_natural_servings(version.natural_servings):
        return False
    requested_components = item.get("components", [])
    catalog_components = component_map.get(version.pk, ())
    if len(requested_components) != len(catalog_components):
        return False
    for requested, catalog in zip(
        requested_components, catalog_components, strict=True
    ):
        if requested.get("food_item_id") != catalog.child_version.food_item_id:
            return False
        if requested.get("food_version_id") != catalog.child_version_id:
            return False
        if not _matches_catalog_value(
            requested.get("servings"), catalog.servings, decimal_places=4
        ):
            return False
        if not _matches_catalog_tree(
            requested,
            catalog.child_version,
            component_map=component_map,
            nutrient_cache=nutrient_cache,
        ):
            return False
    return True


def _apply_review_attribution(
    *,
    items,
    owner,
    allowed_version_ids=(),
    catalog_versions_map=None,
    component_map=None,
    nutrient_cache=None,
):
    if catalog_versions_map is None:
        pairs = _collect_catalog_pairs(items)
        catalog_versions_map = _visible_catalog_versions_map(
            owner=owner,
            pairs=pairs,
            allowed_version_ids=allowed_version_ids,
        )

    if component_map is None:
        component_map = build_component_map(
            [version.pk for version in catalog_versions_map.values()]
        )
    if nutrient_cache is None:
        nutrient_cache = {}

    def annotate(item):
        item = dict(item)
        item["components"] = [
            annotate(component) for component in item.get("components", [])
        ]
        version = _visible_catalog_version(
            owner=owner,
            item=item,
            allowed_version_ids=allowed_version_ids,
            catalog_versions_map=catalog_versions_map,
        )
        modified = version is not None and not _matches_catalog_tree(
            item,
            version,
            component_map=component_map,
            nutrient_cache=nutrient_cache,
        )
        item["is_user_modified"] = modified
        if modified:
            item["provenance"] = FoodItemVersion.Provenance.USER_MODIFIED_ESTIMATE
            item["source_kind"] = "user_modified_estimate"
            item["confidence_score"] = None
            item["evidence"] = {
                **version_evidence(version),
                "status": "user_modified_estimate",
                "nutrients": {},
                "confidence": {"model": None, "evidence": None, "combined": None},
            }
        elif version is not None:
            item["evidence"] = version_evidence(version)
            item["provenance"] = version.provenance
            item["source_kind"] = _source_kind(version.provenance)
            item["confidence_score"] = (
                str(version.confidence_score)
                if version.confidence_score is not None
                else None
            )
        return item

    return [annotate(item) for item in items]


def _matches_materialized_components(version, components):
    catalog_components = list(
        version.components.select_related("child_version__food_item").all()
    )
    if len(components) != len(catalog_components):
        return False
    for materialized, catalog in zip(components, catalog_components, strict=True):
        if materialized["food_version"].pk != catalog.child_version_id:
            return False
        if not _matches_catalog_value(
            materialized["servings"], catalog.servings, decimal_places=4
        ):
            return False
    return True


def _materialize_item(
    *, owner, item, allowed_version_ids=(), catalog_versions_map=None
):
    if catalog_versions_map is None:
        pairs = _collect_catalog_pairs([item])
        catalog_versions_map = _visible_catalog_versions_map(
            owner=owner,
            pairs=pairs,
            allowed_version_ids=allowed_version_ids,
        )

    components = []
    for order, component_item in enumerate(item.get("components", [])):
        child_food, child_version = _materialize_item(
            owner=owner,
            item=component_item,
            allowed_version_ids=allowed_version_ids,
            catalog_versions_map=catalog_versions_map,
        )
        components.append(
            {
                "food_item": child_food,
                "food_version": child_version,
                "servings": _storage_decimal(
                    component_item.get("servings"),
                    decimal_places=4,
                    default="1",
                ),
                "order": order,
            }
        )

    catalog_version = _visible_catalog_version(
        owner=owner,
        item=item,
        allowed_version_ids=allowed_version_ids,
        catalog_versions_map=catalog_versions_map,
    )
    if (
        catalog_version is not None
        and _matches_catalog_tree(item, catalog_version)
        and _matches_materialized_components(catalog_version, components)
    ):
        return catalog_version.food_item, catalog_version

    origin_type = item.get("origin_type") or FoodItem.OriginType.GENERIC
    provider_name = item.get("provider_name", "")
    if (
        origin_type
        in {
            FoodItem.OriginType.BRANDED,
            FoodItem.OriginType.RESTAURANT,
        }
        and not provider_name.strip()
    ):
        origin_type = FoodItem.OriginType.GENERIC
    definition = _definition(item, components)
    if catalog_version is not None:
        definition["provenance"] = FoodItemVersion.Provenance.USER_MODIFIED_ESTIMATE
        definition["confidence_score"] = None
        definition["derived_from"] = catalog_version
        definition["estimation_provider"] = catalog_version.estimation_provider
        definition["estimation_model"] = catalog_version.estimation_model
        definition["estimation_response_id"] = catalog_version.estimation_response_id
    food = create_food_item(
        name=item["name"],
        scope=FoodItem.Scope.PERSONAL,
        origin_type=origin_type,
        provider_name=provider_name,
        owner=owner,
        market=item.get("market", ""),
        product_identifier=item.get("product_identifier", ""),
        identity_url=item.get("identity_url", ""),
        definition=definition,
        created_by=owner,
    )
    return food, food.current_version


def _materialize_meal_items(
    *, items, owner, catalog_versions_map, allowed_version_ids=()
):
    item_inputs = []
    for order, item in enumerate(items):
        food, version = _materialize_item(
            owner=owner,
            item=item,
            allowed_version_ids=allowed_version_ids,
            catalog_versions_map=catalog_versions_map,
        )
        item_inputs.append(
            {
                "food_item": food,
                "food_version": version.pk,
                "selected_portion_key": item.get("selected_portion_key", "base"),
                "portion_selections": item,
                "servings": _storage_decimal(
                    item.get("servings"), decimal_places=4, default="1"
                ),
                "order": order,
            }
        )
    return item_inputs


def saved_meal_version_ids(meal):
    version_ids = set(meal.items.values_list("food_version_id", flat=True))

    def collect(components):
        for component in components:
            version_id = component.get("food_version_id")
            if version_id:
                version_ids.add(version_id)
            collect(component.get("components", []))

    for snapshot in meal.items.values_list("component_snapshot", flat=True):
        collect(snapshot or [])
    return version_ids


def save_draft(actor, data, meal=None):
    """Save a reviewed draft for its actor without a reverse service dependency."""
    if meal is not None:
        require_meal_owner(actor, meal)
    else:
        data = {"name": "", "notes": "", **data}
    return save_meal_draft(owner=actor, meal=meal, **data)


@transaction.atomic
def save_meal_draft(*, owner, meal, entry_date, name, notes, items):
    if meal is not None:
        meal = MealEntry.objects.select_for_update().get(pk=meal.pk, owner=owner)
    allowed_version_ids = saved_meal_version_ids(meal) if meal is not None else set()
    pairs = _collect_catalog_pairs(items)
    catalog_versions_map = _visible_catalog_versions_map(
        owner=owner,
        pairs=pairs,
        allowed_version_ids=allowed_version_ids,
    )
    secured_items = secure_builder_items(
        owner=owner,
        items=items,
        allowed_version_ids=allowed_version_ids,
        catalog_versions_map=catalog_versions_map,
    )
    reviewed_items = _apply_review_attribution(
        items=secured_items,
        owner=owner,
        allowed_version_ids=allowed_version_ids,
        catalog_versions_map=catalog_versions_map,
    )
    item_inputs = _materialize_meal_items(
        items=reviewed_items,
        owner=owner,
        catalog_versions_map=catalog_versions_map,
        allowed_version_ids=allowed_version_ids,
    )

    if meal is None:
        meal = MealEntry.objects.create(
            owner=owner,
            entry_date=entry_date,
            name=name or "",
            notes=notes,
        )
        if not meal.name:
            meal.name = default_meal_name(meal)
            meal.save(update_fields=["name"])
    else:
        meal.entry_date = entry_date
        meal.name = name
        meal.notes = notes
        meal.save(update_fields=["entry_date", "name", "notes", "updated_at"])
    replace_meal_items(meal_entry=meal, item_inputs=item_inputs)
    return meal


@transaction.atomic
def accept_reviewed_proposal(actor, proposal):
    proposal = _locked_proposal(actor, proposal)
    if proposal.status != MealProposal.Status.DRAFT:
        raise ValidationError("This proposal has already been accepted.")
    pairs = _collect_catalog_pairs(proposal.items)
    catalog_versions_map = _visible_catalog_versions_map(
        owner=proposal.owner,
        pairs=pairs,
    )
    items = _apply_review_attribution(
        items=normalize_items(proposal.items),
        owner=proposal.owner,
        catalog_versions_map=catalog_versions_map,
    )
    if not items:
        raise ValidationError("Add at least one food before saving this meal.")

    adjustment_requests = list(
        proposal.revisions.filter(kind=MealProposalRevision.Kind.AI_FOLLOW_UP)
        .exclude(follow_up="")
        .order_by("revision_number", "id")
        .values_list("follow_up", flat=True)
    )
    context_sections = []
    if proposal.description.strip():
        context_sections.append(f"Estimated from: {proposal.description}")
    if adjustment_requests:
        context_sections.append(
            "AI adjustments:\n"
            + "\n".join(f"- {request}" for request in adjustment_requests)
        )
    saved_context = "\n\n".join(context_sections)
    notes = "\n\n".join(
        section for section in (proposal.notes.strip(), saved_context) if section
    )

    meal = MealEntry.objects.create(
        owner=proposal.owner,
        entry_date=proposal.entry_date,
        name=proposal.name,
        notes=notes,
    )
    item_inputs = _materialize_meal_items(
        items=items, owner=proposal.owner, catalog_versions_map=catalog_versions_map
    )
    replace_meal_items(meal_entry=meal, item_inputs=item_inputs)
    proposal.items = items
    proposal.status = MealProposal.Status.ACCEPTED
    proposal.accepted_meal = meal
    proposal.accepted_at = timezone.now()
    proposal.save(
        update_fields=["items", "status", "accepted_meal", "accepted_at", "updated_at"]
    )
    create_proposal_revision(
        proposal=proposal,
        kind=MealProposalRevision.Kind.ACCEPTED,
        created_by=proposal.owner,
    )
    return meal


@contextmanager
def adjust_meal(owner, data, *, meal=None, get_provider=None):
    """Yield an adjustment for review and keep its draft only on builder success."""
    get_provider = get_provider or get_estimation_provider
    proposal = build_adjustment_proposal(owner, data, meal)
    keep_proposal = False
    try:
        result = get_provider(owner).follow_up(
            original_description="",
            meal_name=proposal.name,
            items=proposal.items,
            follow_up=data["adjustment"],
        )
        outcome = apply_proposal_follow_up(
            proposal=proposal,
            owner=owner,
            follow_up=data["adjustment"],
            items=proposal.items,
            result=result,
        )
        outcome["proposal"].refresh_from_db()
        yield outcome
        keep_proposal = meal is None
    finally:
        # The view serializes while the proposal and its revisions still exist.
        if not keep_proposal:
            proposal.delete()


def proposals_for(actor):
    return (
        MealProposal.objects.filter(owner=actor)
        .select_related("accepted_meal")
        .prefetch_related("revisions")
    )


def require_proposal_owner(actor, proposal):
    # Follow-ups can span a provider call, so the caller's copy can be stale.
    if not proposals_for(actor).filter(pk=proposal.pk).exists():
        raise PermissionDenied("Proposal unavailable.")


def _locked_proposal(actor, proposal):
    current = MealProposal.objects.select_for_update().get(pk=proposal.pk)
    if current.owner_id != actor.pk:
        raise PermissionDenied("Proposal unavailable.")
    return current


def estimate_proposal(actor, data, *, before_apply=None, after_apply=None):
    return create_proposal(
        owner=actor,
        description=data["description"],
        entry_date=data["entry_date"],
        before_apply=before_apply,
        after_apply=after_apply,
    )


@transaction.atomic
def update_proposal(actor, proposal, data):
    proposal = _locked_proposal(actor, proposal)
    data = validate_proposal_data(actor, dict(data), proposal)
    for field, value in data.items():
        setattr(proposal, field, value)
    proposal.save()
    create_proposal_revision(
        proposal=proposal,
        kind=MealProposalRevision.Kind.USER_REVIEWED,
        created_by=actor,
    )
    return proposal


@transaction.atomic
def delete_proposal(actor, proposal):
    proposal = _locked_proposal(actor, proposal)
    if proposal.status != MealProposal.Status.DRAFT:
        raise APIValidationError("Accepted proposals cannot be deleted.")
    proposal.delete()


def apply_follow_up(actor, proposal, data, result):
    require_proposal_owner(actor, proposal)
    return apply_proposal_follow_up(
        proposal=proposal,
        owner=actor,
        follow_up=data["follow_up"],
        notes=data.get("notes", proposal.notes),
        entry_date=data.get("entry_date", proposal.entry_date),
        items=data["items"],
        result=result,
    )


def follow_up_proposal(actor, proposal, data, *, get_provider=None):
    require_proposal_owner(actor, proposal)
    result = (get_provider or get_estimation_provider)(actor).follow_up(
        original_description=proposal.description,
        meal_name=data["name"],
        items=data["items"],
        follow_up=data["follow_up"],
    )
    return apply_follow_up(actor, proposal, data, result)


@transaction.atomic
def build_adjustment_proposal(actor, data, meal=None):
    if meal is not None:
        from apps.meals.models import MealEntry

        meal = MealEntry.objects.select_for_update().get(pk=meal.pk)
        require_meal_owner(actor, meal)
    return create_builder_proposal(
        owner=actor,
        entry_date=data["entry_date"],
        name=data.get("name", ""),
        notes=data.get("notes", ""),
        items=data["items"],
        allowed_version_ids=saved_meal_version_ids(meal) if meal else (),
    )


def validate_proposal_data(actor, attrs, instance=None):
    if instance is not None:
        if instance.status != MealProposal.Status.DRAFT:
            raise APIValidationError("Accepted proposals cannot be edited.")
        attrs.pop("description", None)
        if "items" in attrs:
            try:
                attrs["items"] = secure_review_items(
                    proposal=instance,
                    owner=actor,
                    items=attrs["items"],
                )
            except DjangoValidationError:
                raise APIValidationError(
                    "Proposal edits could not be validated."
                ) from None
    return attrs
