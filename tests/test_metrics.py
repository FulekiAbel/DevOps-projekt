import logging
import re

import pytest
from django.http import HttpResponse
from django.test import RequestFactory
from django.urls import resolve
from prometheus_client import generate_latest

from planner.logging import SafeJsonFormatter
from planner.middleware import RequestMetricsMiddleware


@pytest.mark.unit
def test_request_metrics_use_route_templates_not_path_ids():
    request = RequestFactory().get("/api/tasks/123456/")
    request.resolver_match = resolve(request.path_info)
    middleware = RequestMetricsMiddleware(lambda request: HttpResponse(status=200))

    response = middleware(request)
    metrics = generate_latest().decode()

    assert response["X-Request-ID"]
    assert 'route="api/tasks/<pk>/"' in metrics
    assert not re.search(r'route="[^"]*123456', metrics)


@pytest.mark.unit
def test_safe_log_formatter_never_serializes_untrusted_message_text():
    record = logging.LogRecord(
        "django.request",
        logging.ERROR,
        __file__,
        1,
        "password=%s task=%s email=%s",
        ("Fictional-Password", "Fictional task", "learner@example.invalid"),
        None,
    )

    formatted = SafeJsonFormatter().format(record)

    assert "Fictional-Password" not in formatted
    assert "Fictional task" not in formatted
    assert "learner@example.invalid" not in formatted
