from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest
from rest_framework.exceptions import ValidationError

from planner.models import AvailabilityException, PlannerSettings
from planner.services.scheduling import build_plan

LOCAL = ZoneInfo("Europe/Budapest")
NOW = datetime(2030, 1, 7, 8, 0, tzinfo=LOCAL)


@pytest.mark.django_db
@pytest.mark.unit
def test_plan_respects_availability_daily_max_and_breaks(user, task, availability):
    settings = PlannerSettings.objects.get(owner=user)
    settings.daily_max_minutes = 90
    settings.save()

    result = build_plan(user, [task], settings, now=NOW)

    assert sum(item["planned_minutes"] for item in result["sessions"]) == 90
    assert len(result["sessions"]) == 2
    first, second = result["sessions"]
    assert datetime.fromisoformat(first["starts_at"]).time() >= time(9)
    assert datetime.fromisoformat(second["starts_at"]) - datetime.fromisoformat(first["ends_at"])
    assert (
        datetime.fromisoformat(second["starts_at"]) - datetime.fromisoformat(first["ends_at"])
    ).total_seconds() >= 600
    assert all(
        datetime.fromisoformat(item["ends_at"]).time() <= time(12) for item in result["sessions"]
    )
    assert result["deficit_minutes"] == 30


@pytest.mark.django_db
@pytest.mark.unit
def test_short_final_block_is_allowed_and_result_is_deterministic(user, task, availability):
    task.accepted_estimate_minutes = 70
    task.save(update_fields=["accepted_estimate_minutes"])
    settings = PlannerSettings.objects.get(owner=user)

    first = build_plan(user, [task], settings, now=NOW)
    second = build_plan(user, [task], settings, now=NOW)

    assert first == second
    assert [item["planned_minutes"] for item in first["sessions"]] == [50, 20]
    assert first["deficit_minutes"] == 0


@pytest.mark.django_db
@pytest.mark.unit
def test_closed_date_exception_overrides_weekly_availability(user, task, availability):
    AvailabilityException.objects.create(owner=user, date=date(2030, 1, 7), is_closed=True)
    settings = PlannerSettings.objects.get(owner=user)

    result = build_plan(user, [task], settings, now=NOW)

    assert result["sessions"] == []
    assert result["deficit_minutes"] == 120
    assert result["risk"] == "high"


@pytest.mark.django_db
@pytest.mark.unit
def test_exact_deadline_prevents_scheduling_after_cutoff(user, task, availability):
    task.due_time = time(9, 40)
    task.save(update_fields=["due_time"])
    settings = PlannerSettings.objects.get(owner=user)

    result = build_plan(user, [task], settings, now=NOW)

    assert all(
        datetime.fromisoformat(item["ends_at"]) <= datetime(2030, 1, 7, 9, 40, tzinfo=LOCAL)
        for item in result["sessions"]
    )
    assert result["deficit_minutes"] > 0


@pytest.mark.django_db
@pytest.mark.unit
def test_current_time_rounds_forward_without_scheduling_in_the_past(user, task, availability):
    settings = PlannerSettings.objects.get(owner=user)
    now = datetime(2030, 1, 7, 9, 0, 30, tzinfo=LOCAL)

    result = build_plan(user, [task], settings, now=now)

    assert datetime.fromisoformat(result["sessions"][0]["starts_at"]) >= now


@pytest.mark.django_db
@pytest.mark.unit
def test_non_five_minute_remainder_is_split_into_regular_and_short_final_blocks(
    user, task, availability
):
    task.accepted_estimate_minutes = 26
    task.save(update_fields=["accepted_estimate_minutes"])
    settings = PlannerSettings.objects.get(owner=user)

    result = build_plan(user, [task], settings, now=NOW)

    assert [session["planned_minutes"] for session in result["sessions"]] == [25, 1]


@pytest.mark.django_db
@pytest.mark.unit
def test_deadline_fragment_does_not_create_subminimum_nonfinal_block(user, task, availability):
    task.due_time = time(9, 20)
    task.save(update_fields=["due_time"])
    settings = PlannerSettings.objects.get(owner=user)

    result = build_plan(user, [task], settings, now=NOW)

    assert result["sessions"] == []
    assert result["deficit_minutes"] == task.accepted_estimate_minutes


@pytest.mark.django_db
@pytest.mark.unit
def test_hard_constraint_validator_rejects_an_invalid_scheduler_output(
    user, task, availability, monkeypatch
):
    import planner.services.scheduling as scheduling

    monkeypatch.setattr(
        scheduling,
        "_build_plan",
        lambda *args, **kwargs: {
            "sessions": [
                {
                    "task_id": task.pk,
                    "starts_at": "2030-01-07T08:00:00+01:00",
                    "ends_at": "2030-01-07T08:50:00+01:00",
                    "planned_minutes": 50,
                }
            ],
            "deficit_minutes": 70,
            "risk": "high",
        },
    )

    with pytest.raises(ValidationError, match="kemény ütemezési korlátot"):
        build_plan(user, [task], PlannerSettings.objects.get(owner=user), now=NOW)
