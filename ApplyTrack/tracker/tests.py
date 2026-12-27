import datetime
import re
from django.core import mail
from django.core.management import call_command
from django.utils import timezone
from tracker.models import Application, FollowUp, Interview, UserProfile
from datetime import date

from datetime import time, timedelta

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, Client
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Application, Interview, FollowUp


class CacheClearingTestCase(TestCase):
    """The login/register throttle stores counters in the cache; reset it per test."""

    def setUp(self):
        super().setUp()
        cache.clear()


class ApplyTrackAPITests(CacheClearingTestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(
            username="candidate_one",
            password="StrongPass!2026",
            email="one@example.com",
        )
        self.other_user = User.objects.create_user(
            username="candidate_two",
            password="StrongPass!2026",
            email="two@example.com",
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.application = Application.objects.create(
            user=self.user,
            company_name="Acme Technologies",
            job_role="Python Developer",
            application_type="Full-time",
            platform="LinkedIn",
            application_date=date(2026, 12, 1),
            status="Applied",
        )
        self.other_application = Application.objects.create(
            user=self.other_user,
            company_name="Private Company",
            job_role="Engineer",
            application_date=date(2026, 12, 2),
        )

    def test_application_list_is_scoped_to_current_user(self):
        response = self.client.get("/api/applications/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["company_name"], "Acme Technologies")

    def test_application_search_and_filters(self):
        response = self.client.get("/api/applications/?search=python&status=Applied")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        response = self.client.get("/api/applications/?search=missing")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 0)

    def test_application_filters_reject_invalid_values_and_date_ranges(self):
        response = self.client.get("/api/applications/?status=NotAStatus")
        self.assertEqual(response.status_code, 400)
        response = self.client.get("/api/applications/?date_from=not-a-date")
        self.assertEqual(response.status_code, 400)
        response = self.client.get(
            "/api/applications/?date_from=2026-12-10&date_to=2026-12-01"
        )
        self.assertEqual(response.status_code, 400)

    def test_application_create_update_and_delete(self):
        payload = {
            "company_name": "New Company",
            "job_role": "Backend Developer",
            "application_type": "Internship",
            "platform": "Naukri",
            "application_date": "2026-12-03",
            "deadline": None,
            "status": "Interested",
        }
        created = self.client.post("/api/applications/", payload, format="json")
        self.assertEqual(created.status_code, 201)
        application_id = created.data["id"]
        updated = self.client.patch(
            f"/api/applications/{application_id}/",
            {"status": "Interview"},
            format="json",
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["status"], "Interview")
        deleted = self.client.delete(f"/api/applications/{application_id}/")
        self.assertEqual(deleted.status_code, 204)

    def test_user_cannot_access_another_users_application(self):
        response = self.client.get(f"/api/applications/{self.other_application.id}/")
        self.assertEqual(response.status_code, 404)
        response = self.client.patch(
            f"/api/applications/{self.other_application.id}/",
            {"status": "Offer"},
            format="json",
        )
        self.assertEqual(response.status_code, 404)

    def test_interview_create_and_user_ownership(self):
        payload = {
            "application": self.application.id,
            "round_name": "Technical",
            "interview_date": "2026-12-10",
            "interview_time": None,
            "mode": "Online",
        }
        created = self.client.post("/api/interviews/", payload, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["company_name"], "Acme Technologies")
        payload["application"] = self.other_application.id
        rejected = self.client.post("/api/interviews/", payload, format="json")
        self.assertEqual(rejected.status_code, 400)

    def test_followup_create_toggle_and_user_ownership(self):
        payload = {
            "application": self.application.id,
            "followup_date": "2026-12-12",
            "notes": "Email recruiter",
            "is_completed": False,
        }
        created = self.client.post("/api/followups/", payload, format="json")
        self.assertEqual(created.status_code, 201)
        followup_id = created.data["id"]
        updated = self.client.patch(
            f"/api/followups/{followup_id}/", {"is_completed": True}, format="json"
        )
        self.assertEqual(updated.status_code, 200)
        self.assertTrue(updated.data["is_completed"])
        payload["application"] = self.other_application.id
        rejected = self.client.post("/api/followups/", payload, format="json")
        self.assertEqual(rejected.status_code, 400)

    def test_related_records_are_deleted_with_application(self):
        Interview.objects.create(
            application=self.application,
            round_name="HR",
            interview_date=date(2026, 12, 15),
        )
        FollowUp.objects.create(
            application=self.application, followup_date=date(2026, 12, 16)
        )
        self.client.delete(f"/api/applications/{self.application.id}/")
        self.assertFalse(
            Interview.objects.filter(application_id=self.application.id).exists()
        )
        self.assertFalse(
            FollowUp.objects.filter(application_id=self.application.id).exists()
        )

    def test_dashboard_and_feature_pages_require_login(self):
        anonymous = APIClient()
        for path in ("/applications/", "/interviews/", "/followups/", "/calendar/"):
            response = anonymous.get(path)
            self.assertEqual(response.status_code, 302)

    def test_visitor_sees_intro_page_at_home(self):
        response = self.client.get("/")
        self.assertTemplateUsed(response, "tracker/intro.html")
        self.assertContains(response, 'href="/login/"')
        self.assertContains(response, 'href="/register/"')

    def test_authenticated_pages_render_successfully(self):
        client = Client()
        client.force_login(self.user)
        Interview.objects.create(
            application=self.application,
            round_name="Technical Round",
            interview_date=date(2026, 12, 20),
        )
        FollowUp.objects.create(
            application=self.application,
            followup_date=date(2026, 12, 21),
            notes="Send a follow-up email",
        )
        for path in (
            "/",
            "/applications/",
            "/interviews/",
            "/followups/",
            "/calendar/",
        ):
            with self.subTest(path=path):
                response = client.get(path)
                self.assertEqual(response.status_code, 200)

    def test_interview_and_followup_lists_are_user_scoped(self):
        Interview.objects.create(
            application=self.application,
            round_name="My interview",
            interview_date=date(2026, 12, 20),
        )
        Interview.objects.create(
            application=self.other_application,
            round_name="Other interview",
            interview_date=date(2026, 12, 20),
        )
        FollowUp.objects.create(
            application=self.application, followup_date=date(2026, 12, 22)
        )
        FollowUp.objects.create(
            application=self.other_application, followup_date=date(2026, 12, 23)
        )
        interviews = self.client.get("/api/interviews/")
        followups = self.client.get("/api/followups/")
        self.assertEqual(interviews.status_code, 200)
        self.assertEqual(followups.status_code, 200)
        self.assertEqual(len(interviews.data), 1)
        self.assertEqual(len(followups.data), 1)

    def test_interview_and_followup_detail_update_delete(self):
        interview = Interview.objects.create(
            application=self.application,
            round_name="Initial",
            interview_date=date(2026, 12, 20),
        )
        updated_interview = self.client.patch(
            f"/api/interviews/{interview.id}/", {"round_name": "Final"}, format="json"
        )
        self.assertEqual(updated_interview.status_code, 200)
        self.assertEqual(updated_interview.data["round_name"], "Final")
        self.assertEqual(
            self.client.delete(f"/api/interviews/{interview.id}/").status_code, 204
        )

        followup = FollowUp.objects.create(
            application=self.application, followup_date=date(2026, 12, 22)
        )
        self.assertEqual(
            self.client.get(f"/api/followups/{followup.id}/").status_code, 200
        )
        self.assertEqual(
            self.client.delete(f"/api/followups/{followup.id}/").status_code, 204
        )

    def test_application_rejects_blank_company_and_role(self):
        response = self.client.post(
            "/api/applications/",
            {
                "company_name": "   ",
                "job_role": "Developer",
                "application_date": "2026-12-05",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)


class RegistrationAndLoginTests(CacheClearingTestCase):
    def test_registration_creates_user_and_rejects_duplicate_email(self):
        payload = {
            "username": "new_candidate",
            "email": "new@example.com",
            "password": "StrongPass!2026",
        }
        response = self.client.post(
            "/api/register/", payload, content_type="application/json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(User.objects.filter(username="new_candidate").exists())
        payload["username"] = "another_candidate"
        payload["email"] = "NEW@example.com"
        response = self.client.post(
            "/api/register/", payload, content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)

    def test_registration_normalizes_username_and_requires_email(self):
        User.objects.create_user(
            username="existing_user",
            password="StrongPass!2026",
            email="existing@example.com",
        )
        duplicate_username = self.client.post(
            "/api/register/",
            {
                "username": "  EXISTING_USER  ",
                "email": "new@example.com",
                "password": "AnotherStrong!2026",
            },
            content_type="application/json",
        )
        self.assertEqual(duplicate_username.status_code, 400)

        missing_email = self.client.post(
            "/api/register/",
            {
                "username": "fresh_candidate",
                "password": "AnotherStrong!2026",
            },
            content_type="application/json",
        )
        self.assertEqual(missing_email.status_code, 400)

        valid = self.client.post(
            "/api/register/",
            {
                "username": "  fresh_candidate  ",
                "email": "FRESH@example.com",
                "password": "AnotherStrong!2026",
            },
            content_type="application/json",
        )
        self.assertEqual(valid.status_code, 201)
        self.assertTrue(User.objects.filter(username="fresh_candidate").exists())

    def test_registration_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.get("/register/")
        token = client.cookies["csrftoken"].value
        payload = {
            "username": "csrf_register",
            "email": "csrf-register@example.com",
            "password": "StrongPass!2026",
        }
        denied = client.post("/api/register/", payload, content_type="application/json")
        self.assertEqual(denied.status_code, 403)
        allowed = client.post(
            "/api/register/",
            payload,
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(allowed.status_code, 201)

    def test_login_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        User.objects.create_user(username="csrf_user", password="StrongPass!2026")
        client.get("/login/")
        token = client.cookies["csrftoken"].value
        denied = client.post(
            "/api/login/",
            {"username": "csrf_user", "password": "StrongPass!2026"},
            content_type="application/json",
        )
        self.assertEqual(denied.status_code, 403)
        allowed = client.post(
            "/api/login/",
            {"username": "csrf_user", "password": "StrongPass!2026"},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(allowed.status_code, 200)

    def test_invalid_login_is_rejected(self):
        response = self.client.post(
            "/api/login/",
            {"username": "unknown", "password": "wrong"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_logout_ends_session(self):
        User.objects.create_user(username="logout_user", password="StrongPass!2026")
        client = Client()
        self.assertTrue(
            client.login(username="logout_user", password="StrongPass!2026")
        )
        self.assertEqual(client.get("/api/applications/").status_code, 200)
        response = client.post("/api/logout/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(client.get("/api/applications/").status_code, 403)

    def test_password_with_surrounding_spaces_can_log_in(self):
        payload = {
            "username": "space_pw",
            "email": "sp@example.com",
            "password": " Spaced!Pass2026 ",
        }
        self.assertEqual(
            self.client.post(
                "/api/register/", payload, content_type="application/json"
            ).status_code,
            201,
        )
        User.objects.filter(username="space_pw").update(is_active=True)
        response = self.client.post(
            "/api/login/",
            {"username": "space_pw", "password": " Spaced!Pass2026 "},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)

    def test_registration_rejects_invalid_username_characters(self):
        response = self.client.post(
            "/api/register/",
            {
                "username": "bad name<script>",
                "email": "bad@example.com",
                "password": "StrongPass!2026",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("username", response.json())

    def test_registration_rejects_impossible_usernames(self):
        for name in (
            "ab",
            "1abc",
            "_abc",
            "abc.",
            "a..b",
            "a b c",
            "name@site",
            "x" * 31,
        ):
            data = {
                "username": name,
                "email": "u@example.com",
                "password": "StrongPass!2026",
            }
            response = self.client.post(
                "/api/register/", data, content_type="application/json"
            )
            self.assertEqual(response.status_code, 400, name)

    def test_login_is_rate_limited(self):
        statuses = [
            self.client.post(
                "/api/login/",
                {"username": "nobody", "password": "wrong"},
                content_type="application/json",
            ).status_code
            for _ in range(25)
        ]
        self.assertEqual(statuses[0], 400)
        self.assertEqual(statuses[-1], 429)

    def test_logged_in_user_is_redirected_away_from_login_and_register(self):
        User.objects.create_user(username="already_in", password="StrongPass!2026")
        self.client.login(username="already_in", password="StrongPass!2026")
        self.assertRedirects(self.client.get("/login/"), "/")
        self.assertRedirects(self.client.get("/register/"), "/")


class ValidationAndPageTests(CacheClearingTestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(
            username="validator", password="StrongPass!2026"
        )
        self.api = APIClient()
        self.api.force_authenticate(user=self.user)
        self.application = Application.objects.create(
            user=self.user,
            company_name="Acme",
            job_role="Dev",
            application_date=date(2026, 12, 1),
            deadline=date(2026, 12, 20),
        )

    def test_deadline_cannot_be_before_application_date(self):
        payload = {
            "company_name": "Beta",
            "job_role": "QA",
            "application_date": "2026-12-10",
            "deadline": "2026-12-01",
        }
        response = self.api.post("/api/applications/", payload, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("deadline", response.json())
        payload["deadline"] = "2026-12-10"
        self.assertEqual(
            self.api.post("/api/applications/", payload, format="json").status_code, 201
        )

    def test_partial_update_still_checks_deadline(self):
        response = self.api.patch(
            f"/api/applications/{self.application.id}/",
            {"deadline": "2026-11-01"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        ok = self.api.patch(
            f"/api/applications/{self.application.id}/",
            {"status": "Applied"},
            format="json",
        )
        self.assertEqual(ok.status_code, 200)

    def test_impossible_filter_date_returns_400_not_500(self):
        response = self.api.get("/api/applications/?date_from=2026-02-31")
        self.assertEqual(response.status_code, 400)

    def test_applications_page_ignores_invalid_filters(self):
        self.client.force_login(self.user)
        response = self.client.get("/applications/?status=Nope&date_from=bad")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Acme")

    def test_blank_interview_round_is_rejected(self):
        response = self.api.post(
            "/api/interviews/",
            {
                "application": self.application.id,
                "round_name": "   ",
                "interview_date": "2026-12-05",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_edit_buttons_use_html_input_compatible_formats(self):
        """data-* values must be YYYY-MM-DD / HH:MM or <input type=date/time> stays empty."""
        interview = Interview.objects.create(
            application=self.application,
            round_name="Tech",
            interview_date=date(2026, 12, 7),
            interview_time=time(14, 30),
        )
        FollowUp.objects.create(
            application=self.application, followup_date=date(2026, 12, 9)
        )
        self.client.force_login(self.user)

        page = self.client.get("/applications/").content.decode()
        self.assertIn('data-date="2026-12-01"', page)
        self.assertIn('data-deadline="2026-12-20"', page)
        page = self.client.get("/interviews/").content.decode()
        self.assertIn('data-date="2026-12-07"', page)
        self.assertIn('data-time="14:30"', page)
        page = self.client.get("/followups/").content.decode()
        self.assertIn('data-date="2026-12-09"', page)
        self.assertIsNotNone(interview.pk)

    def test_edit_button_without_deadline_or_time_has_empty_values(self):
        Interview.objects.create(
            application=self.application,
            round_name="HR",
            interview_date=date(2026, 12, 7),
        )
        self.application.deadline = None
        self.application.save()
        self.client.force_login(self.user)
        self.assertIn(
            'data-deadline=""', self.client.get("/applications/").content.decode()
        )
        self.assertIn('data-time=""', self.client.get("/interviews/").content.decode())

    def test_calendar_mixes_interviews_and_followups_by_date(self):
        today = timezone.localdate()
        FollowUp.objects.create(
            application=self.application,
            followup_date=today + timedelta(days=1),
            notes="first",
        )
        Interview.objects.create(
            application=self.application,
            round_name="Mid",
            interview_date=today + timedelta(days=2),
        )
        FollowUp.objects.create(
            application=self.application,
            followup_date=today + timedelta(days=3),
            notes="last",
        )
        FollowUp.objects.create(  # completed follow-ups never show up
            application=self.application,
            followup_date=today + timedelta(days=4),
            is_completed=True,
            notes="done",
        )
        self.client.force_login(self.user)
        kinds = [
            event["kind"] for event in self.client.get("/calendar/").context["events"]
        ]
        self.assertEqual(kinds, ["followup", "interview", "followup"])

    def test_dashboard_counts(self):
        Application.objects.create(
            user=self.user,
            company_name="Gamma",
            job_role="Dev",
            application_date=date(2026, 12, 2),
            status="Offer",
        )
        self.client.force_login(self.user)
        context = self.client.get("/").context
        self.assertEqual(context["total"], 2)
        self.assertEqual(context["offers"], 1)


class ReminderTests(CacheClearingTestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(
            username="reminded", password="StrongPass!2026"
        )
        self.other = User.objects.create_user(
            username="someone_else", password="StrongPass!2026"
        )
        self.today = timezone.localdate()
        self.app = Application.objects.create(
            user=self.user,
            company_name="Acme",
            job_role="Dev",
            application_date=self.today,
        )
        self.client.force_login(self.user)

    def reminders(self):
        return self.client.get("/").context["reminders"]

    def test_no_reminders_means_no_banner(self):
        response = self.client.get("/")
        self.assertEqual(response.context["reminders"], [])
        self.assertNotContains(response, "reminder-banner")

    def test_reminder_lines_and_order(self):
        FollowUp.objects.create(
            application=self.app, followup_date=self.today - timedelta(days=3)
        )
        FollowUp.objects.create(application=self.app, followup_date=self.today)
        Interview.objects.create(
            application=self.app,
            round_name="HR",
            interview_date=self.today,
            interview_time=time(15, 0),
        )
        Interview.objects.create(
            application=self.app,
            round_name="Tech",
            interview_date=self.today + timedelta(days=1),
        )
        lines = self.reminders()
        self.assertEqual(
            [r["level"] for r in lines], ["overdue", "today", "today", "soon"]
        )
        self.assertIn("3 days ago", lines[0]["text"])
        self.assertIn("Follow-up due today", lines[1]["text"])
        self.assertIn("Interview today: Acme · HR at 15:00", lines[2]["text"])
        self.assertIn("Interview tomorrow: Acme · Tech", lines[3]["text"])
        self.assertContains(self.client.get("/"), "reminder-banner")

    def test_completed_future_and_old_items_are_not_reminded(self):
        FollowUp.objects.create(
            application=self.app,
            followup_date=self.today - timedelta(days=2),
            is_completed=True,
        )
        FollowUp.objects.create(
            application=self.app, followup_date=self.today + timedelta(days=1)
        )
        Interview.objects.create(
            application=self.app,
            round_name="Old",
            interview_date=self.today - timedelta(days=1),
        )
        Interview.objects.create(
            application=self.app,
            round_name="Later",
            interview_date=self.today + timedelta(days=2),
        )
        self.assertEqual(self.reminders(), [])

    def test_reminders_are_private_to_each_user(self):
        other_app = Application.objects.create(
            user=self.other,
            company_name="Secret Corp",
            job_role="X",
            application_date=self.today,
        )
        FollowUp.objects.create(
            application=other_app, followup_date=self.today - timedelta(days=1)
        )
        self.assertEqual(self.reminders(), [])
        self.assertNotContains(self.client.get("/"), "Secret Corp")

    def test_overdue_followup_stays_on_calendar_and_followups_page(self):
        FollowUp.objects.create(
            application=self.app,
            followup_date=self.today - timedelta(days=5),
            notes="missed",
        )
        events = self.client.get("/calendar/").context["events"]
        self.assertEqual(len(events), 1)
        self.assertTrue(events[0]["overdue"])
        self.assertContains(self.client.get("/calendar/"), "Overdue")
        self.assertContains(self.client.get("/followups/"), "Overdue")

    def test_completed_followup_is_not_marked_overdue(self):
        FollowUp.objects.create(
            application=self.app,
            followup_date=self.today - timedelta(days=5),
            is_completed=True,
        )
        self.assertNotContains(self.client.get("/followups/"), "Overdue")
        self.assertEqual(self.client.get("/calendar/").context["events"], [])


class EmailTests(CacheClearingTestCase):
    def test_register_verify_then_login_with_email(self):
        data = {
            "username": "mailer",
            "email": "m@example.com",
            "password": "StrongPass!2026",
        }
        self.client.post("/api/register/", data, content_type="application/json")
        login = {"username": "m@example.com", "password": data["password"]}
        self.assertEqual(
            self.client.post(
                "/api/login/", login, content_type="application/json"
            ).status_code,
            400,
        )
        link = re.search(r"/verify/\S+/", mail.outbox[0].body).group()
        self.assertRedirects(self.client.get(link), "/")
        self.assertIn("_auth_user_id", self.client.session)
        self.client.logout()
        self.assertEqual(
            self.client.post(
                "/api/login/", login, content_type="application/json"
            ).status_code,
            200,
        )

    def test_reminders_are_sent_once_and_respect_the_switch(self):
        user = User.objects.create_user("rem", "rem@example.com", "StrongPass!2026")
        profile = UserProfile.objects.create(user=user, followup_email_enabled=False)
        job = Application.objects.create(
            user=user,
            company_name="Acme",
            job_role="Dev",
            application_date=timezone.localdate(),
        )
        FollowUp.objects.create(
            application=job,
            followup_date=timezone.localdate() + datetime.timedelta(days=1),
        )
        profile.followup_reminder_minutes = 2880
        profile.save()
        call_command("send_reminders")
        self.assertEqual(len(mail.outbox), 0)
        profile.followup_email_enabled = True
        profile.save()
        call_command("send_reminders")
        call_command("send_reminders")
        self.assertEqual(len(mail.outbox), 1)

    def test_cron_link_needs_the_secret(self):
        with self.settings(CRON_SECRET="abc123"):
            self.assertEqual(self.client.get("/cron/reminders/wrong/").status_code, 404)
            self.assertEqual(
                self.client.get("/cron/reminders/abc123/").status_code, 200
            )

    def test_feedback_only_for_past_interviews_and_export(self):
        user = User.objects.create_user("fb", "fb@example.com", "StrongPass!2026")
        job = Application.objects.create(
            user=user,
            company_name="Acme",
            job_role="Dev",
            application_date=timezone.localdate(),
        )
        past, future = [
            Interview.objects.create(
                application=job,
                round_name="R",
                interview_date=timezone.localdate() + datetime.timedelta(days=d),
            )
            for d in (-1, 2)
        ]
        self.client.force_login(user)
        self.assertEqual(
            self.client.post(
                "/feedback/", {"interview": future.pk, "feedback": "x"}
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                "/feedback/", {"interview": past.pk, "feedback": "Good"}
            ).status_code,
            302,
        )
        self.assertContains(self.client.get("/feedback/"), "Good")
        self.assertContains(self.client.get("/preparation/"), "Acme")
        for url in ("/export/", "/export/excel/", "/export/pdf/"):
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_email_changes_only_after_the_link_is_opened(self):
        user = User.objects.create_user("chg", "old@example.com", "StrongPass!2026")
        self.client.force_login(user)
        self.client.patch(
            "/api/profile/",
            {"email": "new@example.com"},
            content_type="application/json",
        )
        user.refresh_from_db()
        self.assertEqual(user.email, "old@example.com")
        self.client.get(re.search(r"/confirm-email/\S+/", mail.outbox[0].body).group())
        user.refresh_from_db()
        self.assertEqual(user.email, "new@example.com")

    def test_popups_follow_settings_and_skip_closed_applications(self):
        user = User.objects.create_user("pop", "pop@example.com", "StrongPass!2026")
        job = Application.objects.create(
            user=user,
            company_name="Acme",
            job_role="Dev",
            application_date=timezone.localdate(),
        )
        FollowUp.objects.create(application=job, followup_date=timezone.localdate())
        self.client.force_login(user)
        self.assertEqual(len(self.client.get("/api/popups/").json()), 1)
        job.status = "Rejected"
        job.save()
        self.assertEqual(self.client.get("/api/popups/").json(), [])
