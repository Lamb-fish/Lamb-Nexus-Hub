"""A local-only rehearsal. Trust the generated certificate for this process only."""

from http.client import HTTPConnection, HTTPSConnection
from http.cookies import SimpleCookie
import json
import secrets
import ssl
import subprocess

import pyotp
from dotenv import dotenv_values
from production import ROOT, directory

dest = directory(True)
settings = dotenv_values(dest / "compose.env")
if (
    not __debug__
    or settings["HUB_PROJECT"] != "lnh-drill"
    or settings["HUB_BIND"] != "127.0.0.1"
    or settings.get("HUB_HTTPS_BIND", "127.0.0.1") != "127.0.0.1"
):
    raise SystemExit("Requires local drill configuration and assertions")
ctx = ssl.create_default_context(cafile=str(dest / "tls/fullchain.pem"))
origin = "https://localhost:18443"
cookies = SimpleCookie()
marker = secrets.token_hex(20)
dc = [
    "docker",
    "compose",
    "-p",
    "lnh-drill",
    "--env-file",
    str(dest / "compose.env"),
    "-f",
    "compose.production.yaml",
]


def request(path, data=None, expected=200, csrf=True, *, source=origin):
    conn = HTTPSConnection("localhost", 18443, context=ctx, timeout=10)
    headers = {"Cookie": "; ".join(f"{k}={v.value}" for k, v in cookies.items()), "Origin": source}
    if csrf and "__Host-lnh-csrf" in cookies:
        headers["X-CSRFToken"] = cookies["__Host-lnh-csrf"].value
    payload = None
    if data is not None:
        headers["Content-Type"] = "application/json"
        payload = json.dumps(data).encode()
    conn.request("GET" if data is None else "POST", path, payload, headers)
    res = conn.getresponse()
    body = res.read()
    assert res.status == expected, (path.split("?")[0], res.status)
    assert res.getheader("Strict-Transport-Security") == "max-age=300"
    assert res.getheader("X-Content-Type-Options") == "nosniff"
    if path.startswith("/api/"):
        assert "no-store" in res.getheader("Cache-Control", "")
    for k, v in res.getheaders():
        if k.lower() == "set-cookie":
            cookies.load(v)
    conn.close()
    if res.getheader("Content-Type", "").startswith("application/json"):
        return json.loads(body)
    return body


plain = HTTPConnection("localhost", 18080, timeout=5)
plain.request("GET", "/explore?q=drill")
redirect = plain.getresponse()
assert redirect.status == 308 and redirect.getheader("Location") == origin + "/explore?q=drill"
plain.close()
mismatch = HTTPSConnection("localhost", 18443, context=ctx, timeout=10)
mismatch.request("GET", "/api/session/", headers={"Host": "localhost:443"})
assert mismatch.getresponse().status == 421
mismatch.close()
assert b"Lamb Nexus" in request("/")
assert request("/api/session/")["user"] is None
print("PASS trusted local TLS, canonical 308, HSTS, SPA, session no-store")
credentials = {"username": "drill" + secrets.token_hex(6), "password": secrets.token_urlsafe(32)}
request("/api/auth/register/", credentials, 403, csrf=False)
request("/api/auth/register/", credentials, 403, source="https://localhost")
request("/api/auth/register/", credentials)
for name in ("__Host-lnh-session", "__Host-lnh-csrf"):
    cookie = cookies[name]
    assert cookie["secure"] and cookie["httponly"] and cookie["samesite"] == "Lax"
    assert cookie["path"] == "/" and not cookie["domain"]
assert not {"sessionid", "csrftoken"}.intersection(cookies)
print("PASS canonical host enforcement, cross-port CSRF denial and host-only cookies")
request("/api/auth/logout/", {})
assert request("/api/session/")["user"] is None
assert request("/api/auth/login/", credentials)["user"]["name"] == credentials["username"]
print("PASS CSRF denial, registration, Secure cookies, logout and login")
otp = {"action": "begin", "password": credentials["password"]}
secret = request("/api/account/totp/", otp)["secret"]
request("/api/account/totp/", {**otp, "action": "enable", "code": pyotp.TOTP(secret).now()})
article = request(
    "/api/articles/",
    {"title": "Drill", "body": "Local acceptance", "tags": [], "category": "QA", "visibility": "public"},
    201,
)
assert request(f"/api/articles/{article['id']}/")["verified"]
note = request(
    "/api/private/", {"title": marker, "summary": "QA", "body": marker, "base_version": 0}, 201
)
assert request(f"/api/private/{note['id']}/")["body"] == marker
request("/api/articles/?q=" + marker)
print("PASS TOTP enrollment, verified public article and authenticated private read")
logs = subprocess.check_output(dc + ["logs", "--no-color"], cwd=ROOT)
for value in (
    secret,
    marker,
    credentials["password"],
    cookies["__Host-lnh-session"].value,
    cookies["__Host-lnh-csrf"].value,
):
    assert value.encode() not in logs
assert b'"area":"api"' in logs
print("PASS structured access log, no sampled query, body, credentials or token values")
