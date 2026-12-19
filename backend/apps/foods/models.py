from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q

from .evidence import display_evidence, has_retrieved_nutrition
from .nutrients import nutrient_amount
from .portions import clean_natural_servings


class FoodItemQuerySet(models.QuerySet):
    def active(self):
        return self.filter(archived_at__isnull=True)

    def including_merged(self):
        """Allow existing references to a duplicate while its replacement is active."""
        return self.filter(
            Q(archived_at__isnull=True)
            | Q(
                visibility=FoodItem.Visibility.PUBLIC,
                merged_into__visibility=FoodItem.Visibility.PUBLIC,
                merged_into__archived_at__isnull=True,
            )
        )

    def visible_to(self, user):
        if not user or not user.is_authenticated:
            return self.none()
        return self.filter(Q(visibility=FoodItem.Visibility.PUBLIC) | Q(owner=user))


class FoodItem(models.Model):
    class Visibility(models.TextChoices):
        PUBLIC = "public", "Public"
        PRIVATE = "private", "Private"

    class Origin(models.TextChoices):
        GENERIC = "generic", "Generic"
        BRANDED = "branded", "Branded"
        RESTAURANT = "restaurant", "Restaurant"
        HOMEMADE = "homemade", "Homemade"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="food_items",
    )
    current_version = models.OneToOneField(
        "FoodItemVersion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="current_for_food_item",
    )

    name = models.CharField(max_length=200)
    origin = models.CharField(
        max_length=16,
        choices=Origin,
        default=Origin.GENERIC,
    )
    producer = models.CharField(max_length=160, blank=True)
    product_code = models.CharField(max_length=160, blank=True)
    signature = models.CharField(
        max_length=64, null=True, blank=True, unique=True, editable=False
    )

    visibility = models.CharField(max_length=16, choices=Visibility)
    merged_into = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="merged_foods",
        editable=False,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    archived_at = models.DateTimeField(null=True, blank=True)

    objects = FoodItemQuerySet.as_manager()

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(visibility="public", owner__isnull=True)
                    | Q(visibility="private", owner__isnull=False)
                ),
                name="food_visibility_matches_owner",
            ),
            models.CheckConstraint(
                condition=(Q(signature__isnull=True) | Q(visibility="public")),
                name="food_signature_public",
            ),
        ]
        indexes = [
            models.Index(fields=["visibility", "name"]),
            models.Index(fields=["owner", "name"]),
        ]

    def clean(self):
        super().clean()
        if (
            self.visibility == self.Visibility.PRIVATE
            and self.origin != self.Origin.HOMEMADE
        ):
            # Historical entries keep their original visibility and origin.
            if (
                self._state.adding
                or not type(self)
                .objects.filter(
                    pk=self.pk, visibility=self.visibility, origin=self.origin
                )
                .exists()
            ):
                raise ValidationError({"origin": "Only homemade foods can be private."})
        if self.signature and self.visibility != self.Visibility.PUBLIC:
            raise ValidationError({"signature": "Only public foods have signatures."})
        if self.merged_into_id and (
            self.visibility != self.Visibility.PUBLIC
            or self.merged_into.visibility != self.Visibility.PUBLIC
            or self.merged_into_id == self.pk
        ):
            raise ValidationError(
                {"merged_into": "Only distinct public foods can be consolidated."}
            )
        if self.visibility == self.Visibility.PUBLIC and self.owner_id is not None:
            raise ValidationError({"owner": "Public foods cannot have an owner."})
        if self.visibility == self.Visibility.PRIVATE and self.owner_id is None:
            raise ValidationError({"owner": "Private foods require an owner."})
        if (
            self.origin in {self.Origin.BRANDED, self.Origin.RESTAURANT}
            and not self.producer.strip()
        ):
            raise ValidationError(
                {"producer": "Branded and restaurant foods require a producer."}
            )
        if (
            self.current_version_id
            and self.pk
            and self.current_version.food_item_id != self.pk
        ):
            raise ValidationError(
                {"current_version": "The current version must belong to this food."}
            )

    def __str__(self):
        if self.producer:
            return f"{self.producer} - {self.name}"
        return self.name


class FoodItemVersion(models.Model):
    class ServingUnit(models.TextChoices):
        GRAM = "g", "Gram"
        MILLILITER = "ml", "Milliliter"
        OUNCE = "oz", "Ounce"
        FLUID_OUNCE = "fl_oz", "Fluid ounce"
        CUP = "cup", "Cup"
        TABLESPOON = "tbsp", "Tablespoon"
        TEASPOON = "tsp", "Teaspoon"
        ITEM = "item", "Item"
        SERVING = "serving", "Serving"

    food_item = models.ForeignKey(
        FoodItem,
        on_delete=models.CASCADE,
        related_name="versions",
    )
    version_number = models.PositiveIntegerField()
    signature = models.CharField(
        max_length=64, blank=True, editable=False, db_index=True
    )

    serving_quantity = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))],
    )
    serving_unit = models.CharField(max_length=16, choices=ServingUnit)
    serving_label = models.CharField(max_length=120, blank=True)
    serving_weight_grams = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.001"))],
    )
    serving_volume_ml = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.001"))],
    )
    natural_servings = models.JSONField(default=list, blank=True)

    calories = nutrient_amount(max_digits=12)
    protein = nutrient_amount(max_digits=12)
    carbohydrates = nutrient_amount(max_digits=12)
    fat = nutrient_amount(max_digits=12)
    fiber = nutrient_amount(max_digits=12)
    sugar = nutrient_amount(max_digits=12)
    sodium = nutrient_amount(max_digits=12)
    cholesterol = nutrient_amount(max_digits=12)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_food_versions",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["food_item", "version_number"],
                name="unique_food_version_number",
            ),
            models.CheckConstraint(
                condition=Q(serving_quantity__gt=0),
                name="food_version_serving_positive",
            ),
        ]

    @property
    def display_evidence_records(self):
        if hasattr(self, "catalog_evidence_records"):
            return self.catalog_evidence_records
        return self.evidence_records.all()

    @property
    def preferred_evidence(self):
        """The strongest evidence record, kept distinct from original attribution."""
        return next(row for row in self.display_evidence_records if row.is_preferred)

    @property
    def original_evidence(self):
        return next(row for row in self.display_evidence_records if row.is_original)

    def evidence_for(self, snapshot):
        """A saved selection must identify an evidence record on this version."""
        if not snapshot:
            return self.preferred_evidence
        evidence_id = snapshot.get("food_version_evidence_id")
        for row in self.evidence_records.all():
            if row.pk == evidence_id:
                return row
        raise ValidationError(
            "The recorded evidence is unavailable for this food version."
        )

    @property
    def sources(self):
        """Cite each URL once. Prefer the evidence record supporting the displayed values."""
        citations = {
            source.url: source for source in self.preferred_evidence.sources.all()
        }
        for row in self.display_evidence_records:
            if not row.is_preferred:
                for source in row.sources.all():
                    citations.setdefault(source.url, source)
        return list(citations.values())

    def clean(self):
        super().clean()
        clean_natural_servings(self.natural_servings)

    def __str__(self):
        return f"{self.food_item} v{self.version_number}"


class FoodIngredient(models.Model):
    recipe = models.ForeignKey(
        FoodItemVersion,
        on_delete=models.CASCADE,
        related_name="ingredients",
    )
    ingredient = models.ForeignKey(
        FoodItemVersion,
        on_delete=models.PROTECT,
        related_name="used_as_ingredient",
    )
    position = models.PositiveSmallIntegerField(default=0)

    servings = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )

    class Meta:
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["recipe", "ingredient"],
                name="unique_ingredient_per_recipe",
            ),
            models.UniqueConstraint(
                fields=["recipe", "position"],
                name="unique_ingredient_position_per_recipe",
            ),
            models.CheckConstraint(
                condition=Q(servings__gt=0),
                name="food_ingredient_servings_positive",
            ),
            models.CheckConstraint(
                condition=~Q(recipe=F("ingredient")),
                name="food_ingredient_not_self",
            ),
        ]

    def clean(self):
        super().clean()
        if not self.recipe_id or not self.ingredient_id:
            return
        if self.recipe_id == self.ingredient_id:
            raise ValidationError(
                {"ingredient": "A food version cannot contain itself."}
            )

        recipe = self.recipe.food_item
        ingredient = self.ingredient.food_item
        if (
            recipe.visibility == FoodItem.Visibility.PUBLIC
            and ingredient.visibility != FoodItem.Visibility.PUBLIC
        ):
            raise ValidationError(
                {"ingredient": "Public foods can contain only public foods."}
            )
        if (
            recipe.visibility == FoodItem.Visibility.PRIVATE
            and ingredient.visibility == FoodItem.Visibility.PRIVATE
            and recipe.owner_id != ingredient.owner_id
        ):
            raise ValidationError(
                {"ingredient": "Private foods cannot use another user's food."}
            )

        pending = [self.ingredient_id]
        visited = set()
        while pending:
            version_id = pending.pop()
            if version_id == self.recipe_id:
                raise ValidationError(
                    {"ingredient": "Ingredients cannot form a cycle."}
                )
            if version_id in visited:
                continue
            visited.add(version_id)
            pending.extend(
                FoodIngredient.objects.filter(recipe_id=version_id).values_list(
                    "ingredient_id", flat=True
                )
            )

    def __str__(self):
        return f"{self.servings} × {self.ingredient}"


class FoodVersionEvidence(models.Model):
    """One evidence record of a nutritional definition, including its source and confidence."""

    class Provenance(models.TextChoices):
        OFFICIAL = "official", "Official"
        INTERNAL_AI_ESTIMATE = "internal_ai_estimate", "Internal AI estimate"
        EXTERNAL_AI_ESTIMATE = "external_ai_estimate", "External AI estimate"
        USER_MODIFIED_ESTIMATE = (
            "user_modified_estimate",
            "User-modified estimate",
        )
        USER_ENTERED = "user_entered", "User entered"

    food_version = models.ForeignKey(
        FoodItemVersion, on_delete=models.CASCADE, related_name="evidence_records"
    )
    signature = models.CharField(max_length=64, editable=False)

    holistic_provenance = models.CharField(max_length=24, choices=Provenance)
    nutrient_provenance = models.JSONField()

    estimation_provider = models.CharField(max_length=80, blank=True)
    estimation_model = models.CharField(max_length=120, blank=True)
    estimation_response_id = models.CharField(max_length=160, blank=True)
    client_reported_provider = models.CharField(max_length=80, blank=True)
    client_reported_model = models.CharField(max_length=120, blank=True)
    confidence_score = models.DecimalField(
        max_digits=4,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(Decimal("0")),
            MaxValueValidator(Decimal("1")),
        ],
    )

    is_original = models.BooleanField(default=False, editable=False)
    is_preferred = models.BooleanField(default=False, editable=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["food_version", "signature"],
                name="unique_food_version_evidence",
            ),
            models.UniqueConstraint(
                fields=["food_version"],
                condition=Q(is_original=True),
                name="one_original_evidence_per_version",
            ),
            models.UniqueConstraint(
                fields=["food_version"],
                condition=Q(is_preferred=True),
                name="one_preferred_evidence_per_version",
            ),
            models.CheckConstraint(
                condition=Q(confidence_score__isnull=True)
                | Q(confidence_score__range=(0, 1)),
                name="food_evidence_confidence_range",
            ),
            models.CheckConstraint(
                condition=Q(nutrient_provenance__has_key="nutrients")
                | Q(nutrient_provenance__has_key="status"),
                name="food_nutrient_provenance_required",
            ),
        ]

    def clean(self):
        super().clean()
        if (
            not isinstance(self.nutrient_provenance, dict)
            or not self.nutrient_provenance
        ):
            raise ValidationError(
                {
                    "nutrient_provenance": "Record the nutrient sources or their unverified status."
                }
            )
        if (
            self.food_version_id
            and self.food_version.food_item.visibility == FoodItem.Visibility.PUBLIC
            and self.confidence_score is None
        ):
            raise ValidationError(
                {"confidence_score": "Public foods require confidence."}
            )

    @classmethod
    def for_catalog(cls, relation):
        """Fetch original attribution, preferred coverage and any additional citations."""
        first_citations = (
            NutritionSource.objects.order_by()
            .values("food_version_evidence__food_version_id", "url")
            .annotate(first=models.Min("food_version_evidence_id"))
            .values("first")
        )
        return models.Prefetch(
            relation,
            queryset=cls.objects.filter(
                Q(is_preferred=True) | Q(is_original=True) | Q(pk__in=first_citations)
            ).prefetch_related("sources"),
            to_attr="catalog_evidence_records",
        )

    def quality(self, source_count):
        """Rank a single evidence record without mixing claims from different sources."""
        coverage = self.nutrient_provenance.get("nutrients", {})
        verified = sum(
            field.get("status") == "official_verified" for field in coverage.values()
        )
        verification = {
            "official_verified": 3,
            "source_backed_ai_ingredients": 3,
            "partially_source_backed": 2,
            "internal_ai_estimate": 1,
        }.get(display_evidence(self).get("status"), 0)
        provenance = {
            self.Provenance.OFFICIAL: 4,
            self.Provenance.EXTERNAL_AI_ESTIMATE: 2,
            self.Provenance.INTERNAL_AI_ESTIMATE: 2,
            self.Provenance.USER_ENTERED: 1,
            self.Provenance.USER_MODIFIED_ESTIMATE: 0,
        }[self.holistic_provenance]
        return (
            verification,
            verified,
            provenance,
            source_count,
            self.confidence_score or Decimal(0),
        )

    def __str__(self):
        return f"{self.food_version} · {self.get_holistic_provenance_display()}"


class NutritionSource(models.Model):
    food_version_evidence = models.ForeignKey(
        FoodVersionEvidence,
        on_delete=models.CASCADE,
        related_name="sources",
    )

    title = models.CharField(max_length=200)
    publisher = models.CharField(max_length=160, blank=True)
    url = models.URLField(max_length=500)

    retrieved_facts = models.JSONField()
    is_official = models.BooleanField(null=True, blank=True, default=None)

    accessed_on = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["food_version_evidence", "url"],
                name="unique_source_url_per_evidence",
            ),
        ]

    def clean(self):
        super().clean()
        if not has_retrieved_nutrition(self.retrieved_facts):
            raise ValidationError(
                {
                    "retrieved_facts": "Include at least one nutrient retrieved from this source."
                }
            )

    def __str__(self):
        return self.title
