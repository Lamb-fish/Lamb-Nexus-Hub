import base64
import json
import secrets
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pyotp
from django.contrib.auth import SESSION_KEY
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from rest_framework.test import APIClient

from .column_keys import key_path, load_key
from .common import GRANTED_GROUP, OFFICIAL_GROUP, User, profile
from .content import write
from .crypto import canonical, check, document, verified
from .models import Article, Audit, ColumnKey
from .testing import staff_login


def post(client, url, **kwargs):
    return client.post("/api/" + url + "/", kwargs, format="json")


def manage(cmd, *args):
    out = StringIO()
    call_command(cmd, *args, stdout=out)
    return out.getvalue()


class ColumnTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        settings = self.settings(COLUMN_KEY_DIR=Path(temp.name))
        settings.enable()
        self.addCleanup(settings.disable)
        self.root = User.objects.create_user("root", is_staff=True, is_superuser=True)
        self.normal = User.objects.create_user("reader")
        self.a = User.objects.create_user("science")
        self.b = User.objects.create_user("engineering")
        for user in (self.a, self.b, self.normal):
            profile(user)
        self.client = APIClient()
        staff_login(self.client, self.root)
        self.payload = dict(title="from the studio", category="dev", tags=[], visibility="public", body="body")

    def grant(self, user, grant=True, client=None):
        return (client or self.client).put(f"/api/admin/members/{user.pk}/official/",
                                           {"official": grant}, format="json")

    def delegate(self):
        self.assertEqual(self.grant(self.a).status_code, 200)
        result = post(self.client, "identity", column=self.a.pk)
        self.assertEqual(result.status_code, 200, result.data)
        return result.json()["user"]

    def test_switch_operate_and_return(self):
        old_key = self.client.cookies["sessionid"].value
        acting = self.delegate()
        self.assertNotEqual(self.client.cookies["sessionid"].value, old_key)
        self.assertTrue(acting["official"] and acting["delegated"])
        self.assertFalse(acting["staff"] or acting["two_factor"])
        self.assertEqual(acting["role"], "member")
        self.assertEqual(self.client.session[SESSION_KEY], str(self.root.pk))
        self.assertEqual(self.client.get("/api/session/").json()["user"], acting)
        response = post(self.client, "articles", **self.payload, author=self.b.pk)
        self.assertEqual(response.status_code, 400)
        response = post(self.client, "articles", **self.payload)
        self.assertEqual(response.status_code, 201)
        article = Article.objects.get(pk=response.data["id"])
        self.assertEqual(article.author, self.a)
        response = self.client.put(f"/api/articles/{article.pk}/", {**self.payload, "title": "updated"}, format="json")
        self.assertEqual(response.status_code, 200)
        response = self.client.patch("/api/account/", {"bio": "Research", "theme": "Garden"}, format="json")
        self.assertTrue(response.json()["delegated"])
        self.assertEqual(profile(self.a).bio, "Research")
        self.assertEqual(profile(self.root).bio, "")
        for event in ("identity.switch", "article.create", "article.update", "profile.update"):
            row = Audit.objects.get(event=event)
            self.assertEqual((row.actor_id, row.operating_as), (self.root.pk, self.a.username))
            self.assertTrue(row.subject and row.created)
        self.assertEqual(post(self.client, "identity", column=None).json()["user"]["id"], self.root.pk)
        self.assertEqual(self.client.get("/api/admin/").status_code, 200)
        self.assertEqual(Audit.objects.get(event="identity.return").operating_as, self.a.username)

    def test_privilege_isolation(self):
        private_draft = Article(author=self.b)
        write(private_draft, {**self.payload, "visibility": "draft"})
        self.delegate()
        for path in ("/maintenance/", "/api/security/", "/api/admin/", "/api/admin/logs/", "/api/private/"):
            self.assertEqual(self.client.get(path).status_code, 403, path)
        for path in ("private", "account/totp", "security", "auth/login", "auth/register"):
            self.assertEqual(post(self.client, path).status_code, 403, path)
        self.assertEqual(self.grant(self.b).status_code, 403)
        self.assertEqual(self.client.get(f"/api/articles/{private_draft.pk}/").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/articles/{private_draft.pk}/").status_code, 404)
        self.assertEqual(post(self.client, "identity", column=self.root.pk).status_code, 404)
        self.assertEqual(post(self.client, "identity", column=self.b.pk).status_code, 404)

    def test_grants_require_superuser_and_current_factor(self):
        for user in (self.normal, User.objects.create_user("moderator", is_staff=True)):
            other = APIClient()
            staff_login(other, user)
            self.assertEqual(self.grant(self.a, client=other).status_code, 403)
            self.assertEqual(post(other, "identity", column=self.a.pk).status_code, 403)
            self.assertEqual(other.get("/api/identity/").status_code, 403)
            self.assertEqual(other.patch("/api/account/", {"official": True}, format="json").status_code, 400)
        self.assertEqual(self.grant(self.root).status_code, 403)
        self.assertEqual(self.grant(self.a).status_code, 200)
        other = APIClient()
        other.force_login(self.root)
        self.assertEqual(post(other, "identity", column=self.a.pk).status_code, 403)
        session = self.client.session
        session["confirmed_at"] = 1
        session.save()
        self.assertEqual(post(self.client, "identity", column=self.a.pk).status_code, 403)
        self.assertEqual(self.grant(self.a, False).status_code, 403)

    def test_admin_revocation_and_regrant_change_signing_identity(self):
        self.grant(self.a)
        old = ColumnKey.objects.get(author=self.a, active=True)
        post_a = Article(author=self.a)
        write(post_a, self.payload)
        self.assertFalse(self.grant(self.a, False).json()["official"])
        self.assertFalse(ColumnKey.objects.filter(author=self.a, active=True).exists())
        self.assertEqual(post(self.client, "identity", column=self.a.pk).status_code, 404)
        self.assertTrue(self.grant(self.a).json()["official"])
        self.assertNotEqual(ColumnKey.objects.get(author=self.a, active=True).pk, old.pk)
        self.assertTrue(verified(post_a, post_a.body))
        self.assertEqual(Audit.objects.get(event="official.revoke").actor_id, self.root.pk)

    def test_expired_confirmation_can_always_return(self):
        self.grant(self.b)
        self.delegate()
        session = self.client.session
        session["confirmed_at"] = 1
        session.save()
        self.assertEqual(post(self.client, "identity", column=self.b.pk).status_code, 403)
        result = post(self.client, "identity", column=None)
        self.assertEqual(result.json()["user"]["id"], self.root.pk)
        self.assertEqual(self.grant(self.b, False).status_code, 403)

    def test_csrf_rotation_and_logout(self):
        self.grant(self.a)
        client = APIClient(enforce_csrf_checks=True)
        client.cookies.update(self.client.cookies)
        old = client.get("/api/session/").json()["csrf"]
        self.assertEqual(post(client, "identity", column=self.a.pk).status_code, 403)
        switch = client.post("/api/identity/", {"column": self.a.pk}, format="json", HTTP_X_CSRFTOKEN=old)
        self.assertEqual(switch.status_code, 200)
        self.assertEqual(client.post("/api/articles/", self.payload, format="json", HTTP_X_CSRFTOKEN=old).status_code, 403)
        self.assertEqual(client.post("/api/auth/logout/", {}, format="json",
                                     HTTP_X_CSRFTOKEN=switch.json()["csrf"]).status_code, 200)
        self.assertIsNone(client.get("/api/session/").json()["user"])

    def test_revoked_grant_never_resumes_or_writes_as_admin(self):
        self.delegate()
        self.a.groups.clear()
        self.a.groups.add(Group.objects.get(name=GRANTED_GROUP))
        self.assertEqual(post(self.client, "articles", **self.payload).status_code, 403)
        self.assertFalse(Article.objects.exists())
        self.assertEqual(self.client.get("/api/session/").json()["user"]["name"], self.root.username)

    def test_direct_login_totp_password_and_session_revocation(self):
        self.grant(self.a)
        old, new = secrets.token_urlsafe(24), secrets.token_urlsafe(25)
        self.a.set_password(old)
        self.a.save()
        client = APIClient()
        credentials = {"username": self.a.username, "password": old}
        login = post(client, "auth/login", **credentials)
        self.assertTrue(login.json()["user"]["official"])
        self.assertFalse(login.json()["user"]["delegated"])
        self.assertEqual(client.get("/api/identity/").status_code, 403)
        secret = post(client, "account/totp", password=old, action="begin").json()["secret"]
        otp = pyotp.TOTP(secret).now()
        codes = post(client, "account/totp", password=old, action="enable", code=otp).json()["recovery_codes"]
        other = APIClient()
        self.assertTrue(post(other, "auth/login", **credentials).json()["requires_totp"])
        self.assertEqual(post(other, "auth/login", **credentials, code=otp).status_code, 400)
        self.assertEqual(post(other, "auth/login", **credentials, code=codes[0]).status_code, 200)
        change = dict(action="password", password=old, new_password=new)
        self.assertEqual(post(client, "security", **change, code=codes[0]).status_code, 400)
        self.assertEqual(post(client, "security", **change, code=codes[1]).status_code, 200)
        self.assertIsNone(other.get("/api/session/").json()["user"])
        self.assertEqual(client.get("/api/session/").json()["user"]["name"], self.a.username)
        self.assertEqual(post(other, "auth/login", **credentials).status_code, 400)
        self.assertTrue(post(other, "auth/login", username=self.a.username, password=new).json()["requires_totp"])
        self.assertEqual(post(other, "auth/login", username=self.a.username, password=new, code=codes[2]).status_code, 200)

    def test_distinct_keys_binding_rotation_and_missing_key(self):
        self.grant(self.a)
        self.grant(self.b)
        a, b = Article(author=self.a), Article(author=self.b)
        write(a, self.payload)
        write(b, self.payload)
        self.assertNotEqual(a.public_key, b.public_key)
        key = ColumnKey.objects.get(author=self.a)
        message = canonical(document(b, b.body))
        other_sig = base64.b64encode(load_key(key).sign(message)).decode()
        self.assertFalse(check(a.public_key, other_sig, message))
        old = a.public_key
        manage("rotate_column_key", self.a.username)
        write(a, {**self.payload, "title": "next"})
        self.assertNotEqual(old, a.public_key)
        self.assertTrue(verified(a, a.body) and verified(b, b.body))
        self.delegate()
        self.assertTrue(self.client.get(f"/api/articles/{a.pk}/signature/1/").json()["verified"])
        key_path(ColumnKey.objects.get(author=self.a, active=True)).unlink()
        self.assertEqual(post(self.client, "articles", **self.payload).status_code, 503)
        self.assertEqual(Article.objects.count(), 2)

    def test_activation_is_one_time_and_retains_history(self):
        manage("seed_launch", "--apply")
        users = User.objects.filter(groups__name=OFFICIAL_GROUP)
        # Simulate pre-upgrade articles with their original platform receipts.
        owner = users.first()
        with patch("community.common.is_official", return_value=False):
            legacy = Article(author=owner)
            write(legacy, self.payload)
        old_signature = legacy.signature
        values = {u.username: secrets.token_urlsafe(30) for u in users}
        with patch("sys.stdin", StringIO("{}")), self.assertRaises(CommandError):
            manage("activate_columns", "--apply")
        with patch("sys.stdin", StringIO(json.dumps(values))):
            result = manage("activate_columns", "--apply")
        self.assertIn("6 passwords, versioned 1", result)
        self.assertEqual(ColumnKey.objects.values("public_key").distinct().count(), 6)
        for user in users.all():
            self.assertTrue(user.check_password(values[user.username]))
            self.assertNotIn(values[user.username], result)
            self.assertTrue(user.password.startswith("argon2$argon2id$"))
        legacy.refresh_from_db()
        self.assertEqual(legacy.version, 2)
        self.assertEqual(legacy.signedversion_set.get(version=1).signature, old_signature)
        self.assertTrue(verified(legacy, legacy.body))
        passwords = list(users.order_by("pk").values_list("password", flat=True))
        self.assertIn("0 passwords, versioned 0", manage("activate_columns", "--apply"))
        self.assertEqual(passwords, list(users.order_by("pk").values_list("password", flat=True)))
