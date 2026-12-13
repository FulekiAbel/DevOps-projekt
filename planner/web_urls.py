from django.urls import path

from planner import web_views

urlpatterns = [
    path("", web_views.dashboard, name="dashboard"),
    path("register/", web_views.register_view, name="register"),
    path("login/", web_views.login_view, name="login"),
    path("logout/", web_views.logout_view, name="logout"),
    path("password/", web_views.password_change, name="password-change"),
    path("courses/new/", web_views.course_create, name="course-create"),
    path("courses/<int:pk>/archive/", web_views.course_archive, name="course-archive"),
    path("tasks/new/", web_views.task_create, name="task-create"),
    path("tasks/<int:pk>/complete/", web_views.task_complete, name="task-complete"),
    path("settings/", web_views.planner_settings, name="planner-settings-page"),
    path("estimates/", web_views.estimates, name="estimates-page"),
    path(
        "estimates/<int:pk>/suggest/",
        web_views.estimate_suggest,
        name="estimate-suggest",
    ),
    path("estimates/<int:pk>/accept/", web_views.estimate_accept, name="estimate-accept"),
    path("availability/", web_views.availability, name="availability-page"),
    path("plans/preview/", web_views.plan_preview, name="plan-preview"),
    path("plans/<int:pk>/", web_views.plan_detail, name="plan-detail"),
    path("plans/<int:pk>/approve/", web_views.plan_approve, name="plan-approve"),
    path("plans/<int:pk>/reject/", web_views.plan_reject, name="plan-reject"),
    path("plans/<int:pk>/restore/", web_views.plan_restore, name="plan-restore"),
    path("sessions/<int:pk>/status/", web_views.session_status, name="session-status"),
]
