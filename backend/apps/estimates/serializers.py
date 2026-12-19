from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator
from rest_framework import serializers

from apps.foods.models import FoodItem, FoodItemVersion, FoodVersionEvidence
from apps.foods.nutrients import NUTRIENT_FIELDS
from apps.foods.portions import clean_natural_servings, portion_options_for_serving
from apps.foods.serializers import StrictInputMixin
from apps.meals.models import MAX_MEAL_ITEMS, MAX_MEAL_NOTES, MealCategory

from .models import MealProposal, MealProposalRevision
from .services import secure_review_items, validate_proposal_data

SOURCE_KINDS = {
    "official_verified",
    "catalog_estimate",
    "internal_ai_estimate",
    "external_ai_estimate",
    "user_modified_estimate",
    "user_entered",
}
RETIRED_NUTRIENT_STATUSES = (
    "source_backed_ai_components",
    "ai_estimate",
    "community_estimate",
)
ITEM_FIELDS = {
    "key",
    "natural_servings",
    "product_code",
    "food_item_id",
    "food_version_id",
    "name",
    "producer",
    "origin",
    "servings",
    "serving_quantity",
    "serving_unit",
    "serving_label",
    "serving_weight_grams",
    "serving_volume_ml",
    "portion_options",
    "portion_key",
    "holistic_provenance",
    "nutrient_provenance",
    "source_kind",
    "confidence_score",
    "is_user_modified",
    "nutrients",
    "sources",
    "ingredients",
}
PORTION_OPTION_FIELDS = {"key", "label", "unit_label", "serving_multiplier"}


def _decimal(value, *, field, allow_null=False, positive=False):
    if value is None and allow_null:
        return None
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise serializers.ValidationError({field: "Supply a valid number."}) from error
    if not parsed.is_finite():
        raise serializers.ValidationError({field: "Supply a finite number."})
    if parsed < 0 or (positive and parsed <= 0):
        raise serializers.ValidationError(
            {
                field: "Supply a positive number."
                if positive
                else "Must be zero or greater."
            }
        )
    return str(parsed)


def _validate_source(source):
    if not isinstance(source, dict):
        raise serializers.ValidationError("Each source must be an object.")
    if unknown := set(source) - {
        "title",
        "publisher",
        "url",
        "accessed_on",
        "is_official",
        "retrieved_facts",
    }:
        raise serializers.ValidationError(
            {key: "Unsupported source field." for key in unknown}
        )
    title = str(source.get("title", "")).strip()
    if not title or len(title) > 200:
        raise serializers.ValidationError(
            "Each source needs a title of 200 characters or fewer."
        )
    url = str(source.get("url", "")).strip()
    try:
        URLValidator(schemes=["http", "https"])(url)
    except Exception as error:
        raise serializers.ValidationError(
            "Each source needs a valid HTTP(S) URL."
        ) from error
    publisher = str(source.get("publisher", "")).strip()
    if len(publisher) > 160:
        raise serializers.ValidationError(
            "Source publishers must be 160 characters or fewer."
        )
    return {
        "title": title,
        "publisher": publisher,
        "url": url,
        "accessed_on": source.get("accessed_on"),
        "is_official": bool(source.get("is_official", False)),
    }


def _validate_portion_options(item, *, serving_quantity, serving_unit, serving_label):
    raw_options = item.get("portion_options") or portion_options_for_serving(
        quantity=serving_quantity,
        unit=serving_unit,
        label=serving_label,
    )
    if not isinstance(raw_options, list) or len(raw_options) > 20:
        raise serializers.ValidationError(
            "A proposed food may contain at most 20 portion options."
        )

    options = []
    option_keys = set()
    for option in raw_options:
        if not isinstance(option, dict) or set(option) - PORTION_OPTION_FIELDS:
            raise serializers.ValidationError(
                "Each portion option must contain only supported fields."
            )
        key = str(option.get("key", "")).strip()
        label = str(option.get("label", "")).strip()
        unit_label = str(option.get("unit_label", "")).strip()
        if not key or len(key) > 40 or key in option_keys:
            raise serializers.ValidationError(
                "Each portion option needs a unique key of 40 characters or fewer."
            )
        if not label or len(label) > 80:
            raise serializers.ValidationError(
                "Each portion option needs a label of 80 characters or fewer."
            )
        if not unit_label or len(unit_label) > 32:
            raise serializers.ValidationError(
                "Each portion option needs a unit label of 32 characters or fewer."
            )
        option_keys.add(key)
        options.append(
            {
                "key": key,
                "label": label,
                "unit_label": unit_label,
                "serving_multiplier": _decimal(
                    option.get("serving_multiplier"),
                    field="serving_multiplier",
                    positive=True,
                ),
            }
        )

    selected_key = str(item.get("portion_key", "")).strip()
    if not selected_key:
        selected_key = options[0]["key"]
    if selected_key not in option_keys:
        raise serializers.ValidationError("Choose an available portion option.")
    return options, selected_key


def _validate_item(item, *, depth=0, seen_keys=None):
    if depth > 4:
        raise serializers.ValidationError(
            "Proposal ingredients may be at most five levels deep."
        )
    if not isinstance(item, dict):
        raise serializers.ValidationError("Each proposed food must be an object.")
    if "food_item" in item:
        raise serializers.ValidationError(
            "Use food_item_id for the catalog food reference."
        )
    unknown = set(item) - ITEM_FIELDS
    if unknown:
        raise serializers.ValidationError(
            f"Unsupported proposal fields: {', '.join(sorted(unknown))}."
        )
    facts = item.get("nutrient_provenance")
    if facts is not None:
        if (
            not isinstance(facts, dict)
            or "observation_id" in facts
            or facts.get("status") in RETIRED_NUTRIENT_STATUSES
            or not isinstance(facts.get("nutrients", {}), dict)
            or any(
                not isinstance(field, dict)
                or field.get("status") in RETIRED_NUTRIENT_STATUSES
                for field in facts.get("nutrients", {}).values()
            )
        ):
            raise serializers.ValidationError("Supply current nutrient provenance.")
    name = str(item.get("name", "")).strip()
    if not name or len(name) > 200:
        raise serializers.ValidationError(
            "Each proposed food needs a name of 200 characters or fewer."
        )
    key = str(item.get("key", "")).strip()
    if not key or len(key) > 160:
        raise serializers.ValidationError("Each proposed food needs a stable key.")
    seen_keys = seen_keys if seen_keys is not None else set()
    if key in seen_keys:
        raise serializers.ValidationError("Each proposed food key must be unique.")
    seen_keys.add(key)

    origin = item.get("origin", FoodItem.Origin.GENERIC)
    if origin not in FoodItem.Origin.values:
        raise serializers.ValidationError("A proposed food has an invalid origin type.")
    serving_unit = item.get("serving_unit", FoodItemVersion.ServingUnit.SERVING)
    if serving_unit not in FoodItemVersion.ServingUnit.values:
        raise serializers.ValidationError(
            "A proposed food has an invalid serving unit."
        )
    provenance = item.get(
        "holistic_provenance", FoodVersionEvidence.Provenance.USER_ENTERED
    )
    if provenance not in FoodVersionEvidence.Provenance.values:
        raise serializers.ValidationError("A proposed food has invalid provenance.")
    source_kind = item.get("source_kind", "catalog_estimate")
    if source_kind not in SOURCE_KINDS:
        raise serializers.ValidationError(
            "A proposed food has an invalid source label."
        )

    food_item_id = item.get("food_item_id")
    food_version_id = item.get("food_version_id")
    if bool(food_item_id) != bool(food_version_id):
        raise serializers.ValidationError(
            "Catalog food and version identifiers must be supplied together."
        )
    if food_item_id is not None and (
        not isinstance(food_item_id, int) or not isinstance(food_version_id, int)
    ):
        raise serializers.ValidationError("Catalog identifiers must be integers.")

    raw_nutrients = item.get("nutrients", {})
    if not isinstance(raw_nutrients, dict) or set(raw_nutrients) - set(NUTRIENT_FIELDS):
        raise serializers.ValidationError(
            "A proposed food contains unsupported nutrients."
        )
    nutrients = {
        field: _decimal(raw_nutrients.get(field), field=field, allow_null=True)
        for field in NUTRIENT_FIELDS
    }
    sources = item.get("sources", [])
    ingredients = item.get("ingredients", [])
    if not isinstance(sources, list) or len(sources) > 20:
        raise serializers.ValidationError(
            "A proposed food may retain at most 20 sources."
        )
    if not isinstance(ingredients, list) or len(ingredients) > 30:
        raise serializers.ValidationError(
            "A proposed food may contain at most 30 ingredients."
        )
    confidence = _decimal(
        item.get("confidence_score"), field="confidence_score", allow_null=True
    )
    if confidence is not None and Decimal(confidence) > 1:
        raise serializers.ValidationError("Confidence must be between zero and one.")
    serving_quantity = _decimal(
        item.get("serving_quantity", "1"),
        field="serving_quantity",
        positive=True,
    )
    serving_label = str(item.get("serving_label", ""))[:120]
    serving_weight_grams = _decimal(
        item.get("serving_weight_grams"),
        field="serving_weight_grams",
        allow_null=True,
        positive=True,
    )
    serving_volume_ml = _decimal(
        item.get("serving_volume_ml"),
        field="serving_volume_ml",
        allow_null=True,
        positive=True,
    )
    portion_options, portion_key = _validate_portion_options(
        item,
        serving_quantity=serving_quantity,
        serving_unit=serving_unit,
        serving_label=serving_label,
    )

    try:
        natural_servings = clean_natural_servings(item.get("natural_servings", []))
    except DjangoValidationError as error:
        raise serializers.ValidationError(error.messages) from error
    product_code = serializers.CharField(
        max_length=160, allow_blank=True
    ).run_validation(item.get("product_code", ""))
    return {
        "product_code": product_code,
        "key": key,
        "natural_servings": natural_servings,
        "food_item_id": food_item_id,
        "food_version_id": food_version_id,
        "name": name,
        "producer": str(item.get("producer", "")).strip()[:160],
        "origin": origin,
        "servings": _decimal(
            item.get("servings", "1"), field="servings", positive=True
        ),
        "serving_quantity": serving_quantity,
        "serving_unit": serving_unit,
        "serving_label": serving_label,
        "serving_weight_grams": serving_weight_grams,
        "serving_volume_ml": serving_volume_ml,
        "portion_options": portion_options,
        "portion_key": portion_key,
        "holistic_provenance": provenance,
        "source_kind": source_kind,
        "confidence_score": confidence,
        "is_user_modified": bool(item.get("is_user_modified", False)),
        "nutrients": nutrients,
        "sources": [_validate_source(source) for source in sources],
        "ingredients": [
            _validate_item(ingredient, depth=depth + 1, seen_keys=seen_keys)
            for ingredient in ingredients
        ],
    }


def _actor(context):
    return context.get("actor") or getattr(context.get("request"), "user", None)


class ProposalItemsField(serializers.JSONField):
    def to_internal_value(self, data):
        if not isinstance(data, list) or not data:
            raise serializers.ValidationError("Add at least one food to the proposal.")
        if len(data) > MAX_MEAL_ITEMS:
            raise serializers.ValidationError(
                f"A proposal may contain at most {MAX_MEAL_ITEMS} foods."
            )
        seen_keys = set()
        # Normalize only after services restore server-owned evidence. Otherwise
        # an unchanged official composite is replaced by inferred child totals.
        return [_validate_item(item, seen_keys=seen_keys) for item in data]


class MapYourMealItemsField(serializers.JSONField):
    def to_internal_value(self, data):
        if not isinstance(data, list):
            raise serializers.ValidationError("Meal items must be a list.")
        if len(data) > MAX_MEAL_ITEMS:
            raise serializers.ValidationError(
                f"A meal may contain at most {MAX_MEAL_ITEMS} foods."
            )
        seen_keys = set()
        # Normalize only after services restore server-owned evidence. Otherwise
        # an unchanged official composite is replaced by inferred child totals.
        return [_validate_item(item, seen_keys=seen_keys) for item in data]


class MapYourMealDraftSerializer(StrictInputMixin, serializers.Serializer):
    expected_snacks_updated_at = serializers.DateTimeField(
        required=False, allow_null=True, write_only=True
    )
    entry_date = serializers.DateField()
    category = serializers.ChoiceField(choices=MealCategory.choices, required=False)
    title = serializers.CharField(
        max_length=120,
        trim_whitespace=True,
        allow_blank=True,
        required=False,
    )
    notes = serializers.CharField(
        max_length=MAX_MEAL_NOTES, allow_blank=True, required=False
    )
    meal_items = ProposalItemsField()

    def validate(self, attrs):
        if "expected_snacks_updated_at" in attrs and "notes" not in attrs:
            raise serializers.ValidationError(
                {
                    "notes": "Supply the reviewed snack notes, or an empty string to clear them."
                }
            )
        return attrs

    def validate_title(self, value):
        if self.context.get("meal") is not None and not value:
            raise serializers.ValidationError("Name the meal before saving changes.")
        return value


class MealDraftUpdateSerializer(MapYourMealDraftSerializer):
    expected_updated_at = serializers.DateTimeField(write_only=True)


class MealProposalAcceptanceSerializer(StrictInputMixin, serializers.Serializer):
    expected_snacks_updated_at = serializers.DateTimeField(
        required=False, allow_null=True
    )


class MealProposalFollowUpSerializer(StrictInputMixin, serializers.Serializer):
    change_request = serializers.CharField(max_length=500, trim_whitespace=True)
    title = serializers.CharField(max_length=120, trim_whitespace=True)
    notes = serializers.CharField(max_length=2000, allow_blank=True, required=False)
    entry_date = serializers.DateField(required=False)
    category = serializers.ChoiceField(choices=MealCategory.choices, required=False)
    meal_items = ProposalItemsField()

    def validate_change_request(self, value):
        if not value:
            raise serializers.ValidationError("Describe what should change.")
        return value

    def validate_title(self, value):
        if not value:
            raise serializers.ValidationError("Name the proposed meal.")
        return value

    def validate(self, attrs):
        proposal = self.context["proposal"]
        if proposal.status != MealProposal.Status.DRAFT:
            raise serializers.ValidationError(
                "Accepted proposals cannot receive follow-up changes."
            )
        try:
            attrs["meal_items"] = secure_review_items(
                original_items=proposal.meal_items,
                owner=_actor(self.context),
                items=attrs["meal_items"],
            )
        except DjangoValidationError:
            raise serializers.ValidationError(
                "Current proposal edits could not be validated."
            ) from None
        return attrs


class MapYourMealAdjustmentSerializer(StrictInputMixin, serializers.Serializer):
    change_request = serializers.CharField(max_length=500, trim_whitespace=True)
    entry_date = serializers.DateField()
    category = serializers.ChoiceField(choices=MealCategory.choices, required=False)
    title = serializers.CharField(
        max_length=120,
        trim_whitespace=True,
        allow_blank=True,
        required=False,
    )
    notes = serializers.CharField(max_length=2000, allow_blank=True, required=False)
    meal_items = MapYourMealItemsField()

    def validate_change_request(self, value):
        if not value:
            raise serializers.ValidationError("Describe what should change.")
        return value


class MealProposalRevisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = MealProposalRevision
        fields = (
            "id",
            "revision_number",
            "revision_type",
            "entry_date",
            "category",
            "title",
            "notes",
            "meal_items",
            "change_request",
            "change_summary",
            "created_at",
        )
        read_only_fields = fields


class MealEstimateSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = MealProposal
        fields = ("estimation_method", "estimation_provider")
        read_only_fields = fields


class MealProposalSerializer(StrictInputMixin, serializers.ModelSerializer):
    estimate_fields = frozenset({"original_description", "entry_date"})
    review_fields = frozenset(
        {"title", "notes", "entry_date", "category", "meal_items"}
    )

    original_description = serializers.CharField(max_length=2000)
    title = serializers.CharField(max_length=120, required=False)
    meal_items = ProposalItemsField(required=False)
    entry_date = serializers.DateField()
    category = serializers.ChoiceField(choices=MealCategory.choices, required=False)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    revisions = MealProposalRevisionSerializer(many=True, read_only=True)

    class Meta:
        model = MealProposal
        fields = (
            "id",
            "original_description",
            "entry_date",
            "category",
            "title",
            "notes",
            "status",
            "estimation_method",
            "estimation_provider",
            "estimation_model",
            "estimation_response_id",
            "confidence_score",
            "meal_items",
            "revisions",
            "meal_entry_id",
            "accepted_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "status",
            "estimation_method",
            "estimation_provider",
            "estimation_model",
            "estimation_response_id",
            "confidence_score",
            "meal_entry_id",
            "accepted_at",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        allowed = self.review_fields if self.instance else self.estimate_fields
        if unexpected := attrs.keys() - allowed:
            raise serializers.ValidationError(
                {key: "This field is not writable here." for key in unexpected}
            )
        return validate_proposal_data(_actor(self.context), attrs, self.instance)


class MealProposalOutcomeSerializer(serializers.Serializer):
    applied = serializers.BooleanField()
    change_summary = serializers.CharField()
    proposal = MealProposalSerializer()
