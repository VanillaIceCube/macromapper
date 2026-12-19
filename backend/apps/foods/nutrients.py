from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models

NUTRIENT_METADATA = {
    "calories": {"name": "Calories", "unit": "kcal"},
    "protein": {"name": "Protein", "unit": "g"},
    "carbohydrates": {"name": "Carbohydrates", "unit": "g"},
    "fat": {"name": "Fat", "unit": "g"},
    "fiber": {"name": "Fiber", "unit": "g"},
    "sugar": {"name": "Sugar", "unit": "g"},
    "sodium": {"name": "Sodium", "unit": "mg"},
    "cholesterol": {"name": "Cholesterol", "unit": "mg"},
}

NUTRIENT_FIELDS = tuple(NUTRIENT_METADATA)


def nutrient_amount(*, max_digits):
    """Missing nutrition is unknown. An explicit zero is a measured amount."""
    return models.DecimalField(
        max_digits=max_digits,
        decimal_places=4,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )
