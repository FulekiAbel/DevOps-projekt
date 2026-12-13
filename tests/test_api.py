import time
from datetime import datetime, timedelta
from datetime import time as datetime_time

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from planner.models import PlanVersion, StudySession, Task, User


@pytest.mark.django_db
@pytest.mark.integration
def test_owner_scope_rejects_access_to_another_students_records(user, course):
    other = User.objects.create_user(
        email="other@example.invalid", password="Fictional-Test-Password-2030!"
    )
    foreign_course = course
    client = APIClient()
    client.force_authenticate(user=other)

    assert client.get(f"/api/courses/{foreign_course.pk}/").status_code == 404
    foreign_task = Task.objects.create(
        owner=user,
        course=foreign_course,
        title="Saját feladat",
        kind="exam",
        difficulty="medium",
        quantity=1,
        due_date=timezone.localdate() + timedelta(days=1),
        accepted_estimate_minutes=45,
    )
    assert client.get(f"/api/tasks/{foreign_task.pk}/").status_code == 404
    response = client.post(
        "/api/tasks/",
        {
            "course": foreign_course.pk,
            "title": "Idegen feladat",
            "kind": "exam",
            "difficulty": "medium",
            "quantity": 1,
            "due_date": "2030-01-07",
        },
    )
    assert response.status_code == 400
    assert not Task.objects.filter(owner=other).exists()


@pytest.mark.django_db
@pytest.mark.integration
def test_preview_does_not_activate_until_approved(user, course, availability):
    tomorrow = timezone.localdate() + timedelta(days=1)
    availability.weekday = tomorrow.weekday()
    availability.save(update_fields=["weekday"])
    task = Task.objects.create(
        owner=user,
        course=course,
        title="Jóváhagyandó",
        kind="exam",
        difficulty="medium",
        quantity=1,
        due_date=tomorrow + timedelta(days=1),
        accepted_estimate_minutes=45,
    )
    client = APIClient()
    client.force_authenticate(user=user)

    preview_response = client.post("/api/plans/preview/", {}, format="json")

    assert preview_response.status_code == 201
    preview = PlanVersion.objects.get(pk=preview_response.data["id"])
    assert preview.status == PlanVersion.Status.PREVIEW
    assert not PlanVersion.objects.filter(owner=user, status=PlanVersion.Status.ACTIVE).exists()
    approved = client.post(f"/api/plans/{preview.pk}/approve/", {}, format="json")
    assert approved.status_code == 200
    assert PlanVersion.objects.filter(owner=user, status=PlanVersion.Status.ACTIVE).count() == 1
    assert StudySession.objects.filter(plan=preview, task=task).exists()
    assert (
        client.patch(
            f"/api/plans/{preview.pk}/",
            {"snapshot": {"sessions": []}},
            format="json",
        ).status_code
        == 405
    )


@pytest.mark.django_db
@pytest.mark.integration
def test_completed_session_does_not_complete_task_automatically(user, task, availability):
    plan = PlanVersion.objects.create(
        owner=user, number=1, status=PlanVersion.Status.ACTIVE, snapshot={"sessions": []}
    )
    session = StudySession.objects.create(
        plan=plan,
        task=task,
        starts_at="2030-01-07T09:00:00+01:00",
        ends_at="2030-01-07T09:50:00+01:00",
        planned_minutes=50,
    )
    client = APIClient()
    client.force_authenticate(user=user)

    response = client.patch(
        f"/api/sessions/{session.pk}/",
        {"status": "completed"},
        format="json",
    )

    assert response.status_code == 200
    task.refresh_from_db()
    assert task.status == Task.Status.ACTIVE


@pytest.mark.django_db
@pytest.mark.integration
def test_relevant_task_change_invalidates_preview(user, course):
    today = timezone.localdate()
    task = Task.objects.create(
        owner=user,
        course=course,
        title="Elavuló",
        kind="exam",
        difficulty="medium",
        quantity=1,
        due_date=today + timedelta(days=7),
        accepted_estimate_minutes=45,
    )
    client = APIClient()
    client.force_authenticate(user=user)
    preview = client.post("/api/plans/preview/", {}, format="json").data

    changed = client.patch(
        f"/api/tasks/{task.pk}/",
        {"due_date": (today + timedelta(days=8)).isoformat()},
        format="json",
    )

    assert changed.status_code == 200
    plan = PlanVersion.objects.get(pk=preview["id"])
    assert plan.stale
    assert client.post(f"/api/plans/{plan.pk}/approve/", {}, format="json").status_code == 400


@pytest.mark.django_db
@pytest.mark.integration
def test_title_only_task_change_does_not_invalidate_preview(user, task):
    client = APIClient()
    client.force_authenticate(user=user)
    preview = client.post("/api/plans/preview/", {}, format="json").data

    changed = client.patch(
        f"/api/tasks/{task.pk}/",
        {"title": "Átnevezett feladat"},
        format="json",
    )

    assert changed.status_code == 200
    plan = PlanVersion.objects.get(pk=preview["id"])
    assert not plan.stale


@pytest.mark.django_db
@pytest.mark.integration
def test_approval_revalidates_schedule_even_without_stale_flag(user, course, availability):
    tomorrow = timezone.localdate() + timedelta(days=1)
    availability.weekday = tomorrow.weekday()
    availability.save(update_fields=["weekday"])
    Task.objects.create(
        owner=user,
        course=course,
        title="Újraellenőrzendő",
        kind="exam",
        difficulty="medium",
        quantity=1,
        due_date=tomorrow + timedelta(days=1),
        accepted_estimate_minutes=45,
    )
    client = APIClient()
    client.force_authenticate(user=user)
    preview = client.post("/api/plans/preview/", {}, format="json").data
    plan = PlanVersion.objects.get(pk=preview["id"])
    assert preview["snapshot"]["sessions"]

    availability.delete()

    response = client.post(f"/api/plans/{plan.pk}/approve/", {}, format="json")

    assert response.status_code == 400
    plan.refresh_from_db()
    assert plan.status == PlanVersion.Status.PREVIEW
    assert not StudySession.objects.filter(plan=plan).exists()


@pytest.mark.django_db
@pytest.mark.integration
def test_overdue_active_task_is_flagged_and_scheduled_without_changing_deadline(
    user, course, availability
):
    tomorrow = timezone.localdate() + timedelta(days=1)
    availability.weekday = tomorrow.weekday()
    availability.save(update_fields=["weekday"])
    task = Task.objects.create(
        owner=user,
        course=course,
        title="Lejárt, de folytatható",
        kind="exam",
        difficulty="medium",
        quantity=1,
        due_date=timezone.localdate() - timedelta(days=1),
        accepted_estimate_minutes=45,
    )
    client = APIClient()
    client.force_authenticate(user=user)

    response = client.get(f"/api/tasks/{task.pk}/")

    assert response.status_code == 200
    assert response.data["is_overdue"] is True
    assert response.data["status"] == Task.Status.ACTIVE
    preview_response = client.post("/api/plans/preview/", {}, format="json")
    assert preview_response.status_code == 201
    assert preview_response.data["snapshot"]["sessions"]
    assert preview_response.data["risk"] == "high"
    task.refresh_from_db()
    assert task.due_date == timezone.localdate() - timedelta(days=1)


@pytest.mark.django_db
@pytest.mark.integration
def test_overdue_task_can_be_edited_without_changing_its_deadline(user, course):
    task = Task.objects.create(
        owner=user,
        course=course,
        title="Lejárt",
        kind="exam",
        difficulty="medium",
        quantity=1,
        due_date=timezone.localdate() - timedelta(days=1),
        accepted_estimate_minutes=45,
    )
    client = APIClient()
    client.force_authenticate(user=user)

    response = client.patch(
        f"/api/tasks/{task.pk}/", {"title": "Lejárt, frissített cím"}, format="json"
    )

    assert response.status_code == 200
    task.refresh_from_db()
    assert task.due_date == timezone.localdate() - timedelta(days=1)


@pytest.mark.django_db
@pytest.mark.integration
def test_task_rejects_a_deadline_time_already_passed_today(monkeypatch, user, course):
    today = timezone.localdate()
    fixed_now = timezone.make_aware(
        datetime.combine(today, datetime_time(12)),
        timezone.get_current_timezone(),
    )
    monkeypatch.setattr("django.utils.timezone.now", lambda: fixed_now)
    client = APIClient()
    client.force_authenticate(user=user)

    response = client.post(
        "/api/tasks/",
        {
            "course": course.pk,
            "title": "Lejárt pontos idő",
            "kind": "exam",
            "difficulty": "medium",
            "quantity": 1,
            "due_date": today.isoformat(),
            "due_time": "11:00",
        },
        format="json",
    )

    assert response.status_code == 400
    assert "due_date" in response.data


@pytest.mark.django_db
@pytest.mark.integration
def test_restore_requires_approved_source_and_records_version(user, task):
    task.due_date = timezone.localdate() + timedelta(days=2)
    task.save(update_fields=["due_date"])
    source = PlanVersion.objects.create(owner=user, number=1, snapshot={"sessions": []})
    client = APIClient()
    client.force_authenticate(user=user)

    rejected = client.post(f"/api/plans/{source.pk}/restore/", {}, format="json")

    assert rejected.status_code == 400
    source.status = PlanVersion.Status.ACTIVE
    source.save(update_fields=["status"])

    restored = client.post(f"/api/plans/{source.pk}/restore/", {}, format="json")

    assert restored.status_code == 201
    assert restored.data["status"] == PlanVersion.Status.PREVIEW
    assert restored.data["snapshot"]["restored_from_version"] == source.number


@pytest.mark.django_db
@pytest.mark.integration
def test_session_progress_validates_partial_and_missed_is_zero(user, task, availability):
    client = APIClient()
    client.force_authenticate(user=user)
    plan = PlanVersion.objects.create(
        owner=user,
        number=1,
        status=PlanVersion.Status.ACTIVE,
        snapshot={
            "sessions": [
                {
                    "task_id": task.pk,
                    "starts_at": "2030-01-07T09:00:00+01:00",
                    "ends_at": "2030-01-07T09:50:00+01:00",
                    "planned_minutes": 50,
                }
            ]
        },
    )
    session = StudySession.objects.create(
        plan=plan,
        task=task,
        starts_at="2030-01-07T09:00:00+01:00",
        ends_at="2030-01-07T09:50:00+01:00",
        planned_minutes=50,
    )

    invalid = client.patch(f"/api/sessions/{session.pk}/", {"status": "partial"}, format="json")
    assert invalid.status_code == 400
    missed = client.patch(
        f"/api/sessions/{session.pk}/",
        {"status": "missed", "actual_minutes": 50},
        format="json",
    )
    assert missed.status_code == 200
    session.refresh_from_db()
    assert session.actual_minutes == 0
    assert session.status == StudySession.Status.MISSED
    task.refresh_from_db()
    assert task.status == Task.Status.ACTIVE


@pytest.mark.django_db
@pytest.mark.integration
def test_registration_requires_csrf_token():
    from django.test import Client

    client = Client(enforce_csrf_checks=True)
    response = client.post(
        "/api/auth/register/",
        {
            "email": "csrf@example.invalid",
            "password": "Fictional-Test-Password-2030!",
        },
    )

    assert response.status_code == 403


@pytest.mark.django_db
@pytest.mark.integration
def test_login_requires_csrf_token():
    from django.test import Client

    client = Client(enforce_csrf_checks=True)
    response = client.post(
        "/api/auth/login/",
        {
            "email": "csrf@example.invalid",
            "password": "Fictional-Test-Password-2030!",
        },
    )

    assert response.status_code == 403


@pytest.mark.django_db
@pytest.mark.integration
def test_login_rate_limit_expires_and_is_configurable(user):
    from django.test import override_settings

    from planner.services.authentication import _failure_key

    cache.clear()
    client = APIClient()
    with override_settings(LOGIN_FAILURE_LIMIT=2, LOGIN_FAILURE_WINDOW_SECONDS=60):
        for _ in range(2):
            response = client.post(
                "/api/auth/login/",
                {"email": user.email, "password": "Incorrect-Fictional-Password!"},
                format="json",
            )
            assert response.status_code == 400
        assert (
            client.post(
                "/api/auth/login/",
                {"email": user.email, "password": "Fictional-Test-Password-2030!"},
                format="json",
            ).status_code
            == 429
        )
        cache.set(_failure_key(user.email), 2, timeout=0.01)
        time.sleep(0.02)
        success = client.post(
            "/api/auth/login/",
            {"email": user.email, "password": "Fictional-Test-Password-2030!"},
            format="json",
        )
    cache.clear()

    assert success.status_code == 200
