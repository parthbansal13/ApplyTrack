import datetime

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.csrf import csrf_protect
from rest_framework import generics, permissions, status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from .models import Application, Interview, FollowUp
from .serializers import (
    RegisterSerializer,
    ApplicationSerializer,
    InterviewSerializer,
    FollowUpSerializer,
)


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
    ).select_related('application').order_by('interview_date', 'interview_time')
    followups = FollowUp.objects.filter(
        application__user=user, is_completed=False, followup_date__lte=today
    ).select_related('application').order_by('followup_date')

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
        if iv.interview_date == today:
            due_today.append({'level': 'today', 'text': f'Interview today: {line}'})
        else:
            soon.append({'level': 'soon', 'text': f'Interview tomorrow: {line}'})

    return overdue + due_today + soon


# --- Page views ---

@login_required
def dashboard_page(request):
    apps = Application.objects.filter(user=request.user)
    interviews = Interview.objects.filter(application__user=request.user).select_related('application')
    today = timezone.localdate()

    counts = {row['status']: row['count'] for row in apps.values('status').annotate(count=Count('id'))}

    return render(request, 'tracker/dashboard.html', {
        'total': sum(counts.values()),
        'applied': counts.get('Applied', 0),
        'interview': counts.get('Interview', 0),
        'offers': counts.get('Offer', 0),
        'recent_applications': apps[:5],
        'upcoming_interviews': interviews.filter(interview_date__gte=today)
                                         .order_by('interview_date', 'interview_time')[:5],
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

    apps = filter_applications(Application.objects.filter(user=request.user), filters)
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
    interviews = Interview.objects.filter(application__user=request.user).select_related('application')
    return render(request, 'tracker/interviews.html', {
        'interviews': interviews,
        'applications_data': application_options_data(request.user),
        'active_page': 'interviews',
    })


@login_required
def followups_page(request):
    followups = FollowUp.objects.filter(application__user=request.user).select_related('application')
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
        application__user=request.user, interview_date__gte=today
    ).select_related('application')
    # Pending follow-ups stay on the calendar even after their date has passed
    # (shown as "Overdue") so a missed one is never silently dropped.
    followups = FollowUp.objects.filter(
        application__user=request.user, is_completed=False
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


# --- Auth APIs ---

@csrf_protect
@api_view(['POST'])
@permission_classes([permissions.AllowAny])
@throttle_classes([AuthRateThrottle])
def register_api(request):
    serializer = RegisterSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({'message': 'Account created. Please log in.'}, status=status.HTTP_201_CREATED)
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
    user = authenticate(request, username=username.strip(), password=password)
    if user is None:
        return Response({'detail': 'Username or password is incorrect.'}, status=status.HTTP_400_BAD_REQUEST)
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
# Each *Mixin limits the data to the logged-in user, so the list and detail
# views of a model share one queryset definition.

class ApplicationMixin:
    serializer_class = ApplicationSerializer

    def get_queryset(self):
        return Application.objects.filter(user=self.request.user)


class ApplicationListCreate(ApplicationMixin, generics.ListCreateAPIView):
    def get_queryset(self):
        filters = clean_application_filters(self.request.query_params)
        return filter_applications(super().get_queryset(), filters)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ApplicationDetail(ApplicationMixin, generics.RetrieveUpdateDestroyAPIView):
    pass


class InterviewMixin:
    serializer_class = InterviewSerializer

    def get_queryset(self):
        return Interview.objects.filter(application__user=self.request.user).select_related('application')


class InterviewListCreate(InterviewMixin, generics.ListCreateAPIView):
    pass


class InterviewDetail(InterviewMixin, generics.RetrieveUpdateDestroyAPIView):
    pass


class FollowUpMixin:
    serializer_class = FollowUpSerializer

    def get_queryset(self):
        return FollowUp.objects.filter(application__user=self.request.user).select_related('application')


class FollowUpListCreate(FollowUpMixin, generics.ListCreateAPIView):
    pass


class FollowUpDetail(FollowUpMixin, generics.RetrieveUpdateDestroyAPIView):
    pass
