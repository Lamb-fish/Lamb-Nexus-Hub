"""Test clients with the same post-login state as production."""
import secrets
import pyotp

from .common import profile
from .crypto import seal


def staff_login(client, user):
    password = secrets.token_urlsafe(24)
    user.set_password(password)
    user.save(update_fields=["password"])
    credentials = {"username": user.username, "password": password}
    if user.is_superuser:
        secret = pyotp.random_base32()
        p = profile(user)
        p.totp = seal(secret, f"totp:{user.pk}")
        p.save(update_fields=["totp"])
        credentials["code"] = pyotp.TOTP(secret).now()
    response = client.post("/api/auth/login/", credentials, format="json")
    assert response.status_code == 200 and response.data["user"]["id"] == user.pk
