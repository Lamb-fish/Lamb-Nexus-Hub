import base64
import json
import hashlib
from datetime import timezone
import os
import secrets
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidSignature


def key(name):
    value = base64.b64decode(os.environ[name], validate=True)
    if len(value) != 32:
        raise ValueError(f"{name} requires a base64-encoded 32-byte key")
    return value


def seal(text, context):
    nonce = secrets.token_bytes(12)
    return nonce + AESGCM(key("HUB_ENCRYPTION_KEY")).encrypt(nonce, text.encode(), context.encode())


def unseal(blob, context):
    data = bytes(blob)
    return AESGCM(key("HUB_ENCRYPTION_KEY")).decrypt(data[:12], data[12:], context.encode()).decode()


def legacy_payload(article, body):
    return json.dumps(
        {
            "id": article.pk,
            "author": article.author_id,
            "title": article.title,
            "category": article.category,
            "tags": article.tags,
            "visibility": article.visibility,
            "body": body,
            **({"cover": str(article.cover_id)} if article.cover_id else {}),
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()


def canonical(value):
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf8")


def document(article, body):
    stamp = article.published_at
    return {
        "protocol": "LNH-Ed25519-1",
        "article": article.pk,
        "author": article.author_id,
        "version": article.version,
        "title": article.title,
        "body_sha256": hashlib.sha256(body.encode()).hexdigest(),
        "published_at": stamp.astimezone(timezone.utc).isoformat(timespec="microseconds")
        if stamp
        else None,
        "visibility": article.visibility,
        "category": article.category,
        "tags": article.tags,
        "cover": str(article.cover_id) if article.cover_id else None,
    }


def trusted_keys():
    active = Ed25519PrivateKey.from_private_bytes(key("HUB_SIGNING_KEY")).public_key().public_bytes_raw()
    return [
        base64.b64encode(active).decode(),
        *filter(None, os.getenv("HUB_PAST_SIGNING_PUBLIC_KEYS", "").split(",")),
    ]


def verify_bytes(public_key, signature, message):
    try:
        public = Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key, validate=True))
        public.verify(base64.b64decode(signature, validate=True), message)
    except (ValueError, InvalidSignature):
        return False
    return True


def check(public_key, signature, message):
    if public_key not in trusted_keys():
        from .column_keys import genuine
        from .models import ColumnKey
        try:
            author = json.loads(message)["author"]
        except (ValueError, KeyError, TypeError):
            return False
        if type(author) is not int or not 0 < author < 2**63:
            return False
        record = ColumnKey.objects.filter(author_id=author, public_key=public_key).first()
        if not record or not genuine(record):
            return False
    return verify_bytes(public_key, signature, message)


def sign(article, body):
    from .models import SignedVersion

    from .common import is_official
    from .column_keys import load_key
    if is_official(article.author):
        private = load_key(article.author.column_keys.filter(active=True).first())
    else:
        private = Ed25519PrivateKey.from_private_bytes(key("HUB_SIGNING_KEY"))
    doc = document(article, body)
    article.signature = base64.b64encode(private.sign(canonical(doc))).decode()
    article.public_key = base64.b64encode(private.public_key().public_bytes_raw()).decode()
    SignedVersion.objects.create(
        article=article,
        version=article.version,
        document=doc,
        public_key=article.public_key,
        signature=article.signature,
    )


def verified(article, body):
    return check(article.public_key, article.signature, canonical(document(article, body)))
