"""Defensive configuration and application contracts for a disposable PostgreSQL database."""

import base64
import os
import secrets
import time
from unittest.mock import patch

from django.conf import settings
from django.core.checks import Tags, run_checks
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from .common import User
from .models import PrivateArticle, PrivateVersion


def random_key():
    return base64.b64encode(secrets.token_bytes(32)).decode()


class KeyConfigurationTests(SimpleTestCase):
    def setUp(self):
        self.config = {
            "HUB_SIGNING_KEY": random_key(),
            "HUB_ENCRYPTION_KEY": random_key(),
            "HUB_VAULT_KEK": random_key(),
            "HUB_PAST_SIGNING_PUBLIC_KEYS": random_key(),
            "HUB_PAST_VAULT_KEKS": random_key(),
        }

    def check_config(self, expected, **changes):
        env = {**self.config, **changes}
        with patch.dict(os.environ, env):
            errors = [
                item for item in run_checks(tags=[Tags.security]) if item.id.startswith("community.")
            ]
        for error in errors:
            for value in env.values():
                if value:
                    self.assertNotIn(value, str(error))
        self.assertEqual({error.id for error in errors}, expected)

    def test_independent_keys(self):
        self.check_config(set())

    def test_malformed_keys(self):
        for name in self.config:
            with self.subTest(name=name):
                self.check_config({"community.E001"}, **{name: "YWJj"})

    def test_separate_roles(self):
        for name in [
            "HUB_ENCRYPTION_KEY",
            "HUB_VAULT_KEK",
            "HUB_PAST_SIGNING_PUBLIC_KEYS",
            "HUB_PAST_VAULT_KEKS",
        ]:
            with self.subTest(name=name):
                self.check_config({"community.E002"}, **{name: self.config["HUB_SIGNING_KEY"]})


class SecurityContracts(TestCase):
    @override_settings(SESSION_COOKIE_SECURE=True, CSRF_COOKIE_SECURE=True)
    def test_cookie_attributes_and_logout(self):
        api = APIClient(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
        csrf = api.get("/api/session/", secure=True).json()["csrf"]
        credentials = {"username": "secure_reader", "password": secrets.token_urlsafe(24)}
        res = api.post(
            "/api/auth/register/", credentials, format="json", secure=True, HTTP_X_CSRFTOKEN=csrf
        )
        self.assertIn(res.status_code, [200, 201])
        cookie = res.cookies[settings.SESSION_COOKIE_NAME]
        self.assertTrue(cookie["secure"] and cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertTrue(res.cookies[settings.CSRF_COOKIE_NAME]["secure"])
        old = APIClient()
        old.cookies[settings.SESSION_COOKIE_NAME] = cookie.value
        self.assertEqual(
            api.post(
                "/api/auth/logout/", {}, format="json", secure=True, HTTP_X_CSRFTOKEN=res.json()["csrf"]
            ).status_code,
            200,
        )
        self.assertIsNone(old.get("/api/session/", secure=True).json()["user"])

    def test_private_rollback_on_encryption_failure(self):
        user = User.objects.create_user("vault_writer")
        api = APIClient()
        api.force_login(user)
        session = api.session
        session["confirmed_at"] = time.time()
        session.save()
        note = {"title": "Local", "summary": "sample", "body": "notes", "base_version": 0}
        with patch("community.vault.encrypt_version", side_effect=RuntimeError("test rollback")):
            with self.assertRaises(RuntimeError):
                api.post("/api/private/", note, format="json")
        self.assertFalse(PrivateArticle.objects.exists())
        self.assertFalse(PrivateVersion.objects.exists())
        session = api.session
        session["confirmed_at"] = time.time() + 3600
        session.save()
        res = api.get("/api/private/")
        self.assertEqual(res.status_code, 403)
        self.assertIn("no-store", res["Cache-Control"])
