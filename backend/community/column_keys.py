"""Author-bound public certificates and independently generated Ed25519 key files."""
import base64
import hashlib
import os

from django.conf import settings
from django.db import transaction
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from rest_framework.exceptions import APIException

from .crypto import canonical, key, seal, trusted_keys, unseal, verify_bytes
from .models import ColumnKey


class SigningUnavailable(APIException):
    status_code = 503
    default_detail = "栏目签名密钥不可用，写入已取消，请联系管理员"


def binding(author_id, public_key):
    return canonical({"purpose": "LNH-column-Ed25519-1", "author": author_id, "public_key": public_key})


def genuine(record):
    return record.issuer in trusted_keys() and verify_bytes(
        record.issuer, record.certificate, binding(record.author_id, record.public_key)
    )


def key_path(record):
    digest = hashlib.sha256(record.public_key.encode("ascii")).hexdigest()
    return settings.COLUMN_KEY_DIR / f"{record.author_id}-{digest}.key"


def public(private):
    return base64.b64encode(private.public_key().public_bytes_raw()).decode()


def load_key(record):
    if not record or not genuine(record):
        raise SigningUnavailable()
    try:
        raw = unseal(key_path(record).read_bytes(), binding(record.author_id, record.public_key).decode())
        private = Ed25519PrivateKey.from_private_bytes(base64.b64decode(raw, validate=True))
    except (OSError, ValueError, InvalidTag) as exc:
        raise SigningUnavailable() from exc
    if public(private) != record.public_key:
        raise SigningUnavailable()
    return private


@transaction.atomic
def provision(user, *, rotate=False):
    # Serialize grants/rotations for the same account, even on first use.
    type(user).objects.select_for_update().get(pk=user.pk)
    record = ColumnKey.objects.filter(author=user, active=True).first()
    if record and not rotate:
        load_key(record)
        return record
    private = Ed25519PrivateKey.generate()
    issuer = Ed25519PrivateKey.from_private_bytes(key("HUB_SIGNING_KEY"))
    pub = public(private)
    message = binding(user.pk, pub)
    new = ColumnKey(author=user, public_key=pub, issuer=public(issuer),
                    certificate=base64.b64encode(issuer.sign(message)).decode())
    blob = seal(base64.b64encode(private.private_bytes_raw()).decode(), message.decode())
    settings.COLUMN_KEY_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    # The public-key fingerprint makes a leftover from an aborted transaction inert.
    with os.fdopen(os.open(key_path(new), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as f:
        f.write(blob)
        f.flush()
        os.fsync(f.fileno())
    load_key(new)
    if record:
        record.active = False
        record.save(update_fields=["active"])
    new.save()
    return new
