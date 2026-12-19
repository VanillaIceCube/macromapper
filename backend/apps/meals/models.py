from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q

from apps.foods.nutrients import NUTRIENT_FIELDS, nutrient_amount

from .ingredients import ingredient_snapshot

MAX_MEAL_ITEMS = 50
MAX_MEAL_NOTES = 2000


class DayCompletion(models.Model):
    """A row exists only while the owner considers that day's log complete."""

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    entry_date = models.DateField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "entry_date"], name="one_completion_per_diary_day"
            )
        ]


class MealCategory(models.TextChoices):
    MEAL = "meal", "Meal"
    SNACK = "snack", "Snack"


class MealEntry(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="meal_entries",
    )

    entry_date = models.DateField(db_index=True)
    category = models.CharField(
        max_length=5, choices=MealCategory, default=MealCategory.MEAL
    )
    title = models.CharField(max_length=120)
    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["entry_date", "created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(category__in=MealCategory.values),
                name="meal_entry_category_valid",
            ),
            models.UniqueConstraint(
                fields=["owner", "entry_date"],
                condition=Q(category=MealCategory.SNACK),
                name="one_snacks_entry_per_day",
            ),
        ]
        indexes = [models.Index(fields=["owner", "entry_date"])]
        verbose_name_plural = "meal entries"

    def __str__(self):
        return f"{self.entry_date}: {self.title}"


class MealItem(models.Model):
    """The evidence record pins the base version. Adjustments belong to this portion."""

    meal_entry = models.ForeignKey(
        MealEntry,
        on_delete=models.CASCADE,
        related_name="meal_items",
    )
    food_version_evidence = models.ForeignKey(
        "foods.FoodVersionEvidence",
        on_delete=models.PROTECT,
        related_name="meal_items",
        editable=False,
    )
    position = models.PositiveSmallIntegerField(default=0)

    portion_key = models.CharField(max_length=80, default="base")
    servings = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )

    calories = nutrient_amount(max_digits=14)
    protein = nutrient_amount(max_digits=14)
    carbohydrates = nutrient_amount(max_digits=14)
    fat = nutrient_amount(max_digits=14)
    fiber = nutrient_amount(max_digits=14)
    sugar = nutrient_amount(max_digits=14)
    sodium = nutrient_amount(max_digits=14)
    cholesterol = nutrient_amount(max_digits=14)

    is_user_modified = models.BooleanField(default=False, editable=False)

    class Meta:
        ordering = ["position", "id"]
        verbose_name = "meal item"
        verbose_name_plural = "meal items"
        constraints = [
            models.UniqueConstraint(
                fields=["meal_entry", "position"],
                name="unique_meal_item_position",
            ),
            models.CheckConstraint(
                condition=Q(servings__gt=0),
                name="meal_item_servings_positive",
            ),
        ]

    @property
    def ingredient_snapshot(self):
        return ingredient_snapshot(self.ingredients.all())

    @property
    def food_version(self):
        return self.food_version_evidence.food_version

    @property
    def food_version_id(self):
        return self.food_version_evidence.food_version_id

    def __str__(self):
        return f"{self.servings} × {self.food_version.food_item.name}"


class MealIngredient(models.Model):
    """One ingredient as logged in a private meal, per serving of its parent."""

    meal_item = models.ForeignKey(
        MealItem, on_delete=models.CASCADE, related_name="ingredients"
    )
    parent = models.ForeignKey(
        "self", on_delete=models.CASCADE, related_name="children", null=True, blank=True
    )
    food_version_evidence = models.ForeignKey(
        "foods.FoodVersionEvidence",
        on_delete=models.PROTECT,
        related_name="meal_ingredients",
    )
    position = models.PositiveSmallIntegerField(default=0)

    portion_key = models.CharField(max_length=80, default="base")
    servings = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )

    # Absent keys inherit the pinned value. An explicit null clears a value.
    nutrient_overrides = models.JSONField(default=dict, blank=True)
    # Private attribution saved by older diaries but absent from the catalog.
    evidence_overrides = models.JSONField(null=True, editable=False)

    is_user_modified = models.BooleanField(default=False, editable=False)

    class Meta:
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["meal_item", "position"],
                condition=Q(parent__isnull=True),
                name="unique_meal_ingredient_root_position",
            ),
            models.UniqueConstraint(
                fields=["parent", "position"],
                name="unique_meal_ingredient_child_position",
            ),
            models.CheckConstraint(
                condition=Q(servings__gt=0),
                name="meal_ingredient_servings_positive",
            ),
            models.CheckConstraint(
                condition=~Q(parent=F("id")),
                name="meal_ingredient_not_self",
            ),
        ]

    def clean(self):
        super().clean()
        seen = {self.pk}
        parent = self.parent
        while parent is not None:
            if parent.pk in seen:
                raise ValidationError({"parent": "Ingredients cannot form a cycle."})
            if parent.meal_item_id != self.meal_item_id:
                raise ValidationError({"parent": "Choose a parent in this meal item."})
            seen.add(parent.pk)
            parent = parent.parent

        if self.meal_item_id and self.food_version_evidence_id:
            food = self.food_version_evidence.food_version.food_item
            if (
                food.visibility == food.Visibility.PRIVATE
                and food.owner_id != self.meal_item.meal_entry.owner_id
            ):
                raise ValidationError(
                    {
                        "food_version_evidence": "Cannot use another owner's private food."
                    }
                )

        if not isinstance(self.nutrient_overrides, dict):
            raise ValidationError(
                {"nutrient_overrides": "Supply nutrient keys and amounts."}
            )
        for key, value in self.nutrient_overrides.items():
            if key not in NUTRIENT_FIELDS:
                raise ValidationError({"nutrient_overrides": "Unknown nutrient."})
            if value is not None:
                try:
                    amount = Decimal(str(value))
                except InvalidOperation:
                    amount = Decimal("NaN")
                if not amount.is_finite() or amount < 0 or amount >= 100_000_000:
                    raise ValidationError(
                        {"nutrient_overrides": "Choose a valid nutrient amount."}
                    )

    def __str__(self):
        return f"{self.servings} × {self.food_version_evidence.food_version}"
