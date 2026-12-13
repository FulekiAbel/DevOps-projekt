from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.test import Client
from drf_spectacular.views import SpectacularAPIView


class Command(BaseCommand):
    help = "Generate and cache the OpenAPI schema before serving requests."

    def handle(self, *args, **options):
        host = next((value for value in settings.ALLOWED_HOSTS if value != "*"), "localhost")
        accepts = [None, "*/*"] + [
            renderer.media_type for renderer in SpectacularAPIView.renderer_classes
        ]
        client = Client(HTTP_HOST=host)
        for accept in accepts:
            headers = {"HTTP_ACCEPT": accept} if accept else {}
            response = client.get("/api/schema/", **headers)
            if response.status_code != 200:
                raise CommandError(f"OpenAPI cache warmup failed with HTTP {response.status_code}.")
        self.stdout.write(
            self.style.SUCCESS(f"OpenAPI schema cache warmed for {len(accepts)} Accept variants.")
        )
