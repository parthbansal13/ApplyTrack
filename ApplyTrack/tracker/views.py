import datetime
import io
from io import BytesIO
from xml.sax.saxutils import escape

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core import signing
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.core.management import call_command
from django.core.validators import validate_email
from django.db.models import Count, Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.utils.dateparse import parse_date
from django.views.decorators.csrf import csrf_protect
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from rest_framework import generics, permissions, status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from .models import Application, Interview, FollowUp, UserProfile
from .serializers import (
    RegisterSerializer,
    ApplicationSerializer,
    InterviewSerializer,
    FollowUpSerializer,
)
from .management.commands.send_reminders import NINE_AM, aware
from .models import CLOSED_STATUSES, FOLLOWUP_EXPIRY_DAYS
from .serializers import USERNAME_PATTERN, USERNAME_RULES, email_domain_exists


# --- Each user only ever sees their own records ---

def user_applications(user):
    return Application.objects.filter(user=user)


def user_interviews(user):
    return Interview.objects.filter(application__user=user).select_related('application')


def user_followups(user):
    return FollowUp.objects.filter(application__user=user).select_related('application')


class AuthRateThrottle(AnonRateThrottle):
    """Slows down password guessing and bulk sign-ups from one IP address."""

    scope = "auth"


# --- Application filters (shared by the HTML page and the API) ---

FILTER_CHOICES = {
    "status": Application.STATUSES,
    "platform": Application.PLATFORMS,
    "application_type": Application.APPLICATION_TYPES,
}


def clean_application_filters(params):
    """Validate filter values and return them in a clean dict.

    Raises a ValidationError (HTTP 400 for the API) for unsupported choices,
    malformed dates or a reversed date range.
    """
    cleaned = {"search": (params.get("search") or "").strip()}
    errors = {}

    for field, choices in FILTER_CHOICES.items():
        value = params.get(field) or ""
        if value and value not in {key for key, _ in choices}:
            errors[field] = "Select a valid filter option."
        cleaned[field] = value

    for field in ("date_from", "date_to"):
        raw_value = params.get(field) or ""
        parsed = None
        if raw_value:
            try:
                parsed = parse_date(raw_value)
            except ValueError:  # well-formed but impossible, e.g. 2026-02-31
                parsed = None
            if parsed is None:
                errors[field] = "Enter a valid date in YYYY-MM-DD format."
        cleaned[field] = parsed

    if (
        not errors
        and cleaned["date_from"]
        and cleaned["date_to"]
        and cleaned["date_from"] > cleaned["date_to"]
    ):
        errors["date_to"] = "End date must be on or after the start date."

    if errors:
        raise ValidationError(errors)
    return cleaned


def filter_applications(queryset, filters):
    """Apply already-cleaned filters (see clean_application_filters)."""
    if filters["search"]:
        queryset = queryset.filter(
            Q(company_name__icontains=filters["search"])
            | Q(job_role__icontains=filters["search"])
        )
    for field in FILTER_CHOICES:
        if filters[field]:
            queryset = queryset.filter(**{field: filters[field]})
    if filters["date_from"]:
        queryset = queryset.filter(application_date__gte=filters["date_from"])
    if filters["date_to"]:
        queryset = queryset.filter(application_date__lte=filters["date_to"])
    return queryset


def application_options_data(user):
    applications = Application.objects.filter(user=user).only('id', 'company_name', 'job_role')
    return [
        {'id': application.id, 'label': f'{application.company_name} · {application.job_role}'}
        for application in applications
    ]


def build_reminders(user, today):
    """Return the in-app reminder lines shown on the dashboard.

    Most urgent first: overdue follow-ups, then things due today, then tomorrow.
    Each line is {'level': 'overdue' | 'today' | 'soon', 'text': str}.
    """
    tomorrow = today + datetime.timedelta(days=1)
    interviews = Interview.objects.filter(
        application__user=user, interview_date__in=[today, tomorrow]
    ).exclude(application__status__in=CLOSED_STATUSES).select_related('application').order_by('interview_date', 'interview_time')
    followups = FollowUp.objects.filter(
        application__user=user, is_completed=False, followup_date__lte=today,
        followup_date__gte=today - datetime.timedelta(days=FOLLOWUP_EXPIRY_DAYS),
    ).exclude(application__status__in=CLOSED_STATUSES).select_related('application').order_by('followup_date')

    overdue, due_today, soon = [], [], []
    for f in followups:
        label = f'{f.application.company_name} · {f.application.job_role}'
        if f.followup_date < today:
            days = (today - f.followup_date).days
            overdue.append({
                'level': 'overdue',
                'text': f'Overdue follow-up: {label} (due {f.followup_date:%d %b}, {days} day{"s" if days != 1 else ""} ago)',
            })
        else:
            due_today.append({'level': 'today', 'text': f'Follow-up due today: {label}'})

    for iv in interviews:
        at = f' at {iv.interview_time:%H:%M}' if iv.interview_time else ''
        line = f'{iv.application.company_name} · {iv.round_name}{at}'
        if iv.is_completed:
            continue
        if iv.interview_date == today:
            due_today.append({'level': 'today', 'text': f'Interview today: {line}'})
        else:
            soon.append({'level': 'soon', 'text': f'Interview tomorrow: {line}'})

    return overdue + due_today + soon


def due_popups(user, now):
    """Website popups that should be visible right now, as chosen in the profile."""
    profile, _ = UserProfile.objects.get_or_create(user=user)
    today = now.date()

    def is_due(date, at, minutes):
        if minutes == 0:
            return date == today
        return now >= aware(date, at or NINE_AM) - datetime.timedelta(minutes=minutes)

    popups = []
    if profile.interview_popup_enabled:
        for iv in user_interviews(user).filter(interview_date__gte=today).exclude(application__status__in=CLOSED_STATUSES):
            if not iv.is_completed and is_due(iv.interview_date, iv.interview_time, profile.interview_popup_minutes):
                at = f' at {iv.interview_time:%H:%M}' if iv.interview_time else ''
                popups.append({
                    'key': f'interview-{iv.pk}-{iv.interview_date}-{iv.interview_time}',
                    'title': f'Interview: {iv.application.company_name} · {iv.round_name}',
                    'detail': f'{iv.interview_date:%d %b}{at} · {iv.mode}',
                    'link': reverse('interviews-page'),
                })
    if profile.followup_popup_enabled:
        followups = user_followups(user).filter(followup_date__gte=today, is_completed=False)
        for f in followups.exclude(application__status__in=CLOSED_STATUSES):
            if is_due(f.followup_date, None, profile.followup_popup_minutes):
                popups.append({
                    'key': f'followup-{f.pk}-{f.followup_date}',
                    'title': f'Follow-up: {f.application.company_name} · {f.application.job_role}',
                    'detail': f'{f.followup_date:%d %b}',
                    'link': reverse('followups-page'),
                })
    return popups


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def popup_api(request):
    return Response(due_popups(request.user, timezone.localtime()))


# --- Page views ---

def home_page(request):
    """Visitors see the intro page; logged-in users see their dashboard."""
    if request.user.is_authenticated:
        return dashboard_page(request)
    return render(request, 'tracker/intro.html')


@login_required
def dashboard_page(request):
    apps = user_applications(request.user)
    interviews = user_interviews(request.user)
    today = timezone.localdate()

    counts = {row['status']: row['count'] for row in apps.values('status').annotate(count=Count('id'))}

    return render(request, 'tracker/dashboard.html', {
        'total': sum(counts.values()),
        'applied': counts.get('Applied', 0),
        'interview': counts.get('Interview', 0),
        'offers': counts.get('Offer', 0),
        'recent_applications': apps[:5],
        'upcoming_interviews': [
            iv for iv in interviews.filter(interview_date__gte=today)
                                   .order_by('interview_date', 'interview_time')
            if not iv.is_completed
        ][:5],
        'reminders': build_reminders(request.user, today),
        'active_page': 'dashboard',
    })


@login_required
def applications_page(request):
    try:
        filters = clean_application_filters(request.GET)
    except ValidationError:
        # A hand-edited URL with bad values: show everything instead of an error page.
        filters = clean_application_filters({})

    apps = filter_applications(user_applications(request.user), filters)
    return render(request, 'tracker/applications.html', {
        'applications': apps,
        'search': filters['search'],
        'status_filter': filters['status'],
        'platform_filter': filters['platform'],
        'type_filter': filters['application_type'],
        'date_from': filters['date_from'].isoformat() if filters['date_from'] else '',
        'date_to': filters['date_to'].isoformat() if filters['date_to'] else '',
        'status_choices': Application.STATUSES,
        'platform_choices': Application.PLATFORMS,
        'type_choices': Application.APPLICATION_TYPES,
        'active_page': 'applications',
    })


@login_required
def interviews_page(request):
    interviews = user_interviews(request.user)
    return render(request, 'tracker/interviews.html', {
        'interviews': interviews,
        'applications_data': application_options_data(request.user),
        'active_page': 'interviews',
    })


@login_required
def followups_page(request):
    followups = user_followups(request.user)
    return render(request, 'tracker/followups.html', {
        'followups': followups,
        'today': timezone.localdate(),
        'applications_data': application_options_data(request.user),
        'active_page': 'followups',
    })


@login_required
def calendar_page(request):
    today = timezone.localdate()
    interviews = Interview.objects.filter(
        application__user=request.user, interview_date__gte=today - datetime.timedelta(days=30)
    ).select_related('application')
    # Pending follow-ups stay on the calendar even after their date has passed
    # (shown as "Overdue") so a missed one is never silently dropped.
    followups = FollowUp.objects.filter(
        application__user=request.user, is_completed=False,
        followup_date__gte=today - datetime.timedelta(days=FOLLOWUP_EXPIRY_DAYS),
    ).select_related('application')

    # One list sorted by date (then time) so interviews and follow-ups are interleaved.
    events = [
        {'kind': 'interview', 'date': iv.interview_date,
         'sort_time': iv.interview_time or datetime.time.min, 'item': iv}
        for iv in interviews
    ] + [
        {'kind': 'followup', 'date': f.followup_date, 'overdue': f.followup_date < today,
         'sort_time': datetime.time.max, 'item': f}
        for f in followups
    ]
    events.sort(key=lambda event: (event['date'], event['sort_time']))

    return render(request, 'tracker/calendar.html', {
        'events': events,
        'active_page': 'calendar',
    })


def login_page(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'tracker/login.html')


def register_page(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'tracker/register.html')


@login_required
def resume_download(request, pk):
    application = get_object_or_404(Application, pk=pk, user=request.user)
    if not application.resume:
        raise Http404("No resume is attached to this application.")
    return FileResponse(application.resume.open('rb'), as_attachment=True, filename=application.resume.name.split('/')[-1])


@login_required
def profile_page(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    return render(request, 'tracker/profile.html', {'profile': profile, 'active_page': 'profile'})


@api_view(['GET', 'PATCH'])
def profile_api(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'GET':
        return Response({
            'username': request.user.username, 'email': request.user.email,
            'interview_email_enabled': profile.interview_email_enabled,
            'followup_email_enabled': profile.followup_email_enabled,
            'interview_reminder_minutes': profile.interview_reminder_minutes,
            'followup_reminder_minutes': profile.followup_reminder_minutes,
            'interview_popup_enabled': profile.interview_popup_enabled,
            'followup_popup_enabled': profile.followup_popup_enabled,
            'interview_popup_minutes': profile.interview_popup_minutes,
            'followup_popup_minutes': profile.followup_popup_minutes,
        })
    username = str(request.data.get('username', request.user.username)).strip()
    email = str(request.data.get('email', request.user.email)).strip().lower()
    # Only changed values are checked, so older accounts can still save settings.
    if username != request.user.username and not USERNAME_PATTERN.fullmatch(username):
        return Response({'username': USERNAME_RULES}, status=400)
    if not username or User.objects.filter(username__iexact=username).exclude(pk=request.user.pk).exists():
        return Response({'username': 'This name is unavailable.'}, status=400)
    try:
        validate_email(email)
    except DjangoValidationError:
        return Response({'email': 'Enter a valid email address.'}, status=400)
    if User.objects.filter(email__iexact=email).exclude(pk=request.user.pk).exists():
        return Response({'email': 'This email address is already in use.'}, status=400)
    if email != request.user.email.lower() and not email_domain_exists(email):
        return Response({'email': 'This email domain does not exist.'}, status=400)
    for field in ('interview_email_enabled', 'followup_email_enabled',
                  'interview_popup_enabled', 'followup_popup_enabled'):
        if field in request.data:
            setattr(profile, field, str(request.data[field]).lower() in ('true', '1', 'on'))
    for field in ('interview_reminder_minutes', 'followup_reminder_minutes',
                  'interview_popup_minutes', 'followup_popup_minutes'):
        if field in request.data:
            try:
                value = int(request.data[field])
                allowed = (15, 30, 60, 120, 1440, 2880, 10080)
                if 'popup' in field:
                    allowed += (0,)
                if value not in allowed:
                    raise ValueError
                setattr(profile, field, value)
            except (TypeError, ValueError):
                return Response({field: 'Choose a supported reminder interval.'}, status=400)
    request.user.username = username
    request.user.save(update_fields=['username'])
    profile.save()
    if email == request.user.email.lower():
        return Response({'message': 'Your profile settings have been saved.'})
    token = signing.dumps({'id': request.user.pk, 'old': request.user.email, 'new': email}, salt='change-email')
    link = request.build_absolute_uri(reverse('confirm-email', args=[token]))
    try:
        send_mail('Confirm your new ApplyTrack email',
                  f'Hi {username},\n\nOpen this link to use this address:\n{link}\n\nThe link works for 3 days.',
                  None, [email])
    except OSError:
        return Response({'email': 'Could not send the verification email. Your email was not changed.'}, status=503)
    return Response({'message': f'Saved. We sent a link to {email}. Your email changes after you open it.'})


# --- Auth APIs ---

def send_verification(request, user):
    token = signing.dumps({'id': user.pk, 'email': user.email}, salt='verify-email')
    link = request.build_absolute_uri(reverse('verify-email', args=[token]))
    send_mail('Verify your ApplyTrack email',
              f'Hi {user.username},\n\nOpen this link to activate your account:\n{link}\n\nThe link works for 3 days.',
              None, [user.email])


def verify_email(request, token):
    try:
        data = signing.loads(token, salt='verify-email', max_age=3 * 86400)
        # last_login is None: never lets an account disabled by an admin reactivate itself.
        user = User.objects.get(pk=data['id'], email=data['email'], last_login=None)
    except (signing.BadSignature, User.DoesNotExist):
        if request.user.is_authenticated:
            return redirect('dashboard')
        message = 'This link has expired or was already used. Try signing in.'
        return render(request, 'tracker/account.html', {'title': 'Email verification', 'message': message})
    user.is_active = True
    user.save(update_fields=['is_active'])
    login(request, user)
    return redirect('dashboard')


def confirm_email_change(request, token):
    message = 'This link is invalid or has expired. Change the email again from your profile.'
    try:
        data = signing.loads(token, salt='change-email', max_age=3 * 86400)
        user = User.objects.get(pk=data['id'], email=data['old'], is_active=True)
    except (signing.BadSignature, User.DoesNotExist):
        pass
    else:
        if not User.objects.filter(email__iexact=data['new']).exclude(pk=user.pk).exists():
            user.email = data['new']
            user.save(update_fields=['email'])
            message = 'Your new email is verified and saved.'
    return render(request, 'tracker/account.html', {'title': 'Email change', 'message': message})


def run_reminders(request, key):
    """Called every few minutes by an outside cron service."""
    if not settings.CRON_SECRET or not constant_time_compare(key, settings.CRON_SECRET):
        raise Http404
    errors = io.StringIO()
    call_command('send_reminders', stderr=errors, stdout=io.StringIO())
    failed = bool(errors.getvalue())
    return HttpResponse('some emails failed' if failed else 'ok', status=500 if failed else 200)


@csrf_protect
@api_view(['POST'])
@permission_classes([permissions.AllowAny])
@throttle_classes([AuthRateThrottle])
def register_api(request):
    serializer = RegisterSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        user.is_active = False
        user.save(update_fields=['is_active'])
        try:
            send_verification(request, user)
        except OSError:
            user.delete()
            return Response({'detail': 'We could not send the verification email. Please try again.'}, status=503)
        return Response({'message': 'Account created. Check your email and open the link to activate it.'}, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@csrf_protect
@api_view(['POST'])
@permission_classes([permissions.AllowAny])
@throttle_classes([AuthRateThrottle])
def login_api(request):
    username = request.data.get('username', '')
    password = request.data.get('password', '')
    if not isinstance(username, str) or not isinstance(password, str):
        return Response({'detail': 'Username and password must be valid text.'}, status=status.HTTP_400_BAD_REQUEST)
    username = username.strip()
    if '@' in username and not User.objects.filter(username=username).exists():
        match = User.objects.filter(email__iexact=username).first()
        username = match.username if match else username
    user = authenticate(request, username=username, password=password)
    if user is None:
        pending = User.objects.filter(username=username, is_active=False, last_login=None).first()
        if pending and pending.check_password(password):
            try:
                send_verification(request, pending)
            except OSError:
                return Response({'detail': 'Could not send the verification email. Try again.'}, status=503)
            return Response({'detail': 'Please verify your email first. We sent you a new link.'}, status=400)
        account = User.objects.filter(username=username).first()
        if account is None:
            message = 'No account found with this username or email.'
        elif not account.check_password(password):
            message = 'Incorrect password.'
        else:
            message = 'This account is disabled.'
        return Response({'detail': message}, status=status.HTTP_400_BAD_REQUEST)
    login(request, user)
    return Response({'message': 'Logged in successfully.', 'username': user.username})


# DRF marks function-based API views csrf_exempt. Override that marker on the
# two public endpoints so the csrf_protect wrapper above is really enforced.
register_api.csrf_exempt = False
login_api.csrf_exempt = False


@api_view(['POST'])
def logout_api(request):
    logout(request)
    return Response({'message': 'Logged out.'})


# --- Application / Interview / Follow-up APIs ---

class ApplicationListCreate(generics.ListCreateAPIView):
    serializer_class = ApplicationSerializer

    def get_queryset(self):
        filters = clean_application_filters(self.request.query_params)
        return filter_applications(user_applications(self.request.user), filters)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ApplicationDetail(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ApplicationSerializer

    def get_queryset(self):
        return user_applications(self.request.user)


class InterviewListCreate(generics.ListCreateAPIView):
    serializer_class = InterviewSerializer

    def get_queryset(self):
        return user_interviews(self.request.user)


class InterviewDetail(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = InterviewSerializer

    def get_queryset(self):
        return user_interviews(self.request.user)


class FollowUpListCreate(generics.ListCreateAPIView):
    serializer_class = FollowUpSerializer

    def get_queryset(self):
        return user_followups(self.request.user)


class FollowUpDetail(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = FollowUpSerializer

    def get_queryset(self):
        return user_followups(self.request.user)


# ---------- Preparation, feedback and export ----------

def text(value):
    return "" if value is None else ILLEGAL_CHARACTERS_RE.sub("", str(value))


def to_excel(sections):
    book = Workbook()
    book.remove(book.active)
    for title, headers, rows in sections:
        sheet = book.create_sheet(title)
        sheet.append(headers)
        for row in rows:
            values = [text(v) for v in row]
            longest = max(len(v) for v in values)
            for start in range(0, max(longest, 1), 32000):
                sheet.append([v[start:start + 32000] for v in values])
        for cells in sheet.iter_rows():
            for cell in cells:
                cell.data_type = "s"  # typed text is never run as a formula
                cell.alignment = Alignment(wrap_text=True, vertical="top")
        for cell in sheet[1]:
            cell.font = Font(bold=True)
            sheet.column_dimensions[cell.column_letter].width = 22
    out = BytesIO()
    book.save(out)
    return out.getvalue()


def to_pdf(sections):
    styles = getSampleStyleSheet()
    story = [Paragraph("ApplyTrack records", styles["Title"])]
    for title, headers, rows in sections:
        story.append(Paragraph(title, styles["Heading2"]))
        if not rows:
            story.append(Paragraph("No records yet.", styles["Normal"]))
        for row in rows:
            for header, value in zip(headers, row):
                if text(value):
                    body = escape(text(value)).replace("\n", "<br/>")
                    story.append(Paragraph(f"<b>{escape(header)}:</b> {body}", styles["Normal"]))
            story.append(Spacer(1, 12))
    out = BytesIO()
    SimpleDocTemplate(out, title="ApplyTrack records").build(story)
    return out.getvalue()


PAGES = {
    "preparation": ("Interview Preparation", [("prep_questions", "Interview questions"), ("prep_notes", "Preparation notes")]),
    "feedback": ("Interview Feedback", [("feedback", "How did this round go?")]),
}


@login_required
def notes_page(request, page):
    title, fields = PAGES[page]
    rounds = user_interviews(request.user)
    if page == "feedback":  # only interviews that have already taken place
        now = timezone.localtime()
        rounds = rounds.filter(Q(interview_date__lt=now.date()) | Q(interview_date=now.date(), interview_time__lte=now.time()))
    if request.method == "POST":
        number = request.POST.get("interview", "")
        item = get_object_or_404(rounds, pk=number if number.isdigit() else 0)
        for name, _ in fields:
            setattr(item, name, request.POST.get(name, "").strip())
        item.save(update_fields=[name for name, _ in fields])
        return redirect(f"{request.path}?saved={item.pk}")
    items = [(iv, [(name, label, getattr(iv, name)) for name, label in fields]) for iv in rounds]
    return render(request, "tracker/notes.html", {
        "title": title, "items": items, "active_page": page, "saved": request.GET.get("saved"),
    })


def table(queryset, extra=()):
    model = queryset.model
    fields = [f for f in model._meta.concrete_fields if f.name not in ("id", "user", "application", "resume")]
    headers = [label for label, _ in extra] + [str(f.verbose_name).capitalize() for f in fields]
    rows = [[get(obj) for _, get in extra] + [getattr(obj, f.name) for f in fields] for obj in queryset]
    return headers, rows


@login_required
def export_page(request):
    return render(request, "tracker/export.html", {"active_page": "export"})


@login_required
def export_file(request, kind):
    applications = table(user_applications(request.user))
    interviews = table(
        user_interviews(request.user),
        [("Company", lambda i: i.application.company_name), ("Role", lambda i: i.application.job_role),
         ("Status", lambda i: "Completed" if i.is_completed else "Scheduled")],
    )
    sections = [("Applications", *applications), ("Interviews", *interviews)]
    if kind == "excel":
        data, name = to_excel(sections), "applytrack.xlsx"
        content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        data, name, content_type = to_pdf(sections), "applytrack.pdf", "application/pdf"
    response = HttpResponse(data, content_type=content_type)
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    return response
