from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("feedback", "0005_django_tasks")]
    operations = [
        migrations.DeleteModel(name="PublicFeedbackReceipt"),
        # Only installations that ran the former queue backend have this table.
        migrations.RunSQL("DROP TABLE IF EXISTS django_tasks_database_dbtaskresult"),
    ]
