"""Local test-only timers around real signed and encrypted persistence."""

import csv
import secrets
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

from django.db import connection
from django.test import TransactionTestCase
from rest_framework.test import APIClient

from . import content, vault


class WriteMeasurements(TransactionTestCase):
    def test_save_timings(self):
        self.assertTrue(connection.settings_dict["NAME"].startswith("test_"))
        api = APIClient(enforce_csrf_checks=True)
        csrf = api.get("/api/session/").json()["csrf"]
        login = api.post(
            "/api/auth/register/",
            {"username": "bench_writer", "password": secrets.token_urlsafe(24)},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(login.status_code, 200)
        api.credentials(HTTP_X_CSRFTOKEN=login.json()["csrf"])
        out = Path(__file__).resolve().parents[2] / "docs/validation/recheck"
        out.mkdir(exist_ok=True, parents=True)
        stages = []

        def timed(original):
            def call(*args, **kwargs):
                start = perf_counter_ns()
                result = original(*args, **kwargs)
                stages.append(perf_counter_ns() - start)
                return result

            return call

        with (
            (out / "writes.csv").open("w", newline="", encoding="utf8") as output,
            patch.object(content, "sign", timed(content.sign)),
            patch.object(vault, "encrypt_version", timed(vault.encrypt_version)),
        ):
            writer = csv.writer(output)
            writer.writerow(
                ["operation", "bytes", "round", "status", "request_ns", "component_ns", "share_pct"]
            )
            for size in (1024, 16384, 65536):
                # Use a varied, fixed-length ASCII input for both paths.
                body = secrets.token_hex(size // 2)
                public = {
                    "title": "Bench",
                    "body": body,
                    "category": "Local",
                    "tags": [],
                    "visibility": "public",
                }
                private = {"title": "Bench", "body": body, "summary": "Local", "base_version": 0}
                paths = [("sign", "articles", public), ("envelope", "private", private)]
                for n in range(-2, 30):
                    for operation, route, payload in paths if n % 2 else paths[::-1]:
                        stages.clear()
                        start = perf_counter_ns()
                        res = api.post(f"/api/{route}/", payload, format="json")
                        elapsed = perf_counter_ns() - start
                        self.assertEqual(res.status_code, 201)
                        self.assertEqual(len(stages), 1)
                        self.assertLess(stages[0], elapsed)
                        if n >= 0:
                            writer.writerow(
                                [
                                    operation,
                                    size,
                                    n,
                                    res.status_code,
                                    elapsed,
                                    stages[0],
                                    100 * stages[0] / elapsed,
                                ]
                            )
                        if n in (-1, 29):
                            read = api.get(f"/api/{route}/{res.json()['id']}/").json()
                            self.assertEqual(read["body"], body)
                            if route == "articles":
                                self.assertTrue(read["verified"])
