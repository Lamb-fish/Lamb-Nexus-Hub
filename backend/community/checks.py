"""Validate the keyring before running migrations or serving local traffic."""

import base64
import os

from django.core.checks import Error, Tags, register


@register(Tags.security)
def check_keyring(app_configs, **kwargs):
    errors = []
    seen = set()
    for name in (
        "HUB_SIGNING_KEY",
        "HUB_ENCRYPTION_KEY",
        "HUB_VAULT_KEK",
        "HUB_PAST_SIGNING_PUBLIC_KEYS",
        "HUB_PAST_VAULT_KEKS",
    ):
        raw = os.getenv(name, "")
        values = filter(None, raw.split(",")) if name.startswith("HUB_PAST_") else [raw]
        for encoded in values:
            try:
                material = base64.b64decode(encoded, validate=True)
                if len(material) != 32:
                    raise ValueError
            except ValueError:
                errors.append(Error(f"{name} 需要 Base64 编码的 32 字节密钥", id="community.E001"))
                continue
            if material in seen:
                errors.append(
                    Error(f"{name} 与其他密钥配置重复，请检查用途和历史记录", id="community.E002")
                )
            seen.add(material)
    return errors
