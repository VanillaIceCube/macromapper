from django.db import migrations, models


def migrate_pending_receipts(apps, schema_editor):
    alias = schema_editor.connection.alias
    receipts = apps.get_model("feedback", "PublicFeedbackReceipt").objects.using(alias)
    jobs = apps.get_model("django_tasks_database", "DBTaskResult").objects.using(alias)
    pending = receipts.filter(
        publish_started=True, triaged_at__isnull=True, triage_due_at__isnull=False
    )
    for receipt in pending.iterator():
        job = jobs.create(
            args_kwargs={"args": [receipt.pk], "kwargs": {}},
            task_path="apps.feedback.tasks.triage_feedback",
            queue_name="feedback",
            backend_name="default",
            run_after=receipt.triage_due_at,
        )
        receipts.filter(pk=receipt.pk).update(triage_task_id=job.pk)


def restore_pending_receipts(apps, schema_editor):
    from django.utils import timezone

    alias = schema_editor.connection.alias
    receipts = apps.get_model("feedback", "PublicFeedbackReceipt").objects.using(alias)
    jobs = apps.get_model("django_tasks_database", "DBTaskResult").objects.using(alias)
    pending = receipts.filter(
        triage_task_id__isnull=False, publish_started=True, triaged_at__isnull=True
    )
    pending.update(triage_due_at=timezone.now())
    jobs.filter(
        task_path="apps.feedback.tasks.triage_feedback", queue_name="feedback"
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("feedback", "0004_feedback_triage_queue"),
        ("django_tasks_database", "0021_conditional_partial_index_ordering"),
    ]
    operations = [
        migrations.AddField(
            "publicfeedbackreceipt", "triage_task_id", models.UUIDField(null=True)
        ),
        migrations.RunPython(migrate_pending_receipts, restore_pending_receipts),
        migrations.RemoveField("publicfeedbackreceipt", "triage_due_at"),
        migrations.RemoveField("publicfeedbackreceipt", "triage_claim"),
    ]
