import json
import urllib.error
import urllib.request

from django.conf import settings


class HttpEstimator:
    def estimate(self, payload):
        body = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if settings.AI_ESTIMATOR_API_KEY:
            headers["Authorization"] = f"Bearer {settings.AI_ESTIMATOR_API_KEY}"
        request = urllib.request.Request(settings.AI_ESTIMATOR_URL, data=body, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                result = json.loads(response.read())
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            raise RuntimeError("AI-becslés nem érhető el.") from error
        if not isinstance(result, dict) or set(("minutes", "reasoning")) - result.keys():
            raise ValueError("Az AI-válasz formátuma érvénytelen.")
        return result


class MockEstimator:
    def __init__(self, minutes, reasoning="Tesztbecslés"):
        self.minutes = minutes
        self.reasoning = reasoning
        self.payload = None

    def estimate(self, payload):
        self.payload = payload
        return {"minutes": self.minutes, "reasoning": self.reasoning}


def get_estimator():
    if settings.AI_ESTIMATOR_ENABLED and settings.AI_ESTIMATOR_URL:
        return HttpEstimator()
    return None
