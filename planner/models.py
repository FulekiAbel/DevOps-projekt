from datetime import datetime, time

from django.conf import settings
from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.timezone import get_current_timezone


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Az e-mail-cím megadása kötelező.")
        user = self.model(email=self.normalize_email(email).lower(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("A superuser staff és superuser jogosultságú kell legyen.")
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    email = models.EmailField(unique=True)
    username = None
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()


class Course(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="courses"
    )
    name = models.CharField(max_length=120)
    archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "name"], name="unique_course_per_owner"),
        ]

    def __str__(self):
        return self.name


class Task(models.Model):
    class Kind(models.TextChoices):
        EXAM = "exam", "Vizsga"
        ASSIGNMENT = "assignment", "Beadandó"
        READING = "reading", "Olvasási feladat"

    class Difficulty(models.TextChoices):
        EASY = "easy", "Könnyű"
        MEDIUM = "medium", "Közepes"
        HARD = "hard", "Nehéz"

    class Status(models.TextChoices):
        ACTIVE = "active", "Aktív"
        COMPLETED = "completed", "Kész"
        ARCHIVED = "archived", "Archivált"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tasks"
    )
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=180)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    difficulty = models.CharField(max_length=8, choices=Difficulty.choices)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    due_date = models.DateField()
    due_time = models.TimeField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    accepted_estimate_minutes = models.PositiveIntegerField(default=25)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["due_date", "due_time", "pk"]
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gte=1), name="task_quantity_positive"),
            models.CheckConstraint(
                condition=Q(accepted_estimate_minutes__gte=25),
                name="task_estimate_positive",
            ),
        ]

    @property
    def quantity_unit(self):
        return {
            self.Kind.EXAM: "témakör",
            self.Kind.ASSIGNMENT: "szó",
            self.Kind.READING: "oldal",
        }[self.kind]

    @property
    def is_overdue(self):
        due_at = datetime.combine(
            self.due_date,
            self.due_time or time.max,
            tzinfo=get_current_timezone(),
        )
        return self.status == self.Status.ACTIVE and due_at < timezone.now()

    def __str__(self):
        return self.title


class WeeklyAvailabilityRule(models.Model):
    WEEKDAYS = [
        (0, "Hétfő"),
        (1, "Kedd"),
        (2, "Szerda"),
        (3, "Csütörtök"),
        (4, "Péntek"),
        (5, "Szombat"),
        (6, "Vasárnap"),
    ]
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="availability_rules",
    )
    weekday = models.PositiveSmallIntegerField(
        choices=WEEKDAYS, validators=[MinValueValidator(0), MaxValueValidator(6)]
    )
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        ordering = ["weekday", "start_time"]
        constraints = [
            models.CheckConstraint(condition=Q(weekday__lte=6), name="availability_weekday_valid"),
            models.CheckConstraint(
                condition=Q(end_time__gt=models.F("start_time")),
                name="availability_time_order",
            ),
            models.UniqueConstraint(
                fields=["owner", "weekday", "start_time", "end_time"],
                name="unique_weekly_availability",
            ),
        ]


class AvailabilityException(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="availability_exceptions",
    )
    date = models.DateField()
    is_closed = models.BooleanField(default=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)

    class Meta:
        ordering = ["date", "start_time"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(is_closed=True, start_time__isnull=True, end_time__isnull=True)
                    | Q(
                        is_closed=False,
                        start_time__isnull=False,
                        end_time__gt=models.F("start_time"),
                    )
                ),
                name="availability_exception_valid",
            ),
            models.UniqueConstraint(
                fields=["owner", "date"],
                condition=Q(is_closed=True),
                name="one_closed_exception_per_day",
            ),
        ]


class PlannerSettings(models.Model):
    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="planner_settings",
    )
    weekly_target_minutes = models.PositiveIntegerField(default=600)
    daily_max_minutes = models.PositiveIntegerField(default=180)
    block_minutes = models.PositiveSmallIntegerField(default=50)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(block_minutes__gte=25, block_minutes__lte=120),
                name="block_minutes_range",
            ),
            models.CheckConstraint(
                condition=Q(block_minutes__in=list(range(25, 121, 5))),
                name="block_minutes_step",
            ),
            models.CheckConstraint(
                condition=Q(daily_max_minutes__gte=25), name="daily_max_positive"
            ),
        ]


class EstimateRecord(models.Model):
    class AIStatus(models.TextChoices):
        DISABLED = "disabled", "Kikapcsolva"
        VALID = "valid", "Érvényes javaslat"
        REJECTED = "rejected", "Elutasítva"
        ERROR = "error", "Hiba"

    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="estimates")
    rule_minutes = models.PositiveIntegerField()
    ai_status = models.CharField(max_length=12, choices=AIStatus.choices, default=AIStatus.DISABLED)
    ai_minutes = models.PositiveIntegerField(null=True, blank=True)
    ai_reasoning = models.CharField(max_length=240, blank=True)
    accepted_minutes = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.CheckConstraint(condition=Q(rule_minutes__gte=25), name="estimate_rule_minimum"),
            models.CheckConstraint(
                condition=Q(accepted_minutes__gte=25), name="estimate_accepted_minimum"
            ),
        ]


class PlanVersion(models.Model):
    class Status(models.TextChoices):
        PREVIEW = "preview", "Előnézet"
        ACTIVE = "active", "Aktív"
        SUPERSEDED = "superseded", "Lecserélt"
        REJECTED = "rejected", "Elutasított"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="plan_versions"
    )
    number = models.PositiveIntegerField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PREVIEW)
    stale = models.BooleanField(default=False)
    snapshot = models.JSONField(default=dict)
    deficit_minutes = models.PositiveIntegerField(default=0)
    risk = models.CharField(max_length=12, default="low")
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-number"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "number"], name="unique_plan_version_per_owner"
            ),
            models.UniqueConstraint(
                fields=["owner"],
                condition=Q(status="active"),
                name="one_active_plan_per_owner",
            ),
        ]


class StudySession(models.Model):
    class Status(models.TextChoices):
        PLANNED = "planned", "Tervezett"
        COMPLETED = "completed", "Teljesült"
        PARTIAL = "partial", "Részleges"
        MISSED = "missed", "Elmaradt"

    plan = models.ForeignKey(PlanVersion, on_delete=models.CASCADE, related_name="sessions")
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="study_sessions")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    planned_minutes = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PLANNED)
    actual_minutes = models.PositiveSmallIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_at__gt=models.F("starts_at")),
                name="session_time_order",
            ),
            models.CheckConstraint(
                condition=Q(planned_minutes__gte=1, planned_minutes__lte=120),
                name="session_planned_range",
            ),
            models.CheckConstraint(
                condition=Q(actual_minutes__isnull=True) | Q(actual_minutes__lte=120),
                name="session_actual_range",
            ),
        ]
