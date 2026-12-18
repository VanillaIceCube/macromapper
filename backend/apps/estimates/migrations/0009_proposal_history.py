"""Keep the acceptance timestamp authoritative, including after diary deletion."""

from django.db import migrations, models


def check_acceptance(apps, schema_editor):
    proposals = apps.get_model("estimates", "MealProposal").objects.using(
        schema_editor.connection.alias
    )
    inconsistent = proposals.exclude(
        models.Q(status="draft", accepted_at__isnull=True, meal_entry__isnull=True)
        | models.Q(status="accepted", accepted_at__isnull=False)
    ).first()
    if inconsistent:
        raise ValueError(
            f"Review acceptance for proposal {inconsistent.pk} before migrating."
        )


def restore_status(apps, schema_editor):
    proposals = apps.get_model("estimates", "MealProposal").objects.using(
        schema_editor.connection.alias
    )
    proposals.filter(accepted_at__isnull=False).update(status="accepted")


class Migration(migrations.Migration):
    dependencies = [("estimates", "0008_proposal_titles")]

    operations = [
        migrations.RenameField("mealproposal", "provider_name", "estimation_provider"),
        migrations.RenameField("mealproposal", "provider_model", "estimation_model"),
        migrations.RenameField(
            "mealproposal", "provider_response_id", "estimation_response_id"
        ),
        migrations.RenameField("mealproposal", "accepted_meal", "meal_entry"),
        migrations.AlterField(
            "mealproposal", "description", models.TextField(max_length=2000, blank=True)
        ),
        migrations.RemoveIndex("mealproposal", "estimates_m_owner_i_c852eb_idx"),
        migrations.RunPython(check_acceptance, restore_status),
        migrations.RemoveField("mealproposal", "status"),
        migrations.AddIndex(
            "mealproposal",
            models.Index(fields=["owner", "created_at"], name="proposal_owner_created"),
        ),
        migrations.AddConstraint(
            "mealproposal",
            models.CheckConstraint(
                condition=models.Q(meal_entry__isnull=True)
                | models.Q(accepted_at__isnull=False),
                name="proposal_entry_requires_acceptance",
            ),
        ),
        migrations.AddConstraint(
            "mealproposal",
            models.CheckConstraint(
                condition=models.Q(confidence_score__isnull=True)
                | models.Q(confidence_score__range=(0, 1)),
                name="proposal_confidence_range",
            ),
        ),
        migrations.RenameField("mealproposalrevision", "parent_revision", "parent"),
        migrations.AlterField(
            "mealproposalrevision",
            "parent",
            models.ForeignKey(
                "estimates.mealproposalrevision",
                on_delete=models.CASCADE,
                null=True,
                blank=True,
                related_name="children",
            ),
        ),
        migrations.RenameField("mealproposalrevision", "follow_up", "change_request"),
        migrations.RenameField("mealproposalrevision", "message", "change_summary"),
        migrations.AddField(
            "mealproposalrevision", "entry_date", models.DateField(null=True)
        ),
        migrations.AddConstraint(
            "mealproposalrevision",
            models.CheckConstraint(
                condition=models.Q(revision_number__gt=0),
                name="positive_proposal_revision_number",
            ),
        ),
    ]
