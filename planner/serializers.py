from datetime import datetime, time

from django.utils import timezone
from rest_framework import serializers

from planner.models import (
    AvailabilityException,
    Course,
    PlannerSettings,
    PlanVersion,
    StudySession,
    Task,
    WeeklyAvailabilityRule,
)


class RegistrationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(min_length=10, write_only=True)

    def validate(self, attrs):
        from django.contrib.auth.password_validation import validate_password
        from django.core.exceptions import ValidationError as DjangoValidationError

        from planner.models import User

        user = User(email=attrs["email"])
        try:
            validate_password(attrs["password"], user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": error.messages}) from error
        attrs["email"] = attrs["email"].strip().lower()
        return attrs


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class AuthenticatedUserSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    email = serializers.EmailField()


class MessageSerializer(serializers.Serializer):
    detail = serializers.CharField()


class EstimateSuggestionSerializer(serializers.Serializer):
    rule_minutes = serializers.IntegerField()
    ai_status = serializers.ChoiceField(choices=["disabled", "valid", "rejected", "error"])
    ai_minutes = serializers.IntegerField(allow_null=True)
    accepted_minutes = serializers.IntegerField()
    reasoning = serializers.CharField()


class EstimateAcceptanceSerializer(serializers.Serializer):
    minutes = serializers.IntegerField(min_value=25, max_value=2147483647)


class EstimateAcceptedSerializer(serializers.Serializer):
    accepted_estimate_minutes = serializers.IntegerField()


class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(min_length=10, write_only=True)

    def validate(self, attrs):
        user = self.context["request"].user
        if not user.check_password(attrs["old_password"]):
            raise serializers.ValidationError({"old_password": "A jelenlegi jelszó nem megfelelő."})
        from django.contrib.auth.password_validation import validate_password
        from django.core.exceptions import ValidationError as DjangoValidationError

        try:
            validate_password(attrs["new_password"], user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"new_password": error.messages}) from error
        return attrs


class CourseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Course
        fields = ["id", "name", "archived", "created_at"]
        read_only_fields = ["id", "archived", "created_at"]

    def validate_name(self, value):
        existing = Course.objects.filter(
            owner=self.context["request"].user,
            name__iexact=value,
        )
        if self.instance:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise serializers.ValidationError("Ezzel a névvel már van tantárgyad.")
        return value


class TaskSerializer(serializers.ModelSerializer):
    quantity_unit = serializers.CharField(read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = Task
        fields = [
            "id",
            "course",
            "title",
            "kind",
            "difficulty",
            "quantity",
            "quantity_unit",
            "is_overdue",
            "due_date",
            "due_time",
            "status",
            "accepted_estimate_minutes",
        ]
        read_only_fields = ["id"]

    def validate_course(self, course):
        if course.owner_id != self.context["request"].user.id or course.archived:
            raise serializers.ValidationError("A tantárgy nem található.")
        return course

    def validate_accepted_estimate_minutes(self, value):
        if value < 25:
            raise serializers.ValidationError("A becslés legalább 25 perc legyen.")
        return value

    def validate(self, attrs):
        due_date = attrs.get("due_date", getattr(self.instance, "due_date", None))
        due_time = attrs.get("due_time", getattr(self.instance, "due_time", None))
        deadline_changed = self.instance is None or (
            due_date != self.instance.due_date or due_time != self.instance.due_time
        )
        if deadline_changed:
            deadline = timezone.make_aware(
                datetime.combine(due_date, due_time or time.max),
                timezone.get_current_timezone(),
            )
            if deadline <= timezone.now():
                raise serializers.ValidationError({"due_date": "A határidő nem lehet múltbeli."})
        return attrs


class WeeklyAvailabilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = WeeklyAvailabilityRule
        fields = ["id", "weekday", "start_time", "end_time"]
        read_only_fields = ["id"]

    def validate(self, attrs):
        owner = self.context["request"].user
        weekday = attrs.get("weekday", self.instance.weekday if self.instance else None)
        start = attrs.get("start_time", self.instance.start_time if self.instance else None)
        end = attrs.get("end_time", self.instance.end_time if self.instance else None)
        conflicts = WeeklyAvailabilityRule.objects.filter(
            owner=owner, weekday=weekday, start_time__lt=end, end_time__gt=start
        )
        if self.instance:
            conflicts = conflicts.exclude(pk=self.instance.pk)
        if conflicts.exists():
            raise serializers.ValidationError(
                "Az idősáv átfed egy már rögzített heti elérhetőséggel."
            )
        return attrs


class AvailabilityExceptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AvailabilityException
        fields = ["id", "date", "is_closed", "start_time", "end_time"]
        read_only_fields = ["id"]

    def validate_date(self, value):
        if value < timezone.localdate():
            raise serializers.ValidationError("A kivétel dátuma nem lehet múltbeli.")
        return value

    def validate(self, attrs):
        closed = attrs.get("is_closed", getattr(self.instance, "is_closed", True))
        start = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if closed and (start is not None or end is not None):
            raise serializers.ValidationError("Zárt naphoz ne adj meg idősávot.")
        if not closed and (start is None or end is None or end <= start):
            raise serializers.ValidationError(
                "Nyitott kivételnél érvényes kezdő- és záróidő szükséges."
            )
        if self.instance is None or self.instance.is_closed != closed:
            conflicts = AvailabilityException.objects.filter(
                owner=self.context["request"].user,
                date=attrs.get("date", self.instance.date if self.instance else None),
            )
            if self.instance:
                conflicts = conflicts.exclude(pk=self.instance.pk)
            if closed and conflicts.exists():
                raise serializers.ValidationError(
                    "Egész napos zárás mellé ne adj meg más idősávot."
                )
            if not closed and conflicts.filter(is_closed=True).exists():
                raise serializers.ValidationError(
                    "Ezen a napon már egész napos zárást rögzítettél."
                )
        if not closed:
            owner = self.context["request"].user
            date = attrs.get("date", self.instance.date if self.instance else None)
            conflicts = AvailabilityException.objects.filter(
                owner=owner,
                date=date,
                is_closed=False,
                start_time__lt=end,
                end_time__gt=start,
            )
            if self.instance:
                conflicts = conflicts.exclude(pk=self.instance.pk)
            if conflicts.exists():
                raise serializers.ValidationError("A kivétel átfed egy már rögzített idősávval.")
        return attrs


class PlannerSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlannerSettings
        fields = ["weekly_target_minutes", "daily_max_minutes", "block_minutes"]

    def validate_block_minutes(self, value):
        if value < 25 or value > 120 or value % 5:
            raise serializers.ValidationError(
                "A blokk 25 és 120 perc közötti, 5 perces lépésű legyen."
            )
        return value

    def validate_daily_max_minutes(self, value):
        if value < 25:
            raise serializers.ValidationError("A napi maximum legalább 25 perc legyen.")
        return value


class StudySessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = StudySession
        fields = [
            "id",
            "plan",
            "task",
            "starts_at",
            "ends_at",
            "planned_minutes",
            "status",
            "actual_minutes",
        ]
        read_only_fields = [
            "id",
            "plan",
            "task",
            "starts_at",
            "ends_at",
            "planned_minutes",
        ]

    def validate(self, attrs):
        status = attrs.get(
            "status",
            self.instance.status if self.instance else StudySession.Status.PLANNED,
        )
        actual = attrs.get(
            "actual_minutes", self.instance.actual_minutes if self.instance else None
        )
        if status == StudySession.Status.PARTIAL and actual is None:
            raise serializers.ValidationError(
                {"actual_minutes": "Részleges alkalomnál add meg a tényleges perceket."}
            )
        if status == StudySession.Status.MISSED:
            attrs["actual_minutes"] = 0
        if status == StudySession.Status.COMPLETED and actual is not None and actual <= 0:
            raise serializers.ValidationError({"actual_minutes": "A tényleges idő pozitív legyen."})
        return attrs


class PlanVersionSerializer(serializers.ModelSerializer):
    sessions = StudySessionSerializer(many=True, read_only=True)

    class Meta:
        model = PlanVersion
        fields = [
            "id",
            "number",
            "status",
            "stale",
            "snapshot",
            "deficit_minutes",
            "risk",
            "created_at",
            "approved_at",
            "sessions",
        ]
        read_only_fields = fields
