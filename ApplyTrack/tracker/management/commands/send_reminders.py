"""Email due reminders. Run once: send_reminders   Keep running: send_reminders --loop"""
import datetime
import time

from django.core.mail import send_mail
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone

from tracker.models import CLOSED_STATUSES, FollowUp, Interview, ReminderLog

NINE_AM = datetime.time(9, 0)


def aware(date, at):
    return timezone.make_aware(datetime.datetime.combine(date, at))


class Command(BaseCommand):
    help = "Email interview and follow-up reminders that are due."

    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true", help="check every 60 seconds")

    def handle(self, *args, **options):
        while True:
            close_old_connections()
            self.send_due()
            if not options["loop"]:
                return
            time.sleep(60)

    def send_due(self):
        now = timezone.localtime()
        today = now.date()

        interviews = Interview.objects.filter(
            interview_date__gte=today, application__user__is_active=True,
            application__user__profile__interview_email_enabled=True,
        ).exclude(application__status__in=CLOSED_STATUSES).select_related("application__user__profile")
        for iv in interviews:
            start = aware(iv.interview_date, iv.interview_time or NINE_AM)
            # Without a time, the reminder stays valid for the whole day.
            end = start if iv.interview_time else aware(iv.interview_date, datetime.time.max)
            lead = iv.application.user.profile.interview_reminder_minutes
            if start - datetime.timedelta(minutes=lead) <= now < end:
                when = f"{iv.interview_date:%d %b %Y}"
                if iv.interview_time:
                    when += f" at {iv.interview_time:%H:%M}"
                details = f"Round: {iv.round_name}\nWhen: {when}\nMode: {iv.mode}\n{iv.meeting_location}"
                self.send(iv.application, "Interview", f"interview:{iv.pk}:{start:%Y%m%d%H%M}", details)

        followups = FollowUp.objects.filter(
            followup_date__gte=today, is_completed=False, application__user__is_active=True,
            application__user__profile__followup_email_enabled=True,
        ).exclude(application__status__in=CLOSED_STATUSES).select_related("application__user__profile")
        for f in followups:
            lead = f.application.user.profile.followup_reminder_minutes
            if aware(f.followup_date, NINE_AM) - datetime.timedelta(minutes=lead) <= now:
                details = f"Follow-up date: {f.followup_date:%d %b %Y}\n{f.notes}"
                self.send(f.application, "Follow-up", f"followup:{f.pk}:{f.followup_date:%Y%m%d}", details)

    def send(self, application, kind, key, details):
        user = application.user
        if not user.email or ReminderLog.objects.filter(key=key).exists():
            return
        try:
            send_mail(f"{kind} reminder: {application.company_name}",
                      f"Hi {user.username},\n\n{application.company_name} - {application.job_role}\n{details}",
                      None, [user.email])
        except OSError as error:
            self.stderr.write(f"Could not email {user.email}: {error}")
            return
        ReminderLog.objects.create(user=user, key=key)
        self.stdout.write(f"Sent {kind.lower()} reminder to {user.email}")
