from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("estimates", "0007_ai_spending")]

    operations = [
        migrations.RenameField("mealproposal", "name", "title"),
        migrations.RenameField("mealproposalrevision", "name", "title"),
    ]
