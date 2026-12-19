from collections.abc import Mapping
from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .evidence import display_evidence, has_retrieved_nutrition
from .models import (
    FoodIngredient,
    FoodItem,
    FoodItemVersion,
    FoodVersionEvidence,
    NutritionSource,
)
from .nutrients import NUTRIENT_FIELDS, NUTRIENT_METADATA
from .portions import clean_natural_servings, portion_options_for_version
from .services import create_manual_food, update_private_food, validate_food_data


def _actor(context):
    return context.get("actor") or getattr(context.get("request"), "user", None)


class StrictInputMixin:
    """Reject unsupported or read-only payload keys before DRF discards them."""

    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            allowed = {
                name for name, field in self.fields.items() if not field.read_only
            }
            # A PATCH can omit a whole nested record. Once supplied, a replacement
            # must be complete even though DRF marks every child as partial.
            if self.parent is not None and self.root.partial:
                missing = {
                    name
                    for name in allowed
                    if self.fields[name].required and name not in data
                }
                if missing:
                    raise serializers.ValidationError(
                        {key: "This field is required." for key in sorted(missing)}
                    )
            if unknown := data.keys() - allowed:
                raise serializers.ValidationError(
                    {key: "Unsupported field." for key in sorted(unknown)}
                )
        return super().to_internal_value(data)


class NutritionSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NutritionSource
        fields = (
            "id",
            "title",
            "publisher",
            "url",
            "accessed_on",
            "is_official",
            "retrieved_facts",
        )
        read_only_fields = fields


def _serialized_nutrients(version):
    return [
        {
            "key": key,
            "name": metadata["name"],
            "unit": metadata["unit"],
            "amount": f"{value:.4f}",
        }
        for key, metadata in NUTRIENT_METADATA.items()
        if (value := getattr(version, key)) is not None
    ]


def _default_portion_key(version):
    return next(
        (
            option["key"]
            for option in portion_options_for_version(version)
            if option["key"].startswith("size:")
            and Decimal(option["serving_multiplier"]) == 1
        ),
        "base",
    )


def _ingredients_for_version(version, context):
    ingredient_map = context.get("ingredient_map")
    if ingredient_map is None:
        return version.ingredients.select_related(
            "ingredient__food_item"
        ).prefetch_related("ingredient__evidence_records__sources")
    return ingredient_map.get(version.pk, ())


class FoodIngredientSerializer(serializers.ModelSerializer):
    natural_servings = serializers.JSONField(
        source="ingredient.natural_servings", read_only=True
    )
    nutrient_provenance = serializers.SerializerMethodField()

    def get_nutrient_provenance(self, instance):
        return display_evidence(instance.ingredient.preferred_evidence)

    food_item_id = serializers.IntegerField(source="ingredient.food_item_id")
    name = serializers.CharField(source="ingredient.food_item.name")
    food_version_id = serializers.IntegerField(source="ingredient_id")
    producer = serializers.CharField(source="ingredient.food_item.producer")
    origin = serializers.CharField(source="ingredient.food_item.origin")
    product_code = serializers.CharField(source="ingredient.food_item.product_code")
    serving_quantity = serializers.DecimalField(
        source="ingredient.serving_quantity",
        max_digits=10,
        decimal_places=3,
    )
    serving_unit = serializers.CharField(source="ingredient.serving_unit")
    serving_label = serializers.CharField(source="ingredient.serving_label")
    holistic_provenance = serializers.CharField(
        source="ingredient.preferred_evidence.holistic_provenance"
    )
    confidence_score = serializers.DecimalField(
        source="ingredient.preferred_evidence.confidence_score",
        max_digits=4,
        decimal_places=3,
        allow_null=True,
    )
    nutrients = serializers.SerializerMethodField()
    sources = serializers.SerializerMethodField()
    ingredients = serializers.SerializerMethodField()
    portion_options = serializers.SerializerMethodField()

    class Meta:
        model = FoodIngredient
        fields = (
            "id",
            "food_item_id",
            "name",
            "food_version_id",
            "producer",
            "origin",
            "product_code",
            "servings",
            "position",
            "serving_quantity",
            "serving_unit",
            "serving_label",
            "natural_servings",
            "portion_options",
            "holistic_provenance",
            "nutrient_provenance",
            "confidence_score",
            "nutrients",
            "sources",
            "ingredients",
        )

    def get_nutrients(self, instance):
        return _serialized_nutrients(instance.ingredient)

    def get_sources(self, instance):
        return NutritionSourceSerializer(
            instance.ingredient.sources,
            many=True,
            context=self.context,
        ).data

    def get_ingredients(self, instance):
        return FoodIngredientSerializer(
            _ingredients_for_version(instance.ingredient, self.context),
            many=True,
            context=self.context,
        ).data

    def get_portion_options(self, instance):
        return portion_options_for_version(instance.ingredient)


class FoodItemVersionSerializer(serializers.ModelSerializer):
    holistic_provenance = serializers.CharField(
        source="preferred_evidence.holistic_provenance", read_only=True
    )
    confidence_score = serializers.DecimalField(
        source="preferred_evidence.confidence_score",
        max_digits=4,
        decimal_places=3,
        allow_null=True,
        read_only=True,
    )
    estimation_provider = serializers.CharField(
        source="original_evidence.estimation_provider", read_only=True
    )
    estimation_model = serializers.CharField(
        source="original_evidence.estimation_model", read_only=True
    )
    client_reported_provider = serializers.CharField(
        source="original_evidence.client_reported_provider", read_only=True
    )
    client_reported_model = serializers.CharField(
        source="original_evidence.client_reported_model", read_only=True
    )
    nutrient_provenance = serializers.SerializerMethodField()

    def get_nutrient_provenance(self, instance):
        return display_evidence(instance.preferred_evidence)

    nutrients = serializers.SerializerMethodField()
    sources = NutritionSourceSerializer(many=True, read_only=True)
    ingredients = serializers.SerializerMethodField()
    portion_options = serializers.SerializerMethodField()
    portion_key = serializers.SerializerMethodField()

    class Meta:
        model = FoodItemVersion
        fields = (
            "id",
            "version_number",
            "serving_quantity",
            "serving_unit",
            "serving_label",
            "natural_servings",
            "serving_weight_grams",
            "serving_volume_ml",
            "portion_options",
            "portion_key",
            "holistic_provenance",
            "nutrient_provenance",
            "confidence_score",
            "estimation_provider",
            "estimation_model",
            "client_reported_provider",
            "client_reported_model",
            "nutrients",
            "sources",
            "ingredients",
            "created_at",
        )

    def get_nutrients(self, instance):
        return _serialized_nutrients(instance)

    def get_ingredients(self, instance):
        return FoodIngredientSerializer(
            _ingredients_for_version(instance, self.context),
            many=True,
            context=self.context,
        ).data

    def get_portion_options(self, instance):
        return portion_options_for_version(instance)

    def get_portion_key(self, instance):
        return _default_portion_key(instance)


class NutrientValuesInputSerializer(serializers.ModelSerializer):
    class Meta:
        model = FoodItemVersion
        fields = NUTRIENT_FIELDS
        extra_kwargs = {field: {"min_value": 0} for field in NUTRIENT_FIELDS}

    def to_internal_value(self, data):
        if not isinstance(data, Mapping):
            return super().to_internal_value(data)
        unknown_fields = set(data) - set(self.fields)
        if unknown_fields:
            raise serializers.ValidationError(
                {
                    key: "This nutrient is not supported."
                    for key in sorted(unknown_fields)
                }
            )
        return super().to_internal_value(data)


class NutritionSourceInputSerializer(StrictInputMixin, serializers.Serializer):
    retrieved_facts = serializers.JSONField()
    title = serializers.CharField(max_length=200)
    publisher = serializers.CharField(max_length=160, required=False, allow_blank=True)
    url = serializers.URLField(max_length=500)
    accessed_on = serializers.DateField(required=False, allow_null=True)

    def validate_retrieved_facts(self, value):
        if not has_retrieved_nutrition(value):
            raise serializers.ValidationError("Include a retrieved nutrient amount.")
        return value


class FoodItemReferenceSerializer(StrictInputMixin, serializers.Serializer):
    food_item_id = serializers.PrimaryKeyRelatedField(
        source="food_item", queryset=FoodItem.objects.all()
    )

    def to_internal_value(self, data):
        if isinstance(data, Mapping) and "food_item" in data:
            raise serializers.ValidationError(
                {"food_item_id": "Use food_item_id for the catalog food reference."}
            )
        return super().to_internal_value(data)


class FoodIngredientInputSerializer(FoodItemReferenceSerializer):
    food_version_id = serializers.IntegerField(min_value=1, required=False)
    servings = serializers.DecimalField(
        max_digits=10,
        decimal_places=4,
        min_value=Decimal("0.0001"),
    )
    position = serializers.IntegerField(min_value=0, max_value=32767, default=0)

    def validate(self, attrs):
        expected = attrs.pop("food_version_id", None)
        food = attrs["food_item"]
        if expected is not None and expected != food.current_version_id:
            raise serializers.ValidationError(
                f"{food.name} changed. Remove it and select it again before saving."
            )
        return attrs

    def validate_food_item_id(self, food_item):
        actor = _actor(self.context)
        if (
            not actor
            or not FoodItem.objects.active()
            .visible_to(actor)
            .filter(pk=food_item.pk)
            .exists()
        ):
            raise serializers.ValidationError("This food is not available.")
        if food_item.current_version_id is None:
            raise serializers.ValidationError("This food has no current definition.")
        return food_item


class FoodDefinitionInputSerializer(StrictInputMixin, serializers.Serializer):
    natural_servings = serializers.JSONField(required=False)

    def validate_natural_servings(self, value):
        try:
            return clean_natural_servings(value)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages) from error

    serving_quantity = serializers.DecimalField(
        max_digits=10,
        decimal_places=3,
        min_value=Decimal("0.001"),
    )
    serving_unit = serializers.ChoiceField(choices=FoodItemVersion.ServingUnit)
    serving_label = serializers.CharField(
        max_length=120,
        required=False,
        allow_blank=True,
    )
    serving_weight_grams = serializers.DecimalField(
        max_digits=10,
        decimal_places=3,
        min_value=Decimal("0.001"),
        required=False,
        allow_null=True,
    )
    serving_volume_ml = serializers.DecimalField(
        max_digits=10,
        decimal_places=3,
        min_value=Decimal("0.001"),
        required=False,
        allow_null=True,
    )
    holistic_provenance = serializers.ChoiceField(
        choices=FoodVersionEvidence.Provenance
    )
    confidence_score = serializers.DecimalField(
        max_digits=4,
        decimal_places=3,
        min_value=0,
        max_value=1,
        required=False,
        allow_null=True,
    )
    nutrients = NutrientValuesInputSerializer(required=False)
    sources = NutritionSourceInputSerializer(many=True, required=False)
    ingredients = FoodIngredientInputSerializer(many=True, required=False)

    def validate(self, attrs):
        sources = attrs.get("sources", [])
        source_urls = [item["url"] for item in sources]
        if len(source_urls) != len(set(source_urls)):
            raise serializers.ValidationError(
                {"sources": "Each source URL may appear only once."}
            )

        ingredients = attrs.get("ingredients", [])
        ingredient_ids = [item["food_item"].pk for item in ingredients]
        if len(ingredient_ids) != len(set(ingredient_ids)):
            raise serializers.ValidationError(
                {"ingredients": "Each ingredient food may appear only once."}
            )
        positions = [item.setdefault("position", 0) for item in ingredients]
        if len(positions) != len(set(positions)):
            raise serializers.ValidationError(
                {"ingredients": "Each ingredient position must be unique."}
            )
        return attrs


class FoodItemSerializer(StrictInputMixin, serializers.ModelSerializer):
    visibility = serializers.ChoiceField(choices=FoodItem.Visibility)
    current_version = FoodItemVersionSerializer(read_only=True)
    definition = FoodDefinitionInputSerializer(write_only=True, required=False)

    class Meta:
        model = FoodItem
        fields = (
            "id",
            "name",
            "visibility",
            "origin",
            "producer",
            "product_code",
            "merged_into",
            "current_version",
            "definition",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "merged_into",
            "current_version",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        return validate_food_data(_actor(self.context), attrs, self.instance)

    def create(self, validated_data):
        food, self.submitted_version = create_manual_food(
            _actor(self.context), validated_data
        )
        return food

    def update(self, instance, validated_data):
        return update_private_food(_actor(self.context), instance, validated_data)


def create_food_tree(data, context, *, depth=0):
    """Resolve new ingredients inside the POST transaction, never during validation."""
    if depth >= 10:
        raise serializers.ValidationError("Use at most 10 levels of new foods.")
    definition = data.get("definition") if isinstance(data, Mapping) else None
    rows = definition.get("ingredients") if isinstance(definition, Mapping) else None
    submitted = {}
    if isinstance(rows, list):
        resolved = []
        for index, row in enumerate(rows):
            if isinstance(row, Mapping) and "new_food" in row:
                if "food_item_id" in row or "food_version_id" in row:
                    raise serializers.ValidationError(
                        "Choose a catalog ingredient or create a new one."
                    )
                row = dict(row)
                child, version = create_food_tree(
                    row.pop("new_food"), context, depth=depth + 1
                )
                row["food_item_id"] = child.pk
                submitted[index] = version
            resolved.append(row)
        data = {**data, "definition": {**definition, "ingredients": resolved}}
    serializer = FoodItemSerializer(data=data, context=context)
    serializer.is_valid(raise_exception=True)
    # A stronger catalog version may remain preferred after a public submission.
    for index, version in submitted.items():
        serializer.validated_data["definition"]["ingredients"][index][
            "food_version"
        ] = version
    return serializer.save(), serializer.submitted_version
