from django.test import TestCase
from rest_framework.test import APIClient

from .common import User
from .crypto import verified
from .models import Article, Audit, BlogLink, Comment, Report, Term
from .content import write
from .testing import staff_login


class ManagementTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("writer")
        self.member, self.mod, self.root = APIClient(), APIClient(), APIClient()
        self.member.force_login(self.user)
        staff_login(self.mod, User.objects.create_user("moderator", is_staff=True))
        staff_login(self.root, User.objects.create_superuser("maintainer"))
        self.article = Article(author=self.user)
        write(
            self.article,
            {
                "title": "社区开发",
                "body": "公开正文",
                "tags": ["安全"],
                "category": "开发",
                "visibility": "public",
            },
        )
        self.path = f"/api/admin/articles/{self.article.pk}/"

    def test_closed_management_routes(self):
        for endpoint in [
            "",
            "articles/",
            "terms/",
            "members/",
            "comments/",
            "reports/",
            "logs/",
            "announcements/",
        ]:
            self.assertEqual(self.member.get("/api/admin/" + endpoint).status_code, 403, endpoint)
        self.assertEqual(self.member.get(self.path).status_code, 403)
        self.assertEqual(self.member.put(self.path, {}, format="json").status_code, 403)
        self.assertEqual(self.member.delete(self.path).status_code, 403)
        self.assertEqual(self.member.post("/api/admin/terms/", {}, format="json").status_code, 403)
        self.assertEqual(self.member.patch("/api/admin/reports/1/", {}, format="json").status_code, 403)
        self.assertEqual(self.mod.get("/api/admin/announcements/").status_code, 403)
        self.assertEqual(self.mod.get("/maintenance/").status_code, 302)
        self.assertEqual(self.member.get("/maintenance/").status_code, 302)
        self.assertEqual(self.root.get("/maintenance/").status_code, 200)
        self.assertNotEqual(self.root.get("/maintenance/auth/user/").status_code, 200)
        self.assertNotEqual(self.root.get("/maintenance/community/profile/").status_code, 200)
        self.assertEqual(APIClient().get("/maintenance/login/").url, "/auth")

    def test_public_only_edit_and_revision(self):
        for state in ["private", "draft"]:
            hidden = Article.objects.create(
                author=self.user, title="隐私记录", body="隐私内容", visibility=state
            )
            path = f"/api/admin/articles/{hidden.pk}/"
            Comment.objects.create(article=hidden, author=self.user, text="隐藏评论")
            for method in ["get", "put", "delete"]:
                self.assertEqual(getattr(self.root, method)(path).status_code, 404)
        self.assertEqual(self.root.get("/api/admin/articles/?q=隐私").json()["count"], 0)
        self.assertEqual(self.root.get("/api/admin/comments/").json()["count"], 0)
        fields = {
            "title": "校对标题",
            "category": "运维",
            "tags": ["维护"],
            "body": "校对正文",
            "base_version": 1,
        }
        self.assertEqual(
            self.mod.put(self.path, {**fields, "author": 2}, format="json").status_code, 400
        )
        edited = self.mod.put(self.path, fields, format="json")
        self.assertEqual(edited.status_code, 200, edited.content)
        self.assertEqual(self.mod.put(self.path, fields, format="json").status_code, 409)
        self.article.refresh_from_db()
        self.assertTrue(verified(self.article, self.article.body))
        self.assertEqual(self.article.revisions.get().snapshot["title"], "社区开发")
        self.assertEqual(self.article.author, self.user)
        self.assertEqual(self.mod.delete(self.path).status_code, 204)
        self.assertEqual(Article.objects.count(), 2)

    def test_user_and_recommendation_boundaries(self):
        url = f"/api/admin/members/{self.user.pk}/active/"
        self.assertEqual(self.mod.put(url, {"active": False}, format="json").status_code, 403)
        self.assertEqual(
            self.root.put(url, {"active": False, "is_superuser": True}, format="json").status_code, 400
        )
        idle = APIClient()
        idle.force_login(self.user)
        self.root.put(url, {"active": False}, format="json")
        self.assertIsNone(self.member.get("/api/session/").json()["user"])
        root = User.objects.get(is_superuser=True)
        self.assertEqual(
            self.root.put(
                f"/api/admin/members/{root.pk}/active/", {"active": False}, format="json"
            ).status_code,
            403,
        )
        self.assertEqual(self.root.put(url, {"active": True}, format="json").status_code, 200)
        self.assertIsNone(idle.get("/api/session/").json()["user"])
        row = self.root.get("/api/admin/members/?q=writer").json()["items"][0]
        self.assertEqual(set(row), {"id", "name", "role", "active", "joined", "last_login", "official"})
        self.assertFalse(row["official"])
        site = BlogLink.objects.create(
            title="站点", url="https://example.org/", category="新", description="简介"
        )
        path = f"/api/sites/{site.pk}/"
        self.assertEqual(self.mod.patch(path, {"recommended": True}, format="json").status_code, 403)
        self.assertEqual(self.root.patch(path, {"recommended": True}, format="json").status_code, 200)
        self.assertEqual(self.member.get("/api/sites/?recommended=1").json()["count"], 2)
        self.mod.patch(path, {"status": "rejected"}, format="json")
        self.assertEqual(self.member.get("/api/sites/?recommended=1").json()["count"], 1)

    def test_term_changes_sign_public_posts_only(self):
        term = Term.objects.get(kind="category", name="开发")
        path = f"/api/admin/terms/{term.pk}/"
        self.assertEqual(self.mod.delete(path).status_code, 400)
        self.assertEqual(
            self.mod.put(path, {"kind": "category", "name": "后端"}, format="json").status_code, 200
        )
        tag = Term.objects.get(kind="tag", name="安全")
        self.assertEqual(self.mod.delete(f"/api/admin/terms/{tag.pk}/").status_code, 204)
        self.article.refresh_from_db()
        self.assertEqual(
            (self.article.tags, self.article.category, self.article.version), ([], "后端", 3)
        )
        self.assertTrue(verified(self.article, self.article.body))
        self.assertEqual(self.member.get("/api/vocabulary/").json()["categories"], ["后端"])

    def test_handling_reports_and_announcements(self):
        comment = Comment.objects.create(article=self.article, author=self.user, text="需处理")
        complaint = {"kind": "comment", "target": comment.pk, "reason": "广告"}
        self.assertEqual(self.member.post("/api/reports/", complaint, format="json").status_code, 201)
        self.assertEqual(self.member.post("/api/reports/", complaint, format="json").status_code, 400)
        url = f"/api/admin/comments/{comment.pk}/"
        self.assertEqual(self.member.delete(url).status_code, 403)
        session = self.mod.session
        stamp = session["confirmed_at"]
        session["confirmed_at"] = 0
        session.save()
        public_url = f"/api/articles/{self.article.pk}/comments/{comment.pk}/"
        self.assertEqual(self.mod.delete(public_url).status_code, 403)
        self.assertEqual(self.mod.delete(url).status_code, 403)
        session["confirmed_at"] = stamp
        session.save()
        self.assertEqual(self.mod.delete(url).status_code, 204)
        self.assertFalse(self.mod.get("/api/admin/reports/").json()["items"][0]["available"])
        url = f"/api/admin/reports/{Report.objects.get().pk}/"
        decision = {"status": "resolved", "note": "已删除评论"}
        self.assertEqual(self.mod.patch(url, decision, format="json").status_code, 204)
        self.assertEqual(self.mod.patch(url, decision, format="json").status_code, 400)
        self.assertTrue(Audit.objects.filter(event="report.resolved").exists())
        notice = {"title": "维护", "text": "维护通知", "published": False}
        response = self.root.post("/api/admin/announcements/", notice, format="json")
        self.assertEqual(self.member.get("/api/announcements/").json()["count"], 0)
        path = f"/api/admin/announcements/{response.json()['id']}/"
        self.root.put(path, {**notice, "published": True}, format="json")
        self.assertEqual(self.member.get("/api/announcements/").json()["count"], 1)
        self.assertEqual(self.root.delete(path).status_code, 204)
        self.assertEqual(self.mod.get("/api/admin/logs/?q=announcement").json()["count"], 3)
        self.assertEqual(len(self.root.get("/api/admin/").json()["trend"]["days"]), 7)
