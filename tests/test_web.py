from datetime import date, datetime, time, timedelta

import pytest
from django.utils import timezone

from planner.models import Course, PlanVersion, StudySession, Task, User


@pytest.mark.django_db
@pytest.mark.integration
def test_registration_course_and_task_are_available_via_hungarian_ui(client):
    register = client.post(
        "/register/",
        {
            "email": "web-learner@example.invalid",
            "password": "Fictional-Study-Password-2030!",
        },
    )

    assert register.status_code == 302
    course = client.post("/courses/new/", {"name": "Magyar irodalom"})
    assert course.status_code == 302
    owner = User.objects.get(email="web-learner@example.invalid")
    course_id = Course.objects.get(owner=owner, name="Magyar irodalom").pk
    task = client.post(
        "/tasks/new/",
        {
            "course": course_id,
            "title": "Olvasási feladat",
            "kind": "reading",
            "difficulty": "easy",
            "quantity": 20,
            "due_date": (date.today() + timedelta(days=7)).isoformat(),
            "accepted_estimate_minutes": "",
        },
    )
    assert task.status_code == 302, task.context["form"].errors
    assert "Olvasási feladat" in client.get("/").content.decode()


@pytest.mark.django_db
@pytest.mark.integration
def test_dashboard_marks_a_past_due_time_today_as_overdue(client, monkeypatch, user, course):
    today = timezone.localdate()
    fixed_now = timezone.make_aware(
        datetime.combine(today, time(12)),
        timezone.get_current_timezone(),
    )
    monkeypatch.setattr("django.utils.timezone.now", lambda: fixed_now)
    task = Task.objects.create(
        owner=user,
        course=course,
        title="Déli határidő",
        kind=Task.Kind.EXAM,
        difficulty=Task.Difficulty.MEDIUM,
        quantity=1,
        due_date=today,
        due_time=time(11),
        accepted_estimate_minutes=45,
    )
    client.force_login(user)

    response = client.get("/")

    assert response.status_code == 200
    assert response.context["overdue_tasks"].filter(pk=task.pk).exists()


@pytest.mark.django_db
@pytest.mark.integration
def test_dashboard_renders_selected_week_as_budapest_calendar(
    client, user, course, task, availability
):
    today = timezone.localdate()
    days_until_monday = 7 - today.weekday()
    monday = today + timedelta(days=days_until_monday)
    starts_at = timezone.make_aware(datetime.combine(monday, time(10)))
    plan = PlanVersion.objects.create(
        owner=user,
        number=1,
        status=PlanVersion.Status.ACTIVE,
        snapshot={"sessions": []},
    )
    StudySession.objects.create(
        plan=plan,
        task=task,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(minutes=50),
        planned_minutes=50,
    )
    client.force_login(user)

    response = client.get("/", {"week": monday.isoformat()})

    assert response.status_code == 200
    assert len(response.context["calendar"]["calendar_days"]) == 7
    assert "Hétfő" in response.content.decode()
    assert "Tesztfeladat" in response.content.decode()
    assert "10:00–10:50" in response.content.decode()
    assert "top:240px;height:50px" in response.content.decode()
