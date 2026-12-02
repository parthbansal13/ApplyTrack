from django.urls import path
from . import views

urlpatterns = [
    # page routes
    path('', views.dashboard_page, name='dashboard'),
    path('applications/', views.applications_page, name='applications-page'),
    path('interviews/', views.interviews_page, name='interviews-page'),
    path('followups/', views.followups_page, name='followups-page'),
    path('calendar/', views.calendar_page, name='calendar-page'),
    path('login/', views.login_page, name='login-page'),
    path('register/', views.register_page, name='register-page'),

    # auth
    path('api/register/', views.register_api, name='register-api'),
    path('api/login/', views.login_api, name='login-api'),
    path('api/logout/', views.logout_api, name='logout-api'),

    # applications
    path('api/applications/', views.ApplicationListCreate.as_view(), name='applications-api'),
    path('api/applications/<int:pk>/', views.ApplicationDetail.as_view(), name='application-detail-api'),

    # interviews
    path('api/interviews/', views.InterviewListCreate.as_view(), name='interviews-api'),
    path('api/interviews/<int:pk>/', views.InterviewDetail.as_view(), name='interview-detail-api'),

    # followups
    path('api/followups/', views.FollowUpListCreate.as_view(), name='followups-api'),
    path('api/followups/<int:pk>/', views.FollowUpDetail.as_view(), name='followup-detail-api'),
]
