from django.db import migrations, models


# Keep the historical schema transition without requiring the retired queue backend.
class Migration(migrations.Migration):
    dependencies = [
        ("feedback", "0004_feedback_triage_queue"),
    ]
    operations = [
        migrations.AddField(
            "publicfeedbackreceipt", "triage_task_id", models.UUIDField(null=True)
        ),
        migrations.RemoveField("publicfeedbackreceipt", "triage_due_at"),
        migrations.RemoveField("publicfeedbackreceipt", "triage_claim"),
    ]
