from django.contrib.auth import views as auth_views
from django.urls import path
from . import views

urlpatterns = [
    # page routes
    path('', views.home_page, name='dashboard'),
    path('applications/', views.applications_page, name='applications-page'),
    path('interviews/', views.interviews_page, name='interviews-page'),
    path('followups/', views.followups_page, name='followups-page'),
    path('calendar/', views.calendar_page, name='calendar-page'),
    path('profile/', views.profile_page, name='profile-page'),
    path('api/profile/', views.profile_api, name='profile-api'),
    path('applications/<int:pk>/resume/', views.resume_download, name='resume-download'),
    path('login/', views.login_page, name='login-page'),
    path('register/', views.register_page, name='register-page'),

    path('verify/<str:token>/', views.verify_email, name='verify-email'),
    path('password-reset/', auth_views.PasswordResetView.as_view(template_name='tracker/account.html', extra_context={'title': 'Forgot password'}), name='password_reset'),
    path('password-reset/sent/', auth_views.PasswordResetDoneView.as_view(template_name='tracker/account.html', extra_context={'title': 'Check your email', 'message': 'If an active account uses that email, we sent a reset link.'}), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(template_name='tracker/account.html', extra_context={'title': 'Set a new password'}), name='password_reset_confirm'),
    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(template_name='tracker/account.html', extra_context={'title': 'Password changed', 'message': 'You can sign in with your new password.'}), name='password_reset_complete'),

    path('cron/reminders/<str:key>/', views.run_reminders, name='run-reminders'),

    path('preparation/', views.notes_page, {'page': 'preparation'}, name='preparation-page'),
    path('feedback/', views.notes_page, {'page': 'feedback'}, name='feedback-page'),
    path('export/', views.export_page, name='export-page'),
    path('export/excel/', views.export_file, {'kind': 'excel'}, name='export-excel'),
    path('export/pdf/', views.export_file, {'kind': 'pdf'}, name='export-pdf'),

    path('confirm-email/<str:token>/', views.confirm_email_change, name='confirm-email'),

    path('api/popups/', views.popup_api, name='popup-api'),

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
