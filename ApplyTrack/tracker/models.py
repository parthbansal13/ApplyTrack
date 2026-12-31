from django.conf import settings
from django.db import models
from django.utils import timezone

class Application(models.Model):
    APPLICATION_TYPES = [
        ("Internship", "Internship"),
        ("Full-time", "Full-time"),
        ("Part-time", "Part-time"),
    ]
    PLATFORMS = [
        ("LinkedIn", "LinkedIn"),
        ("Naukri", "Naukri"),
        ("Internshala", "Internshala"),
        ("Company Website", "Company Website"),
        ("Other", "Other"),
    ]
    STATUSES = [
        ("Interested", "Interested"),
        ("Applied", "Applied"),
        ("Assessment", "Assessment"),
        ("Interview", "Interview"),
        ("Offer", "Offer"),
        ("Rejected", "Rejected"),
        ("Withdrawn", "Withdrawn"),
    ]
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="applications"
    )
    company_name = models.CharField(max_length=120)
    job_role = models.CharField(max_length=120)
    application_type = models.CharField(
        max_length=20, choices=APPLICATION_TYPES, default="Full-time"
    )
    platform = models.CharField(max_length=30, choices=PLATFORMS, default="LinkedIn")
    application_date = models.DateField()
    job_url = models.URLField(blank=True)
    location = models.CharField(max_length=120, blank=True)
    salary_stipend = models.CharField(max_length=80, blank=True)
    deadline = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUSES, default="Interested")
    notes = models.TextField(blank=True)
    resume = models.FileField(upload_to='resumes/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-application_date", "-created_at"]

    def __str__(self):
        return f"{self.company_name} - {self.job_role}"


class Interview(models.Model):
    MODES = [("Online", "Online"), ("Offline", "Offline")]
    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="interviews"
    )
    round_name = models.CharField(max_length=100)
    interview_date = models.DateField()
    interview_time = models.TimeField(null=True, blank=True)
    mode = models.CharField(max_length=10, choices=MODES, default="Online")
    meeting_location = models.CharField(max_length=250, blank=True)
    notes = models.TextField(blank=True)
    # Edited only on the Preparation and Feedback pages.
    prep_questions = models.TextField(blank=True, editable=False)
    prep_notes = models.TextField(blank=True, editable=False)
    feedback = models.TextField(blank=True, editable=False)

    class Meta:
        ordering = ["interview_date", "interview_time"]

    @property
    def is_completed(self):
        """The date and time have passed. Without a time, after the whole day."""
        now = timezone.localtime()
        if self.interview_date == now.date():
            return self.interview_time is not None and self.interview_time <= now.time()
        return self.interview_date < now.date()

    def __str__(self):
        return f"{self.application.company_name} - {self.round_name}"


FOLLOWUP_EXPIRY_DAYS = 7


class FollowUp(models.Model):
    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="followups"
    )
    followup_date = models.DateField()
    notes = models.TextField(blank=True)
    is_completed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["followup_date"]

    @property
    def is_expired(self):
        """Still pending more than 7 days after its date: stop chasing this one."""
        days = (timezone.localdate() - self.followup_date).days
        return not self.is_completed and days > FOLLOWUP_EXPIRY_DAYS

    def __str__(self):
        return f"Follow-up: {self.application.company_name} on {self.followup_date}"


# No reminders are sent for applications in these states.
CLOSED_STATUSES = ("Rejected", "Withdrawn")


class UserProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile')
    interview_email_enabled = models.BooleanField(default=False)
    followup_email_enabled = models.BooleanField(default=False)
    interview_reminder_minutes = models.PositiveIntegerField(default=60)
    followup_reminder_minutes = models.PositiveIntegerField(default=1440)
    # Website popups. 0 minutes = show once on the day itself.
    interview_popup_enabled = models.BooleanField(default=True)
    followup_popup_enabled = models.BooleanField(default=True)
    interview_popup_minutes = models.PositiveIntegerField(default=0)
    followup_popup_minutes = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f'Preferences for {self.user.username}'


class ReminderLog(models.Model):
    """One row per reminder already emailed, so it is never sent twice."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    key = models.CharField(max_length=100, unique=True)
    sent_at = models.DateTimeField(auto_now_add=True)
