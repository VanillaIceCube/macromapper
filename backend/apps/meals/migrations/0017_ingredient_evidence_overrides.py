"""Bring databases that already applied the original 0010 up to date."""

from django.db import migrations


def ensure_column(apps, schema_editor):
    ingredient = apps.get_model("meals", "MealIngredient")
    field = ingredient._meta.get_field("evidence_overrides")
    connection = schema_editor.connection
    with connection.cursor() as cursor:
        columns = connection.introspection.get_table_description(
            cursor, ingredient._meta.db_table
        )
    if field.column not in {column.name for column in columns}:
        schema_editor.add_field(ingredient, field)


class Migration(migrations.Migration):
    dependencies = [("meals", "0016_day_completion")]

    operations = [migrations.RunPython(ensure_column, migrations.RunPython.noop)]
