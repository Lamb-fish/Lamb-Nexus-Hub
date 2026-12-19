from io import StringIO
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from rest_framework.test import APIClient

from .common import OFFICIAL_GROUP, User
from .content import write
from .crypto import verified
from .models import Article, ArticleImage, Audit, Comment, Profile, SignedVersion, Term
from .testing import staff_login


def seed(*args):
    output = StringIO()
    call_command("seed_launch", *args, stdout=output)
    return output.getvalue()


class LaunchTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        settings = self.settings(COLUMN_KEY_DIR=Path(folder.name))
        settings.enable()
        self.addCleanup(settings.disable)
        self.reader = User.objects.create_user("reader")
        Profile.objects.create(user=self.reader, nickname="Lamb Nexus 官方")
        self.old = Article(author=self.reader)
        write(self.old, dict(title="Before", category="密码学", tags=["旧文"], body="Original", visibility="public"))

    def test_preview_repeat_restore_and_reapply(self):
        self.assertIn("PREVIEW", seed())
        self.assertFalse(Audit.objects.exists())
        self.assertEqual(User.objects.count(), 1)
        self.assertIn("APPLIED", seed("--apply"))
        ids = list(Article.objects.values_list("pk", flat=True))
        self.assertEqual(len(ids), 25)
        self.assertIn("NOOP", seed("--apply"))
        self.assertEqual(ids, list(Article.objects.values_list("pk", flat=True)))
        self.assertEqual(ArticleImage.objects.count(), 24)
        self.assertEqual(SignedVersion.objects.count(), 25)
        self.assertEqual(Profile.objects.exclude(user=self.reader).values("avatar_digest").distinct().count(), 6)
        for user in User.objects.exclude(pk=self.reader.pk):
            self.assertFalse(user.is_staff or user.is_superuser or user.has_usable_password())
            self.assertEqual(user.articles.count(), 4)
            for post in user.articles.all():
                self.assertEqual(post.cover.owner_id, user.pk)
                self.assertTrue(verified(post, post.body))
        self.assertIn("ROLLED BACK", seed("--rollback"))
        self.assertIn("NOOP", seed("--rollback"))
        self.assertEqual(Article.objects.get().signature, self.old.signature)
        self.assertEqual(User.objects.get(), self.reader)
        self.assertEqual(SignedVersion.objects.count(), 1)
        self.assertFalse(ArticleImage.objects.exists())
        self.assertCountEqual(Term.objects.values_list("name", flat=True), ["密码学", "旧文"])
        self.assertIn("APPLIED", seed("--apply"))
        write(Article(author=self.reader), dict(title="After", category="官方公告",
                                                tags=["社区介绍"], body="Later", visibility="draft"))
        seed("--rollback")
        self.assertEqual(Article.objects.count(), 2)
        self.assertEqual(Term.objects.count(), 4)

    def test_foreign_name_group_or_title_refused(self):
        user = User.objects.create_user("LAMB_AI")
        with self.assertRaises(CommandError):
            seed("--apply")
        user.delete()
        group = Group.objects.create(name=OFFICIAL_GROUP)
        with self.assertRaises(CommandError):
            seed("--rollback")
        group.delete()
        Article.objects.filter(pk=self.old.pk).update(title="ECDSA 的安全性为何依赖随机数？")
        with self.assertRaises(CommandError):
            seed("--apply")
        self.assertEqual(User.objects.count(), 1)

    def test_failure_rolls_back(self):
        with patch("community.content.sign", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            seed("--apply")
        self.assertEqual(User.objects.get(), self.reader)
        self.assertEqual(Term.objects.count(), 2)
        self.assertFalse(Group.objects.exists() or ArticleImage.objects.exists() or Audit.objects.exists())

    def test_interaction_and_edit_block_rollback(self):
        seed("--apply")
        post = Article.objects.first()
        comment = Comment.objects.create(article=post, author=self.reader, text="Keep")
        with self.assertRaises(CommandError):
            seed("--rollback")
        self.assertEqual(Comment.objects.get(), comment)
        comment.delete()
        post.likes.add(self.reader)
        with self.assertRaises(CommandError):
            seed("--rollback")
        post.likes.clear()
        Article.objects.filter(pk=post.pk).update(body="Edited by the operator")
        with self.assertRaises(CommandError):
            seed("--rollback")
        self.assertIn("NOOP", seed("--apply"))
        post.refresh_from_db()
        self.assertEqual(post.body, "Edited by the operator")

    def test_official_badges_and_management(self):
        seed("--apply")
        client = APIClient()
        post = Article.objects.first()
        info = client.get(f"/api/articles/{post.pk}/").json()
        self.assertTrue(info["author_official"] and info["verified"])
        self.assertEqual(info["body"].splitlines()[0], info["excerpt"])
        self.assertFalse(client.get(f"/api/articles/{self.old.pk}/").json()["author_official"])
        self.assertEqual(sum(p["official"] for p in client.get("/api/blogs/").json()["items"]), 6)
        column = post.author
        denial = client.post("/api/auth/login/", {"username": column.username,
                             "password": "test-only-not-for-login"}, format="json")
        self.assertEqual(denial.status_code, 400)
        url = f"/api/admin/articles/{post.pk}/"
        mod = User.objects.create_user("editor", is_staff=True)
        staff_login(client, mod)
        self.assertEqual(client.delete(url).status_code, 403)
        tag = Term.objects.get(kind="tag", name=post.tags[0])
        self.assertEqual(client.delete(f"/api/admin/terms/{tag.pk}/").status_code, 403)
        self.assertTrue(Term.objects.filter(pk=tag.pk).exists())
        client = APIClient()
        staff_login(client, User.objects.create_user("operator", is_superuser=True, is_staff=True))
        self.assertEqual(client.put(f"/api/admin/members/{column.pk}/role/",
                                    {"role": "moderator"}, format="json").status_code, 403)
        self.assertEqual(client.get(url).status_code, 200)
        data = dict(title="Edited", tags=post.tags, body=post.body, category=post.category, base_version=1)
        self.assertEqual(client.put(url, data, format="json").status_code, 200)
        post.refresh_from_db()
        self.assertTrue(post.version == 2 and verified(post, post.body))
