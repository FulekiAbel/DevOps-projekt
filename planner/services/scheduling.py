import time as monotonic_time
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from planner.metrics import (
    PLAN_CONSTRAINT_VIOLATIONS,
    PLAN_FAILURES,
    PLAN_GENERATIONS,
    PLAN_RESULTS,
)
from planner.models import AvailabilityException, Task

LOCAL_TZ = ZoneInfo("Europe/Budapest")
BREAK_MINUTES = 10


def remaining_minutes(task):
    used = 0
    for session in task.study_sessions.all():
        if session.status == "completed":
            used += (
                session.actual_minutes
                if session.actual_minutes is not None
                else session.planned_minutes
            )
        elif session.status == "partial":
            used += session.actual_minutes or 0
    return max(0, task.accepted_estimate_minutes - used)


def _due_datetime(task):
    local_due = task.due_time or time.max
    return datetime.combine(task.due_date, local_due, tzinfo=LOCAL_TZ)


def _day_intervals(owner, day):
    exceptions = list(
        AvailabilityException.objects.filter(owner=owner, date=day).order_by("start_time")
    )
    if exceptions:
        if any(exception.is_closed for exception in exceptions):
            return []
        return [(item.start_time, item.end_time) for item in exceptions]
    return list(
        owner.availability_rules.filter(weekday=day.weekday())
        .order_by("start_time")
        .values_list("start_time", "end_time")
    )


def _risk(reserve, block):
    if reserve < 0:
        return "high"
    if reserve < block:
        return "tight"
    return "low"


def _capacity_with_breaks(intervals, daily_limit, block_minutes, deadline=None):
    remaining = daily_limit
    capacity = 0
    previous_end = None
    for interval_start, interval_end in intervals:
        start = interval_start
        end = min(interval_end, deadline) if deadline else interval_end
        if previous_end is not None:
            start = max(start, previous_end + timedelta(minutes=BREAK_MINUTES))
        while remaining > 0 and end > start:
            available = int((end - start).total_seconds() // 60)
            block = min(block_minutes, remaining, available)
            if block >= 25:
                block -= block % 5
            if block < 25 and remaining >= 25:
                break
            if block <= 0:
                break
            capacity += block
            remaining -= block
            previous_end = start + timedelta(minutes=block)
            start = previous_end + timedelta(minutes=BREAK_MINUTES)
    return capacity


def build_plan(owner, tasks, planner_settings, now=None):
    tasks = list(tasks)
    started = monotonic_time.monotonic()
    try:
        result = _build_plan(owner, tasks, planner_settings, now=now)
        validate_plan(owner, tasks, planner_settings, result, now=now)
    except Exception:
        PLAN_FAILURES.inc()
        raise
    finally:
        PLAN_GENERATIONS.observe(monotonic_time.monotonic() - started)
    PLAN_RESULTS.labels("partial" if result["deficit_minutes"] else "success").inc()
    return result


def _build_plan(owner, tasks, planner_settings, now=None):
    now = now or timezone.now()
    today = timezone.localtime(now, LOCAL_TZ).date()
    tasks = [
        {
            "task": task,
            "due": _due_datetime(task),
            "overdue": _due_datetime(task) < now,
            "remaining": remaining_minutes(task),
        }
        for task in tasks
        if task.status == Task.Status.ACTIVE and remaining_minutes(task) > 0
    ]
    tasks.sort(key=lambda item: (item["due"], item["task"].pk))
    if not tasks:
        return {
            "sessions": [],
            "deficit_minutes": 0,
            "risk": "low",
            "deadline_checks": [],
        }

    overdue_tasks = [item for item in tasks if item["overdue"]]
    upcoming_deadlines = [item["due"] for item in tasks if not item["overdue"]]
    if overdue_tasks:
        if upcoming_deadlines:
            overdue_cutoff = max(upcoming_deadlines)
        else:
            horizon_date = today + timedelta(days=settings.OVERDUE_PLANNING_DAYS - 1)
            overdue_cutoff = datetime.combine(horizon_date, time.max, tzinfo=LOCAL_TZ)
        for item in overdue_tasks:
            item["planning_due"] = overdue_cutoff
    for item in tasks:
        if not item["overdue"]:
            item["planning_due"] = item["due"]

    for item in tasks:
        item["initial_remaining"] = item["remaining"]
    schedule = []
    daily_totals = {}
    daily_capacity = {}
    available_capacity = 0
    deadline_checks = []
    final_date = max(item["planning_due"].date() for item in tasks)

    for offset in range((final_date - today).days + 1):
        day = today + timedelta(days=offset)
        intervals = _day_intervals(owner, day)
        interval_values = []
        for start_time, end_time in intervals:
            start = datetime.combine(day, start_time, tzinfo=LOCAL_TZ)
            end = datetime.combine(day, end_time, tzinfo=LOCAL_TZ)
            if day == today:
                local_now = now.astimezone(LOCAL_TZ)
                start = max(start, local_now)
                start = start.replace(second=0, microsecond=0)
                start += timedelta(minutes=(-start.minute) % 5)
                if start < local_now:
                    start += timedelta(minutes=5)
            if end > start:
                interval_values.append([start, end])
        daily_capacity[day.isoformat()] = _capacity_with_breaks(
            interval_values,
            planner_settings.daily_max_minutes,
            planner_settings.block_minutes,
        )
        available_capacity += daily_capacity[day.isoformat()]
        used_today = 0
        previous_end = None

        for interval in interval_values:
            cursor, end = interval
            if previous_end is not None:
                cursor = max(cursor, previous_end + timedelta(minutes=BREAK_MINUTES))
            while used_today < planner_settings.daily_max_minutes:
                if cursor >= end:
                    break
                eligible = [
                    item
                    for item in tasks
                    if item["remaining"]
                    and item["planning_due"] > cursor
                    and cursor.date() <= item["planning_due"].date()
                ]
                if not eligible:
                    break
                eligible.sort(
                    key=lambda item: (
                        item["planning_due"],
                        item["overdue"],
                        -(item["remaining"] / item["initial_remaining"]),
                        item["task"].pk,
                    )
                )
                selected = eligible[0]
                remaining_interval = int((end - cursor).total_seconds() // 60)
                day_left = planner_settings.daily_max_minutes - used_today
                target = min(planner_settings.block_minutes, selected["remaining"], day_left)
                block = min(target, remaining_interval)
                if block >= 25:
                    block -= block % 5
                if block <= 0:
                    break
                if block < 25 and selected["remaining"] >= 25:
                    break
                session_end = cursor + timedelta(minutes=block)
                if session_end > selected["planning_due"]:
                    possible = int((selected["planning_due"] - cursor).total_seconds() // 60)
                    block = min(block, possible)
                    if block >= 25:
                        block -= block % 5
                    if block <= 0 or (block < 25 and selected["remaining"] >= 25):
                        break
                    session_end = cursor + timedelta(minutes=block)
                schedule.append(
                    {
                        "task_id": selected["task"].pk,
                        "task_title": selected["task"].title,
                        "starts_at": cursor.isoformat(),
                        "ends_at": session_end.isoformat(),
                        "planned_minutes": block,
                    }
                )
                selected["remaining"] -= block
                used_today += block
                previous_end = session_end
                cursor = session_end + timedelta(minutes=BREAK_MINUTES)
        daily_totals[day.isoformat()] = used_today
        due_today = [item for item in tasks if not item["overdue"] and item["due"].date() <= day]
        if due_today:
            due_times = sorted({item["due"] for item in due_today})
            for deadline in due_times:
                due_items = [item for item in due_today if item["due"] <= deadline]
                due_demand = sum(item["initial_remaining"] for item in due_items)
                before_day_capacity = sum(
                    minutes
                    for date, minutes in daily_capacity.items()
                    if date < deadline.date().isoformat()
                )
                last_day_capacity = 0
                if deadline.date() == day:
                    last_day_capacity = _capacity_with_breaks(
                        interval_values,
                        planner_settings.daily_max_minutes,
                        planner_settings.block_minutes,
                        deadline,
                    )
                due_capacity = before_day_capacity + last_day_capacity
                due_planned = sum(
                    item["planned_minutes"]
                    for item in schedule
                    if item["task_id"] in {due["task"].pk for due in due_items}
                    and datetime.fromisoformat(item["ends_at"]) <= deadline
                )
                deadline_checks.append(
                    {
                        "date": deadline.date().isoformat(),
                        "deadline": deadline.isoformat(),
                        "demand_minutes": due_demand,
                        "capacity_minutes": due_capacity,
                        "deficit_minutes": max(0, due_demand - due_capacity),
                        "reserve_minutes": due_capacity - due_demand,
                        "planned_minutes": due_planned,
                    }
                )

    deficit = sum(item["remaining"] for item in tasks)
    if deadline_checks:
        worst_reserve = min(item["reserve_minutes"] for item in deadline_checks)
    else:
        worst_reserve = available_capacity
    risk = (
        "high"
        if deficit or any(item["overdue"] for item in tasks)
        else _risk(worst_reserve, planner_settings.block_minutes)
    )
    return {
        "sessions": schedule,
        "deficit_minutes": deficit,
        "risk": risk,
        "deadline_checks": deadline_checks,
        "daily_totals": daily_totals,
    }


def validate_plan(owner, tasks, planner_settings, result, now=None):
    now = now or timezone.now()
    task_map = {task.pk: task for task in tasks}
    remaining = {task.pk: remaining_minutes(task) for task in tasks}
    daily_totals = {}
    sessions = sorted(
        result["sessions"],
        key=lambda item: (
            datetime.fromisoformat(item["starts_at"]),
            datetime.fromisoformat(item["ends_at"]),
            item["task_id"],
        ),
    )
    previous_by_day = {}
    for session in sessions:
        task = task_map.get(session["task_id"])
        if task is None or task.owner_id != owner.pk or task.status != Task.Status.ACTIVE:
            return _reject_plan()
        start = datetime.fromisoformat(session["starts_at"])
        end = datetime.fromisoformat(session["ends_at"])
        minutes = session["planned_minutes"]
        if start.tzinfo is None or end.tzinfo is None or end <= start:
            return _reject_plan()
        local_start = start.astimezone(LOCAL_TZ)
        local_end = end.astimezone(LOCAL_TZ)
        duration = int((end - start).total_seconds() // 60)
        if (
            duration != minutes
            or minutes < 1
            or minutes > planner_settings.block_minutes
            or (minutes >= 25 and minutes % 5 != 0)
            or (minutes < 25 and remaining[task.pk] >= 25)
            or (_due_datetime(task) >= now and end > _due_datetime(task))
            or start < now
        ):
            return _reject_plan()
        intervals = _day_intervals(owner, local_start.date())
        if not any(
            interval_start <= local_start.time() and local_end.time() <= interval_end
            for interval_start, interval_end in intervals
        ):
            return _reject_plan()
        day_key = local_start.date()
        daily_totals[day_key] = daily_totals.get(day_key, 0) + minutes
        if daily_totals[day_key] > planner_settings.daily_max_minutes:
            return _reject_plan()
        previous_end = previous_by_day.get(day_key)
        if previous_end and local_start < previous_end + timedelta(minutes=BREAK_MINUTES):
            return _reject_plan()
        previous_by_day[day_key] = local_end
        if minutes > remaining[task.pk]:
            return _reject_plan()
        remaining[task.pk] -= minutes
    return True


def _reject_plan():
    PLAN_CONSTRAINT_VIOLATIONS.inc()
    raise ValidationError("A tervező kemény ütemezési korlátot sértő tervet állított elő.")
