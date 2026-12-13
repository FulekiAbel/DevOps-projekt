from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from planner.models import PlannerSettings, PlanVersion, StudySession, Task
from planner.services.scheduling import build_plan


def approve_plan(owner, plan_id):
    with transaction.atomic():
        from planner.models import User

        User.objects.select_for_update().get(pk=owner.pk)
        plan = PlanVersion.objects.select_for_update().get(owner=owner, pk=plan_id)
        if plan.status != PlanVersion.Status.PREVIEW:
            raise ValidationError("Csak előnézet hagyható jóvá.")
        if plan.stale:
            raise ValidationError("Az előnézet elavult; készíts új előnézetet.")
        settings_obj, _ = PlannerSettings.objects.get_or_create(owner=owner)
        tasks = list(
            Task.objects.filter(
                owner=owner, status=Task.Status.ACTIVE, course__archived=False
            ).order_by("due_date", "pk")
        )
        current = build_plan(owner, tasks, settings_obj)
        expected = [
            (item["task_id"], item["starts_at"], item["ends_at"], item["planned_minutes"])
            for item in current["sessions"]
        ]
        preview = [
            (item["task_id"], item["starts_at"], item["ends_at"], item["planned_minutes"])
            for item in plan.snapshot.get("sessions", [])
        ]
        if (
            preview != expected
            or plan.deficit_minutes != current["deficit_minutes"]
            or plan.risk != current["risk"]
        ):
            raise ValidationError("A tervezési feltételek megváltoztak; készíts új előnézetet.")
        previous = (
            PlanVersion.objects.select_for_update()
            .filter(owner=owner, status=PlanVersion.Status.ACTIVE)
            .first()
        )
        if previous:
            previous.status = PlanVersion.Status.SUPERSEDED
            previous.save(update_fields=["status"])
        plan.status = PlanVersion.Status.ACTIVE
        plan.approved_at = timezone.now()
        plan.save(update_fields=["status", "approved_at"])
        StudySession.objects.bulk_create(
            [
                StudySession(
                    plan=plan,
                    task_id=item["task_id"],
                    starts_at=item["starts_at"],
                    ends_at=item["ends_at"],
                    planned_minutes=item["planned_minutes"],
                )
                for item in plan.snapshot.get("sessions", [])
            ]
        )
    return plan


def mark_plans_stale(owner):
    PlanVersion.objects.filter(
        owner=owner,
        status__in=[PlanVersion.Status.ACTIVE, PlanVersion.Status.PREVIEW],
    ).update(stale=True)
