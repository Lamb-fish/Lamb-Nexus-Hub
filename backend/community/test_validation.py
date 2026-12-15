from django.db import connection
from django.test import TestCase
from rest_framework.test import APIClient
from .models import Article
from .common import User


class ValidationTests(TestCase):
    def test_search_literals_and_pagination(self):
        user = User.objects.create_user("writer")
        term = "O'Brien_50%"
        Article.objects.bulk_create(
            [
                Article(author=user, title=title, body="notes", visibility="public")
                for title in [term, "O'BrienX500", *[str(i) for i in range(14)]]
            ]
        )
        Article.objects.create(author=user, title=term, visibility="draft")
        queries = []

        def capture(execute, sql, params, many, context):
            if "community_article" in sql:
                queries.append((sql, params))
            return execute(sql, params, many, context)

        api = APIClient()
        with connection.execute_wrapper(capture):
            found = api.get("/api/articles/", {"q": term}).json()
        self.assertEqual([a["title"] for a in found["items"]], [term])
        self.assertTrue(queries)
        for sql, params in queries:
            self.assertNotIn("O'Brien", sql)
            self.assertTrue(any("O'Brien" in str(v) for v in params))
        pages = [api.get("/api/articles/", {"page": i}).json() for i in (1, 2)]
        self.assertEqual([len(p["items"]) for p in pages], [12, 4])
        self.assertEqual(len({row["id"] for p in pages for row in p["items"]}), 16)

    def test_private_csrf_and_cache(self):
        user = User.objects.create_user("note_owner")
        api = APIClient(enforce_csrf_checks=True)
        api.force_login(user)
        for path in ["/api/private/", "/api/security/", "/api/account/totp/", "/api/articles/"]:
            res = api.post(path, {}, format="json")
            self.assertEqual(res.status_code, 403)
            self.assertIn("CSRF", str(res.data))
            self.assertIn("no-store", res["Cache-Control"])
