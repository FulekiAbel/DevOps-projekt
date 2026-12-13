from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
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

DEMO_EMAIL = "hallgato@demo.example.hu"


@pytest.mark.django_db
@pytest.mark.integration
def test_seed_demo_data_is_repeatable_and_keeps_other_users_untouched(user, course):
    output = StringIO()
    call_command("seed_demo_data", stdout=output)
    first_counts = _demo_counts()

    call_command("seed_demo_data", stdout=output)
    second_counts = _demo_counts()

    demo_user = get_user_model().objects.get(email=DEMO_EMAIL)
    active_plan = PlanVersion.objects.get(owner=demo_user, status=PlanVersion.Status.ACTIVE)
    history_plan = PlanVersion.objects.get(owner=demo_user, status=PlanVersion.Status.SUPERSEDED)
    now = timezone.now()
    local_today = timezone.localtime(now).date()

    assert first_counts == second_counts
    assert demo_user.check_password("DemoHallgato2026!")
    assert Course.objects.filter(owner=demo_user, archived=False).count() == 3
    assert Course.objects.filter(pk=course.pk, owner=user).exists()
    assert Task.objects.filter(owner=demo_user, status=Task.Status.COMPLETED).count() == 5
    assert (
        active_plan.sessions.filter(
            status=StudySession.Status.COMPLETED, actual_minutes__isnull=False
        ).count()
        == 5
    )
    assert (
        active_plan.sessions.filter(
            status=StudySession.Status.PARTIAL, actual_minutes__isnull=False
        ).count()
        == 1
    )
    assert not history_plan.sessions.exists()
    assert active_plan.sessions.filter(status=StudySession.Status.PLANNED).count() > 0
    assert not active_plan.sessions.filter(
        status=StudySession.Status.PLANNED, starts_at__lte=now
    ).exists()
    assert (
        Task.objects.filter(
            owner=demo_user, status=Task.Status.ACTIVE, due_date__gt=local_today
        ).count()
        == 6
    )
    assert active_plan.sessions.filter(status=StudySession.Status.PLANNED).count() >= 5
    assert len(active_plan.snapshot["demo_progress"]) == 6
    assert output.getvalue().count("mintaadatok létrejöttek") == 2


def _demo_counts():
    demo_user = get_user_model().objects.get(email=DEMO_EMAIL)
    return (
        Course.objects.filter(owner=demo_user).count(),
        Task.objects.filter(owner=demo_user).count(),
        PlannerSettings.objects.filter(owner=demo_user).count(),
        WeeklyAvailabilityRule.objects.filter(owner=demo_user).count(),
        AvailabilityException.objects.filter(owner=demo_user).count(),
        EstimateRecord.objects.filter(task__owner=demo_user).count(),
        PlanVersion.objects.filter(owner=demo_user).count(),
        StudySession.objects.filter(plan__owner=demo_user).count(),
    )
