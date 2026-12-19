"""Diary, nutrition and actor-scoped meal services shared by REST and MCP."""

from collections import defaultdict
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Prefetch
from django.utils.dateparse import parse_date
from rest_framework.exceptions import PermissionDenied
from rest_framework.exceptions import ValidationError as APIValidationError

from apps.foods.models import FoodItem, FoodItemVersion
from apps.foods.nutrients import NUTRIENT_FIELDS, NUTRIENT_METADATA
from apps.foods.portions import portion_options_for_version
from apps.foods.services import build_ingredient_map

from .ingredients import ingredient_nutrients, serving_nutrients
from .models import (
    MAX_MEAL_ITEMS,
    MAX_MEAL_NOTES,
    DayCompletion,
    MealCategory,
    MealEntry,
    MealIngredient,
    MealItem,
)


def default_meal_title(meal):
    """Choose a title after inserting the meal inside its save transaction."""
    # The insert acquires SQLite's write lock before we read existing titles.
    existing_titles = list(
        MealEntry.objects.filter(
            owner_id=meal.owner_id, entry_date=meal.entry_date, category=meal.category
        )
        .exclude(pk=meal.pk)
        .values_list("title", flat=True)
    )
    entry_number = len(existing_titles)
    titles_in_use = set(existing_titles)
    while f"Meal-{entry_number:02d}" in titles_in_use:
        entry_number += 1
    return f"Meal-{entry_number:02d}"


def _effective_nutrients(
    version, visited=None, *, ingredient_map=None, nutrient_cache=None
):
    visited = set(visited or ())
    if version.pk in visited:
        return {field: None for field in NUTRIENT_FIELDS}
    if ingredient_map is None:
        ingredient_map = build_ingredient_map([version.pk])
    if nutrient_cache is None:
        nutrient_cache = {}
    cache_key = (version.pk, frozenset(visited))
    if cache_key in nutrient_cache:
        return nutrient_cache[cache_key]
    path = visited | {version.pk}

    children = [
        (
            ingredient.servings,
            _effective_nutrients(
                ingredient.ingredient,
                path,
                ingredient_map=ingredient_map,
                nutrient_cache=nutrient_cache,
            ),
        )
        for ingredient in ingredient_map.get(version.pk, ())
    ]
    result = serving_nutrients(
        version, version.preferred_evidence if children else None, children
    )
    nutrient_cache[cache_key] = result
    return result


def _prepare_ingredients(
    item,
    version,
    ingredient_map,
    levels,
    *,
    selection,
    adjustment=None,
    parent=None,
    path=(),
):
    """Build the reviewed tree, or the pinned recipe when no adjustment was made."""
    if version.pk in path:
        raise APIValidationError({"meal_items": "Ingredients cannot form a cycle."})
    selections = selection.get("ingredients", [])
    ingredients = (
        adjustment["ingredients"]
        if adjustment is not None
        else ingredient_map.get(version.pk, ())
    )
    portions = []
    for position, ingredient in enumerate(ingredients):
        child = (
            ingredient["version"] if adjustment is not None else ingredient.ingredient
        )
        selected = selections[position] if position < len(selections) else {}
        key = selected.get("portion_key", "base")
        if key != "base" and key not in {
            option["key"] for option in portion_options_for_version(child)
        }:
            raise APIValidationError(
                {"meal_items": "Choose a valid ingredient portion."}
            )
        food = child.food_item
        if (
            food.visibility == FoodItem.Visibility.PRIVATE
            and food.owner_id != item.meal_entry.owner_id
        ):
            raise APIValidationError(
                {"meal_items": "This ingredient is not available."}
            )
        row = MealIngredient(
            meal_item=item,
            food_version_evidence=child.evidence_for(
                selected.get("nutrient_provenance")
            ),
            parent=parent,
            position=position,
            portion_key=key,
            servings=ingredient["servings"]
            if adjustment is not None
            else ingredient.servings,
            is_user_modified=ingredient["modified"]
            if adjustment is not None
            else False,
        )
        levels[len(path)].append(row)
        children = _prepare_ingredients(
            item,
            child,
            ingredient_map,
            levels,
            selection=selected,
            adjustment=ingredient if adjustment is not None else None,
            parent=row,
            path=(*path, version.pk),
        )
        requested = ingredient["nutrients"] if row.is_user_modified else None
        portions.append(ingredient_nutrients(row, children, requested))
    return portions


@transaction.atomic
def replace_meal_items(*, meal_entry, item_inputs, append=False):
    requested_version_ids = [
        item["food_version_id"] for item in item_inputs if "food_version_id" in item
    ]
    pinned_versions = {
        version.pk: version
        for version in FoodItemVersion.objects.filter(pk__in=requested_version_ids)
        .select_related("food_item")
        .prefetch_related("evidence_records")
    }
    current_versions = {
        version.food_item_id: version
        for version in FoodItemVersion.objects.filter(
            food_item_id__in=[item["food_item"].pk for item in item_inputs],
            current_for_food_item__isnull=False,
        )
        .select_related("food_item")
        .prefetch_related("evidence_records")
    }
    # A quantity-only PATCH references a saved version and omits the full draft.
    # Preserve that portion's adjustments and the evidence originally used.
    retained = {
        (item["position"], item["food_version_id"])
        for item in item_inputs
        if "food_version_id" in item and "portion_selections" not in item
    }
    previous = {}
    if retained:
        previous = {
            (row.position, row.food_version_id): row
            for row in meal_entry.meal_items.select_related("food_version_evidence")
            if (row.position, row.food_version_id) in retained
        }
    if not append:
        meal_entry.meal_items.exclude(
            pk__in=[row.pk for row in previous.values()]
        ).delete()
    ingredient_map = build_ingredient_map(
        [
            version.pk
            for version in [*pinned_versions.values(), *current_versions.values()]
        ]
    )
    levels = defaultdict(list)

    for item_input in item_inputs:
        food_item = item_input["food_item"]
        version_id = item_input.get("food_version_id")
        version = pinned_versions.get(version_id) or current_versions[food_item.pk]
        servings = item_input["servings"]
        selections = item_input.get("portion_selections", {})
        adjustment = item_input.get("adjustment")
        prior = previous.get((item_input["position"], version_id))
        if prior:
            for field in NUTRIENT_FIELDS:
                amount = getattr(prior, field)
                if amount is not None:
                    setattr(prior, field, amount / prior.servings * servings)
            prior.servings = servings
            prior.save(update_fields=["servings", *NUTRIENT_FIELDS])
            continue

        evidence = version.evidence_for(selections.get("nutrient_provenance"))
        item = MealItem(
            meal_entry=meal_entry,
            is_user_modified=adjustment is not None,
            food_version_evidence=evidence,
            servings=servings,
            position=item_input["position"],
            portion_key=item_input.get("portion_key", "base"),
        )
        portions = _prepare_ingredients(
            item,
            version,
            ingredient_map,
            levels,
            selection=selections,
            adjustment=adjustment,
        )
        amounts = (
            adjustment["nutrients"]
            if adjustment is not None
            else serving_nutrients(version, evidence, portions)
        )
        for field, amount in amounts.items():
            if amount is not None:
                setattr(item, field, amount * servings)
        item.save()

    # Each level gets its database IDs before the next level references it.
    for rows in levels.values():
        MealIngredient.objects.bulk_create(rows)


def is_day_complete(owner, entry_date):
    return DayCompletion.objects.filter(owner=owner, entry_date=entry_date).exists()


def _lock_diary(owner):
    # Even an empty day has to serialize completion with the first meal or snack.
    get_user_model().objects.select_for_update().only("pk").get(pk=owner.pk)


@transaction.atomic
def set_day_completion(owner, *, entry_date, is_complete):
    _lock_diary(owner)
    if is_complete:
        DayCompletion.objects.get_or_create(owner=owner, entry_date=entry_date)
    else:
        DayCompletion.objects.filter(owner=owner, entry_date=entry_date).delete()
    return {"entry_date": entry_date, "is_complete": is_complete}


def daily_totals(meals):
    items = [item for meal in meals for item in meal.meal_items.all()]
    return [
        {
            "key": key,
            "name": metadata["name"],
            "unit": metadata["unit"],
            "amount": (
                sum(
                    (
                        getattr(item, key)
                        for item in items
                        if getattr(item, key) is not None
                    ),
                    Decimal("0"),
                )
                if any(getattr(item, key) is not None for item in items)
                else None
            ),
        }
        for key, metadata in NUTRIENT_METADATA.items()
    ]


def diary_items():
    return MealItem.objects.select_related(
        "food_version_evidence__food_version__food_item"
    ).prefetch_related(
        "food_version_evidence__sources",
        Prefetch(
            "ingredients",
            queryset=MealIngredient.objects.select_related(
                "food_version_evidence__food_version__food_item"
            ).prefetch_related("food_version_evidence__sources"),
        ),
    )


def meals_for(actor, query=None):
    query = query or {}
    queryset = (
        MealEntry.objects.filter(owner=actor)
        .prefetch_related(
            Prefetch(
                "meal_items",
                queryset=diary_items(),
            )
        )
        .select_related("owner")
    )
    if unsupported := query.keys() - {"entry_date", "format"}:
        raise APIValidationError({key: "Unsupported filter." for key in unsupported})
    requested_date = query.get("entry_date")
    if requested_date is not None:
        try:
            parsed_date = parse_date(requested_date)
        except ValueError:
            parsed_date = None
        if parsed_date is None:
            raise APIValidationError(
                {"entry_date": "Supply a valid date in YYYY-MM-DD format."}
            )
        queryset = queryset.filter(entry_date=parsed_date)
    return queryset


def require_meal_owner(actor, meal):
    if not MealEntry.objects.filter(pk=meal.pk, owner=actor).exists():
        raise PermissionDenied("Meal unavailable.")


# A missing field means append. A reviewed empty day is explicitly null.
UNREVIEWED_SNACK_NOTES = object()


class StaleMealEntry(APIValidationError):
    status_code = 409

    def __init__(
        self,
        message="This entry changed while you were editing. Close this draft and reopen it to review the latest foods and notes.",
    ):
        super().__init__({"detail": message})


def _validate_meal_size(count):
    if count > MAX_MEAL_ITEMS:
        raise APIValidationError(
            {"meal_items": f"A meal may contain at most {MAX_MEAL_ITEMS} foods."}
        )


def _validate_snack_notes(notes):
    if len(notes) > MAX_MEAL_NOTES:
        raise APIValidationError(
            {
                "notes": f"Shorten the day's snack notes to {MAX_MEAL_NOTES:,} characters."
            }
        )


def _append_snacks(target, source, item_inputs, notes):
    """Append a new log or move an entire entry without rebuilding saved portions."""
    if source is not None and item_inputs is not None:
        replace_meal_items(meal_entry=source, item_inputs=item_inputs)

    existing = list(target.meal_items.order_by("position"))
    count = len(item_inputs) if item_inputs is not None else source.meal_items.count()
    _validate_meal_size(len(existing) + count)
    # Direct API entries may have sparse positions. Compact them before appending.
    for position, item in enumerate(existing):
        if item.position != position:
            item.position = position
            item.save(update_fields=["position"])
    offset = len(existing)
    if source is None:
        ordered = sorted(item_inputs, key=lambda item: item["position"])
        additions = [dict(item, position=offset + i) for i, item in enumerate(ordered)]
        replace_meal_items(meal_entry=target, item_inputs=additions, append=True)
    else:
        for position, item in enumerate(source.meal_items.all(), start=offset):
            item.meal_entry = target
            item.position = position
            item.save(update_fields=["meal_entry", "position"])
        source.accepted_proposals.update(meal_entry=target)
        source.delete()

    target.notes = notes
    target.save(update_fields=["notes", "updated_at"])
    return target


@transaction.atomic
def save_meal_entry(
    *,
    owner,
    meal,
    entry_date,
    category,
    title,
    notes,
    item_inputs,
    expected_snacks_updated_at=UNREVIEWED_SNACK_NOTES,
):
    """Save validated portions from a direct write, reviewed draft or accepted estimate."""
    if (
        expected_snacks_updated_at is not UNREVIEWED_SNACK_NOTES
        and category != MealCategory.SNACK
    ):
        raise APIValidationError(
            {
                "expected_snacks_updated_at": "Only supply a Snacks timestamp when adding to Snacks."
            }
        )
    if item_inputs is not None:
        _validate_meal_size(len(item_inputs))
    _lock_diary(owner)
    # A move or merge changes both logs. Failed saves roll this back with the meal.
    affected_dates = {entry_date}
    if meal is not None:
        affected_dates.add(meal.entry_date)
    DayCompletion.objects.filter(owner=owner, entry_date__in=affected_dates).delete()
    if category == MealCategory.SNACK:
        target = (
            MealEntry.objects.select_for_update()
            .filter(owner=owner, entry_date=entry_date, category=MealCategory.SNACK)
            .first()
        )
        if expected_snacks_updated_at is not UNREVIEWED_SNACK_NOTES:
            current = target.updated_at if target is not None else None
            if current != expected_snacks_updated_at or (
                target is not None and target == meal
            ):
                raise StaleMealEntry()
        elif target is not None and target != meal:
            # Clients adding only new foods and notes have not reviewed the existing note.
            notes = "\n\n".join(part for part in (target.notes, notes) if part)
        _validate_snack_notes(notes)
        if target is not None and target != meal:
            return _append_snacks(target, meal, item_inputs, notes)
        title = title or "Snacks"

    if meal is None:
        meal = MealEntry(owner=owner)
    meal.entry_date = entry_date
    meal.category = category
    meal.title = title
    meal.notes = notes
    meal.save()
    if not meal.title:
        meal.title = default_meal_title(meal)
        meal.save(update_fields=["title"])
    if item_inputs is not None:
        replace_meal_items(meal_entry=meal, item_inputs=item_inputs)
    return meal


@transaction.atomic
def create_meal(actor, data):
    data = validate_meal_data(actor, dict(data), partial=False)
    return save_meal_entry(
        owner=actor,
        meal=None,
        entry_date=data["entry_date"],
        category=data.get("category", MealCategory.MEAL),
        title=data["title"],
        notes=data.get("notes", ""),
        item_inputs=data["meal_items"],
    )


@transaction.atomic
def update_meal(actor, meal, data):
    meal = MealEntry.objects.select_for_update().get(pk=meal.pk)
    require_meal_owner(actor, meal)
    data = validate_meal_data(actor, dict(data), meal)
    return save_meal_entry(
        owner=actor,
        meal=meal,
        entry_date=data.get("entry_date", meal.entry_date),
        category=data.get("category", meal.category),
        title=data["title"],
        notes=data.get("notes", meal.notes),
        item_inputs=data.get("meal_items"),
    )


@transaction.atomic
def delete_meal(actor, meal, *, expected_updated_at=None):
    expected = expected_updated_at or meal.updated_at
    current = MealEntry.objects.select_for_update().filter(pk=meal.pk).first()
    if current is None:
        raise StaleMealEntry("This entry is no longer available.")
    require_meal_owner(actor, current)
    if current.updated_at != expected:
        raise StaleMealEntry(
            "This entry changed. Review the latest foods and notes before deleting."
        )
    set_day_completion(actor, entry_date=current.entry_date, is_complete=False)
    current.delete()


def validate_meal_data(actor, attrs, instance=None, *, partial=True):
    title = attrs.get("title", getattr(instance, "title", "")).strip()
    if not title and instance is not None:
        raise APIValidationError({"title": "This field may not be blank."})
    attrs["title"] = title

    item_inputs = attrs.get("meal_items")
    if item_inputs is None:
        if instance is None or not partial:
            raise APIValidationError({"meal_items": "Meal items are required."})
        return attrs
    if not item_inputs:
        raise APIValidationError({"meal_items": "Add at least one food to the meal."})
    existing_versions = set()
    if instance is not None:
        existing_versions = set(
            instance.meal_items.values_list(
                "food_version_evidence__food_version__food_item_id",
                "food_version_evidence__food_version_id",
            )
        )

    available_food_ids = set()
    if actor:
        available_food_ids = set(
            FoodItem.objects.active()
            .visible_to(actor)
            .filter(
                pk__in=[item["food_item"].pk for item in item_inputs],
                current_version__isnull=False,
            )
            .values_list("pk", flat=True)
        )
    if any(
        item["food_item"].pk not in available_food_ids
        and (item["food_item"].pk, item.get("food_version_id")) not in existing_versions
        for item in item_inputs
    ):
        raise APIValidationError({"meal_items": "This food is not available."})
    positions = [item["position"] for item in item_inputs]
    if len(positions) != len(set(positions)):
        raise APIValidationError(
            {"meal_items": "Each meal item position must be unique."}
        )
    supplied_versions = [
        (item["food_item"].pk, item["food_version_id"])
        for item in item_inputs
        if "food_version_id" in item
    ]
    if instance is None and supplied_versions:
        raise APIValidationError(
            {"meal_items": "New meals always use each food's current definition."}
        )
    if instance is not None:
        if any(pair not in existing_versions for pair in supplied_versions):
            raise APIValidationError(
                {"meal_items": "A saved food version must already belong to this meal."}
            )
    return attrs
