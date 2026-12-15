"""Run using manage.py test community.browser_checks after npm run build."""
import os
import sys
import subprocess
from pathlib import Path

from django.core.management import call_command
from django.http import FileResponse
from django.test import LiveServerTestCase, override_settings
from django.urls import re_path
from django.views.static import serve
from django.contrib.auth import get_user_model

from hub.urls import urlpatterns as api_urls

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "frontend" / "dist"


def index(request):
    return FileResponse((DIST / "index.html").open("rb"), content_type="text/html; charset=utf-8")


urlpatterns = [
    *api_urls,
    re_path(r"^assets/(?P<path>.+)$", serve, {"document_root": DIST / "assets"}),
    re_path(r"^.*$", index),
]


@override_settings(ROOT_URLCONF=__name__, STATIC_URL="/test-static/", MEDIA_URL="/test-media/")
class BrowserCheck(LiveServerTestCase):
    host = "127.0.0.1"

    def test_frontend(self):
        call_command("seed_readings")
        # A temporary staff credential exists only in Django's disposable test database.
        import secrets
        staff_password = secrets.token_urlsafe(24)
        get_user_model().objects.create_superuser("previewStaff", password=staff_password)
        subprocess.run(["node", "tests/browser.mjs"], cwd=ROOT / "frontend", check=True,
                       env={**os.environ, "HUB_TEST_ORIGIN": self.live_server_url,
                            "HUB_TEST_PYTHON": sys.executable, "HUB_TEST_STAFF_PASSWORD": staff_password})
