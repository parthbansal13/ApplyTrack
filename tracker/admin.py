from django.contrib import admin

from .models import Application, Interview, FollowUp


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ("company_name", "job_role", "user", "status", "application_date")
    list_filter = ("status", "platform", "application_type")
    search_fields = ("company_name", "job_role", "user__username")


@admin.register(Interview)
class InterviewAdmin(admin.ModelAdmin):
    list_display = ("application", "round_name", "interview_date", "mode")
    list_filter = ("mode",)


@admin.register(FollowUp)
class FollowUpAdmin(admin.ModelAdmin):
    list_display = ("application", "followup_date", "is_completed")
    list_filter = ("is_completed",)
