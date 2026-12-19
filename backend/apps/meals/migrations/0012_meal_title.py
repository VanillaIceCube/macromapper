from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("meals", "0011_evidence_and_portion_keys")]

    operations = [
        migrations.RenameField("mealentry", "name", "title"),
    ]
