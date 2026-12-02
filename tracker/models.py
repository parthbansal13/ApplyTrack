from django.conf import settings
from django.db import models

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

    class Meta:
        ordering = ["interview_date", "interview_time"]

    def __str__(self):
        return f"{self.application.company_name} - {self.round_name}"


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

    def __str__(self):
        return f"Follow-up: {self.application.company_name} on {self.followup_date}"
