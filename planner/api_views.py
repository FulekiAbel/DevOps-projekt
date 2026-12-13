from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.http import HttpResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiResponse,
    OpenApiTypes,
    extend_schema,
    extend_schema_view,
)
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import MethodNotAllowed, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from planner.models import (
    AvailabilityException,
    Course,
    EstimateRecord,
    PlannerSettings,
    PlanVersion,
    StudySession,
    Task,
    WeeklyAvailabilityRule,
)
from planner.serializers import (
    AuthenticatedUserSerializer,
    AvailabilityExceptionSerializer,
    CourseSerializer,
    EstimateAcceptanceSerializer,
    EstimateAcceptedSerializer,
    EstimateSuggestionSerializer,
    LoginSerializer,
    MessageSerializer,
    PasswordChangeSerializer,
    PlannerSettingsSerializer,
    PlanVersionSerializer,
    RegistrationSerializer,
    StudySessionSerializer,
    TaskSerializer,
    WeeklyAvailabilitySerializer,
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


@method_decorator(csrf_protect, name="dispatch")
class RegistrationAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        request=RegistrationSerializer,
        responses={
            201: AuthenticatedUserSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
        examples=[
            OpenApiExample(
                "Példa regisztráció",
                value={
                    "email": "hallgato@example.invalid",
                    "password": "Example-only-not-a-real-password",
                },
                request_only=True,
            )
        ],
    )
    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        from planner.models import User

        email = serializer.validated_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            return Response(
                {"email": ["Ezzel az e-mail-címmel már létezik fiók."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    email=email, password=serializer.validated_data["password"]
                )
                PlannerSettings.objects.create(owner=user)
        except IntegrityError:
            return Response(
                {"email": ["Ezzel az e-mail-címmel már létezik fiók."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        login(request, user)
        return Response({"id": user.pk, "email": user.email}, status=status.HTTP_201_CREATED)


@method_decorator(csrf_protect, name="dispatch")
class LoginAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        request=LoginSerializer,
        responses={
            200: AuthenticatedUserSerializer,
            400: MessageSerializer,
            429: MessageSerializer,
        },
        examples=[
            OpenApiExample(
                "Példa belépés",
                value={
                    "email": "hallgato@example.invalid",
                    "password": "Example-only-not-a-real-password",
                },
                request_only=True,
            )
        ],
    )
    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        if login_is_throttled(email):
            return Response(
                {"detail": "Túl sok sikertelen próbálkozás. Próbáld újra később."},
                status=429,
            )
        user = authenticate(request, email=email, password=request.data.get("password", ""))
        if user is None:
            record_login_failure(email)
            return Response({"detail": "Az e-mail-cím vagy a jelszó nem megfelelő."}, status=400)
        clear_login_failures(email)
        login(request, user)
        return Response({"id": user.pk, "email": user.email})


class LogoutAPIView(APIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordChangeAPIView(APIView):
    @extend_schema(
        request=PasswordChangeSerializer,
        responses={
            200: MessageSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
    )
    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)
        return Response({"detail": "A jelszót módosítottuk."})


class OwnerModelViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = None
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @extend_schema(exclude=True)
    def destroy(self, request, *args, **kwargs):
        raise MethodNotAllowed("DELETE", detail="Az előzmények megőrzéséhez archiválást használj.")


@extend_schema_view(
    create=extend_schema(
        request=CourseSerializer,
        responses={
            201: CourseSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
        examples=[
            OpenApiExample(
                "Tantárgy létrehozása",
                value={"name": "Matematika"},
                request_only=True,
            )
        ],
    ),
    update=extend_schema(
        request=CourseSerializer,
        responses={
            200: CourseSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
    ),
    partial_update=extend_schema(
        request=CourseSerializer,
        responses={
            200: CourseSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
    ),
)
class CourseViewSet(OwnerModelViewSet):
    queryset = Course.objects.none()
    serializer_class = CourseSerializer

    def get_queryset(self):
        return Course.objects.filter(owner=self.request.user)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        course = self.get_object()
        course.archived = True
        course.save(update_fields=["archived"])
        mark_plans_stale(request.user)
        return Response(CourseSerializer(course).data)


@extend_schema_view(
    create=extend_schema(
        request=TaskSerializer,
        responses={
            201: TaskSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
        examples=[
            OpenApiExample(
                "Vizsgafeladat létrehozása",
                value={
                    "course": 1,
                    "title": "Első vizsga",
                    "kind": "exam",
                    "difficulty": "medium",
                    "quantity": 2,
                    "due_date": "2030-01-31",
                    "due_time": "09:00:00",
                    "accepted_estimate_minutes": 90,
                },
                request_only=True,
            )
        ],
    ),
    update=extend_schema(
        request=TaskSerializer,
        responses={
            200: TaskSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
    ),
    partial_update=extend_schema(
        request=TaskSerializer,
        responses={
            200: TaskSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
    ),
)
class TaskViewSet(OwnerModelViewSet):
    queryset = Task.objects.none()
    serializer_class = TaskSerializer

    def get_queryset(self):
        return Task.objects.filter(owner=self.request.user).select_related("course")

    def perform_create(self, serializer):
        task = serializer.save(owner=self.request.user)
        if "accepted_estimate_minutes" not in serializer.validated_data:
            task.accepted_estimate_minutes = rule_estimate(task)
            task.save(update_fields=["accepted_estimate_minutes", "updated_at"])
        record_rule_estimate(task)
        PlannerSettings.objects.get_or_create(owner=self.request.user)
        mark_plans_stale(self.request.user)

    def perform_update(self, serializer):
        old = self.get_object()
        relevant = {
            "course",
            "kind",
            "difficulty",
            "quantity",
            "due_date",
            "due_time",
            "status",
            "accepted_estimate_minutes",
        }
        changed = any(
            name in serializer.validated_data
            and getattr(old, f"{name}_id" if name == "course" else name)
            != getattr(serializer.validated_data[name], "pk", serializer.validated_data[name])
            for name in relevant
        )
        task = serializer.save()
        estimate_inputs_changed = bool(
            {"kind", "difficulty", "quantity"}.intersection(serializer.validated_data)
        )
        if estimate_inputs_changed and "accepted_estimate_minutes" not in serializer.validated_data:
            from planner.services.estimating import rule_estimate

            task.accepted_estimate_minutes = rule_estimate(task)
            task.save(update_fields=["accepted_estimate_minutes", "updated_at"])
            changed = True
        if estimate_inputs_changed:
            record_rule_estimate(task)
        elif "accepted_estimate_minutes" in serializer.validated_data:
            latest = task.estimates.first()
            if latest:
                latest.accepted_minutes = task.accepted_estimate_minutes
                latest.save(update_fields=["accepted_minutes"])
            else:
                record_rule_estimate(task)
        if changed:
            mark_plans_stale(self.request.user)
        return task

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        task = self.get_object()
        task.status = Task.Status.ARCHIVED
        task.save(update_fields=["status", "updated_at"])
        mark_plans_stale(request.user)
        return Response(TaskSerializer(task).data)

    @extend_schema(
        responses={
            200: EstimateSuggestionSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        }
    )
    @action(detail=True, methods=["post"])
    def estimate(self, request, pk=None):
        task = self.get_object()
        record, reasoning = estimate_task(task)
        if record.ai_status in {
            EstimateRecord.AIStatus.REJECTED,
            EstimateRecord.AIStatus.ERROR,
        }:
            reasoning = "Az AI-javaslatot elutasítottuk; a szabályalapú becslés maradt érvényben."
        return Response(
            {
                "rule_minutes": record.rule_minutes,
                "ai_status": record.ai_status,
                "ai_minutes": record.ai_minutes,
                "accepted_minutes": record.accepted_minutes,
                "reasoning": reasoning,
            }
        )

    @extend_schema(
        request=EstimateAcceptanceSerializer,
        responses={
            200: EstimateAcceptedSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
    )
    @action(detail=True, methods=["post"], url_path="accept-estimate")
    def accept_estimate(self, request, pk=None):
        task = self.get_object()
        serializer = EstimateAcceptanceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            minutes = accept_estimate(task, serializer.validated_data["minutes"])
        except ValueError as error:
            raise ValidationError({"minutes": str(error)}) from error
        PlanVersion.objects.filter(
            owner=request.user,
            status__in=[PlanVersion.Status.ACTIVE, PlanVersion.Status.PREVIEW],
        ).update(stale=True)
        return Response({"accepted_estimate_minutes": minutes})


@extend_schema_view(
    create=extend_schema(
        request=WeeklyAvailabilitySerializer,
        responses={
            201: WeeklyAvailabilitySerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
    ),
    update=extend_schema(
        request=WeeklyAvailabilitySerializer,
        responses={
            200: WeeklyAvailabilitySerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
    ),
    partial_update=extend_schema(
        request=WeeklyAvailabilitySerializer,
        responses={
            200: WeeklyAvailabilitySerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
    ),
)
class WeeklyAvailabilityViewSet(OwnerModelViewSet):
    queryset = WeeklyAvailabilityRule.objects.none()
    serializer_class = WeeklyAvailabilitySerializer
    http_method_names = ["get", "post", "put", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return WeeklyAvailabilityRule.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):
        super().perform_create(serializer)
        mark_plans_stale(self.request.user)

    def perform_update(self, serializer):
        super().perform_update(serializer)
        mark_plans_stale(self.request.user)

    def perform_destroy(self, instance):
        instance.delete()
        mark_plans_stale(self.request.user)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        self.perform_destroy(instance)
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema_view(
    create=extend_schema(
        request=AvailabilityExceptionSerializer,
        responses={
            201: AvailabilityExceptionSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
    ),
    update=extend_schema(
        request=AvailabilityExceptionSerializer,
        responses={
            200: AvailabilityExceptionSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
    ),
    partial_update=extend_schema(
        request=AvailabilityExceptionSerializer,
        responses={
            200: AvailabilityExceptionSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
    ),
)
class AvailabilityExceptionViewSet(WeeklyAvailabilityViewSet):
    queryset = AvailabilityException.objects.none()
    serializer_class = AvailabilityExceptionSerializer

    def get_queryset(self):
        return AvailabilityException.objects.filter(owner=self.request.user)


class PlannerSettingsView(APIView):
    def get_object(self):
        instance, _ = PlannerSettings.objects.get_or_create(owner=self.request.user)
        return instance

    @extend_schema(responses=PlannerSettingsSerializer)
    def get(self, request):
        return Response(PlannerSettingsSerializer(self.get_object()).data)

    @extend_schema(
        request=PlannerSettingsSerializer,
        responses={
            200: PlannerSettingsSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
        examples=[
            OpenApiExample(
                "Tervezési beállítások módosítása",
                value={
                    "weekly_target_minutes": 600,
                    "daily_max_minutes": 180,
                    "block_minutes": 50,
                },
                request_only=True,
            )
        ],
    )
    def put(self, request):
        return self._save(request)

    @extend_schema(
        request=PlannerSettingsSerializer,
        responses={
            200: PlannerSettingsSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
        examples=[
            OpenApiExample(
                "Tervezési beállítások módosítása",
                value={
                    "weekly_target_minutes": 600,
                    "daily_max_minutes": 180,
                    "block_minutes": 50,
                },
                request_only=True,
            )
        ],
    )
    def patch(self, request):
        return self._save(request, partial=True)

    def _save(self, request, partial=False):
        serializer = PlannerSettingsSerializer(
            self.get_object(), data=request.data, partial=partial
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        mark_plans_stale(request.user)
        return Response(serializer.data)


class PlanVersionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = PlanVersion.objects.none()
    serializer_class = PlanVersionSerializer

    def get_queryset(self):
        return PlanVersion.objects.filter(owner=self.request.user).prefetch_related("sessions")

    @extend_schema(
        request=None,
        responses={
            201: PlanVersionSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
    )
    @action(detail=False, methods=["post"])
    def preview(self, request):
        settings_obj, _ = PlannerSettings.objects.get_or_create(owner=request.user)
        tasks = list(
            Task.objects.filter(
                owner=request.user, status=Task.Status.ACTIVE, course__archived=False
            ).order_by("due_date", "pk")
        )
        result = build_plan(request.user, tasks, settings_obj)
        number = (
            PlanVersion.objects.filter(owner=request.user).aggregate(value=Max("number"))["value"]
            or 0
        ) + 1
        plan = PlanVersion.objects.create(
            owner=request.user,
            number=number,
            snapshot=result,
            deficit_minutes=result["deficit_minutes"],
            risk=result["risk"],
        )
        return Response(PlanVersionSerializer(plan).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        responses={
            200: PlanVersionSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        }
    )
    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        plan = approve_plan(request.user, pk)
        return Response(PlanVersionSerializer(plan).data)

    @extend_schema(
        responses={
            200: PlanVersionSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        }
    )
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        plan = self.get_object()
        if plan.status != PlanVersion.Status.PREVIEW:
            raise ValidationError("Csak előnézet utasítható el.")
        plan.status = PlanVersion.Status.REJECTED
        plan.save(update_fields=["status"])
        return Response(PlanVersionSerializer(plan).data)

    @extend_schema(
        responses={
            201: PlanVersionSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        }
    )
    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        old = self.get_object()
        if old.status not in {PlanVersion.Status.ACTIVE, PlanVersion.Status.SUPERSEDED}:
            raise ValidationError("Csak jóváhagyott tervverzió állítható vissza.")
        settings_obj, _ = PlannerSettings.objects.get_or_create(owner=request.user)
        tasks = list(
            Task.objects.filter(
                owner=request.user, status=Task.Status.ACTIVE, course__archived=False
            ).order_by("due_date", "pk")
        )
        result = build_plan(request.user, tasks, settings_obj)
        result["restored_from_version"] = old.number
        number = (
            PlanVersion.objects.filter(owner=request.user).aggregate(value=Max("number"))["value"]
            or 0
        ) + 1
        new = PlanVersion.objects.create(
            owner=request.user,
            number=number,
            snapshot=result,
            deficit_minutes=result["deficit_minutes"],
            risk=result["risk"],
        )
        return Response(PlanVersionSerializer(new).data, status=status.HTTP_201_CREATED)


class StudySessionViewSet(
    viewsets.GenericViewSet,
    viewsets.mixins.ListModelMixin,
    viewsets.mixins.RetrieveModelMixin,
    viewsets.mixins.UpdateModelMixin,
):
    queryset = StudySession.objects.none()
    serializer_class = StudySessionSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        return StudySession.objects.filter(
            plan__owner=self.request.user, plan__status="active"
        ).select_related("task", "plan")

    @extend_schema(
        responses={
            200: StudySessionSerializer,
            400: OpenApiResponse(OpenApiTypes.OBJECT, description="Validation error"),
        },
        examples=[
            OpenApiExample(
                "Elkészült alkalom rögzítése",
                value={"status": "completed", "actual_minutes": 50},
                request_only=True,
            )
        ],
    )
    def partial_update(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)

    def perform_update(self, serializer):
        session = self.get_object()
        if session.status != StudySession.Status.PLANNED:
            raise ValidationError("A már rögzített alkalom nem módosítható.")
        serializer.save()
        mark_plans_stale(self.request.user)


def metrics_view(request):
    from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

    return HttpResponse(generate_latest(), content_type=CONTENT_TYPE_LATEST)
