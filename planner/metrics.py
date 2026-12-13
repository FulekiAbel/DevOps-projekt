from prometheus_client import Counter, Histogram

HTTP_REQUESTS = Counter(
    "study_planner_http_requests_total",
    "HTTP requests by route template and response status",
    ["method", "route", "status"],
)
HTTP_LATENCY = Histogram(
    "study_planner_http_request_duration_seconds",
    "HTTP response time by route template",
    ["method", "route"],
)
PLAN_GENERATIONS = Histogram(
    "study_planner_plan_generation_seconds", "Rule-based planner generation time"
)
PLAN_RESULTS = Counter("study_planner_plan_generation_total", "Planner results", ["result"])
PLAN_FAILURES = Counter(
    "study_planner_plan_generation_failures_total", "Failed rule-based planner generations"
)
PLAN_CONSTRAINT_VIOLATIONS = Counter(
    "study_planner_plan_constraint_violations_total",
    "Planner outputs rejected for violating a hard scheduling constraint",
)
AI_REQUEST_DURATION = Histogram(
    "study_planner_ai_request_duration_seconds",
    "Time spent waiting for the optional AI estimator",
    buckets=(0.1, 0.25, 0.5, 1, 2, 5, 10),
)
AI_FALLBACKS = Counter("study_planner_ai_fallback_total", "Rule estimate fallbacks", ["reason"])
