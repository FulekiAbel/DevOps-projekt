import re
import time
import uuid

from planner.logging import request_id
from planner.metrics import HTTP_LATENCY, HTTP_REQUESTS


class RequestMetricsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started = time.monotonic()
        current_request_id = uuid.uuid4().hex
        token = request_id.set(current_request_id)
        try:
            response = self.get_response(request)
        finally:
            request_id.reset(token)
        route = getattr(getattr(request, "resolver_match", None), "route", None) or "unmatched"
        route = re.sub(r"\(\?P<([A-Za-z_]\w*)>[^)]*\)", r"<\1>", route).rstrip("$")
        HTTP_REQUESTS.labels(request.method, route, str(response.status_code)).inc()
        HTTP_LATENCY.labels(request.method, route).observe(time.monotonic() - started)
        response["X-Request-ID"] = current_request_id
        return response
