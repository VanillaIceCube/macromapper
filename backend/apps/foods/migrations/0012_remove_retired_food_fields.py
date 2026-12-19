"""Drop obsolete copy links and migration metadata. Rollback recreates empty fields."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("foods", "0011_structured_evidence")]

    operations = [
        migrations.RemoveField("fooditemversion", "derived_from"),
        migrations.RemoveField("foodversionevidence", "legacy_metadata"),
    ]
