import pytest

from planner.models import Course, PlannerSettings, Task, User, WeeklyAvailabilityRule


@pytest.fixture
def user(db):
    user = User.objects.create_user(
        email="learner@example.invalid", password="Fictional-Test-Password-2030!"
    )
    PlannerSettings.objects.create(owner=user)
    return user


@pytest.fixture
def course(user):
    return Course.objects.create(owner=user, name="Teszt tantárgy")


@pytest.fixture
def task(user, course):
    from datetime import date

    return Task.objects.create(
        owner=user,
        course=course,
        title="Tesztfeladat",
        kind=Task.Kind.EXAM,
        difficulty=Task.Difficulty.MEDIUM,
        quantity=1,
        due_date=date(2030, 1, 7),
        accepted_estimate_minutes=120,
    )


@pytest.fixture
def availability(user):
    return WeeklyAvailabilityRule.objects.create(
        owner=user,
        weekday=0,
        start_time="09:00",
        end_time="12:00",
    )
