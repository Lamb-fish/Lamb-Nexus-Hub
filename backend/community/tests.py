import time
from unittest.mock import patch

import pyotp
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .crypto import seal, unseal
from .models import Article, Audit

User = get_user_model()


class CommunityTests(TestCase):
    def setUp(self):
        self.api = APIClient()
        self.author = User.objects.create_user("readerA", password="test-Reading-Notebook!245")
        self.other = User.objects.create_user("readerB")
        self.api.force_login(self.author)
        self.post = {"title": "A test note", "category": "数学", "tags": ["代数"],
                     "body": "private notebook content", "visibility": "draft"}

    def create(self, visibility="draft"):
        res = self.api.post("/api/articles/", {**self.post, "visibility": visibility}, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        return f"/api/articles/{res.data['id']}/"

    def test_ordinary_draft_and_reserved_private_visibility(self):
        path = self.create()
        article = Article.objects.get()
        self.assertEqual(article.body, self.post["body"])
        self.assertFalse(article.ciphertext)
        self.assertEqual(self.api.get(path).data["body"], self.post["body"])
        self.api.force_login(self.other)
        self.assertEqual(self.api.get(path).status_code, 404)
        self.assertEqual(self.api.get(path + "comments/").status_code, 404)
        self.assertEqual(self.api.get("/api/articles/?q=notebook").data["count"], 0)
        self.api.force_login(self.author)
        private = {**self.post, "visibility": "private"}
        self.assertEqual(self.api.post("/api/articles/", private, format="json").status_code, 400)
        encrypted = seal(article.body, f"article:{article.pk}:{article.author_id}")
        Article.objects.filter(pk=article.pk).update(body="", ciphertext=encrypted)
        self.assertEqual(self.api.get(path).data["body"], self.post["body"])
        self.assertEqual(self.api.put(path, {**self.post, "body":"new draft"}, format="json").status_code, 200)
        self.assertEqual(self.api.get(path+"versions/1/").json()["body"], self.post["body"])
        Article.objects.filter(pk=article.pk).update(visibility="private", body="", ciphertext=encrypted)
        for suffix in ["", "versions/", "comments/"]:
            self.assertEqual(self.api.get(path+suffix).status_code, 404)
        self.assertEqual(self.api.delete(path).status_code, 404)
        self.assertEqual(bytes(Article.objects.get().ciphertext), encrypted)

    def test_signature_and_publish_transitions(self):
        path = self.create()
        self.assertTrue(self.api.get(path).data["verified"])
        self.api.put(path, {**self.post, "visibility": "public"}, format="json")
        a = Article.objects.get()
        self.assertEqual(bytes(a.ciphertext), b"")
        self.assertTrue(self.api.get(path).data["verified"])
        Article.objects.filter(pk=a.pk).update(title="Changed outside publication")
        self.assertFalse(self.api.get(path).data["verified"])

    def test_interactions_and_ownership(self):
        path = self.create("public")
        self.api.force_login(self.other)
        self.assertEqual(self.api.delete(path).status_code, 404)
        self.assertEqual(self.api.put(path, self.post, format="json").status_code, 404)
        for _ in range(2):
            self.assertEqual(self.api.put(path + "like/").data["count"], 1)
            self.api.put(path + "bookmark/")
            self.api.put("/api/blogs/readerA/")
        self.assertEqual(self.api.get("/api/articles/?scope=saved").data["count"], 1)
        self.assertEqual(self.api.get("/api/articles/?scope=following").data["count"], 1)
        cid = self.api.post(path + "comments/", {"text": "thanks"}, format="json").data["id"]
        self.api.force_login(self.author)
        self.assertEqual(self.api.delete(path + f"comments/{cid}/").status_code, 403)

    def test_admin_and_directory(self):
        self.assertEqual(self.api.get("/api/admin/").status_code, 403)
        self.assertEqual(self.api.post("/api/sites/", {}, format="json").status_code, 403)
        self.author.is_staff = True
        self.author.save()
        from .testing import staff_login
        staff_login(self.api, self.author)
        res = self.api.post("/api/sites/", {"title": "Notes", "url": "https://example.org/",
                            "category": "技术", "description": "An independent blog"}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.api.get("/api/sites/?q=Notes").data["count"], 1)
        self.assertTrue(Audit.objects.filter(event="directory.save").exists())

    def test_auth_csrf_and_argon(self):
        api = APIClient(enforce_csrf_checks=True)
        data = {"username": "newMember", "password": "local-Reader-Q49tZ!"}
        self.assertEqual(api.post("/api/auth/register/", data, format="json").status_code, 403)
        token = api.get("/api/session/").data["csrf"]
        res = api.post("/api/auth/register/", data, format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(res.status_code, 200, res.content)
        self.assertIn("argon2id", User.objects.get(username="newMember").password)

    def test_two_factor_replay_and_login(self):
        password = "test-Reading-Notebook!245"
        begin = self.api.post("/api/account/totp/", {"password": password, "action": "begin"}, format="json")
        secret = begin.data["secret"]
        now = int(time.time())
        def send(path, data):
            return self.api.post(path, data, format="json")
        code = pyotp.TOTP(secret).at(now)
        with patch("community.two_factor.time.time", return_value=now):
            enabled = send("/api/account/totp/", {"password": password, "action": "enable", "code": code})
            self.assertTrue(enabled.data["two_factor"])
            self.api.logout()
            login = {"username": self.author.username, "password": password}
            self.assertTrue(send("/api/auth/login/", login).data["requires_totp"])
            self.assertEqual(send("/api/auth/login/", {**login, "code": code}).status_code, 400)
        with patch("community.two_factor.time.time", return_value=now + 30):
            result = send("/api/auth/login/", {**login, "code": pyotp.TOTP(secret).at(now + 30)})
            self.assertEqual(result.data["user"]["id"], self.author.pk)
        blob = self.author.profile.totp
        self.assertEqual(unseal(blob, f"totp:{self.author.pk}"), secret)

    def test_explore_plaza_and_studio(self):
        self.create("public")
        self.create("draft")
        self.api.get("/api/session/")
        self.assertEqual(self.api.get("/api/blogs/?q=readerA").data["items"][0]["posts"], 1)
        self.assertEqual(self.api.get("/api/articles/?scope=mine&visibility=draft").data["count"], 1)
        self.assertEqual(self.api.get("/api/articles/?tag=代数&q=note").data["count"], 1)
        self.assertTrue(self.api.get("/api/sites/?q=Lamb").data["items"][0]["url"].startswith("https://lamb-fish.github.io"))
