from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from planner.models import (
    AvailabilityException,
    Course,
    EstimateRecord,
    PlannerSettings,
    PlanVersion,
    StudySession,
    Task,
    User,
    WeeklyAvailabilityRule,
)


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ["email"]
    list_display = ["email", "is_staff", "is_active"]
    search_fields = ["email"]
    fieldsets = [
        (None, {"fields": ["email", "password"]}),
        (
            "Jogosultság",
            {
                "fields": [
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ]
            },
        ),
        ("Időbélyegek", {"fields": ["last_login", "date_joined"]}),
    ]
    add_fieldsets = [
        (
            None,
            {"classes": ["wide"], "fields": ["email", "password1", "password2"]},
        ),
    ]


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PlanVersion)
class PlanVersionAdmin(ReadOnlyAdmin):
    list_display = ["owner", "number", "status", "stale", "created_at"]
    readonly_fields = [
        "owner",
        "number",
        "status",
        "stale",
        "snapshot",
        "deficit_minutes",
        "risk",
        "created_at",
        "approved_at",
    ]


@admin.register(StudySession)
class StudySessionAdmin(ReadOnlyAdmin):
    list_display = ["plan", "task", "starts_at", "planned_minutes", "status"]
    readonly_fields = ["plan", "task", "starts_at", "ends_at", "planned_minutes", "created_at"]


admin.site.register(
    [
        Course,
        Task,
        WeeklyAvailabilityRule,
        AvailabilityException,
        PlannerSettings,
        EstimateRecord,
    ],
    ReadOnlyAdmin,
)
