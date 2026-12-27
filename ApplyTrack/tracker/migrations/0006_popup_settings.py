from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tracker", "0005_interview_notes")]
    operations = [
        migrations.AddField("userprofile", "interview_popup_enabled", models.BooleanField(default=True)),
        migrations.AddField("userprofile", "followup_popup_enabled", models.BooleanField(default=True)),
        migrations.AddField("userprofile", "interview_popup_minutes", models.PositiveIntegerField(default=0)),
        migrations.AddField("userprofile", "followup_popup_minutes", models.PositiveIntegerField(default=0)),
    ]
