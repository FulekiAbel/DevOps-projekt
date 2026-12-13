import math
import statistics

from django.conf import settings
from django.db.models import Sum

from planner.metrics import AI_FALLBACKS, AI_REQUEST_DURATION
from planner.models import EstimateRecord, StudySession, Task

MIN_ESTIMATE_MINUTES = 25
MAX_ESTIMATE_MINUTES = 2147483647


def rule_estimate(task):
    unit_minutes = settings.ESTIMATE_UNIT_MINUTES[task.kind]
    units = task.quantity if task.kind != Task.Kind.ASSIGNMENT else task.quantity / 500
    raw = max(
        MIN_ESTIMATE_MINUTES,
        unit_minutes * units * settings.DIFFICULTY_MULTIPLIERS[task.difficulty],
    )
    return max(MIN_ESTIMATE_MINUTES, int(math.ceil(raw / 5) * 5))


def personalized_estimate(task, base_minutes):
    measured = (
        StudySession.objects.filter(
            task__owner=task.owner,
            task__status=Task.Status.COMPLETED,
            task__kind=task.kind,
            task__difficulty=task.difficulty,
            status=StudySession.Status.COMPLETED,
            actual_minutes__isnull=False,
        )
        .exclude(task=task)
        .values("task_id", "task__quantity")
        .annotate(actual=Sum("actual_minutes"))
    )
    unit = settings.ESTIMATE_UNIT_MINUTES[task.kind]
    ratios = []
    for row in measured:
        quantity = row["task__quantity"]
        if quantity and task.quantity / quantity <= 2 and quantity / task.quantity <= 2:
            normalized_quantity = quantity if task.kind != Task.Kind.ASSIGNMENT else quantity / 500
            normalized = row["actual"] / normalized_quantity
            ratios.append(min(2.0, max(0.5, normalized / unit)))
    if len(ratios) < 3:
        return base_minutes
    weight = 0.3 if len(ratios) >= 5 else 0.1
    estimate = base_minutes * ((1 - weight) + weight * statistics.median(ratios))
    return max(MIN_ESTIMATE_MINUTES, int(math.ceil(estimate / 5) * 5))


def estimate_task(task, adapter=None):
    from planner.services.ai import get_estimator

    base = personalized_estimate(task, rule_estimate(task))
    status = EstimateRecord.AIStatus.DISABLED
    suggested = None
    store_suggestion = None
    reasoning = ""
    accepted = task.accepted_estimate_minutes
    adapter = adapter or get_estimator()
    if adapter is not None:
        history = list(
            StudySession.objects.filter(
                task__owner=task.owner,
                task__kind=task.kind,
                task__difficulty=task.difficulty,
                status=StudySession.Status.COMPLETED,
                actual_minutes__isnull=False,
            )
            .values("task_id")
            .annotate(total=Sum("actual_minutes"))
            .values_list("total", flat=True)[:50]
        )
        payload = {
            "task_type": task.kind,
            "difficulty": task.difficulty,
            "quantity": task.quantity,
            "prior_actual_minutes": history,
        }
        try:
            with AI_REQUEST_DURATION.time():
                result = adapter.estimate(payload)
            if not isinstance(result, dict):
                raise ValueError("Az AI-válasz formátuma érvénytelen.")
            if {"minutes", "reasoning"} - result.keys():
                raise ValueError("Az AI-válasz nem tartalmaz minden kötelező mezőt.")
            suggested = result.get("minutes")
            reasoning = result.get("reasoning", "")
            if not isinstance(reasoning, str):
                raise ValueError("Az AI-indoklás formátuma érvénytelen.")
            if isinstance(suggested, bool) or not isinstance(suggested, int):
                raise ValueError("Az AI-becslés egész percekben adható meg.")
            finite = not isinstance(suggested, float) or math.isfinite(suggested)
            if finite and 0 < suggested <= 2147483647:
                store_suggestion = int(suggested)
            if (
                not finite
                or suggested <= 0
                or suggested > 2147483647
                or abs(suggested - base) > base * 0.25
            ):
                status = EstimateRecord.AIStatus.REJECTED
            else:
                status = EstimateRecord.AIStatus.VALID
        except Exception:
            status = EstimateRecord.AIStatus.ERROR
            suggested = None
            store_suggestion = None
            reasoning = "Az AI-javaslat nem érhető el; a szabályalapú becslés maradt érvényben."
    record = EstimateRecord.objects.create(
        task=task,
        rule_minutes=base,
        ai_status=status,
        ai_minutes=store_suggestion,
        ai_reasoning=reasoning[:240],
        accepted_minutes=accepted,
    )
    if status in {EstimateRecord.AIStatus.REJECTED, EstimateRecord.AIStatus.ERROR}:
        reasoning = "Az AI-javaslatot elutasítottuk; a szabályalapú becslés maradt érvényben."
    if status != EstimateRecord.AIStatus.VALID:
        AI_FALLBACKS.labels(status).inc()
    return record, reasoning[:240]


def record_rule_estimate(task):
    base = personalized_estimate(task, rule_estimate(task))
    EstimateRecord.objects.create(
        task=task,
        rule_minutes=base,
        accepted_minutes=task.accepted_estimate_minutes,
    )
    return base


def accept_estimate(task, minutes):
    if isinstance(minutes, str) and minutes.isdecimal():
        minutes = int(minutes)
    if (
        isinstance(minutes, bool)
        or not isinstance(minutes, int)
        or not MIN_ESTIMATE_MINUTES <= minutes <= MAX_ESTIMATE_MINUTES
    ):
        raise ValueError("A jóváhagyott becslés 25 és 2147483647 közötti egész perc legyen.")
    task.accepted_estimate_minutes = minutes
    task.save(update_fields=["accepted_estimate_minutes", "updated_at"])
    record = task.estimates.first()
    if record:
        record.accepted_minutes = minutes
        record.save(update_fields=["accepted_minutes"])
    return minutes
