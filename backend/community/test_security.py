import base64
import os
import secrets
import tempfile
from pathlib import Path
from unittest.mock import patch

import pyotp
from django.conf import settings
from django.contrib.sessions.models import Session
from django.core import serializers
from django.core.management import call_command
from django.test import TestCase
from rest_framework.exceptions import APIException
from rest_framework.test import APIClient
from .common import User
from .content import write
from .crypto import verified
from .models import Article, Audit, PrivateArticle, PrivateVersion, SignedVersion
from .vault import decrypt


class ProtocolTests(TestCase):
    def setUp(self):
        self.password = secrets.token_urlsafe(24)
        self.owner = User.objects.create_user("owner", password=self.password)
        self.client = APIClient()
        self.credentials = {"username": "owner", "password": self.password}
        self.client.post("/api/auth/login/", self.credentials, format="json")
        self.note = {
            "title": "title-sentinel",
            "summary": "summary-sentinel",
            "body": "body-sentinel",
            "base_version": 0,
        }

    def test_signatures(self):
        post = Article(author=self.owner)
        data = {
            "title": "公开",
            "body": "Δ\n正文",
            "category": "日记",
            "tags": [],
            "visibility": "public",
        }
        write(post, data)
        for name, changed in [
            ("title", "修改"),
            ("version", 8),
            ("author_id", 987),
            ("public_key", base64.b64encode(os.urandom(32)).decode()),
            ("visibility", "draft"),
            ("published_at", None),
        ]:
            with self.subTest(field=name), patch.object(post, name, changed):
                self.assertFalse(verified(post, post.body))
        self.assertFalse(verified(post, "changed"))
        previous_key = post.public_key
        with patch.dict(
            os.environ,
            HUB_SIGNING_KEY=base64.b64encode(os.urandom(32)).decode(),
            HUB_PAST_SIGNING_PUBLIC_KEYS=previous_key,
        ):
            write(post, {**data, "body": "新版"})
            self.assertNotEqual(post.public_key, previous_key)
            for version in [1, 2]:
                receipt = self.client.get(f"/api/articles/{post.pk}/signature/{version}/").json()
                self.assertTrue(receipt["verified"])
            with (
                patch("community.content.sign", side_effect=RuntimeError),
                self.assertRaises(RuntimeError),
            ):
                write(post, {**data, "title": "rollback"})
            post.refresh_from_db()
            self.assertEqual(post.version, 2)
            self.assertEqual(SignedVersion.objects.count(), 2)
            self.assertEqual(post.revisions.count(), 1)

    def test_enrollment_and_recovery(self):
        self.owner.is_superuser = True
        self.owner.is_staff = True
        self.owner.save()
        self.assertEqual(self.client.get("/api/admin/").status_code, 403)
        challenge = self.client.post("/api/auth/login/", self.credentials, format="json").json()
        self.assertTrue(challenge["qr"].startswith("data:image/png;base64,"))
        self.assertIsNone(self.client.get("/api/session/").json()["user"])
        self.assertEqual(self.client.get("/maintenance/").status_code, 302)
        login = {**self.credentials, "code": pyotp.TOTP(challenge["secret"]).now()}
        codes = self.client.post("/api/auth/login/", login, format="json").json()["recovery_codes"]
        self.assertEqual(self.client.get("/api/admin/").status_code, 200)
        self.client.post("/api/auth/logout/")
        self.assertEqual(self.client.post("/api/auth/login/", login, format="json").status_code, 400)
        login["code"] = codes[0]
        self.assertEqual(
            self.client.post("/api/auth/login/", login, format="json").json()["user"]["id"],
            self.owner.pk,
        )
        self.client.post("/api/auth/logout/")
        self.assertEqual(self.client.post("/api/auth/login/", login, format="json").status_code, 400)
        self.owner.profile.refresh_from_db()
        self.assertNotIn(challenge["secret"].encode(), bytes(self.owner.profile.totp))
        self.assertNotIn(codes[1], str(self.owner.profile.recovery_hashes))

    def test_sessions(self):
        second = APIClient()
        second.post("/api/auth/login/", self.credentials, format="json")
        stolen = APIClient()
        stolen.cookies[settings.SESSION_COOKIE_NAME] = Session.objects.first().pk
        self.assertIsNone(stolen.get("/api/session/").json()["user"])
        session = self.client.session
        session["confirmed_at"] = 0
        session.save()
        self.assertEqual(self.client.get("/api/private/").status_code, 403)
        self.assertEqual(
            self.client.post(
                "/api/security/", {"action": "revoke", "password": self.password}, format="json"
            ).status_code,
            200,
        )
        self.assertEqual(self.client.get("/api/private/").status_code, 200)
        self.assertIsNone(second.get("/api/session/").json()["user"])

    def test_legacy_private(self):
        from .crypto import seal
        legacy = Article.objects.create(title="旧私密标题", author=self.owner, visibility="private")
        legacy.ciphertext = seal("旧私密正文", f"article:{legacy.pk}:{self.owner.pk}")
        legacy.save()
        call_command("upgrade_private")
        call_command("upgrade_private")
        article = PrivateArticle.objects.get()
        self.assertFalse(Article.objects.exists())
        self.assertEqual(self.client.get(f"/api/private/{article.pk}/").json()["body"], "旧私密正文")

    def test_vault(self):
        created = self.client.post("/api/private/", self.note, format="json")
        self.assertEqual(created.status_code, 201, created.content)
        article = PrivateArticle.objects.get()
        path = f"/api/private/{article.pk}/"
        self.assertEqual(
            self.client.put(
                path, {**self.note, "base_version": 1, "body": "another"}, format="json"
            ).status_code,
            200,
        )
        self.assertEqual(self.client.put(path, self.note, format="json").status_code, 409)
        rows = list(article.versions.order_by("number"))
        self.assertNotEqual(rows[0].wrapped_key, rows[1].wrapped_key)
        self.assertNotEqual(rows[0].nonce, rows[1].nonce)
        dump = serializers.serialize("json", [*rows, article, *Audit.objects.all()])
        for field in ("title", "summary", "body"):
            self.assertNotIn(self.note[field], dump)
        self.assertFalse(Article.objects.exists())
        self.assertEqual(self.client.get("/api/articles/?q=sentinel").json()["count"], 0)
        self.assertIn("no-store", self.client.get(path)["Cache-Control"])
        other = APIClient()
        other.post(
            "/api/auth/register/",
            {"username": "other", "password": secrets.token_urlsafe(24)},
            format="json",
        )
        for method in ["get", "put", "delete"]:
            self.assertEqual(getattr(other, method)(path).status_code, 404)
        self.assertEqual(other.get(path + "versions/1/").status_code, 404)
        for obj, field, value in [
            (article, "owner_id", 957),
            (article, "id", 956),
            (rows[0], "number", 2),
            (rows[0], "ciphertext", bytes(rows[0].ciphertext) + b"x"),
        ]:
            with patch.object(obj, field, value), self.assertRaises(APIException):
                decrypt(article, rows[0])
        old = os.environ["HUB_VAULT_KEK"]
        with patch.dict(
            os.environ, HUB_VAULT_KEK=base64.b64encode(os.urandom(32)).decode(), HUB_PAST_VAULT_KEKS=""
        ):
            with self.assertRaises(APIException):
                decrypt(article, rows[0])
            with patch.dict(os.environ, HUB_PAST_VAULT_KEKS=old):
                call_command("rewrap_vault")
            with tempfile.TemporaryDirectory() as tmp:
                archive = Path(tmp) / "backup"
                call_command("vault_archive", "backup", archive)
                before = list(PrivateVersion.objects.values_list("ciphertext", flat=True))
                article.delete()
                call_command("vault_archive", "restore", archive)
                self.assertEqual(
                    before, list(PrivateVersion.objects.values_list("ciphertext", flat=True))
                )
                self.assertEqual(self.client.get(path + "versions/1/").json()["body"], self.note["body"])
