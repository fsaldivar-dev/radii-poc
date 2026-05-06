"""ASGI entry point for radii."""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "radii.settings")

application = get_asgi_application()
