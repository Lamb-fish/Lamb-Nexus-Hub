from io import BytesIO
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from PIL import Image
from rest_framework.test import APIClient

from .common import User
from .models import Article, Follow, BlogLink


def picture():
    stream = BytesIO()
    Image.new("RGB", (500, 120), "#3f548d").save(stream, "PNG")
    return SimpleUploadedFile("cover.png", stream.getvalue(), "image/png")


class DiscoveryTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alpha")
        self.bob = User.objects.create_user("beta")
        self.author, self.reader, self.staff = APIClient(), APIClient(), APIClient()
        self.author.force_login(self.alice)
        self.reader.force_login(self.bob)
        from .testing import staff_login
        staff_login(self.staff, User.objects.create_user("editor", is_staff=True))
        self.guest = APIClient()
        self.site = dict(title="Aurora", category="开发", url="https://example.org",
                         description="观察星空")

    def test_review_permissions_cover_and_feature(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError("No outbound DNS")):
            submitted = self.author.post("/api/sites/submit/", {**self.site, "screenshot":picture(),
                "status":"approved", "featured":"true"}, format="multipart")
        self.assertEqual(submitted.status_code, 201, submitted.content)
        row = submitted.json()
        self.assertEqual(row["status"], "pending")
        self.assertFalse(row["featured"])
        detail = f"/api/sites/{row['id']}/"
        self.assertEqual(self.guest.get(row["cover_url"]).status_code, 404)
        self.assertEqual(self.staff.get(row["cover_url"])["Content-Type"], "image/jpeg")
        self.assertEqual(self.reader.get("/api/sites/?scope=review").status_code, 403)
        self.assertEqual(self.reader.get("/api/sites/?q=Aurora").json()["count"], 0)
        review = {"status":"approved", "featured":True}
        self.assertEqual(self.author.patch(detail, review, format="json").status_code, 403)
        self.assertEqual(self.staff.patch(detail, review, format="json").status_code, 200)
        self.assertEqual(self.guest.get(row["cover_url"]).status_code, 200)
        self.assertEqual(self.guest.get("/api/sites/?featured=1&category=开发").json()["count"], 1)
        self.assertEqual(self.author.post("/api/sites/submit/", {**self.site,
            "url":"https://EXAMPLE.org:443/", "screenshot":picture()}, format="multipart").status_code, 400)
        self.staff.patch(detail, {"status":"rejected"}, format="json")
        self.assertEqual(self.guest.get(row["cover_url"]).status_code, 404)
        self.assertEqual(self.guest.get("/api/overview/").json()["sites"], 1)
        owner = self.guest.get("/api/sites/").json()["items"][0]
        self.assertTrue(owner["owner_pick"])
        self.assertEqual(self.staff.delete(f"/api/sites/{owner['id']}/").status_code, 400)

    def test_safe_links_and_required_screenshot(self):
        for url in ["ftp://example.com", "https://a@example.org/", "https://127.0.0.1/",
                    "https://localhost/", "https://[::1]/", "https://192.168.1.1/",
                    "https://site.local/", "https://example.org:99999/"]:
            with self.subTest(url=url):
                self.assertEqual(self.author.patch("/api/account/", {"blog_url":url}, format="json").status_code, 400)
                self.assertEqual(self.staff.post("/api/sites/", {**self.site,"url":url}, format="json").status_code, 400)
        self.assertEqual(self.author.post("/api/sites/submit/", self.site, format="multipart").status_code, 400)
        self.assertEqual(BlogLink.objects.count(), 1)

    def test_theme_independence_and_validation(self):
        result = self.author.patch("/api/account/", {"theme":"Cyber","accent":"#223344",
            "blog_title":"编程笔记", "background":picture()}, format="multipart")
        self.assertEqual(result.status_code, 200, result.content)
        background = result.json()["background_url"]
        self.assertEqual(self.reader.get(background)["Content-Type"], "image/jpeg")
        self.assertEqual(self.reader.get("/api/blogs/alpha/").json()["accent"], "#223344")
        self.assertEqual(self.reader.get("/api/account/").json()["theme"], "Classic")
        for data in [{"theme":"OTHER"},{"accent":"red;"},{"css":"body{}"},{"background_url":"https://example.org/"}]:
            self.assertEqual(self.author.patch("/api/account/", data, format="json").status_code, 400)
        self.author.patch("/api/account/", {"theme":"Classic","accent":"","clear_background":True}, format="json")
        self.assertEqual(self.reader.get(background).status_code, 404)
        self.assertEqual(self.reader.get("/api/blogs/alpha/").json()["blog_title"], "编程笔记")

    def test_discovery_visibility_and_unique_interactions(self):
        self.author.patch("/api/account/", {"nickname":"写作者","blog_title":"日记"}, format="json")
        draft = dict(title="保密草稿",body="仅作者可见",tags=["隐藏"],category="非公开",visibility="draft")
        self.author.post("/api/articles/",draft,format="json")
        published = {**draft,"title":"公开文章","body":"读书笔记","tags":["Vue"],"category":"编程","visibility":"public"}
        pk = self.author.post("/api/articles/",published,format="json").json()["id"]
        self.author.post("/api/articles/", {**published,"title":"新文"},format="json")
        self.assertEqual(self.guest.get("/api/articles/").json()["items"][0]["title"],"新文")
        self.assertEqual(self.guest.get("/api/blogs/?q=日记").json()["count"],1)
        self.assertEqual(self.reader.get("/api/articles/?q=写作者&tag=Vue").json()["count"],2)
        self.assertEqual(self.reader.get("/api/articles/?q=隐藏").json()["count"],0)
        self.assertEqual(self.reader.get("/api/articles/?scope=mine&q=仅作者可见").json()["count"],0)
        self.assertEqual(self.guest.get("/api/articles/?scope=following").status_code,403)
        paths=[f"/api/articles/{pk}/like/",f"/api/articles/{pk}/bookmark/","/api/blogs/alpha/"]
        for path in paths:
            for _ in range(2):
                self.assertEqual(self.reader.put(path).status_code,200)
        self.assertEqual(Follow.objects.count(),1)
        article = Article.objects.get(pk=pk)
        self.assertEqual((article.likes.count(),article.bookmarks.count()),(1,1))
        self.assertEqual(self.guest.get("/api/articles/?sort=popular").json()["items"][0]["id"],pk)
        self.assertEqual(self.reader.get("/api/articles/?scope=following").json()["count"],2)
        self.assertEqual(self.reader.get("/api/articles/?scope=saved").json()["count"],1)
        for path in paths:
            for _ in range(2):
                self.assertEqual(self.reader.delete(path).status_code,200)
        self.assertEqual((article.likes.count(), article.bookmarks.count(), Follow.objects.count()),(0,0,0))
        self.assertEqual(self.reader.get("/api/articles/?scope=following").json()["count"],0)
        self.assertEqual(self.author.put("/api/blogs/alpha/").status_code,400)

    def test_visits_are_persistent_and_csrf_protected(self):
        client = APIClient(enforce_csrf_checks=True)
        before = client.get("/api/overview/").json()
        self.assertEqual(client.post("/api/visits/").status_code,403)
        csrf = client.get("/api/session/").json()["csrf"]
        for _ in range(2):
            self.assertEqual(client.post("/api/visits/", HTTP_X_CSRFTOKEN=csrf).status_code,204)
        after = client.get("/api/overview/").json()
        self.assertEqual(after["views"],before["views"]+2)
        self.assertEqual(after["counting_since"],before["counting_since"])
        self.assertGreaterEqual(after["uptime_seconds"],before["uptime_seconds"])
