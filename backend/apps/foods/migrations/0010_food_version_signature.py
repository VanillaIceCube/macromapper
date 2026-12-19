from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("foods", "0009_original_estimate")]

    operations = [
        migrations.RenameField(
            model_name="fooditemversion",
            old_name="content_fingerprint",
            new_name="signature",
        ),
    ]
