from django.db import migrations


def rename_items(items, fields):
    if not isinstance(items, list):
        return
    for item in items:
        if not isinstance(item, dict):
            continue
        for old, new in fields.items():
            if old in item:
                item[new] = item.pop(old)
        rename_items(item.get("components"), fields)


def migrate_items(apps, schema_editor, *, reverse=False):
    fields = {
        "provider_name": "producer",
        "origin_type": "origin",
        "product_identifier": "product_code",
    }
    if reverse:
        fields = {v: k for k, v in fields.items()}
    for app, name, column in (
        ("meals", "MealItem", "component_snapshot"),
        ("estimates", "MealProposal", "items"),
        ("estimates", "MealProposalRevision", "items"),
    ):
        rows = apps.get_model(app, name).objects.using(schema_editor.connection.alias)
        for pk, items in (
            rows.exclude(**{column: []}).values_list("pk", column).iterator()
        ):
            rename_items(items, fields)
            rows.filter(pk=pk).update(**{column: items})


def restore_items(apps, schema_editor):
    migrate_items(apps, schema_editor, reverse=True)


class Migration(migrations.Migration):
    dependencies = [
        ("meals", "0005_mealitem_selected_portion_key"),
        ("estimates", "0007_ai_spending"),
        ("foods", "0007_food_visibility"),
    ]
    operations = [
        migrations.RenameField("mealitem", "provider_name", "producer"),
        migrations.RunPython(migrate_items, restore_items),
    ]
