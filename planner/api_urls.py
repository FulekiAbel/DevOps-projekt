from django.urls import include, path
from rest_framework.routers import DefaultRouter

from planner.api_views import (
    AvailabilityExceptionViewSet,
    CourseViewSet,
    LoginAPIView,
    LogoutAPIView,
    PasswordChangeAPIView,
    PlannerSettingsView,
    PlanVersionViewSet,
    RegistrationAPIView,
    StudySessionViewSet,
    TaskViewSet,
    WeeklyAvailabilityViewSet,
)

router = DefaultRouter()
router.register("courses", CourseViewSet, basename="course")
router.register("tasks", TaskViewSet, basename="task")
router.register("availability/weekly", WeeklyAvailabilityViewSet, basename="weekly-availability")
router.register(
    "availability/exceptions",
    AvailabilityExceptionViewSet,
    basename="availability-exception",
)
router.register("plans", PlanVersionViewSet, basename="plan")
router.register("sessions", StudySessionViewSet, basename="session")

urlpatterns = [
    path("auth/register/", RegistrationAPIView.as_view(), name="api-register"),
    path("auth/login/", LoginAPIView.as_view(), name="api-login"),
    path("auth/logout/", LogoutAPIView.as_view(), name="api-logout"),
    path("auth/password/", PasswordChangeAPIView.as_view(), name="api-password"),
    path("settings/", PlannerSettingsView.as_view(), name="planner-settings"),
    path("", include(router.urls)),
]
