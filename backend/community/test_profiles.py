from datetime import timedelta
from io import BytesIO
import json
import re

from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import resolve
from django.utils import timezone
from rest_framework.test import APIClient

from .common import User
from .models import Attempt, Audit, Profile


class AccountContractTests(TestCase):
    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.secret = "local-Notebook.52-Reader"
        self.csrf = self.client.get("/api/session/").json()["csrf"]

    def send(self, method, path, data, csrf=None):
        return getattr(self.client, method)(path, data, format="json",
                                           HTTP_X_CSRFTOKEN=csrf or self.csrf)

    def register(self, username="alice"):
        response = self.send("post", "/api/auth/register/", {"username": username, "password": self.secret})
        self.assertEqual(response.status_code, 200, response.content)
        self.csrf = response.json()["csrf"]
        return response.json()["user"]

    def test_registration_creates_blog_and_session_rotation(self):
        self.assertEqual(self.client.get("/api/account/").status_code, 403)
        self.assertEqual(self.client.post("/api/auth/login/", {}, format="json").status_code, 403)
        old_csrf = self.csrf
        user = self.register()
        self.assertEqual(user["role"], "member")
        self.assertTrue(Profile.objects.filter(user_id=user["id"]).exists())
        self.assertEqual(self.client.get("/api/blogs/alice/").json()["name"], "alice")
        self.assertEqual(self.send("patch", "/api/account/", {"bio":"old token"}, old_csrf).status_code, 403)
        old_session = self.client.cookies["sessionid"].value
        self.assertEqual(self.send("post", "/api/auth/logout/", {}).status_code, 200)
        other = APIClient()
        other.cookies["sessionid"] = old_session
        self.assertIsNone(other.get("/api/session/").json()["user"])

    def test_profile_links_and_legacy_update(self):
        self.register()
        account = "/api/account/"
        for data in [{"role":"admin"}, {"is_staff": True}, {"github_url":"https://example.org/profile"},
                     {"blog_url":"ftp://example.org/file"}, {"blog_url":"https://user@example.org/"}]:
            self.assertEqual(self.send("patch", account, data).status_code, 400, data)
        self.assertEqual(self.send("patch", account, {"nickname":"展示名","blog_url":"https://example.org/"}).status_code, 200)
        response = self.send("put", account, {"bio":"新的简介","theme":"Garden"}).json()
        self.assertEqual(response["nickname"], "展示名")
        public = self.client.get("/api/blogs/alice/").json()
        self.assertEqual(public["blog_url"], "https://example.org/")
        self.assertNotIn("two_factor", public)
        self.assertNotIn("role", public)
        self.assertEqual(self.send("post", "/api/auth/register/", {"username":"other","password":self.secret,"is_superuser":True}).status_code, 400)

    def test_invalid_request_shape_is_a_client_error(self):
        self.register()
        for path in ("/api/account/totp/", "/api/auth/login/"):
            self.assertEqual(self.send("post", path, ["invalid"]).status_code, 400)

    def test_avatar_validation_replacement_and_removal(self):
        self.register()
        def upload(raw):
            file = SimpleUploadedFile("photo.png", raw, "image/png")
            return self.client.put("/api/account/avatar/", {"avatar":file}, format="multipart", HTTP_X_CSRFTOKEN=self.csrf)
        self.assertEqual(upload(b"invalid image").status_code, 400)
        data = BytesIO()
        Image.new("RGB", (512, 256), "blue").save(data, "PNG")
        first = upload(data.getvalue())
        self.assertEqual(first.status_code, 200)
        url = first.json()["avatar_url"]
        pic = self.client.get(url, HTTP_ACCEPT="image/jpeg")
        self.assertEqual(Image.open(BytesIO(pic.content)).size, (256, 128))
        self.assertEqual(upload(b"0" * (769 * 1024)).status_code, 400)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.send("delete", "/api/account/avatar/", {}).json()["avatar_url"], "")
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_login_throttle_and_expiry(self):
        self.register()
        self.csrf = self.send("post", "/api/auth/logout/", {}).json()["csrf"]
        for _ in range(15):
            self.assertEqual(self.send("post", "/api/auth/login/", {"username":"alice","password":"wrong"}).status_code, 400)
        data = {"username":"alice","password":self.secret}
        denied = self.send("post", "/api/auth/login/", data)
        self.assertEqual(denied.status_code, 429)
        self.assertGreater(int(denied.headers["Retry-After"]), 0)
        Attempt.objects.update(window=timezone.now()-timedelta(minutes=11))
        self.assertEqual(self.send("post", "/api/auth/login/", data).json()["user"]["name"], "alice")

    def test_roles_and_object_permissions(self):
        target = User.objects.create_user("regular")
        admin = User.objects.create_superuser("admin")
        other = APIClient()
        other.force_login(target)
        endpoint = f"/api/admin/members/{target.pk}/role/"
        self.assertEqual(other.put(endpoint, {"role":"moderator"}, format="json").status_code, 403)
        root = APIClient()
        from .testing import staff_login
        staff_login(root, admin)
        self.assertEqual(root.put(endpoint, {"role":"moderator"}, format="json").json()["role"], "moderator")
        self.assertEqual(other.get("/api/admin/").status_code, 200)
        self.assertEqual(other.get("/api/admin/members/").status_code, 403)
        self.assertEqual(root.put(endpoint, {"role":"admin"}, format="json").status_code, 400)
        protected = f"/api/admin/members/{admin.pk}/role/"
        self.assertEqual(root.put(protected, {"role":"member"}, format="json").status_code, 403)
        self.assertEqual(root.put(endpoint, {"role":"member"}, format="json").status_code, 200)
        self.assertEqual(other.get("/api/admin/").status_code, 403)
        self.assertTrue(Audit.objects.filter(actor=admin,event="role.member",subject=str(target.pk)).exists())

    def test_openapi_operations_match_routes(self):
        response = self.client.get("/api/openapi.json")
        doc = json.loads(b"".join(response.streaming_content))
        self.assertEqual(doc["openapi"], "3.1.1")
        ids = set()
        for path, operations in doc["paths"].items():
            sample = re.sub(r"\{(pk|cid|number)\}", "1", path).replace("{name}", "alice").replace("{digest}", "abcdef").replace("{image_id}", "12345678-1234-1234-1234-123456789012")
            view = resolve("/api" + sample).func
            if hasattr(view, "cls"):
                methods = set(view.cls.http_method_names) - {"head", "options"}
                self.assertEqual(methods, set(operations), path)
            for op in operations.values():
                self.assertNotIn(op["operationId"], ids)
                ids.add(op["operationId"])
        for ref in re.findall(r'"\$ref": "#/components/schemas/([^"]+)"', json.dumps(doc)):
            self.assertIn(ref, doc["components"]["schemas"])
