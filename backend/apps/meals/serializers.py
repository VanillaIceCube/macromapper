from decimal import Decimal

from django.db.models import Prefetch, prefetch_related_objects
from rest_framework import serializers

from apps.estimates.serializers import MealEstimateSourceSerializer
from apps.foods.evidence import adjusted_evidence, display_evidence, source_data
from apps.foods.models import FoodVersionEvidence
from apps.foods.nutrients import NUTRIENT_METADATA
from apps.foods.portions import portion_options_for_version
from apps.foods.serializers import FoodItemReferenceSerializer, StrictInputMixin

from .models import MAX_MEAL_ITEMS, MealEntry, MealItem
from .services import (
    create_meal,
    diary_items,
    update_meal,
    validate_meal_data,
)


def _actor(context):
    return context.get("actor") or getattr(context.get("request"), "user", None)


class MealItemSerializer(serializers.ModelSerializer):
    nutrient_provenance = serializers.SerializerMethodField()

    def get_nutrient_provenance(self, instance):
        evidence = display_evidence(instance.food_version_evidence)
        return adjusted_evidence(evidence) if instance.is_user_modified else evidence

    def get_holistic_provenance(self, instance):
        if instance.is_user_modified:
            return FoodVersionEvidence.Provenance.USER_MODIFIED_ESTIMATE
        return instance.food_version_evidence.holistic_provenance

    def get_confidence_score(self, instance):
        score = instance.food_version_evidence.confidence_score
        if instance.is_user_modified or score is None:
            return None
        return f"{score:.3f}"

    name = serializers.CharField(source="food_version.food_item.name", read_only=True)
    producer = serializers.CharField(
        source="food_version.food_item.producer", read_only=True
    )
    serving_quantity = serializers.DecimalField(
        source="food_version.serving_quantity",
        max_digits=10,
        decimal_places=3,
        read_only=True,
    )
    serving_unit = serializers.CharField(
        source="food_version.serving_unit", read_only=True
    )
    serving_label = serializers.CharField(
        source="food_version.serving_label", read_only=True
    )
    food_item_id = serializers.IntegerField(source="food_version.food_item_id")
    food_version_id = serializers.IntegerField(read_only=True)
    holistic_provenance = serializers.SerializerMethodField()
    confidence_score = serializers.SerializerMethodField()
    nutrients = serializers.SerializerMethodField()
    ingredient_snapshot = serializers.ReadOnlyField()
    portion_options = serializers.SerializerMethodField()
    origin = serializers.CharField(source="food_version.food_item.origin")
    serving_weight_grams = serializers.DecimalField(
        source="food_version.serving_weight_grams",
        max_digits=10,
        decimal_places=3,
        allow_null=True,
    )
    serving_volume_ml = serializers.DecimalField(
        source="food_version.serving_volume_ml",
        max_digits=10,
        decimal_places=3,
        allow_null=True,
    )
    sources = serializers.SerializerMethodField()

    class Meta:
        model = MealItem
        fields = (
            "id",
            "food_item_id",
            "food_version_id",
            "name",
            "producer",
            "origin",
            "servings",
            "position",
            "serving_quantity",
            "serving_unit",
            "serving_label",
            "portion_key",
            "serving_weight_grams",
            "serving_volume_ml",
            "portion_options",
            "holistic_provenance",
            "nutrient_provenance",
            "confidence_score",
            "ingredient_snapshot",
            "nutrients",
            "sources",
        )

    def get_nutrients(self, instance):
        return [
            {
                "key": key,
                "name": metadata["name"],
                "unit": metadata["unit"],
                "amount": f"{value:.4f}",
            }
            for key, metadata in NUTRIENT_METADATA.items()
            if (value := getattr(instance, key)) is not None
        ]

    def get_sources(self, instance):
        return [
            source_data(source)
            for source in instance.food_version_evidence.sources.all()
        ]

    def get_portion_options(self, instance):
        return portion_options_for_version(instance.food_version)


class MealItemInputSerializer(FoodItemReferenceSerializer):
    food_version_id = serializers.IntegerField(required=False, min_value=1)
    servings = serializers.DecimalField(
        max_digits=10,
        decimal_places=4,
        min_value=Decimal("0.0001"),
    )
    position = serializers.IntegerField(min_value=0, max_value=32767)

    def to_representation(self, instance):
        return MealItemSerializer(instance, context=self.context).data


class MealEntrySerializer(StrictInputMixin, serializers.ModelSerializer):
    title = serializers.CharField(max_length=120, allow_blank=True, required=False)
    estimate_source = MealEstimateSourceSerializer(
        source="single_estimate", read_only=True, allow_null=True
    )
    confidence_score = serializers.DecimalField(
        source="single_estimate.confidence_score",
        max_digits=4,
        decimal_places=3,
        read_only=True,
        allow_null=True,
        default=None,
    )
    meal_items = MealItemInputSerializer(
        many=True, required=False, max_length=MAX_MEAL_ITEMS
    )

    class Meta:
        model = MealEntry
        fields = (
            "id",
            "entry_date",
            "category",
            "title",
            "notes",
            "estimate_source",
            "confidence_score",
            "meal_items",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def to_representation(self, instance):
        # Freshly written meals do not pass through the diary list queryset.
        if "meal_items" in self.fields:
            prefetch_related_objects(
                [instance], Prefetch("meal_items", queryset=diary_items())
            )
        return super().to_representation(instance)

    def validate(self, attrs):
        return validate_meal_data(
            _actor(self.context), attrs, self.instance, partial=self.partial
        )

    def create(self, validated_data):
        return create_meal(_actor(self.context), validated_data)

    def update(self, instance, validated_data):
        return update_meal(_actor(self.context), instance, validated_data)
