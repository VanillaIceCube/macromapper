from django.contrib import admin
from django.db.models import Count
from django.urls import reverse
from django.utils.html import format_html

from .models import (
    FoodIngredient,
    FoodItem,
    FoodItemVersion,
    FoodVersionEvidence,
    NutritionSource,
)


def admin_change_link(obj, label=None):
    """Return a consistent link to another admin record."""
    if obj is None:
        return "-"
    url = reverse(
        f"admin:{obj._meta.app_label}_{obj._meta.model_name}_change",
        args=(obj.pk,),
    )
    return format_html('<a href="{}">{}</a>', url, label or str(obj))


def display_number(value):
    return format(value.normalize(), "f")


class ArchiveStatusFilter(admin.SimpleListFilter):
    title = "status"
    parameter_name = "archive_status"

    def lookups(self, request, model_admin):
        return (("active", "Active"), ("archived", "Archived"))

    def queryset(self, request, queryset):
        if self.value() == "active":
            return queryset.filter(archived_at__isnull=True)
        if self.value() == "archived":
            return queryset.filter(archived_at__isnull=False)
        return queryset


class ImmutableAdminMixin:
    """Expose versioned catalog records without mutable admin forms."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class NutritionSourceInline(ImmutableAdminMixin, admin.TabularInline):
    model = NutritionSource
    extra = 0
    fields = ("title", "publisher", "source_link", "accessed_on")
    readonly_fields = fields
    verbose_name = "nutrition source"
    verbose_name_plural = "Nutrition sources"

    @admin.display(description="Source")
    def source_link(self, obj):
        if not obj.url:
            return "-"
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">Open source ↗</a>',
            obj.url,
        )


class FoodIngredientInline(ImmutableAdminMixin, admin.TabularInline):
    model = FoodIngredient
    fk_name = "recipe"
    extra = 0
    fields = ("position", "ingredient_link", "servings")
    readonly_fields = fields
    verbose_name = "ingredient"
    verbose_name_plural = "Ingredients"

    @admin.display(description="Ingredient")
    def ingredient_link(self, obj):
        return admin_change_link(obj.ingredient)


@admin.register(FoodItem)
class FoodItemAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "producer",
        "visibility",
        "origin",
        "current_version_summary",
        "version_count",
        "meal_log_count",
        "is_active",
    )
    list_filter = (ArchiveStatusFilter, "visibility", "origin")
    search_fields = ("name", "producer", "owner__username", "owner__email")
    autocomplete_fields = ("owner",)
    list_select_related = ("owner", "current_version")
    list_per_page = 50
    save_on_top = True
    fieldsets = (
        (
            "Food identity",
            {
                "fields": (
                    "name",
                    "producer",
                    "origin",
                    "product_code",
                    "signature",
                )
            },
        ),
        (
            "Ownership and visibility",
            {"fields": ("visibility", "owner", "archived_at")},
        ),
        ("Current nutrition definition", {"fields": ("current_version_link",)}),
        (
            "Record history",
            {
                "classes": ("collapse",),
                "fields": ("created_at", "updated_at"),
            },
        ),
    )
    readonly_fields = (
        "current_version",
        "current_version_link",
        "signature",
        "created_at",
        "updated_at",
    )

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("owner", "current_version")
            .annotate(
                _admin_version_count=Count("versions", distinct=True),
                _admin_meal_log_count=Count(
                    "versions__evidence_records__meal_items", distinct=True
                ),
            )
        )

    def get_readonly_fields(self, request, obj=None):
        fields = list(self.readonly_fields)
        if obj is not None:
            fields.extend(("visibility", "owner"))
        return fields

    @admin.display(description="Current version")
    def current_version_link(self, obj):
        if obj is None or obj.pk is None:
            return "Available after the food is created."
        return admin_change_link(obj.current_version)

    @admin.display(
        description="Current nutrition", ordering="current_version__version_number"
    )
    def current_version_summary(self, obj):
        version = obj.current_version
        if version is None:
            return "-"
        serving = version.serving_label or (
            f"{display_number(version.serving_quantity)} "
            f"{version.get_serving_unit_display()}"
        )
        calories = (
            f"{display_number(version.calories)} kcal"
            if version.calories is not None
            else "unknown kcal"
        )
        label = f"v{version.version_number} · {serving} · {calories}"
        return admin_change_link(version, label)

    @admin.display(description="Versions", ordering="_admin_version_count")
    def version_count(self, obj):
        return obj._admin_version_count

    @admin.display(description="Meal logs", ordering="_admin_meal_log_count")
    def meal_log_count(self, obj):
        return obj._admin_meal_log_count

    @admin.display(boolean=True, description="Active", ordering="archived_at")
    def is_active(self, obj):
        return obj.archived_at is None


class FoodVersionEvidenceInline(ImmutableAdminMixin, admin.TabularInline):
    model = FoodVersionEvidence
    extra = 0
    fields = (
        "holistic_provenance",
        "confidence_score",
        "is_original",
        "is_preferred",
        "created_at",
    )
    readonly_fields = fields
    show_change_link = True


@admin.register(FoodVersionEvidence)
class FoodVersionEvidenceAdmin(ImmutableAdminMixin, admin.ModelAdmin):
    list_display = (
        "food_version",
        "holistic_provenance",
        "confidence_score",
        "is_original",
        "is_preferred",
        "created_at",
    )
    list_filter = ("holistic_provenance", "is_preferred", "is_original")
    list_select_related = ("food_version__food_item",)
    readonly_fields = (
        "signature",
        "is_original",
        "is_preferred",
        "created_at",
    )
    inlines = (NutritionSourceInline,)


@admin.register(FoodItemVersion)
class FoodItemVersionAdmin(ImmutableAdminMixin, admin.ModelAdmin):
    list_display = (
        "food_item_link",
        "version_number",
        "is_current",
        "serving_summary",
        "calories_display",
        "macro_summary",
        "holistic_provenance",
        "source_count",
        "ingredient_count",
        "created_at",
    )
    list_display_links = ("version_number",)
    list_filter = ("serving_unit", "created_at")
    search_fields = (
        "food_item__name",
        "food_item__producer",
        "created_by__username",
        "created_by__email",
    )
    date_hierarchy = "created_at"
    list_select_related = ("food_item", "created_by")
    list_per_page = 50
    readonly_fields = (
        "food_item_link",
        "version_number",
        "serving_quantity",
        "serving_unit",
        "serving_label",
        "serving_weight_grams",
        "serving_volume_ml",
        "signature",
        "natural_servings",
        "calories",
        "protein",
        "carbohydrates",
        "fat",
        "fiber",
        "sugar",
        "sodium",
        "cholesterol",
        "created_by",
        "created_at",
    )
    fieldsets = (
        (
            "Food version",
            {
                "fields": (
                    "food_item_link",
                    "version_number",
                    "signature",
                )
            },
        ),
        (
            "Serving",
            {
                "fields": (
                    "serving_quantity",
                    "serving_unit",
                    "serving_label",
                    "serving_weight_grams",
                    "serving_volume_ml",
                    "natural_servings",
                )
            },
        ),
        (
            "Nutrition per serving",
            {
                "fields": (
                    ("calories", "protein"),
                    ("carbohydrates", "fat"),
                    ("fiber", "sugar"),
                    ("sodium", "cholesterol"),
                )
            },
        ),
        (
            "Record history",
            {
                "classes": ("collapse",),
                "fields": ("created_by", "created_at"),
            },
        ),
    )
    inlines = (FoodVersionEvidenceInline, FoodIngredientInline)

    @admin.display(description="Holistic provenance")
    def holistic_provenance(self, obj):
        return obj.preferred_evidence.get_holistic_provenance_display()

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("food_item", "created_by")
            .prefetch_related("evidence_records")
            .annotate(
                _admin_source_count=Count(
                    "evidence_records__sources__url", distinct=True
                ),
                _admin_ingredient_count=Count("ingredients", distinct=True),
            )
        )

    @admin.display(description="Food", ordering="food_item__name")
    def food_item_link(self, obj):
        return admin_change_link(obj.food_item)

    @admin.display(boolean=True, description="Current")
    def is_current(self, obj):
        return obj.food_item.current_version_id == obj.pk

    @admin.display(description="Serving", ordering="serving_quantity")
    def serving_summary(self, obj):
        if obj.serving_label:
            return obj.serving_label
        return (
            f"{display_number(obj.serving_quantity)} {obj.get_serving_unit_display()}"
        )

    @admin.display(description="Calories", ordering="calories", empty_value="-")
    def calories_display(self, obj):
        return (
            f"{display_number(obj.calories)} kcal" if obj.calories is not None else None
        )

    @admin.display(description="Protein / carbs / fat")
    def macro_summary(self, obj):
        values = (obj.protein, obj.carbohydrates, obj.fat)
        return " / ".join(
            "-" if value is None else f"{display_number(value)}g" for value in values
        )

    @admin.display(description="Sources", ordering="_admin_source_count")
    def source_count(self, obj):
        return obj._admin_source_count

    @admin.display(description="Ingredients", ordering="_admin_ingredient_count")
    def ingredient_count(self, obj):
        return obj._admin_ingredient_count


@admin.register(FoodIngredient)
class FoodIngredientAdmin(ImmutableAdminMixin, admin.ModelAdmin):
    list_display = (
        "recipe_link",
        "ingredient_link",
        "servings",
        "position",
    )
    list_display_links = ("servings",)
    search_fields = (
        "recipe__food_item__name",
        "ingredient__food_item__name",
    )
    list_select_related = (
        "recipe__food_item",
        "ingredient__food_item",
    )
    readonly_fields = (
        "recipe_link",
        "ingredient_link",
        "servings",
        "position",
    )
    fields = readonly_fields

    @admin.display(description="Recipe")
    def recipe_link(self, obj):
        return admin_change_link(obj.recipe)

    @admin.display(description="Ingredient")
    def ingredient_link(self, obj):
        return admin_change_link(obj.ingredient)


@admin.register(NutritionSource)
class NutritionSourceAdmin(ImmutableAdminMixin, admin.ModelAdmin):
    list_display = (
        "title",
        "food_version_evidence_link",
        "publisher",
        "source_link",
        "accessed_on",
    )
    list_display_links = ("title",)
    list_filter = ("publisher", "accessed_on")
    search_fields = (
        "title",
        "publisher",
        "url",
        "food_version_evidence__food_version__food_item__name",
        "food_version_evidence__food_version__food_item__producer",
    )
    date_hierarchy = "accessed_on"
    list_select_related = ("food_version_evidence__food_version__food_item",)
    readonly_fields = (
        "food_version_evidence_link",
        "title",
        "publisher",
        "source_link",
        "accessed_on",
    )
    fields = readonly_fields

    @admin.display(description="Food version evidence")
    def food_version_evidence_link(self, obj):
        return admin_change_link(obj.food_version_evidence)

    @admin.display(description="Source")
    def source_link(self, obj):
        if not obj.url:
            return "-"
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">Open source ↗</a>',
            obj.url,
        )
