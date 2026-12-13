from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from planner.models import (
    AvailabilityException,
    Course,
    EstimateRecord,
    PlannerSettings,
    PlanVersion,
    StudySession,
    Task,
    WeeklyAvailabilityRule,
)
from planner.services.estimating import personalized_estimate, record_rule_estimate, rule_estimate
from planner.services.plans import approve_plan
from planner.services.scheduling import build_plan

LOCAL_TZ = ZoneInfo("Europe/Budapest")
DEMO_EMAIL = "hallgato@demo.example.hu"
DEMO_PASSWORD = "DemoHallgato2026!"


class Command(BaseCommand):
    help = "Create or reset the fictional Hungarian study planner demo account and data."

    def handle(self, *args, **options):
        try:
            with transaction.atomic():
                user, _ = get_user_model().objects.get_or_create(
                    email=DEMO_EMAIL,
                    defaults={"first_name": "Demo", "last_name": "Hallgató"},
                )
                user.first_name = "Demo"
                user.last_name = "Hallgató"
                user.is_active = True
                user.set_password(DEMO_PASSWORD)
                user.save(update_fields=["first_name", "last_name", "is_active", "password"])

                self._clear_demo_data(user)
                courses = self._create_courses(user)
                settings_obj = self._create_settings_and_availability(user)
                history_plan = PlanVersion.objects.create(
                    owner=user,
                    number=1,
                    status=PlanVersion.Status.SUPERSEDED,
                    snapshot={"sessions": [], "demo_history": True},
                )
                completed_progress = self._create_completed_history(user, courses["databases"])
                partial_task = self._create_active_tasks(user, courses)
                partial_progress = self._create_partial_history(partial_task, history_plan)
                self._create_approved_plan(user, settings_obj, completed_progress, partial_progress)
        except Exception as exc:
            raise CommandError(f"A demonstrációs adatok létrehozása nem sikerült: {exc}") from exc

        self.stdout.write(
            self.style.SUCCESS(
                "A fiktív demonstrációs fiók és a mintaadatok létrejöttek "
                "(3 tantárgy, 5 mért előzmény, aktív jóváhagyott terv)."
            )
        )

    @staticmethod
    def _clear_demo_data(user):
        PlanVersion.objects.filter(owner=user).delete()
        Course.objects.filter(owner=user).delete()
        WeeklyAvailabilityRule.objects.filter(owner=user).delete()
        AvailabilityException.objects.filter(owner=user).delete()
        PlannerSettings.objects.filter(owner=user).delete()
        EstimateRecord.objects.filter(task__owner=user).delete()
        Task.objects.filter(owner=user).delete()

    @staticmethod
    def _create_courses(user):
        return {
            "devops": Course.objects.create(owner=user, name="DevOps és felhőalapú rendszerek"),
            "databases": Course.objects.create(owner=user, name="Adatbázis-rendszerek"),
            "operating_systems": Course.objects.create(owner=user, name="Operációs rendszerek"),
        }

    @staticmethod
    def _create_settings_and_availability(user):
        settings_obj = PlannerSettings.objects.create(
            owner=user,
            weekly_target_minutes=900,
            daily_max_minutes=240,
            block_minutes=50,
        )
        for weekday in range(5):
            WeeklyAvailabilityRule.objects.create(
                owner=user,
                weekday=weekday,
                start_time=time(16),
                end_time=time(20),
            )
        WeeklyAvailabilityRule.objects.create(
            owner=user,
            weekday=5,
            start_time=time(9),
            end_time=time(13),
        )
        today = timezone.localtime(timezone.now(), LOCAL_TZ).date()
        AvailabilityException.objects.create(
            owner=user,
            date=today + timedelta(days=2),
            is_closed=True,
        )
        return settings_obj

    @staticmethod
    def _create_completed_history(user, course):
        today = timezone.localtime(timezone.now(), LOCAL_TZ).date()
        progress = []
        for index, actual_minutes in enumerate((60, 65, 70, 75, 80), start=1):
            task = Task.objects.create(
                owner=user,
                course=course,
                title=f"Korábbi vizsgatétel {index}",
                kind=Task.Kind.EXAM,
                difficulty=Task.Difficulty.MEDIUM,
                quantity=1,
                due_date=today - timedelta(days=index),
                status=Task.Status.COMPLETED,
                accepted_estimate_minutes=45,
            )
            record_rule_estimate(task)
            starts_at = Command._previous_session_start(today, index)
            progress.append(
                {
                    "task": task,
                    "starts_at": starts_at,
                    "planned_minutes": 50,
                    "actual_minutes": actual_minutes,
                    "status": StudySession.Status.COMPLETED,
                }
            )
        return progress

    @staticmethod
    def _create_active_tasks(user, courses):
        today = timezone.localtime(timezone.now(), LOCAL_TZ).date()
        specifications = (
            (
                courses["databases"],
                "Zárthelyi felkészülés",
                Task.Kind.EXAM,
                Task.Difficulty.MEDIUM,
                1,
                14,
            ),
            (
                courses["devops"],
                "Felhőplatformok beadandó",
                Task.Kind.ASSIGNMENT,
                Task.Difficulty.HARD,
                1500,
                21,
            ),
            (
                courses["databases"],
                "Tranzakciók és indexek olvasása",
                Task.Kind.READING,
                Task.Difficulty.EASY,
                40,
                28,
            ),
            (
                courses["operating_systems"],
                "Folyamatkezelés vizsga",
                Task.Kind.EXAM,
                Task.Difficulty.HARD,
                2,
                35,
            ),
            (
                courses["devops"],
                "Konténeres beadandó",
                Task.Kind.ASSIGNMENT,
                Task.Difficulty.EASY,
                500,
                28,
            ),
            (
                courses["operating_systems"],
                "Memóriakezelés olvasási feladat",
                Task.Kind.READING,
                Task.Difficulty.MEDIUM,
                30,
                35,
            ),
        )
        tasks = []
        for course, title, kind, difficulty, quantity, due_in_days in specifications:
            task = Task.objects.create(
                owner=user,
                course=course,
                title=title,
                kind=kind,
                difficulty=difficulty,
                quantity=quantity,
                due_date=today + timedelta(days=due_in_days),
                due_time=time(20),
                accepted_estimate_minutes=25,
            )
            estimate = rule_estimate(task)
            if title == "Zárthelyi felkészülés":
                estimate = personalized_estimate(task, estimate)
            task.accepted_estimate_minutes = estimate
            task.save(update_fields=["accepted_estimate_minutes", "updated_at"])
            record_rule_estimate(task)
            tasks.append(task)
        return tasks[0]

    @staticmethod
    def _create_partial_history(task, history_plan):
        today = timezone.localtime(timezone.now(), LOCAL_TZ).date()
        starts_at = Command._previous_session_start(today, 8)
        return StudySession.objects.create(
            plan=history_plan,
            task=task,
            starts_at=starts_at,
            ends_at=starts_at + timedelta(minutes=50),
            planned_minutes=50,
            status=StudySession.Status.PARTIAL,
            actual_minutes=30,
        )

    @staticmethod
    def _previous_session_start(today, days_back):
        day = today - timedelta(days=days_back)
        while day.weekday() == 6:
            day -= timedelta(days=1)
        start = time(10) if day.weekday() == 5 else time(18)
        return timezone.make_aware(datetime.combine(day, start), LOCAL_TZ)

    @staticmethod
    def _create_approved_plan(user, settings_obj, completed_progress, partial_progress):
        tasks = list(
            Task.objects.filter(
                owner=user,
                status=Task.Status.ACTIVE,
                course__archived=False,
            ).order_by("due_date", "pk")
        )
        result = build_plan(user, tasks, settings_obj)
        if not result["sessions"]:
            raise CommandError("A demonstrációs feladatokhoz nem készült tanulási alkalom.")
        progress = [
            {
                "task_id": item["task"].pk,
                "starts_at": item["starts_at"].isoformat(),
                "planned_minutes": item["planned_minutes"],
                "actual_minutes": item["actual_minutes"],
                "status": item["status"],
            }
            for item in completed_progress
        ]
        progress.append(
            {
                "task_id": partial_progress.task_id,
                "starts_at": partial_progress.starts_at.isoformat(),
                "planned_minutes": partial_progress.planned_minutes,
                "actual_minutes": partial_progress.actual_minutes,
                "status": partial_progress.status,
            }
        )
        result["demo_progress"] = progress
        number = (
            PlanVersion.objects.filter(owner=user).aggregate(value=Max("number"))["value"] or 0
        ) + 1
        preview = PlanVersion.objects.create(
            owner=user,
            number=number,
            snapshot=result,
            deficit_minutes=result["deficit_minutes"],
            risk=result["risk"],
        )
        active_plan = approve_plan(user, preview.pk)
        partial_progress.plan = active_plan
        partial_progress.save(update_fields=["plan"])
        StudySession.objects.bulk_create(
            [
                StudySession(
                    plan=active_plan,
                    task=item["task"],
                    starts_at=item["starts_at"],
                    ends_at=item["starts_at"] + timedelta(minutes=item["planned_minutes"]),
                    planned_minutes=item["planned_minutes"],
                    status=item["status"],
                    actual_minutes=item["actual_minutes"],
                )
                for item in completed_progress
            ]
        )
