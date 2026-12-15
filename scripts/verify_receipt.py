"""Verify exported platform evidence using a separately trusted Ed25519 public key."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


def verify(receipt, trusted_public, body):
    document = receipt["document"]
    if document["protocol"] != "LNH-Ed25519-1" or trusted_public != receipt["public_key"]:
        raise ValueError("Unexpected protocol or signing key")
    canonical = json.dumps(
        document, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()
    if canonical != base64.b64decode(receipt["canonical_base64"], validate=True):
        raise ValueError("Canonical bytes do not match document")
    key = Ed25519PublicKey.from_public_bytes(base64.b64decode(trusted_public, validate=True))
    key.verify(base64.b64decode(receipt["signature"], validate=True), canonical)
    if hashlib.sha256(body).hexdigest() != document["body_sha256"]:
        raise ValueError("Body digest mismatch")
    return document


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("receipt", type=Path)
    p.add_argument("body", type=Path)
    p.add_argument("--public-key", required=True)
    args = p.parse_args()
    try:
        doc = verify(
            json.loads(args.receipt.read_text(encoding="utf8")), args.public_key, args.body.read_bytes()
        )
    except (InvalidSignature, ValueError, KeyError):
        p.exit(1, "Verification failed\n")
    print(f"Verified platform signature for article {doc['article']}, version {doc['version']}")
