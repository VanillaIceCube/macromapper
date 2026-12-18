from collections.abc import Mapping
from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .evidence import display_evidence
from .models import (
    FoodIngredient,
    FoodItem,
    FoodItemVersion,
    FoodVersionEvidence,
    NutritionSource,
)
from .nutrients import NUTRIENT_FIELDS, NUTRIENT_METADATA
from .portions import clean_natural_servings, portion_options_for_version
from .services import create_manual_food, update_personal_food, validate_food_data


def _actor(context):
    return context.get("actor") or getattr(context.get("request"), "user", None)


class NutritionSourceSerializer(serializers.ModelSerializer):
    provider = serializers.CharField(source="publisher", read_only=True)
    evidence = serializers.JSONField(source="retrieved_facts", read_only=True)

    class Meta:
        model = NutritionSource
        fields = (
            "id",
            "title",
            "provider",
            "url",
            "accessed_on",
            "is_official",
            "evidence",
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


def _selected_portion_key(version):
    return next(
        (
            option["key"]
            for option in portion_options_for_version(version)
            if option["key"].startswith("size:")
            and Decimal(option["serving_multiplier"]) == 1
        ),
        "base",
    )


def _components_for_version(version, context):
    component_map = context.get("component_map")
    if component_map is None:
        return version.ingredients.select_related(
            "ingredient__food_item"
        ).prefetch_related("ingredient__evidence_records__sources")
    return component_map.get(version.pk, ())


class FoodIngredientSerializer(serializers.ModelSerializer):
    order = serializers.IntegerField(source="position", read_only=True)
    natural_servings = serializers.JSONField(
        source="ingredient.natural_servings", read_only=True
    )
    evidence = serializers.SerializerMethodField()

    def get_evidence(self, instance):
        return display_evidence(instance.ingredient.preferred_evidence)

    food_item_id = serializers.IntegerField(source="ingredient.food_item_id")
    food_item_name = serializers.CharField(source="ingredient.food_item.name")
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
    provenance = serializers.CharField(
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
    components = serializers.SerializerMethodField()
    portion_options = serializers.SerializerMethodField()

    class Meta:
        model = FoodIngredient
        fields = (
            "id",
            "food_item_id",
            "food_item_name",
            "food_version_id",
            "producer",
            "origin",
            "product_code",
            "servings",
            "order",
            "serving_quantity",
            "serving_unit",
            "serving_label",
            "natural_servings",
            "portion_options",
            "provenance",
            "evidence",
            "confidence_score",
            "nutrients",
            "sources",
            "components",
        )

    def get_nutrients(self, instance):
        return _serialized_nutrients(instance.ingredient)

    def get_sources(self, instance):
        return NutritionSourceSerializer(
            instance.ingredient.sources,
            many=True,
            context=self.context,
        ).data

    def get_components(self, instance):
        return FoodIngredientSerializer(
            _components_for_version(instance.ingredient, self.context),
            many=True,
            context=self.context,
        ).data

    def get_portion_options(self, instance):
        return portion_options_for_version(instance.ingredient)


class FoodItemVersionSerializer(serializers.ModelSerializer):
    provenance = serializers.CharField(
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
    evidence = serializers.SerializerMethodField()

    def get_evidence(self, instance):
        return display_evidence(instance.preferred_evidence)

    nutrients = serializers.SerializerMethodField()
    sources = NutritionSourceSerializer(many=True, read_only=True)
    components = serializers.SerializerMethodField()
    portion_options = serializers.SerializerMethodField()
    selected_portion_key = serializers.SerializerMethodField()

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
            "selected_portion_key",
            "provenance",
            "evidence",
            "confidence_score",
            "estimation_provider",
            "estimation_model",
            "nutrients",
            "sources",
            "components",
            "created_at",
        )

    def get_nutrients(self, instance):
        return _serialized_nutrients(instance)

    def get_components(self, instance):
        return FoodIngredientSerializer(
            _components_for_version(instance, self.context),
            many=True,
            context=self.context,
        ).data

    def get_portion_options(self, instance):
        return portion_options_for_version(instance)

    def get_selected_portion_key(self, instance):
        return _selected_portion_key(instance)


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


class NutritionSourceInputSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    provider = serializers.CharField(max_length=160, required=False, allow_blank=True)
    url = serializers.URLField(max_length=500)
    accessed_on = serializers.DateField(required=False, allow_null=True)


class FoodItemReferenceSerializer(serializers.Serializer):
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
    servings = serializers.DecimalField(
        max_digits=10,
        decimal_places=4,
        min_value=Decimal("0.0001"),
    )
    order = serializers.IntegerField(min_value=0, max_value=32767, default=0)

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


class FoodDefinitionInputSerializer(serializers.Serializer):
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
    provenance = serializers.ChoiceField(choices=FoodVersionEvidence.Provenance)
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
    components = FoodIngredientInputSerializer(many=True, required=False)

    def validate(self, attrs):
        sources = attrs.get("sources", [])
        source_urls = [item["url"] for item in sources]
        if len(source_urls) != len(set(source_urls)):
            raise serializers.ValidationError(
                {"sources": "Each source URL may appear only once."}
            )

        components = attrs.get("components", [])
        component_ids = [item["food_item"].pk for item in components]
        if len(component_ids) != len(set(component_ids)):
            raise serializers.ValidationError(
                {"components": "Each component food may appear only once."}
            )
        orders = [item["order"] for item in components]
        if len(orders) != len(set(orders)):
            raise serializers.ValidationError(
                {"components": "Each component order must be unique."}
            )
        return attrs


class FoodItemSerializer(serializers.ModelSerializer):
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
        return create_manual_food(_actor(self.context), validated_data)

    def update(self, instance, validated_data):
        return update_personal_food(_actor(self.context), instance, validated_data)
