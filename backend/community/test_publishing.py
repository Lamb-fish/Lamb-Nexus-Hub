from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from PIL import Image
from rest_framework.test import APIClient


class PublishingTests(TestCase):
    def setUp(self):
        self.alice = APIClient()
        self.bob = APIClient()
        self.guest = APIClient()
        for client, name in [(self.alice, "author"), (self.bob, "reader")]:
            client.force_login(get_user_model().objects.create_user(name))
        self.form = {"title": "笔记", "body": "第一稿", "category": "研究", "tags": ["Vue"], "visibility": "draft"}

    def create(self, **changes):
        result = self.alice.post("/api/articles/", {**self.form, **changes}, format="json")
        self.assertEqual(result.status_code, 201, result.content)
        return "/api/articles/%d/" % result.json()["id"]

    def upload(self, raw):
        return self.alice.post("/api/article-images/", {"image": SimpleUploadedFile("figure.png", raw, "image/png")}, format="multipart")

    def test_history_conflict_withdraw_and_restore(self):
        url = self.create()
        edit = {**self.form, "body":"出版稿", "visibility":"public", "base_version":1}
        self.assertEqual(self.alice.put(url, edit, format="json").json()["version"], 2)
        self.assertEqual(self.alice.put(url, edit, format="json").status_code, 409)
        self.assertEqual(self.alice.post(url+"withdraw/", {"base_version":1}, format="json").status_code, 409)
        self.assertEqual(self.guest.get(url).json()["body"], "出版稿")
        for suffix in ["versions/", "versions/1/"]:
            self.assertEqual(self.bob.get(url+suffix).status_code, 404)
        self.assertEqual(self.bob.post(url+"withdraw/", {}, format="json").status_code, 404)
        self.assertEqual(self.alice.get(url+"versions/").json()["count"], 1)
        self.assertEqual(self.alice.post(url+"withdraw/", {"base_version":2}, format="json").json()["version"], 3)
        self.assertEqual(self.guest.get(url).status_code, 404)
        old = self.alice.get(url+"versions/1/").json()
        restored = self.alice.put(url, {**old, "base_version":3}, format="json")
        self.assertEqual(restored.json()["version"], 4)
        self.assertEqual(self.alice.get(url).json()["body"], "第一稿")
        self.assertEqual(self.alice.put(url, {**old, "base_version":4}, format="json").json()["version"], 4)
        self.assertEqual(self.alice.get(url+"versions/2/").json()["body"], "出版稿")
        self.assertEqual(self.alice.delete(url).status_code, 204)
        self.assertEqual(self.alice.get(url+"versions/").status_code, 404)

    def test_image_validation_and_visibility_across_articles(self):
        self.assertEqual(self.upload(b"invalid image").status_code, 400)
        self.assertEqual(self.upload(b"0" * (4 * 1024 * 1024 + 1)).status_code, 400)
        large = BytesIO()
        Image.new("1", (4001, 4000)).save(large, "PNG")
        self.assertEqual(self.upload(large.getvalue()).status_code, 400)
        stream = BytesIO()
        Image.new("RGB", (2000, 120), "blue").save(stream, "PNG")
        upload = self.upload(stream.getvalue())
        self.assertEqual(upload.status_code, 201)
        self.assertEqual(self.upload(stream.getvalue()).status_code, 200)
        img = upload.json()
        file = self.alice.get(img["url"])
        self.assertEqual(Image.open(BytesIO(file.content)).size, (1920, 115))
        self.assertEqual(file["X-Content-Type-Options"], "nosniff")
        self.assertEqual(self.guest.get(img["url"]).status_code, 404)
        url = self.create(cover=img["id"], visibility="public")
        self.assertEqual(self.guest.get(img["url"]).status_code, 200)
        self.assertTrue(self.guest.get(url).json()["verified"])
        inline = "![图](" + img["url"] + ")"
        for fields in [{"body":inline}, {"cover":img["id"]}]:
            denied = self.bob.post("/api/articles/", {**self.form, **fields}, format="json")
            self.assertEqual(denied.status_code, 400)
        second = self.create(body=inline, visibility="public")
        self.alice.post(url + "withdraw/", {}, format="json")
        self.assertEqual(self.bob.get(img["url"]).status_code, 200)
        self.alice.delete(second)
        self.assertEqual(self.bob.get(img["url"]).status_code, 404)
        self.assertEqual(self.alice.get(img["url"]).status_code, 200)

    def test_cross_user_replies_remain_bound_to_article(self):
        url = self.create(visibility="public")
        second = self.create(visibility="public")
        parent = self.bob.post(url+"comments/", {"text":"读者提问"}, format="json").json()["id"]
        reply = {"text":"作者回复", "parent":parent}
        self.assertEqual(self.alice.post(second+"comments/", reply, format="json").status_code, 404)
        self.assertEqual(self.alice.post(url+"comments/", reply, format="json").status_code, 201)
        rows = self.guest.get(url+"comments/").json()["items"]
        self.assertEqual((rows[0]["parent"], rows[0]["reply_to"]), (parent, "reader"))
        self.assertEqual(self.bob.delete(url + f"comments/{parent}/").status_code, 204)
        self.assertIsNone(self.alice.get(url+"comments/").json()["items"][0]["parent"])
        self.alice.post(url + "withdraw/", {}, format="json")
        self.assertEqual(self.bob.get(url+"comments/").status_code, 404)
        self.assertEqual(self.alice.post(url+"comments/", {"text":"草稿"}, format="json").status_code, 404)
