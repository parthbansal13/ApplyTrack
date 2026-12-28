from django.contrib import admin
from .models import Application, FollowUp, Interview, ReminderLog, UserProfile


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "company_name",
        "job_role",
        "user",
        "status",
        "platform",
        "application_type",
        "application_date",
        "deadline",
    )
    list_filter = ("status", "platform", "application_type")
    search_fields = ("company_name", "job_role", "user__username")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Interview)
class InterviewAdmin(admin.ModelAdmin):
    list_display = (
        "application",
        "round_name",
        "interview_date",
        "interview_time",
        "mode",
    )
    list_filter = ("mode",)
    search_fields = ("application__company_name", "round_name")
    
    readonly_fields = ("prep_questions", "prep_notes", "feedback")


@admin.register(FollowUp)
class FollowUpAdmin(admin.ModelAdmin):
    list_display = ("application", "followup_date", "is_completed", "created_at")
    list_filter = ("is_completed",)
    readonly_fields = ("created_at",)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "interview_email_enabled",
        "interview_reminder_minutes",
        "followup_email_enabled",
        "followup_reminder_minutes",
        "interview_popup_enabled",
        "interview_popup_minutes",
        "followup_popup_enabled",
        "followup_popup_minutes",
    )
    search_fields = ("user__username", "user__email")


@admin.register(ReminderLog)
class ReminderLogAdmin(admin.ModelAdmin):
    list_display = ("user", "key", "sent_at")
    search_fields = ("user__username", "key")
    readonly_fields = ("user", "key", "sent_at")

    def has_add_permission(self, request):  
        return False

