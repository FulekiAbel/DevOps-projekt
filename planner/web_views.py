from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Max, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from planner.forms import (
    AvailabilityExceptionForm,
    CourseForm,
    PasswordChangeForm,
    PlannerSettingsForm,
    RegistrationForm,
    TaskForm,
    WeeklyAvailabilityForm,
)
from planner.models import (
    AvailabilityException,
    Course,
    PlannerSettings,
    PlanVersion,
    StudySession,
    Task,
    User,
    WeeklyAvailabilityRule,
)
from planner.services.authentication import (
    clear_login_failures,
    login_is_throttled,
    record_login_failure,
)
from planner.services.estimating import (
    accept_estimate,
    estimate_task,
    record_rule_estimate,
    rule_estimate,
)
from planner.services.plans import approve_plan, mark_plans_stale
from planner.services.scheduling import build_plan

LOCAL_TZ = ZoneInfo("Europe/Budapest")
CALENDAR_START_HOUR = 6
CALENDAR_END_HOUR = 23
COURSE_COLORS = [
    ("#4f46e5", "#eef2ff"),
    ("#0891b2", "#ecfeff"),
    ("#16a34a", "#f0fdf4"),
    ("#d97706", "#fffbeb"),
    ("#db2777", "#fdf2f8"),
    ("#7c3aed", "#f5f3ff"),
]


def _week_start(request, today):
    try:
        selected = datetime.strptime(request.GET.get("week", ""), "%Y-%m-%d").date()
    except ValueError:
        selected = today
    return selected - timedelta(days=selected.weekday())


def _calendar_context(owner, week_start, sessions):
    days = []
    weekday_names = ("Hétfő", "Kedd", "Szerda", "Csütörtök", "Péntek", "Szombat", "Vasárnap")
    for offset in range(7):
        day = week_start + timedelta(days=offset)
        exceptions = list(
            AvailabilityException.objects.filter(owner=owner, date=day).order_by("start_time")
        )
        if exceptions:
            intervals = (
                []
                if any(item.is_closed for item in exceptions)
                else [(item.start_time, item.end_time) for item in exceptions]
            )
        else:
            intervals = list(
                WeeklyAvailabilityRule.objects.filter(owner=owner, weekday=day.weekday())
                .order_by("start_time")
                .values_list("start_time", "end_time")
            )
        availability = []
        for start, end in intervals:
            start_minute = start.hour * 60 + start.minute
            end_minute = end.hour * 60 + end.minute
            calendar_start = CALENDAR_START_HOUR * 60
            calendar_end = CALENDAR_END_HOUR * 60
            visible_start = max(start_minute, calendar_start)
            visible_end = min(end_minute, calendar_end)
            if visible_end > visible_start:
                availability.append(
                    {
                        "top": visible_start - calendar_start,
                        "height": visible_end - visible_start,
                    }
                )

        day_sessions = []
        for session in sessions:
            start = session["starts_at"].astimezone(LOCAL_TZ)
            end = session["ends_at"].astimezone(LOCAL_TZ)
            if start.date() != day:
                continue
            start_minute = start.hour * 60 + start.minute
            end_minute = end.hour * 60 + end.minute
            calendar_start = CALENDAR_START_HOUR * 60
            calendar_end = CALENDAR_END_HOUR * 60
            visible_start = max(start_minute, calendar_start)
            visible_end = min(end_minute, calendar_end)
            if visible_end <= visible_start:
                continue
            day_sessions.append(
                {
                    **session,
                    "top": visible_start - calendar_start,
                    "height": visible_end - visible_start,
                    "time_label": f"{start:%H:%M}–{end:%H:%M}",
                }
            )
        day_sessions.sort(key=lambda item: item["top"])
        breaks = []
        for previous, following in zip(day_sessions, day_sessions[1:]):
            rest_start = previous["top"] + previous["height"]
            rest_length = following["top"] - rest_start
            if rest_length == 10:
                breaks.append({"top": rest_start, "height": 10})
        days.append(
            {
                "date": day,
                "name": weekday_names[offset],
                "is_today": day == timezone.localtime().date(),
                "availability": availability,
                "sessions": day_sessions,
                "breaks": breaks,
            }
        )
    return {
        "calendar_days": days,
        "calendar_start_hour": CALENDAR_START_HOUR,
        "calendar_end_hour": CALENDAR_END_HOUR,
        "calendar_hours": range(CALENDAR_START_HOUR, CALENDAR_END_HOUR + 1),
    }


def _course_color(course_id):
    return COURSE_COLORS[course_id % len(COURSE_COLORS)]


def _session_calendar_data(session):
    course = session.task.course
    color, background = _course_color(course.pk)
    status_tone = {
        StudySession.Status.PLANNED: "indigo",
        StudySession.Status.COMPLETED: "success",
        StudySession.Status.PARTIAL: "warning",
        StudySession.Status.MISSED: "neutral",
    }[session.status]
    return {
        "id": session.pk,
        "task_title": session.task.title,
        "course_name": course.name,
        "course_id": course.pk,
        "starts_at": session.starts_at,
        "ends_at": session.ends_at,
        "planned_minutes": session.planned_minutes,
        "status": session.status,
        "status_label": session.get_status_display(),
        "status_tone": status_tone,
        "actual_minutes": session.actual_minutes,
        "color": color,
        "background": background,
        "status_url": reverse("session-status", args=(session.pk,)),
    }


def register_view(request):
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            form.add_error("email", "Ezzel az e-mail-címmel már létezik fiók.")
        else:
            try:
                with transaction.atomic():
                    user = User.objects.create_user(
                        email=email, password=form.cleaned_data["password"]
                    )
                    PlannerSettings.objects.create(owner=user)
            except IntegrityError:
                form.add_error("email", "Ezzel az e-mail-címmel már létezik fiók.")
            else:
                login(request, user)
                return redirect("dashboard")
    return render(request, "planner/register.html", {"form": form})


def login_view(request):
    form = RegistrationForm(request.POST or None)
    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()
        password = request.POST.get("password", "")
        if login_is_throttled(email):
            form.add_error(None, "Túl sok sikertelen próbálkozás. Próbáld újra később.")
        else:
            user = authenticate(request, email=email, password=password)
            if user is None:
                record_login_failure(email)
                form.add_error(None, "Az e-mail-cím vagy a jelszó nem megfelelő.")
            else:
                clear_login_failures(email)
                login(request, user)
                return redirect("dashboard")
    return render(request, "planner/login.html", {"form": form})


@login_required
@require_POST
def logout_view(request):
    logout(request)
    return redirect("login")


@login_required
def password_change(request):
    form = PasswordChangeForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        request.user.set_password(form.cleaned_data["new_password"])
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)
        messages.success(request, "A jelszót módosítottuk.")
        return redirect("dashboard")
    return render(request, "planner/form.html", {"form": form, "title": "Jelszó módosítása"})


@login_required
def dashboard(request):
    now = timezone.localtime(timezone.now(), LOCAL_TZ)
    today = now.date()
    week_start = _week_start(request, today)
    courses = list(Course.objects.filter(owner=request.user, archived=False))
    tasks = Task.objects.filter(
        owner=request.user, status=Task.Status.ACTIVE, course__archived=False
    ).select_related("course")
    overdue_tasks = tasks.filter(Q(due_date__lt=today) | Q(due_date=today, due_time__lt=now.time()))
    active_plan = PlanVersion.objects.filter(
        owner=request.user, status=PlanVersion.Status.ACTIVE
    ).first()
    active_sessions = []
    if active_plan:
        active_sessions = [
            _session_calendar_data(session)
            for session in active_plan.sessions.select_related("task__course").order_by("starts_at")
        ]
    calendar = _calendar_context(request.user, week_start, active_sessions)
    week_end = week_start + timedelta(days=7)
    week_sessions = [
        item
        for item in active_sessions
        if week_start <= item["starts_at"].astimezone(LOCAL_TZ).date() < week_end
    ]
    weekly_planned_minutes = sum(
        item["planned_minutes"]
        for item in week_sessions
        if item["status"] == StudySession.Status.PLANNED
    )
    weekly_completed_minutes = sum(
        item["planned_minutes"]
        if item["status"] == StudySession.Status.COMPLETED and item.get("actual_minutes") is None
        else item.get("actual_minutes") or 0
        for item in week_sessions
        if item["status"] in {StudySession.Status.COMPLETED, StudySession.Status.PARTIAL}
    )
    upcoming_sessions = [
        item
        for item in active_sessions
        if item["status"] == StudySession.Status.PLANNED and item["starts_at"] > timezone.now()
    ][:8]
    course_progress = []
    for course in courses:
        course_tasks = [task for task in tasks if task.course_id == course.pk]
        estimated_minutes = sum(task.accepted_estimate_minutes for task in course_tasks)
        planned_minutes = sum(
            item["planned_minutes"]
            for item in active_sessions
            if item["course_id"] == course.pk and item["status"] == StudySession.Status.PLANNED
        )
        completed_minutes = sum(
            item["planned_minutes"]
            if item.get("actual_minutes") is None
            else item["actual_minutes"]
            for item in active_sessions
            if item["course_id"] == course.pk and item["status"] == StudySession.Status.COMPLETED
        ) + sum(
            item.get("actual_minutes") or 0
            for item in active_sessions
            if item["course_id"] == course.pk and item["status"] == StudySession.Status.PARTIAL
        )
        percent = (
            min(100, round(completed_minutes * 100 / estimated_minutes)) if estimated_minutes else 0
        )
        color, background = _course_color(course.pk)
        course_progress.append(
            {
                "course": course,
                "active_task_count": len(course_tasks),
                "planned_minutes": planned_minutes,
                "completed_minutes": completed_minutes,
                "percent": percent,
                "color": color,
                "background": background,
            }
        )
    course_progress.sort(key=lambda item: (-item["planned_minutes"], item["course"].name))
    for course in courses:
        course.active_task_count = sum(task.course_id == course.pk for task in tasks)
    deadline_tasks = list(tasks.order_by("due_date", "due_time")[:8])
    for task in deadline_tasks:
        if task.is_overdue:
            task.deadline_badge = "Késésben"
            task.deadline_tone = "danger"
        elif task.due_date == today:
            task.deadline_badge = "Ma esedékes"
            task.deadline_tone = "danger"
        elif task.due_date == today + timedelta(days=1):
            task.deadline_badge = "Holnap"
            task.deadline_tone = "warning"
        elif active_plan and active_plan.risk in {"high", "tight"}:
            task.deadline_badge = "Kockázatos"
            task.deadline_tone = "warning"
        else:
            task.deadline_badge = task.due_date.strftime("%b %d.")
            task.deadline_tone = "neutral"
    deadline_count = tasks.filter(due_date__lte=today + timedelta(days=7)).count()
    closest_deadline = deadline_tasks[0] if deadline_tasks else None
    planner_settings, _ = PlannerSettings.objects.get_or_create(owner=request.user)
    weekly_progress = (
        min(100, round(weekly_completed_minutes * 100 / planner_settings.weekly_target_minutes))
        if planner_settings.weekly_target_minutes
        else 0
    )
    return render(
        request,
        "planner/dashboard.html",
        {
            "today": today,
            "courses": courses,
            "tasks": tasks,
            "overdue_tasks": overdue_tasks,
            "upcoming_sessions": upcoming_sessions,
            "active_plan": active_plan,
            "plans": PlanVersion.objects.filter(owner=request.user)[:10],
            "week_start": week_start,
            "week_end": week_end - timedelta(days=1),
            "previous_week": week_start - timedelta(days=7),
            "next_week": week_start + timedelta(days=7),
            "today_week": today - timedelta(days=today.weekday()),
            "calendar_base_url": reverse("dashboard"),
            "calendar": calendar,
            "weekly_planned_minutes": weekly_planned_minutes,
            "weekly_completed_minutes": weekly_completed_minutes,
            "weekly_target_minutes": planner_settings.weekly_target_minutes,
            "weekly_progress": weekly_progress,
            "deadline_count": deadline_count,
            "closest_deadline": closest_deadline,
            "course_progress": course_progress,
            "focus_course": course_progress[0] if course_progress else None,
            "deadline_tasks": deadline_tasks,
        },
    )


@login_required
def course_create(request):
    form = CourseForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        course = form.save(commit=False)
        course.owner = request.user
        course.save()
        messages.success(request, "A tantárgyat elmentettük.")
        return redirect("dashboard")
    return render(request, "planner/form.html", {"form": form, "title": "Tantárgy hozzáadása"})


@login_required
@require_POST
def course_archive(request, pk):
    course = get_object_or_404(Course, owner=request.user, pk=pk)
    course.archived = True
    course.save(update_fields=["archived"])
    mark_plans_stale(request.user)
    messages.success(request, "A tantárgy archiválva; az előzmények megmaradtak.")
    return redirect("dashboard")


@login_required
def task_create(request):
    form = TaskForm(request.POST or None, owner=request.user)
    if request.method == "POST" and form.is_valid():
        task = form.save(commit=False)
        task.owner = request.user
        if not task.accepted_estimate_minutes:
            task.accepted_estimate_minutes = rule_estimate(task)
        task.save()
        record_rule_estimate(task)
        PlannerSettings.objects.get_or_create(owner=request.user)
        mark_plans_stale(request.user)
        messages.success(request, "A feladatot és a becslést elmentettük.")
        return redirect("dashboard")
    return render(request, "planner/form.html", {"form": form, "title": "Feladat hozzáadása"})


@login_required
@require_POST
def task_complete(request, pk):
    task = get_object_or_404(Task, owner=request.user, pk=pk)
    task.status = Task.Status.COMPLETED
    task.save(update_fields=["status", "updated_at"])
    mark_plans_stale(request.user)
    messages.success(request, "A feladatot késznek jelölted.")
    return redirect("dashboard")


@login_required
def planner_settings(request):
    instance, _ = PlannerSettings.objects.get_or_create(owner=request.user)
    form = PlannerSettingsForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        mark_plans_stale(request.user)
        messages.success(request, "A tervezési beállításokat elmentettük.")
        return redirect("planner-settings-page")
    return render(request, "planner/form.html", {"form": form, "title": "Tervezési beállítások"})


@login_required
def availability(request):
    form = WeeklyAvailabilityForm(request.POST or None, owner=request.user)
    exception_form = AvailabilityExceptionForm(
        request.POST or None,
        prefix="exception",
        owner=request.user,
    )
    if (
        request.method == "POST"
        and request.POST.get("form_type") == "exception"
        and exception_form.is_valid()
    ):
        exception = exception_form.save(commit=False)
        exception.owner = request.user
        exception.save()
        mark_plans_stale(request.user)
        messages.success(request, "A dátumhoz kötött kivételt elmentettük.")
        return redirect("availability-page")
    if (
        request.method == "POST"
        and request.POST.get("form_type") != "exception"
        and form.is_valid()
    ):
        rule = form.save(commit=False)
        rule.owner = request.user
        rule.save()
        mark_plans_stale(request.user)
        messages.success(request, "Az elérhetőséget elmentettük.")
        return redirect("availability-page")
    return render(
        request,
        "planner/availability.html",
        {
            "form": form,
            "exception_form": exception_form,
            "rules": WeeklyAvailabilityRule.objects.filter(owner=request.user),
            "exceptions": AvailabilityException.objects.filter(owner=request.user),
        },
    )


@login_required
@require_POST
def plan_preview(request):
    settings_obj, _ = PlannerSettings.objects.get_or_create(owner=request.user)
    tasks = list(
        Task.objects.filter(
            owner=request.user, status=Task.Status.ACTIVE, course__archived=False
        ).order_by("due_date", "pk")
    )
    result = build_plan(request.user, tasks, settings_obj)
    number = (
        PlanVersion.objects.filter(owner=request.user).aggregate(value=Max("number"))["value"] or 0
    ) + 1
    plan = PlanVersion.objects.create(
        owner=request.user,
        number=number,
        snapshot=result,
        deficit_minutes=result["deficit_minutes"],
        risk=result["risk"],
    )
    return redirect("plan-detail", pk=plan.pk)


@login_required
def plan_detail(request, pk):
    plan = get_object_or_404(PlanVersion, owner=request.user, pk=pk)
    today = timezone.localtime(timezone.now(), LOCAL_TZ).date()
    week_start = _week_start(request, today)
    snapshot_sessions = plan.snapshot.get("sessions", [])
    snapshot_rows = [
        {
            "task_title": item["task_title"],
            "starts_at_display": datetime.fromisoformat(item["starts_at"])
            .astimezone(LOCAL_TZ)
            .strftime("%Y. %m. %d. %H:%M"),
            "planned_minutes": item["planned_minutes"],
        }
        for item in snapshot_sessions
    ]
    if plan.sessions.exists():
        session_data = [
            _session_calendar_data(session)
            for session in plan.sessions.select_related("task__course").order_by("starts_at")
        ]
    else:
        tasks = {
            task.pk: task
            for task in Task.objects.filter(
                owner=request.user,
                pk__in=[item["task_id"] for item in snapshot_sessions],
            ).select_related("course")
        }
        session_data = []
        for item in snapshot_sessions:
            task = tasks.get(item["task_id"])
            if task is None:
                continue
            starts_at = datetime.fromisoformat(item["starts_at"])
            ends_at = datetime.fromisoformat(item["ends_at"])
            color, background = _course_color(task.course_id)
            session_data.append(
                {
                    "id": None,
                    "task_title": task.title,
                    "course_name": task.course.name,
                    "course_id": task.course_id,
                    "starts_at": starts_at,
                    "ends_at": ends_at,
                    "planned_minutes": item["planned_minutes"],
                    "status": StudySession.Status.PLANNED,
                    "status_label": StudySession.Status.PLANNED.label,
                    "status_tone": "indigo",
                    "actual_minutes": None,
                    "color": color,
                    "background": background,
                    "status_url": "",
                }
            )
    return render(
        request,
        "planner/plan_detail.html",
        {
            "plan": plan,
            "week_start": week_start,
            "week_end": week_start + timedelta(days=6),
            "previous_week": week_start - timedelta(days=7),
            "next_week": week_start + timedelta(days=7),
            "today_week": today - timedelta(days=today.weekday()),
            "calendar_base_url": reverse("plan-detail", args=(plan.pk,)),
            "calendar": _calendar_context(request.user, week_start, session_data),
            "snapshot_sessions": snapshot_rows,
        },
    )


@login_required
@require_POST
def plan_approve(request, pk):
    from rest_framework.exceptions import ValidationError

    try:
        approve_plan(request.user, pk)
        messages.success(request, "A tervverziót jóváhagytuk.")
    except ValidationError as error:
        messages.error(request, str(error.detail))
    return redirect("dashboard")


@login_required
@require_POST
def plan_reject(request, pk):
    plan = get_object_or_404(
        PlanVersion, owner=request.user, pk=pk, status=PlanVersion.Status.PREVIEW
    )
    plan.status = PlanVersion.Status.REJECTED
    plan.save(update_fields=["status"])
    messages.info(request, "Az előnézetet elutasítottad; az aktív terv nem változott.")
    return redirect("dashboard")


@login_required
@require_POST
def plan_restore(request, pk):
    old = get_object_or_404(PlanVersion, owner=request.user, pk=pk)
    if old.status not in {PlanVersion.Status.ACTIVE, PlanVersion.Status.SUPERSEDED}:
        messages.error(request, "Csak jóváhagyott tervverzió állítható vissza.")
        return redirect("dashboard")
    response = plan_preview(request)
    if response.status_code == 302:
        new = get_object_or_404(
            PlanVersion,
            owner=request.user,
            pk=int(response.url.rstrip("/").rsplit("/", 1)[-1]),
        )
        new.snapshot["restored_from_version"] = old.number
        new.save(update_fields=["snapshot"])
    return response


@login_required
def estimates(request):
    tasks = (
        Task.objects.filter(owner=request.user, status=Task.Status.ACTIVE)
        .select_related("course")
        .prefetch_related("estimates")
    )
    return render(request, "planner/estimates.html", {"tasks": tasks})


@login_required
@require_POST
def estimate_suggest(request, pk):
    task = get_object_or_404(Task, owner=request.user, pk=pk)
    record, reasoning = estimate_task(task)
    messages.info(
        request,
        f"Javaslat: {record.ai_minutes or record.rule_minutes} perc ({record.ai_status}). "
        "A becslés csak jóváhagyással módosul.",
    )
    return redirect("estimates-page")


@login_required
@require_POST
def estimate_accept(request, pk):
    task = get_object_or_404(Task, owner=request.user, pk=pk)
    try:
        minutes = int(request.POST.get("accepted_estimate_minutes", ""))
        accept_estimate(task, minutes)
    except (ValueError, TypeError) as error:
        messages.error(request, str(error) or "Adj meg legalább 25 egész percet.")
    else:
        PlanVersion.objects.filter(
            owner=request.user,
            status__in=[PlanVersion.Status.ACTIVE, PlanVersion.Status.PREVIEW],
        ).update(stale=True)
        messages.success(request, "A becslést elmentettük.")
    return redirect("estimates-page")


@login_required
@require_POST
def session_status(request, pk):
    session = get_object_or_404(
        StudySession,
        pk=pk,
        plan__owner=request.user,
        plan__status=PlanVersion.Status.ACTIVE,
    )
    status_value = request.POST.get("status")
    if session.status != StudySession.Status.PLANNED:
        messages.error(request, "A már rögzített alkalom nem módosítható.")
    elif status_value not in {
        StudySession.Status.COMPLETED,
        StudySession.Status.PARTIAL,
        StudySession.Status.MISSED,
    }:
        messages.error(request, "Érvénytelen alkalomállapot.")
    else:
        actual = request.POST.get("actual_minutes")
        if status_value == StudySession.Status.PARTIAL and not actual:
            messages.error(request, "Részleges alkalomnál add meg a tényleges perceket.")
        else:
            try:
                actual_minutes = (
                    0
                    if status_value == StudySession.Status.MISSED
                    else (int(actual) if actual else None)
                )
            except ValueError:
                messages.error(request, "A tényleges idő egész perc legyen.")
                return redirect("dashboard")
            session.status = status_value
            session.actual_minutes = actual_minutes
            if session.actual_minutes is not None and not 0 <= session.actual_minutes <= 120:
                messages.error(request, "A tényleges idő 0 és 120 perc közötti legyen.")
            else:
                session.save(update_fields=["status", "actual_minutes"])
                mark_plans_stale(request.user)
                messages.success(
                    request,
                    "Az alkalom állapotát rögzítettük. "
                    "Késznek jelöléshez erősítsd meg a feladatnál.",
                )
    return redirect("dashboard")
