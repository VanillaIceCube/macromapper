"""Diary, nutrition and actor-scoped meal services shared by REST and MCP."""

from collections import defaultdict
from decimal import Decimal

from django.db import transaction
from django.db.models import Prefetch
from django.utils.dateparse import parse_date
from rest_framework.exceptions import PermissionDenied
from rest_framework.exceptions import ValidationError as APIValidationError

from apps.foods.models import FoodItem, FoodItemVersion
from apps.foods.nutrients import NUTRIENT_FIELDS, NUTRIENT_METADATA
from apps.foods.portions import portion_options_for_version
from apps.foods.services import build_component_map

from .ingredients import ingredient_nutrients, serving_nutrients
from .models import MealEntry, MealIngredient, MealItem


def default_meal_title(meal):
    """Choose a title after inserting the meal inside its save transaction."""
    # The insert acquires SQLite's write lock before we read existing titles.
    existing_titles = list(
        MealEntry.objects.filter(owner_id=meal.owner_id, entry_date=meal.entry_date)
        .exclude(pk=meal.pk)
        .values_list("title", flat=True)
    )
    meal_number = len(existing_titles)
    titles_in_use = set(existing_titles)
    while f"Meal-{meal_number:02d}" in titles_in_use:
        meal_number += 1
    return f"Meal-{meal_number:02d}"


def _effective_nutrients(
    version, visited=None, *, component_map=None, nutrient_cache=None
):
    visited = set(visited or ())
    if version.pk in visited:
        return {field: None for field in NUTRIENT_FIELDS}
    if component_map is None:
        component_map = build_component_map([version.pk])
    if nutrient_cache is None:
        nutrient_cache = {}
    cache_key = (version.pk, frozenset(visited))
    if cache_key in nutrient_cache:
        return nutrient_cache[cache_key]
    path = visited | {version.pk}

    children = [
        (
            component.servings,
            _effective_nutrients(
                component.ingredient,
                path,
                component_map=component_map,
                nutrient_cache=nutrient_cache,
            ),
        )
        for component in component_map.get(version.pk, ())
    ]
    result = serving_nutrients(
        version, version.preferred_evidence if children else None, children
    )
    nutrient_cache[cache_key] = result
    return result


def _prepare_ingredients(
    item,
    version,
    component_map,
    levels,
    *,
    selection,
    adjustment=None,
    parent=None,
    path=(),
):
    """Build the reviewed tree, or the pinned recipe when no adjustment was made."""
    if version.pk in path:
        raise APIValidationError({"items": "Ingredients cannot form a cycle."})
    selections = selection.get("components", [])
    components = (
        adjustment["components"]
        if adjustment is not None
        else component_map.get(version.pk, ())
    )
    portions = []
    for position, component in enumerate(components):
        child = component["version"] if adjustment is not None else component.ingredient
        selected = selections[position] if position < len(selections) else {}
        key = selected.get("selected_portion_key", "base")
        if key != "base" and key not in {
            option["key"] for option in portion_options_for_version(child)
        }:
            raise APIValidationError({"items": "Choose a valid ingredient portion."})
        food = child.food_item
        if (
            food.visibility == FoodItem.Visibility.PRIVATE
            and food.owner_id != item.meal_entry.owner_id
        ):
            raise APIValidationError({"items": "This ingredient is not available."})
        row = MealIngredient(
            meal_item=item,
            food_version_evidence=child.evidence_for(selected.get("evidence")),
            parent=parent,
            position=position,
            portion_key=key,
            servings=component["servings"]
            if adjustment is not None
            else component.servings,
            is_user_modified=component["modified"] if adjustment is not None else False,
        )
        levels[len(path)].append(row)
        children = _prepare_ingredients(
            item,
            child,
            component_map,
            levels,
            selection=selected,
            adjustment=component if adjustment is not None else None,
            parent=row,
            path=(*path, version.pk),
        )
        requested = component["nutrients"] if row.is_user_modified else None
        portions.append(ingredient_nutrients(row, children, requested))
    return portions


@transaction.atomic
def replace_meal_items(*, meal_entry, item_inputs):
    requested_version_ids = [
        item["food_version"] for item in item_inputs if "food_version" in item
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
        (item["order"], item["food_version"])
        for item in item_inputs
        if "food_version" in item and "portion_selections" not in item
    }
    previous = {}
    if retained:
        previous = {
            (row.position, row.food_version_id): row
            for row in meal_entry.meal_items.select_related("food_version_evidence")
            if (row.position, row.food_version_id) in retained
        }
    meal_entry.meal_items.exclude(pk__in=[row.pk for row in previous.values()]).delete()
    component_map = build_component_map(
        [
            version.pk
            for version in [*pinned_versions.values(), *current_versions.values()]
        ]
    )
    levels = defaultdict(list)

    for item_input in item_inputs:
        food_item = item_input["food_item"]
        version_id = item_input.get("food_version")
        version = pinned_versions.get(version_id) or current_versions[food_item.pk]
        servings = item_input["servings"]
        selections = item_input.get("portion_selections", {})
        adjustment = item_input.get("adjustment")
        prior = previous.get((item_input["order"], version_id))
        if prior:
            for field in NUTRIENT_FIELDS:
                amount = getattr(prior, field)
                if amount is not None:
                    setattr(prior, field, amount / prior.servings * servings)
            prior.servings = servings
            prior.save(update_fields=["servings", *NUTRIENT_FIELDS])
            continue

        evidence = version.evidence_for(selections.get("evidence"))
        item = MealItem(
            meal_entry=meal_entry,
            is_user_modified=adjustment is not None,
            food_version_evidence=evidence,
            servings=servings,
            position=item_input["order"],
            portion_key=item_input.get("selected_portion_key", "base"),
        )
        portions = _prepare_ingredients(
            item,
            version,
            component_map,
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
        .select_related("owner", "accepted_proposal")
    )
    requested_date = query.get("date")
    if requested_date is not None:
        parsed_date = parse_date(requested_date)
        if parsed_date is None:
            raise APIValidationError(
                {"date": "Supply a valid date in YYYY-MM-DD format."}
            )
        queryset = queryset.filter(entry_date=parsed_date)
    return queryset


def require_meal_owner(actor, meal):
    if not MealEntry.objects.filter(pk=meal.pk, owner=actor).exists():
        raise PermissionDenied("Meal unavailable.")


@transaction.atomic
def create_meal(actor, data):
    data = validate_meal_data(actor, dict(data), partial=False)
    item_inputs = data.pop("meal_items")
    meal = MealEntry.objects.create(owner=actor, **data)
    if not meal.title:
        meal.title = default_meal_title(meal)
        meal.save(update_fields=["title"])
    replace_meal_items(meal_entry=meal, item_inputs=item_inputs)
    return meal


@transaction.atomic
def update_meal(actor, meal, data):
    meal = MealEntry.objects.select_for_update().get(pk=meal.pk)
    require_meal_owner(actor, meal)
    data = validate_meal_data(actor, dict(data), meal)
    item_inputs = data.pop("meal_items", None)
    for field, value in data.items():
        setattr(meal, field, value)
    meal.save()
    if item_inputs is not None:
        replace_meal_items(meal_entry=meal, item_inputs=item_inputs)
    return meal


@transaction.atomic
def delete_meal(actor, meal):
    meal = MealEntry.objects.select_for_update().get(pk=meal.pk)
    require_meal_owner(actor, meal)
    meal.delete()


def validate_meal_data(actor, attrs, instance=None, *, partial=True):
    title = attrs.get("title", getattr(instance, "title", "")).strip()
    if not title and instance is not None:
        raise APIValidationError({"name": "This field may not be blank."})
    attrs["title"] = title

    item_inputs = attrs.get("meal_items")
    if item_inputs is None:
        if instance is None or not partial:
            raise APIValidationError({"item_inputs": "Meal items are required."})
        return attrs
    if not item_inputs:
        raise APIValidationError({"item_inputs": "Add at least one food to the meal."})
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
        and (item["food_item"].pk, item.get("food_version")) not in existing_versions
        for item in item_inputs
    ):
        raise APIValidationError({"item_inputs": "This food is not available."})
    orders = [item["order"] for item in item_inputs]
    if len(orders) != len(set(orders)):
        raise APIValidationError(
            {"item_inputs": "Each meal item order must be unique."}
        )
    supplied_versions = [
        (item["food_item"].pk, item["food_version"])
        for item in item_inputs
        if "food_version" in item
    ]
    if instance is None and supplied_versions:
        raise APIValidationError(
            {"item_inputs": "New meals always use each food's current definition."}
        )
    if instance is not None:
        if any(pair not in existing_versions for pair in supplied_versions):
            raise APIValidationError(
                {
                    "item_inputs": "A saved food version must already belong to this meal."
                }
            )
    return attrs
