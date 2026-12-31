import re

from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from email_validator import EmailNotValidError
from email_validator import validate_email as check_email
from rest_framework import serializers

from .models import Application, Interview, FollowUp


# 3-30 characters, starts with a letter; single . or _ only between letters/numbers.
USERNAME_PATTERN = re.compile(r"[A-Za-z]([A-Za-z0-9]|[._](?=[A-Za-z0-9])){2,29}")
USERNAME_RULES = "Username: 3-30 characters, start with a letter, use letters, numbers, single . or _"


def email_domain_exists(email):
    """Ask DNS whether the part after @ can receive mail."""
    if not settings.EMAIL_DOMAIN_CHECK:
        return True
    try:
        check_email(email, check_deliverability=True)
    except EmailNotValidError:
        return False
    return True


class RegisterSerializer(serializers.ModelSerializer):
    # The model's unique validator is replaced by validate_username() below so that
    # " User " and "user" are treated as the same name (case-insensitive, trimmed).
    username = serializers.CharField(max_length=150, trim_whitespace=True, validators=[])
    email = serializers.EmailField(required=True, allow_blank=False, trim_whitespace=True)
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    class Meta:
        model = User
        fields = ["username", "email", "password"]

    def validate_username(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Username is required.")
        if not USERNAME_PATTERN.fullmatch(value):
            raise serializers.ValidationError(USERNAME_RULES)
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("A user with this username already exists.")
        return value

    def validate_email(self, value):
        value = value.strip().lower()
        if not value:
            raise serializers.ValidationError("Email address is required.")
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        if not email_domain_exists(value):
            raise serializers.ValidationError("This email domain does not exist.")
        return value

    def validate(self, attrs):
        # Passing a user object lets Django also reject passwords that are
        # too similar to the username or email.
        candidate = User(username=attrs.get("username", ""), email=attrs.get("email", ""))
        try:
            validate_password(attrs["password"], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class ApplicationSerializer(serializers.ModelSerializer):
    # Blank/whitespace-only company_name and job_role are already rejected by
    # DRF (CharField trims whitespace and the model fields are not blank=True).
    class Meta:
        model = Application
        fields = [
            "id",
            "company_name",
            "job_role",
            "application_type",
            "platform",
            "application_date",
            "job_url",
            "location",
            "salary_stipend",
            "deadline",
            "status",
            "notes",
            "resume",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_resume(self, value):
        if not value:
            return value
        allowed = (".pdf", ".doc", ".docx")
        name = value.name.lower()
        if not name.endswith(allowed):
            raise serializers.ValidationError("Upload a PDF, DOC or DOCX resume.")
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("Resume must be 5 MB or smaller.")
        return value

    def validate(self, attrs):
        # Fall back to the stored values so a partial update (PATCH) is still checked.
        current = self.instance
        applied = attrs.get("application_date", getattr(current, "application_date", None))
        deadline = attrs.get("deadline", getattr(current, "deadline", None))
        touched = "application_date" in attrs or "deadline" in attrs
        if touched and applied and deadline and deadline < applied:
            raise serializers.ValidationError(
                {"deadline": "Deadline cannot be earlier than the application date."}
            )
        return attrs


class OwnApplicationMixin:
    """Make sure an interview/follow-up can only be attached to the user's own application."""

    def validate_application(self, value):
        request = self.context.get("request")
        if request and value.user_id != request.user.id:
            raise serializers.ValidationError("Select one of your own applications.")
        return value


class InterviewSerializer(OwnApplicationMixin, serializers.ModelSerializer):
    company_name = serializers.CharField(
        source="application.company_name", read_only=True
    )

    class Meta:
        model = Interview
        fields = [
            "id",
            "application",
            "company_name",
            "round_name",
            "interview_date",
            "interview_time",
            "mode",
            "meeting_location",
            "notes",
        ]


class FollowUpSerializer(OwnApplicationMixin, serializers.ModelSerializer):
    company_name = serializers.CharField(
        source="application.company_name", read_only=True
    )
    job_role = serializers.CharField(source="application.job_role", read_only=True)

    class Meta:
        model = FollowUp
        fields = [
            "id",
            "application",
            "company_name",
            "job_role",
            "followup_date",
            "notes",
            "is_completed",
            "created_at",
        ]
