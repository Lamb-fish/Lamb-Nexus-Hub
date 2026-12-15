"""Explicit opt-in, loopback-only measurements against Django's disposable database."""

import csv
import json
import os
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from pathlib import Path
from threading import Barrier
from time import perf_counter_ns
from urllib.parse import urlsplit

from django.conf import settings
from django.db import connection
from django.test import Client, LiveServerTestCase
from django.utils import timezone
from .common import User, profile
from .models import Article
from .content import write

OUT = Path(__file__).resolve().parents[2] / "docs/validation"
RECHECK = os.getenv("HUB_RECHECK") == "1"
if RECHECK:
    OUT /= "recheck"
OUT.mkdir(exist_ok=True, parents=True)


class HTTPMeasurements(LiveServerTestCase):
    host = "127.0.0.1"

    def test_matrix(self):
        self.assertTrue(connection.settings_dict["NAME"].startswith("test_"))
        stage = os.environ.get("HUB_BENCH_STAGE", "after")
        self.assertIn(stage, ["run1", "run2", "run3"] if RECHECK else ["before", "after"])
        users = [User.objects.create_user(f"bench{i}") for i in range(8)]
        cookies = []
        for user in users:
            profile(user)
            client = Client()
            client.force_login(user)
            cookies.append(client.cookies[settings.SESSION_COOKIE_NAME].OutputString().split(";")[0])
        payload = dict(
            visibility="public", title="Benchmark 0", body="x" * 2048, category="Bench", tags=["test"]
        )
        first = Article(author=users[0])
        write(first, payload)
        routes = {
            "latest": "/api/articles/",
            "search": "/api/articles/?q=Benchmark",
            "detail": f"/api/articles/{first.pk}/",
        }
        port = urlsplit(self.live_server_url).port
        with (OUT / f"http-{stage}.csv").open("w", newline="", encoding="utf8") as output:
            writer = csv.writer(output)
            writer.writerow(
                [
                    "articles",
                    "clients",
                    "endpoint",
                    "client",
                    "sample",
                    "status",
                    "bytes",
                    "elapsed_ns",
                    "group_ns",
                ]
            )
            for size in [100, 1000, 5000]:
                # List fixtures carry no signature. Only the genuinely published detail is requested.
                Article.objects.bulk_create(
                    [
                        Article(
                            author=users[i % 8],
                            published_at=timezone.now(),
                            **{**payload, "title": f"Benchmark {i}"},
                        )
                        for i in range(Article.objects.count(), size)
                    ],
                    batch_size=250,
                )
                self.assertEqual(Article.objects.count(), size)
                for concurrency in [1, 4, 8]:
                    for endpoint, path in routes.items():
                        gate = Barrier(concurrency, timeout=30)

                        def worker(index):
                            conn = HTTPConnection(self.host, port, timeout=20)
                            results = []
                            try:
                                for n in range(-1, 48 // concurrency):
                                    if n == 0:
                                        gate.wait()
                                    start = perf_counter_ns()
                                    conn.request("GET", path, headers={"Cookie": cookies[index]})
                                    response = conn.getresponse()
                                    body = response.read()
                                    stop = perf_counter_ns()
                                    if n < 0:
                                        data = json.loads(body)
                                        if endpoint == "detail":
                                            self.assertTrue(data["verified"])
                                        else:
                                            self.assertEqual(data["count"], size)
                                    else:
                                        results.append(
                                            (index, n, response.status, len(body), start, stop)
                                        )
                            finally:
                                conn.close()
                            return results

                        with ThreadPoolExecutor(concurrency) as pool:
                            rows = [r for group in pool.map(worker, range(concurrency)) for r in group]
                        duration = max(r[-1] for r in rows) - min(r[-2] for r in rows)
                        for i, n, status, length, start, stop in rows:
                            writer.writerow(
                                [
                                    size,
                                    concurrency,
                                    endpoint,
                                    i,
                                    n,
                                    status,
                                    length,
                                    stop - start,
                                    duration,
                                ]
                            )
                        output.flush()
                        self.assertEqual({r[2] for r in rows}, {200})
                print(size, "articles completed", flush=True)
