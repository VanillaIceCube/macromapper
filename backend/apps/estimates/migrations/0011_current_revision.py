"""Make the current revision the sole source of editable meal content."""

from django.db import migrations, models


def link_current_revision(apps, schema_editor):
    db = schema_editor.connection.alias
    proposals = apps.get_model("estimates", "MealProposal").objects.using(db)
    revisions = apps.get_model("estimates", "MealProposalRevision").objects.using(db)
    for proposal in proposals.iterator():
        history = revisions.filter(proposal_id=proposal.pk).order_by("revision_number")
        previous = None
        for pk, parent_id in history.values_list("pk", "parent_id"):
            if parent_id != previous:
                raise ValueError(
                    f"Review non-linear history for proposal {proposal.pk}."
                )
            previous = pk
        latest = history.last()
        content = dict(
            title=proposal.title,
            notes=proposal.notes,
            entry_date=proposal.entry_date,
            meal_items=proposal.items,
        )
        # Preserve a draft that never had a revision or changed after its last one.
        # Do not assign the current meal date to an undated historical snapshot.
        if latest is None or any(
            getattr(latest, key) != value for key, value in content.items()
        ):
            revision_type = (
                "accepted"
                if proposal.accepted_at
                else ("user_reviewed" if latest else "generated")
            )
            latest = revisions.create(
                proposal_id=proposal.pk,
                revision_number=latest.revision_number + 1 if latest else 1,
                revision_type=revision_type,
                parent_id=previous,
                **content,
            )
            revisions.filter(pk=latest.pk).update(created_at=proposal.updated_at)
        proposals.filter(pk=proposal.pk).update(current_revision_id=latest.pk)


def restore_content(apps, schema_editor):
    db = schema_editor.connection.alias
    proposals = apps.get_model("estimates", "MealProposal").objects.using(db)
    revisions = apps.get_model("estimates", "MealProposalRevision").objects.using(db)
    for proposal in proposals.select_related("current_revision").iterator():
        current = proposal.current_revision
        if (
            current is None
            or current.proposal_id != proposal.pk
            or not current.entry_date
        ):
            raise ValueError(f"Review the current revision for proposal {proposal.pk}.")
        proposals.filter(pk=proposal.pk).update(
            title=current.title,
            notes=current.notes,
            items=current.meal_items,
            entry_date=current.entry_date,
        )
        previous = None
        for pk in (
            revisions.filter(proposal_id=proposal.pk)
            .order_by("revision_number")
            .values_list("pk", flat=True)
        ):
            revisions.filter(pk=pk).update(parent_id=previous)
            previous = pk


class Migration(migrations.Migration):
    dependencies = [
        ("estimates", "0010_estimation_method"),
        # This earlier migration rewrites food fields inside both items columns.
        ("meals", "0006_meal_food_fields"),
    ]

    operations = [
        migrations.RenameField("mealproposalrevision", "kind", "revision_type"),
        migrations.RenameField("mealproposalrevision", "items", "meal_items"),
        migrations.AlterField(
            "mealproposalrevision",
            "meal_items",
            models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            "mealproposal",
            "current_revision",
            models.OneToOneField(
                "estimates.mealproposalrevision",
                blank=True,
                editable=False,
                null=True,
                on_delete=models.RESTRICT,
                related_name="current_for_proposal",
            ),
        ),
        # On rollback these columns are populated before restoring NOT NULL.
        migrations.AlterField(
            "mealproposal", "entry_date", models.DateField(db_index=True, null=True)
        ),
        migrations.AlterField(
            "mealproposal", "title", models.CharField(max_length=120, null=True)
        ),
        migrations.AlterField(
            "mealproposal",
            "notes",
            models.TextField(max_length=2000, blank=True, null=True),
        ),
        migrations.RunPython(link_current_revision, restore_content),
        migrations.RemoveField("mealproposalrevision", "parent"),
        migrations.RemoveField("mealproposal", "title"),
        migrations.RemoveField("mealproposal", "entry_date"),
        migrations.RemoveField("mealproposal", "notes"),
        migrations.RemoveField("mealproposal", "items"),
    ]
