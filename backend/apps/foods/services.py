"""Catalog, versioning and actor-scoped food services shared by REST and MCP."""

from collections import defaultdict

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import (
    Case,
    Count,
    DateField,
    IntegerField,
    Max,
    OuterRef,
    Q,
    Subquery,
    Value,
    When,
)
from django.utils import timezone
from django.utils.text import smart_split, unescape_string_literal
from rest_framework.exceptions import PermissionDenied
from rest_framework.exceptions import ValidationError as APIValidationError
from rest_framework.fields import CharField

from apps.meals.models import MealItem

from .evidence import (
    nutrient_provenance,
    source_signature_fields,
    unverified_nutrients,
    usable_nutrition,
)
from .identity import (
    definition_signature,
    evidence_signature,
    food_signature,
)
from .models import (
    FoodIngredient,
    FoodItem,
    FoodItemVersion,
    FoodVersionEvidence,
    NutritionSource,
)
from .nutrients import NUTRIENT_FIELDS


def build_ingredient_map(root_version_ids):
    ingredient_map = defaultdict(list)
    pending_version_ids = {vid for vid in root_version_ids if vid}
    visited_version_ids = set()
    while pending_version_ids:
        pending_version_ids -= visited_version_ids
        if not pending_version_ids:
            break
        ingredients = list(
            FoodIngredient.objects.filter(recipe_id__in=pending_version_ids)
            .select_related("ingredient__food_item")
            .prefetch_related("ingredient__evidence_records__sources")
        )
        visited_version_ids.update(pending_version_ids)
        pending_version_ids = set()
        for ingredient in ingredients:
            ingredient_map[ingredient.recipe_id].append(ingredient)
            if ingredient.ingredient_id not in visited_version_ids:
                pending_version_ids.add(ingredient.ingredient_id)
    return ingredient_map


def _version_has_nutrition(version, visited=None):
    if version is None:
        return False
    visited = set(visited or ())
    if version.pk in visited:
        return False
    if usable_nutrition({field: getattr(version, field) for field in NUTRIENT_FIELDS}):
        return True
    return any(
        _version_has_nutrition(ingredient.ingredient, visited | {version.pk})
        for ingredient in version.ingredients.select_related("ingredient")
    )


@transaction.atomic
def create_food_item(
    *,
    name,
    visibility,
    origin,
    producer,
    owner,
    definition,
    created_by,
    signature=None,
    product_code="",
):
    food_item = FoodItem(
        name=name,
        visibility=visibility,
        origin=origin,
        producer=producer,
        owner=owner,
        signature=signature,
        product_code=product_code,
    )
    food_item.full_clean()
    food_item.save()
    create_food_version(
        food_item=food_item,
        definition=definition,
        created_by=created_by,
    )
    return food_item


def _pin_ingredient(parent, item):
    child = item["food_item"]
    version = item.get("food_version") or child.current_version
    if child.pk == parent.pk:
        raise ValidationError(
            {"ingredients": "A food cannot include itself as an ingredient."}
        )
    if version is None:
        raise ValidationError(
            {"ingredients": f"{child.name} has no current definition."}
        )
    if version.food_item_id != child.pk:
        raise ValidationError(
            {"ingredients": "A pinned ingredient version must belong to its food."}
        )
    return {**item, "food_version": version}


def create_food_version(*, food_item, definition, created_by):
    return _record_definition(
        food_item=food_item, definition=definition, created_by=created_by
    ).food_version


@transaction.atomic
def _record_definition(*, food_item, definition, created_by):
    """Save the definition and return the exact evidence record that supported it."""
    locked_item = FoodItem.objects.select_for_update().get(pk=food_item.pk)
    next_version = (
        locked_item.versions.aggregate(highest=Max("version_number"))["highest"] or 0
    ) + 1

    fields = definition.copy()
    nutrients = fields.pop("nutrients", {})
    sources = fields.pop("sources", [])
    ingredients = [
        _pin_ingredient(locked_item, item) for item in fields.pop("ingredients", [])
    ]
    public = locked_item.visibility == FoodItem.Visibility.PUBLIC
    if public:
        if ingredients:
            usable = all(
                _version_has_nutrition(item["food_version"]) for item in ingredients
            )
        else:
            usable = usable_nutrition(nutrients)
        if not usable:
            raise ValidationError(
                {
                    "nutrients": "Public foods require usable nutrition. No food was published."
                }
            )

    evidence_record = FoodVersionEvidence(
        holistic_provenance=fields.pop("holistic_provenance", ""),
        confidence_score=fields.pop("confidence_score", None),
        estimation_provider=fields.pop("estimation_provider", ""),
        estimation_model=fields.pop("estimation_model", ""),
        estimation_response_id=fields.pop("estimation_response_id", ""),
        client_reported_provider=fields.pop("client_reported_provider", ""),
        client_reported_model=fields.pop("client_reported_model", ""),
    )
    evidence = fields.pop("nutrient_provenance", {})
    evidence_record.nutrient_provenance = (
        nutrient_provenance(evidence, evidence_record.confidence_score)
        if evidence
        else unverified_nutrients(nutrients, evidence_record.holistic_provenance)
    )
    # Validate a candidate even when an equivalent version already exists.
    candidate = FoodItemVersion(
        food_item=locked_item,
        version_number=next_version,
        created_by=created_by,
        **nutrients,
        **fields,
    )
    candidate.full_clean()
    candidate.signature = definition_signature(
        {**definition, "ingredients": ingredients}
    )
    reusable = public and bool(locked_item.signature)
    existing = None
    if reusable:
        # Old versions that differed only in research keep their historical
        # IDs. Prefer the active match when their new signatures coincide.
        active = locked_item.current_version
        if active and active.signature == candidate.signature:
            existing = active
        else:
            existing = locked_item.versions.filter(
                signature=candidate.signature
            ).first()
    is_new = existing is None
    version = existing or candidate
    if is_new:
        version.save()

    for item in ingredients:
        ingredient = FoodIngredient(
            recipe=version,
            ingredient=item["food_version"],
            servings=item["servings"],
            position=item.get("position", 0),
        )
        ingredient.full_clean(validate_unique=is_new, validate_constraints=is_new)
        if is_new:
            ingredient.save()

    recorded = _record_evidence(version, evidence_record, sources, evidence, is_new)
    locked_item.current_version = (
        _best_public_version(locked_item) if reusable else version
    )
    locked_item.full_clean()
    locked_item.save(update_fields=["current_version", "updated_at"])
    food_item.current_version = locked_item.current_version
    food_item.updated_at = locked_item.updated_at
    return recorded


def _record_evidence(version, evidence_record, sources, evidence, is_new):
    evidence_record.food_version = version
    evidence_record.is_original = is_new
    evidence_record.full_clean(exclude=["signature"])
    citations = [
        NutritionSource(
            title=data.get("title", ""),
            publisher=data.get("publisher", ""),
            url=data.get("url", ""),
            accessed_on=data.get("accessed_on"),
            is_official=data.get("is_official"),
            retrieved_facts=data.get("retrieved_facts", {}),
        )
        for data in sources
    ]
    for citation in citations:
        citation.full_clean(exclude=["food_version_evidence"])
    if len({citation.url for citation in citations}) != len(citations):
        raise ValidationError({"sources": "Each source URL may appear only once."})

    evidence_record.signature = evidence_signature(
        evidence_record,
        [source_signature_fields(source) for source in citations],
        provenance=evidence_record.holistic_provenance,
        evidence=evidence,
    )
    if not is_new:
        existing = version.evidence_records.filter(
            signature=evidence_record.signature
        ).first()
        if existing:
            return existing

    # The food row is locked for this transaction. Preserve the first evidence record
    # permanently, even if stronger evidence becomes available later.
    if is_new:
        evidence_record.is_preferred = True
    else:
        preferred = version.evidence_records.get(is_preferred=True)
        if evidence_record.quality(len(citations)) > preferred.quality(
            preferred.sources.count()
        ):
            version.evidence_records.filter(pk=preferred.pk).update(is_preferred=False)
            evidence_record.is_preferred = True
    evidence_record.save()
    for citation in citations:
        citation.food_version_evidence = evidence_record
    NutritionSource.objects.bulk_create(citations)
    return evidence_record


def _best_public_version(food):
    """Compare the strongest evidence record per version, preferring earlier ties."""

    candidates = (
        FoodVersionEvidence.objects.filter(
            food_version__food_item=food, is_preferred=True
        )
        .select_related("food_version")
        .annotate(
            url_count=Count(
                "food_version__evidence_records__sources__url", distinct=True
            )
        )
    )
    best = max(
        candidates,
        key=lambda row: (row.quality(row.url_count), -row.food_version.version_number),
    )
    return best.food_version


def publish_public_food(*, item, definition, created_by=None):
    food, evidence_record = publish_public_evidence(
        item=item, definition=definition, created_by=created_by
    )
    return food, evidence_record.food_version


@transaction.atomic
def publish_public_evidence(*, item, definition, created_by=None):
    """The caller must validate all public item/source fields before publication."""
    from django.db import IntegrityError

    attributes = {
        "name": item["name"],
        "producer": item.get("producer", ""),
        "origin": item.get("origin") or FoodItem.Origin.GENERIC,
        "product_code": item.get("product_code", ""),
    }
    identity = food_signature(**attributes)
    food = FoodItem.objects.select_for_update().filter(signature=identity).first()
    if food is None:
        # A migration collision needs a human decision before another publication.
        unresolved = (
            FoodItem.objects.active()
            .filter(
                visibility=FoodItem.Visibility.PUBLIC,
                signature=None,
                merged_into=None,
            )
            .select_for_update()
            .values("id", *attributes)
        )
        matches = [
            row["id"]
            for row in unresolved
            if food_signature(**{k: row[k] for k in attributes}) == identity
        ]
        if len(matches) > 1:
            raise ValidationError(
                {
                    "name": "An existing food needs review. Choose a catalog match or specify a distinct product code."
                }
            )
        try:
            with transaction.atomic():
                if matches:
                    food = FoodItem.objects.get(pk=matches[0])
                    food.signature = identity
                    food.save(update_fields=["signature"])
                else:
                    food = FoodItem.objects.create(
                        **attributes,
                        visibility=FoodItem.Visibility.PUBLIC,
                        signature=identity,
                    )
        except IntegrityError:
            food = FoodItem.objects.select_for_update().get(signature=identity)
    if food.archived_at or food.merged_into_id:
        raise ValidationError({"name": "This food is no longer available."})
    evidence_record = _record_definition(
        food_item=food, definition=definition, created_by=created_by
    )
    return food, evidence_record


def foods_for(actor, query=None, *, retrieve=False):
    query = query or {}
    available = (
        FoodItem.objects.including_merged() if retrieve else FoodItem.objects.active()
    )
    queryset = (
        available.visible_to(actor)
        .select_related("owner", "current_version")
        .prefetch_related(
            FoodVersionEvidence.for_catalog("current_version__evidence_records"),
        )
    )
    latest_log = (
        MealItem.objects.filter(
            meal_entry__owner=actor,
            food_version_evidence__food_version__food_item_id=OuterRef("pk"),
        )
        .order_by(
            "-meal_entry__entry_date",
            "-meal_entry__created_at",
            "-id",
        )
        .values("meal_entry__entry_date")[:1]
    )
    queryset = queryset.annotate(
        last_logged_on=Subquery(latest_log, output_field=DateField())
    ).annotate(
        has_logged=Case(
            When(last_logged_on__isnull=False, then=Value(1)),
            default=Value(0),
            output_field=IntegerField(),
        )
    )
    search_query = query.get("search", "").strip()
    if search_query:
        queryset = queryset.annotate(
            relevance=Case(
                When(name__iexact=search_query, then=Value(0)),
                When(name__istartswith=search_query, then=Value(1)),
                When(producer__iexact=search_query, then=Value(2)),
                When(name__icontains=search_query, then=Value(3)),
                When(producer__istartswith=search_query, then=Value(4)),
                default=Value(5),
                output_field=IntegerField(),
            )
        )
    else:
        queryset = queryset.annotate(relevance=Value(0, output_field=IntegerField()))
    allowed = {
        "search",
        "limit",
        "offset",
        "ordering",
        "mine",
        "visibility",
        "producer",
        "origin",
        "holistic_provenance",
        "format",
    }
    if unsupported := query.keys() - allowed:
        raise APIValidationError({key: "Unsupported filter." for key in unsupported})
    if "mine" in query:
        if query["mine"] not in ("true", "false"):
            raise APIValidationError({"mine": "Choose true or false."})
        if query["mine"] == "true":
            contributions = FoodItemVersion.objects.filter(created_by=actor)
            queryset = queryset.filter(
                Q(owner=actor) | Q(pk__in=contributions.values("food_item_id"))
            )
    visibility = query.get("visibility", "").strip()
    if visibility:
        if visibility not in FoodItem.Visibility.values:
            raise APIValidationError({"visibility": "Choose private or public."})
        queryset = queryset.filter(visibility=visibility)

    producer = query.get("producer", "").strip()
    if producer:
        queryset = queryset.filter(producer__icontains=producer)

    provenance = query.get("holistic_provenance", "").strip()
    if provenance:
        requested = {value.strip() for value in provenance.split(",") if value.strip()}
        invalid = requested - set(FoodVersionEvidence.Provenance.values)
        if invalid:
            raise APIValidationError(
                {"holistic_provenance": "Choose a valid provenance."}
            )
        queryset = queryset.filter(
            current_version__evidence_records__is_preferred=True,
            current_version__evidence_records__holistic_provenance__in=requested,
        )

    origin = query.get("origin", "").strip()
    if origin:
        if origin not in FoodItem.Origin.values:
            raise APIValidationError({"origin": "Choose a valid food type."})
        queryset = queryset.filter(origin=origin)
    return filter_foods(queryset, query)


def require_private_owner(actor, food):
    if food.visibility != FoodItem.Visibility.PRIVATE or food.owner_id != actor.pk:
        raise PermissionDenied("You do not have permission to perform this action.")
    if food.archived_at is not None:
        raise PermissionDenied("This food is no longer available.")


def _validation_details(error):
    return (
        error.message_dict
        if hasattr(error, "message_dict")
        else {"detail": error.messages}
    )


def create_manual_food(actor, data):
    """Return the food and the submitted version, even when another version ranks higher."""
    data = validate_food_data(actor, dict(data))
    definition = data.pop("definition")
    visibility = data.pop("visibility")
    try:
        if visibility == FoodItem.Visibility.PUBLIC:
            return publish_public_food(
                item=data, definition=definition, created_by=actor
            )
        food = create_food_item(
            visibility=FoodItem.Visibility.PRIVATE,
            owner=actor,
            created_by=actor,
            definition=definition,
            **data,
        )
        return food, food.current_version
    except ValidationError as error:
        raise APIValidationError(_validation_details(error)) from error


@transaction.atomic
def update_private_food(actor, food, data):
    food = FoodItem.objects.select_for_update().get(pk=food.pk)
    require_private_owner(actor, food)
    data = validate_food_data(actor, dict(data), food)
    definition = data.pop("definition", None)
    try:
        for field, value in data.items():
            setattr(food, field, value)
        food.full_clean()
        food.save()
        if definition is not None:
            create_food_version(food_item=food, definition=definition, created_by=actor)
        return food
    except ValidationError as error:
        raise APIValidationError(_validation_details(error)) from error


@transaction.atomic
def archive_private_food(actor, food):
    food = FoodItem.objects.select_for_update().get(pk=food.pk)
    require_private_owner(actor, food)
    food.archived_at = timezone.now()
    food.save(update_fields=["archived_at", "updated_at"])


def validate_food_data(actor, attrs, instance=None):
    visibility = attrs.get("visibility")
    if instance is None and visibility is None:
        raise APIValidationError({"visibility": "Choose private or public."})
    if visibility is not None:
        if instance is not None:
            raise APIValidationError(
                {"visibility": "Create a new food to change its visibility."}
            )
        if visibility not in FoodItem.Visibility.values:
            raise APIValidationError({"visibility": "Choose private or public."})
        if (
            visibility == FoodItem.Visibility.PRIVATE
            and attrs.get("origin") != FoodItem.Origin.HOMEMADE
        ):
            raise APIValidationError(
                {"visibility": "Only homemade foods can be marked Private."}
            )
    for ingredient in (attrs.get("definition") or {}).get("ingredients", []):
        food = ingredient["food_item"]
        if (
            not FoodItem.objects.active()
            .visible_to(actor)
            .filter(pk=food.pk, current_version__isnull=False)
            .exists()
        ):
            raise APIValidationError(
                {"definition": {"ingredients": "This food is not available."}}
            )
        if (
            visibility == FoodItem.Visibility.PUBLIC
            and food.visibility == FoodItem.Visibility.PRIVATE
        ):
            raise APIValidationError(
                {
                    "definition": {
                        "ingredients": "Replace private ingredients with public foods or keep this recipe private."
                    }
                }
            )
    definition = attrs.get("definition")
    if instance is None and definition is None:
        raise APIValidationError({"definition": "A food definition is required."})
    if definition is not None:
        # The manual write path determines attribution, even for an edited food.
        public = visibility == FoodItem.Visibility.PUBLIC
        provenance = FoodVersionEvidence.Provenance
        declared = definition.get("holistic_provenance")
        if declared == provenance.INTERNAL_AI_ESTIMATE:
            raise APIValidationError(
                {
                    "definition": {
                        "holistic_provenance": "Only MacroMapper can issue internal AI estimates."
                    }
                }
            )
        external = declared == provenance.EXTERNAL_AI_ESTIMATE
        if not external and (
            definition.get("client_reported_provider")
            or definition.get("client_reported_model")
        ):
            raise APIValidationError(
                {
                    "definition": {
                        "holistic_provenance": "Declare external_ai_estimate for client model details."
                    }
                }
            )
        if external and not public:
            raise APIValidationError(
                {"visibility": "Client estimates require explicit public visibility."}
            )
        attrs["definition"] = {
            **definition,
            "holistic_provenance": provenance.EXTERNAL_AI_ESTIMATE
            if external
            else provenance.USER_ENTERED,
            "confidence_score": 0 if public else definition.get("confidence_score"),
        }
    if instance is not None and definition:
        if any(
            item["food_item"].pk == instance.pk
            for item in definition.get("ingredients", [])
        ):
            raise APIValidationError(
                {"definition": {"ingredients": "A food cannot include itself."}}
            )

    name = attrs.get("name", getattr(instance, "name", "")).strip()
    if not name:
        raise APIValidationError({"name": "This field may not be blank."})
    attrs["name"] = name

    producer = attrs.get(
        "producer",
        getattr(instance, "producer", ""),
    ).strip()
    attrs["producer"] = producer
    origin = attrs.get(
        "origin",
        getattr(instance, "origin", FoodItem.Origin.GENERIC),
    )
    if (
        instance is not None
        and origin != instance.origin
        and origin != FoodItem.Origin.HOMEMADE
    ):
        raise APIValidationError({"origin": "Only homemade foods can be private."})
    if (
        origin
        in {
            FoodItem.Origin.BRANDED,
            FoodItem.Origin.RESTAURANT,
        }
        and not producer
    ):
        raise APIValidationError(
            {"producer": "Branded and restaurant foods require a producer."}
        )
    return attrs


def filter_foods(rows, query):
    """The catalog's existing token/quoted-phrase search and allowed ordering."""
    terms = []
    search = CharField(trim_whitespace=False, allow_blank=True).run_validation(
        query.get("search", "")
    )
    for term in smart_split(search):
        term = term.strip(",")
        if term.startswith(('"', "'")) and term[0] == term[-1]:
            terms.append(unescape_string_literal(term))
        else:
            terms.extend(part.strip() for part in term.split(",") if part)
    if terms:
        matched = rows
        for term in terms:
            matched = matched.filter(
                Q(name__icontains=term)
                | Q(producer__icontains=term)
                | Q(current_version__evidence_records__sources__title__icontains=term)
                | Q(
                    current_version__evidence_records__sources__publisher__icontains=term
                )
            )
        # Keep the same correlated existence policy as the REST search backend.
        from django.db.models import Exists

        rows = rows.filter(Exists(matched.filter(pk=OuterRef("pk"))))
    allowed = {
        "id",
        "name",
        "created_at",
        "updated_at",
        "relevance",
        "has_logged",
        "last_logged_on",
    }
    ordering = [
        field.strip()
        for field in query.get("ordering", "name,id").split(",")
        if field.strip()
    ]
    if any(field.removeprefix("-") not in allowed for field in ordering):
        raise APIValidationError({"ordering": "Unsupported ordering field."})
    return rows.order_by(*(ordering or ["name", "id"]))
