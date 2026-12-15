import time
import base64
from django_otp.oath import TOTP
from .security import binding, issue

import pyotp
from django.contrib.auth import update_session_auth_hash
from django.db import transaction
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .common import account, audit, profile
from .crypto import seal, unseal
from .models import Profile
from .permissions import member
from .throttling import limit


def consume(secret, code, last_step):
    if not isinstance(code, str) or len(code) != 6 or not code.isascii() or not code.isdigit():
        return None
    otp = TOTP(base64.b32decode(secret))
    otp.time = time.time()
    return otp.t() if otp.verify(int(code), tolerance=1, min_t=last_step + 1) else None


@api_view(["POST"])
def configure(request):
    user = member(request)
    limit("totp:" + str(user.pk), 20)
    if not isinstance(request.data.get("password"), str) or not user.check_password(
        request.data["password"]
    ):
        raise ValidationError("请确认当前密码")
    with transaction.atomic():
        profile(user)
        p = Profile.objects.select_for_update().get(user=user)
        context = f"totp:{user.pk}"
        action = request.data.get("action")
        if action == "begin" and not p.totp:
            secret = pyotp.random_base32()
            p.pending_totp = seal(secret, context)
            p.save(update_fields=["pending_totp"])
            audit(user, "totp.begin")
            return Response(binding(user, secret))
        if action == "enable" and p.pending_totp and not p.totp:
            secret = p.pending_totp
        elif action == "disable" and p.totp and not user.is_superuser:
            secret = p.totp
        else:
            raise ValidationError("双因素认证状态不允许此操作")
        code = request.data.get("code", "")
        step = consume(unseal(secret, context), code, p.last_step) if isinstance(code, str) else None
        if step is None:
            return Response({"detail": "动态码无效或已使用"}, status=400)
        p.totp = secret if action == "enable" else b""
        p.pending_totp, p.last_step = b"", step if p.totp else -1
        p.recovery_hashes = []
        codes = issue(p) if p.totp else []
        p.save(update_fields=["totp", "pending_totp", "last_step", "recovery_hashes"])
        # Rotate the account's session authentication hash to invalidate older sessions.
        user.set_password(request.data["password"])
        user.save(update_fields=["password"])
        update_session_auth_hash(request, user)
        audit(user, "totp." + action)
    request.session["factor_user"] = user.pk if p.totp else None
    request.session["confirmed_at"] = time.time()
    return Response({**account(user), "recovery_codes": codes})
