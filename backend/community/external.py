"""Validate outbound links locally. No network resolution or remote previews."""
from ipaddress import ip_address
import re
from urllib.parse import urlsplit, urlunsplit

from rest_framework.exceptions import ValidationError

OWNER_URL = "https://lamb-fish.github.io/"


def external_url(value):
    if not value:
        return value
    try:
        parts = urlsplit(value)
        host = (parts.hostname or "").rstrip(".").encode("idna").decode().lower()
        port = parts.port
    except (UnicodeError, ValueError):
        raise ValidationError("网址格式错误")
    if (parts.scheme not in ("http", "https") or parts.username is not None
            or re.search(r"[\s\\\x00-\x1f\x7f]", value) or not host or "%" in host or port == 0):
        raise ValidationError("请输入不含账号或密码的 HTTP 或 HTTPS 网址")
    try:
        address = ip_address(host)
    except ValueError:
        if ("." not in host or host.endswith((".localhost", ".local", ".internal", ".home.arpa"))
                or re.fullmatch(r"(?:[0-9]+|0x[0-9a-f]+)", host.split(".")[-1])
                or not re.fullmatch(r"[a-z0-9.-]+", host)):
            raise ValidationError("请填写公开网站域名")
    else:
        if not address.is_global or address.is_multicast:
            raise ValidationError("请填写公开网站地址")
        if address.version == 6:
            host = f"[{host}]"
    if port and port != (443 if parts.scheme == "https" else 80):
        host += f":{port}"
    return urlunsplit((parts.scheme, host, parts.path or "/", parts.query, parts.fragment))
