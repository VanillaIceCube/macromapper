from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("feedback", "0003_publicfeedbackreceipt")]
    operations = [
        migrations.AddField(
            "publicfeedbackreceipt",
            "triage_due_at",
            models.DateTimeField(null=True, db_index=True),
        ),
        migrations.AddField(
            "publicfeedbackreceipt", "triage_claim", models.UUIDField(null=True)
        ),
        migrations.AddField(
            "publicfeedbackreceipt",
            "triage_attempts",
            models.PositiveIntegerField(default=0),
        ),
        migrations.AddField(
            "publicfeedbackreceipt", "triaged_at", models.DateTimeField(null=True)
        ),
    ]
