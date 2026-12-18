from django.db import migrations


def version_definition(version):
    """Read the FoodComponent layout used before migration 0013."""
    from apps.foods.nutrients import NUTRIENT_FIELDS

    return {
        **{
            key: getattr(version, key)
            for key in (
                "serving_quantity",
                "serving_unit",
                "serving_label",
                "serving_weight_grams",
                "serving_volume_ml",
                "natural_servings",
            )
        },
        "nutrients": {key: getattr(version, key) for key in NUTRIENT_FIELDS},
        "ingredients": [
            {
                "food_version": component.child_version,
                "servings": component.servings,
                "position": component.order,
            }
            for component in version.components.select_related(
                "child_version__food_item"
            )
        ],
    }


def migrate_catalog(apps, schema_editor):
    from collections import defaultdict

    from apps.foods.identity import definition_signature, digest, food_signature

    db = schema_editor.connection.alias
    foods = apps.get_model("foods", "FoodItem").objects.using(db)
    versions = apps.get_model("foods", "FoodItemVersion").objects.using(db)
    evidence = apps.get_model("foods", "FoodVersionEvidence").objects.using(db)
    foods.filter(visibility="personal").update(visibility="private")
    foods.filter(visibility="shared").update(visibility="public")
    foods.update(signature=None)
    groups = defaultdict(list)
    for food in foods.iterator():
        # Retain former product references without promoting them to verified sources.
        if food.current_version_id and (food.market or food.identity_url):
            metadata = {
                "legacy_identity": {"market": food.market, "url": food.identity_url}
            }
            evidence.get_or_create(
                food_version_id=food.current_version_id,
                fingerprint=digest(metadata),
                defaults={"metadata": metadata},
            )
        if (
            food.visibility == "public"
            and not food.archived_at
            and not food.merged_into_id
        ):
            key = food_signature(
                name=food.name,
                producer=food.producer,
                origin=food.origin,
                product_code=food.product_code,
            )
            groups[key].append(food.pk)
    # Never choose a winner for formerly distinct regional products.
    for key, ids in groups.items():
        if len(ids) == 1:
            foods.filter(pk=ids[0]).update(signature=key)

    # Components are pinned to pre-existing versions. Refresh derived hashes
    # from the leaves upward without touching nutrition or historical links.
    edges = apps.get_model("foods", "FoodComponent").objects.using(db)
    parents = defaultdict(set)
    for parent, child in edges.values_list("parent_version_id", "child_version_id"):
        parents[parent].add(child)
    while parents:
        ready = [pk for pk, children in parents.items() if children.isdisjoint(parents)]
        if not ready:
            raise ValueError("Cannot reindex cyclic food components.")
        for version in versions.filter(pk__in=ready):
            parents.pop(version.pk)
            definition = version_definition(version)
            definition["nutrient_provenance"] = version.evidence
            # These historical children still use the column name from 0006.
            for component in definition["ingredients"]:
                child = component["food_version"]
                child.signature = child.content_fingerprint or definition_signature(
                    version_definition(child)
                )
            versions.filter(pk=version.pk).update(
                content_fingerprint=definition_signature(definition)
            )


def restore_visibility(apps, schema_editor):
    foods = apps.get_model("foods", "FoodItem").objects.using(
        schema_editor.connection.alias
    )
    foods.filter(visibility="private").update(visibility="personal")
    foods.filter(visibility="public").update(visibility="shared", signature=None)


class Migration(migrations.Migration):
    dependencies = [("foods", "0006_canonical_food_identity")]
    operations = [
        migrations.RemoveConstraint("fooditem", "food_scope_matches_owner"),
        migrations.RemoveConstraint("fooditem", "food_shared_fingerprint_scope"),
        migrations.RemoveIndex("fooditem", "foods_foodi_scope_4b1c7e_idx"),
        migrations.RenameField("fooditem", "scope", "visibility"),
        migrations.RenameField("fooditem", "provider_name", "producer"),
        migrations.RenameField("fooditem", "product_identifier", "product_code"),
        migrations.RenameField("fooditem", "origin_type", "origin"),
        migrations.RenameField("fooditem", "canonical_identity", "signature"),
        migrations.RunPython(migrate_catalog, restore_visibility),
        migrations.RemoveField("fooditem", "market"),
        migrations.RemoveField("fooditem", "identity_url"),
        migrations.RemoveField("fooditem", "shared_fingerprint"),
    ]
