from datetime import date
from types import SimpleNamespace

import pytest
from prometheus_client import REGISTRY

from planner.models import EstimateRecord, StudySession, Task
from planner.services.ai import MockEstimator
from planner.services.estimating import (
    estimate_task,
    personalized_estimate,
    rule_estimate,
)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("kind", "quantity", "difficulty", "expected"),
    [
        (Task.Kind.EXAM, 1, Task.Difficulty.MEDIUM, 45),
        (Task.Kind.EXAM, 2, Task.Difficulty.HARD, 130),
        (Task.Kind.ASSIGNMENT, 500, Task.Difficulty.MEDIUM, 90),
        (Task.Kind.ASSIGNMENT, 250, Task.Difficulty.EASY, 40),
        (Task.Kind.READING, 20, Task.Difficulty.EASY, 80),
    ],
)
def test_rule_estimate_uses_type_quantity_and_difficulty(kind, quantity, difficulty, expected):
    task = SimpleNamespace(kind=kind, quantity=quantity, difficulty=difficulty)
    assert rule_estimate(task) == expected


@pytest.mark.django_db
@pytest.mark.unit
def test_personalization_waits_for_three_similar_measured_tasks(user, course, task):
    for index in range(2):
        completed = Task.objects.create(
            owner=user,
            course=course,
            title=f"Korábbi {index}",
            kind=task.kind,
            difficulty=task.difficulty,
            quantity=1,
            due_date=date(2030, 1, 7),
            status=Task.Status.COMPLETED,
            accepted_estimate_minutes=45,
        )
        StudySession.objects.create(
            plan=_active_plan(user, index + 1),
            task=completed,
            starts_at="2030-01-07T09:00:00+01:00",
            ends_at="2030-01-07T09:45:00+01:00",
            planned_minutes=45,
            status=StudySession.Status.COMPLETED,
            actual_minutes=90,
        )
    assert personalized_estimate(task, 45) == 45


@pytest.mark.django_db
@pytest.mark.unit
@pytest.mark.parametrize(
    ("sample_count", "expected"),
    [(3, 50), (4, 50), (5, 60)],
)
def test_personalization_uses_light_then_stronger_correction(
    user, course, task, sample_count, expected
):
    _create_measured_history(user, course, task, [90] * sample_count)

    assert personalized_estimate(task, 45) == expected


@pytest.mark.django_db
@pytest.mark.unit
def test_personalization_uses_median_and_ignores_unmeasured_sessions(user, course, task):
    _create_measured_history(user, course, task, [45, 45, 45, 45, 120, None])

    assert personalized_estimate(task, 45) == 45


@pytest.mark.django_db
@pytest.mark.integration
def test_ai_valid_suggestion_does_not_change_accepted_estimate(user, task):
    task.accepted_estimate_minutes = 75
    task.save(update_fields=["accepted_estimate_minutes"])
    adapter = MockEstimator(50)

    record, _ = estimate_task(task, adapter=adapter)

    assert record.ai_status == EstimateRecord.AIStatus.VALID
    assert record.ai_minutes == 50
    assert record.accepted_minutes == 75
    assert task.__class__.objects.get(pk=task.pk).accepted_estimate_minutes == 75
    assert set(adapter.payload) == {
        "task_type",
        "difficulty",
        "quantity",
        "prior_actual_minutes",
    }


@pytest.mark.django_db
@pytest.mark.integration
def test_ai_outside_tolerance_is_rejected_without_changing_user_estimate(task):
    task.accepted_estimate_minutes = 70
    task.save(update_fields=["accepted_estimate_minutes"])

    record, reasoning = estimate_task(task, adapter=MockEstimator(60))

    assert record.ai_status == EstimateRecord.AIStatus.REJECTED
    assert record.ai_minutes == 60
    assert record.accepted_minutes == 70
    assert "szabályalapú" in reasoning


@pytest.mark.django_db
@pytest.mark.integration
def test_ai_error_falls_back_to_rule_without_exposing_task_data(task):
    class FailedEstimator:
        def estimate(self, payload):
            assert "Tesztfeladat" not in repr(payload)
            raise RuntimeError("offline")

    record, reasoning = estimate_task(task, adapter=FailedEstimator())

    assert record.ai_status == EstimateRecord.AIStatus.ERROR
    assert record.accepted_minutes == task.accepted_estimate_minutes
    assert "szabályalapú" in reasoning


@pytest.mark.django_db
@pytest.mark.integration
@pytest.mark.parametrize("invalid_minutes", [49.5, True, "50", float("nan")])
def test_ai_rejects_non_integer_or_non_finite_estimates(task, invalid_minutes):
    record, reasoning = estimate_task(task, adapter=MockEstimator(invalid_minutes))

    assert record.ai_status == EstimateRecord.AIStatus.ERROR
    assert record.ai_minutes is None
    assert record.accepted_minutes == task.accepted_estimate_minutes
    assert "szabályalapú" in reasoning


@pytest.mark.django_db
@pytest.mark.integration
def test_ai_adapter_wait_is_recorded_separately_from_planner(task):
    before = REGISTRY.get_sample_value("study_planner_ai_request_duration_seconds_count") or 0

    estimate_task(task, adapter=MockEstimator(45))

    after = REGISTRY.get_sample_value("study_planner_ai_request_duration_seconds_count") or 0
    assert after == before + 1


def _active_plan(user, number):
    from planner.models import PlanVersion

    return PlanVersion.objects.create(
        owner=user,
        number=number,
        status=PlanVersion.Status.SUPERSEDED,
    )


def _create_measured_history(user, course, task, actual_minutes):
    for index, actual in enumerate(actual_minutes):
        completed = Task.objects.create(
            owner=user,
            course=course,
            title=f"Korábbi mért feladat {index}",
            kind=task.kind,
            difficulty=task.difficulty,
            quantity=1,
            due_date=date(2030, 1, 7),
            status=Task.Status.COMPLETED,
            accepted_estimate_minutes=45,
        )
        StudySession.objects.create(
            plan=_active_plan(user, index + 1),
            task=completed,
            starts_at="2030-01-07T09:00:00+01:00",
            ends_at="2030-01-07T09:45:00+01:00",
            planned_minutes=45,
            status=StudySession.Status.COMPLETED,
            actual_minutes=actual,
        )
