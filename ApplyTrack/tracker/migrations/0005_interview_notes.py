from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tracker", "0004_reminderlog")]
    operations = [
        migrations.AddField("interview", name, models.TextField(blank=True, editable=False, default=""), preserve_default=False)
        for name in ("prep_questions", "prep_notes", "feedback")
    ]
