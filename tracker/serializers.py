from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from .models import Application, Interview, FollowUp

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])

    class Meta:
        model = User
        fields = ["username", "email", "password"]

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class ApplicationSerializer(serializers.ModelSerializer):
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
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def _clean(self, value, field):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(f"{field} is required.")
        return value

    def validate_company_name(self, value):
        return self._clean(value, "Company name")

    def validate_job_role(self, value):
        return self._clean(value, "Job role")


class InterviewSerializer(serializers.ModelSerializer):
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

    def validate_application(self, value):
        request = self.context.get("request")
        if request and value.user_id != request.user.id:
            raise serializers.ValidationError("Select one of your own applications.")
        return value


class FollowUpSerializer(serializers.ModelSerializer):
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

    def validate_application(self, value):
        request = self.context.get("request")
        if request and value.user_id != request.user.id:
            raise serializers.ValidationError("Select one of your own applications.")
        return value

