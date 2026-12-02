import json
from datetime import date
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import render
from django.utils.dateparse import parse_date
from rest_framework import generics, permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from .models import Application, Interview, FollowUp
from .serializers import (
    RegisterSerializer,
    ApplicationSerializer,
    InterviewSerializer,
    FollowUpSerializer,
)


# --- Page views ---

@login_required(login_url='/login/')
def dashboard_page(request):
    apps = Application.objects.filter(user=request.user)
    interviews = Interview.objects.filter(application__user=request.user).select_related('application')
    today = date.today()

    sc = {row['status']: row['count'] for row in apps.values('status').annotate(count=Count('id'))}

    context = {
        'username': request.user.username,
        'total': sum(sc.values()) if sc else 0,
        'applied': sc.get('Applied', 0),
        'interview': sc.get('Interview', 0),
        'offers': sc.get('Offer', 0),
        'status_counts': [{'status': k, 'count': v} for k, v in sc.items()],
        'recent_applications': apps[:5],
        'upcoming_interviews': interviews.filter(interview_date__gte=today).order_by('interview_date')[:5],
    }
    context['active_page'] = 'dashboard'
    return render(request, 'tracker/dashboard.html', context)


@login_required(login_url='/login/')
def applications_page(request):
    apps = Application.objects.filter(user=request.user)

    search = request.GET.get('search', '')
    status_filter = request.GET.get('status', '')
    platform_filter = request.GET.get('platform', '')
    type_filter = request.GET.get('application_type', '')
    date_from = parse_date(request.GET.get('date_from', '') or '')
    date_to = parse_date(request.GET.get('date_to', '') or '')

    if search:
        apps = apps.filter(Q(company_name__icontains=search) | Q(job_role__icontains=search))
    if status_filter:
        apps = apps.filter(status=status_filter)
    if platform_filter:
        apps = apps.filter(platform=platform_filter)
    if type_filter:
        apps = apps.filter(application_type=type_filter)
    if date_from:
        apps = apps.filter(application_date__gte=date_from)
    if date_to:
        apps = apps.filter(application_date__lte=date_to)

    context = {
        'applications': apps,
        'search': search,
        'status_filter': status_filter,
        'platform_filter': platform_filter,
        'type_filter': type_filter,
        'date_from': request.GET.get('date_from', ''),
        'date_to': request.GET.get('date_to', ''),
    }
    context['active_page'] = 'applications'
    return render(request, 'tracker/applications.html', context)


@login_required(login_url='/login/')
def interviews_page(request):
    interviews = Interview.objects.filter(application__user=request.user).select_related('application')
    applications = Application.objects.filter(user=request.user)
    apps_json = json.dumps([{'id': a.id, 'label': f'{a.company_name} · {a.job_role}'} for a in applications])
    return render(request, 'tracker/interviews.html', {
        'interviews': interviews,
        'applications': applications,
        'applications_json': apps_json,
        'active_page': 'interviews',
    })


@login_required(login_url='/login/')
def followups_page(request):
    followups = FollowUp.objects.filter(application__user=request.user).select_related('application')
    applications = Application.objects.filter(user=request.user)
    apps_json = json.dumps([{'id': a.id, 'label': f'{a.company_name} · {a.job_role}'} for a in applications])
    return render(request, 'tracker/followups.html', {
        'followups': followups,
        'applications': applications,
        'applications_json': apps_json,
        'active_page': 'followups',
    })


@login_required(login_url='/login/')
def calendar_page(request):
    today = date.today()
    interviews = Interview.objects.filter(
        application__user=request.user,
        interview_date__gte=today
    ).select_related('application').order_by('interview_date')

    followups = FollowUp.objects.filter(
        application__user=request.user,
        is_completed=False,
        followup_date__gte=today
    ).select_related('application').order_by('followup_date')

    return render(request, 'tracker/calendar.html', {
        'interviews': interviews,
        'followups': followups,
        'active_page': 'calendar',
    })


def login_page(request):
    return render(request, 'tracker/login.html')


def register_page(request):
    return render(request, 'tracker/register.html')


# --- Auth APIs ---

@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def register_api(request):
    serializer = RegisterSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({'message': 'Account created. Please log in.'}, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def login_api(request):
    username = request.data.get('username', '').strip()
    password = request.data.get('password', '')
    user = authenticate(request, username=username, password=password)
    if user is None:
        return Response({'detail': 'Username or password is incorrect.'}, status=status.HTTP_400_BAD_REQUEST)
    login(request, user)
    return Response({'message': 'Logged in successfully.', 'username': user.username})


@api_view(['POST'])
def logout_api(request):
    logout(request)
    return Response({'message': 'Logged out.'})


# --- Application APIs ---

class ApplicationListCreate(generics.ListCreateAPIView):
    serializer_class = ApplicationSerializer

    def get_queryset(self):
        qs = Application.objects.filter(user=self.request.user)

        search = self.request.query_params.get('search', '')
        if search:
            qs = qs.filter(Q(company_name__icontains=search) | Q(job_role__icontains=search))

        for field in ['status', 'platform', 'application_type']:
            val = self.request.query_params.get(field)
            if val:
                qs = qs.filter(**{field: val})

        date_from = parse_date(self.request.query_params.get('date_from', '') or '')
        date_to = parse_date(self.request.query_params.get('date_to', '') or '')
        if date_from:
            qs = qs.filter(application_date__gte=date_from)
        if date_to:
            qs = qs.filter(application_date__lte=date_to)

        return qs.distinct()

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ApplicationDetail(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ApplicationSerializer

    def get_queryset(self):
        return Application.objects.filter(user=self.request.user)

    def perform_update(self, serializer):
        serializer.save()


# --- Interview APIs ---

class InterviewListCreate(generics.ListCreateAPIView):
    serializer_class = InterviewSerializer

    def get_queryset(self):
        return Interview.objects.filter(application__user=self.request.user).select_related('application')


class InterviewDetail(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = InterviewSerializer

    def get_queryset(self):
        return Interview.objects.filter(application__user=self.request.user).select_related('application')


# --- Follow-up APIs ---

class FollowUpListCreate(generics.ListCreateAPIView):
    serializer_class = FollowUpSerializer

    def get_queryset(self):
        return FollowUp.objects.filter(application__user=self.request.user).select_related('application')


class FollowUpDetail(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = FollowUpSerializer

    def get_queryset(self):
        return FollowUp.objects.filter(application__user=self.request.user).select_related('application')

