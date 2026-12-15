"""Run from the project virtual environment. All keys and inputs are disposable."""

import csv
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from importlib.metadata import version
from pathlib import Path

import bcrypt
from argon2.low_level import Type, hash_secret_raw
from cryptography.hazmat.backends.openssl.backend import backend
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, ed25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.keywrap import aes_key_wrap, aes_key_unwrap

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/validation"
if os.getenv("HUB_RECHECK") == "1":
    OUT /= "recheck"
OUT.mkdir(exist_ok=True, parents=True)
sys.path.insert(0, str(ROOT / "backend"))
from community.crypto import canonical  # noqa: E402 - import the application's canonical encoder


def command(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()


env = {
    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    "system": platform.platform(),
    "python": sys.version,
    "openssl": backend.openssl_version_text(),
    "cpu": command("powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).Name"),
    "threads": os.cpu_count(),
    "ram_bytes": int(
        command(
            "powershell",
            "-NoProfile",
            "-Command",
            "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory",
        )
    ),
    "versions": {
        p: version(p)
        for p in [
            "Django",
            "djangorestframework",
            "psycopg",
            "cryptography",
            "argon2-cffi",
            "bcrypt",
            "django-otp",
        ]
    },
    "node": command("node", "-v"),
    "docker": command("docker", "version", "--format", "{{.Server.Version}}"),
    "postgres": command(
        "docker", "compose", "-p", "lambnexushub", "exec", "-T", "db", "postgres", "--version"
    ),
    "timer": str(time.get_clock_info("perf_counter")),
}
(OUT / "environment.json").write_text(json.dumps(env, indent=2), encoding="utf8")
rows = []


def sample(name, operation, size, func, repeats=40, batch=25):
    for run in range(-2, repeats):
        start = time.perf_counter_ns()
        for _ in range(batch):
            func()
        elapsed = time.perf_counter_ns() - start
        if run >= 0:
            rows.append([name, operation, size, run, batch, elapsed, elapsed / batch / 1000])


password = os.urandom(24)
salt = os.urandom(16)
bsalt = bcrypt.gensalt(rounds=12)
for name, func in [
    ("PBKDF2-SHA256", lambda: hashlib.pbkdf2_hmac("sha256", password, salt, 600000, 32)),
    ("bcrypt", lambda: bcrypt.hashpw(password, bsalt)),
    ("Argon2id", lambda: hash_secret_raw(password, salt, 2, 102400, 8, 32, Type.ID)),
]:
    sample(name, "derive", len(password), func, 12, 1)

ecc = ec.generate_private_key(ec.SECP256R1())
ed = ed25519.Ed25519PrivateKey.generate()
p256 = ecc.public_key()
pub = ed.public_key()
algorithm = ec.ECDSA(hashes.SHA256())
msg = os.urandom(384)
for name, sign, verify in [
    ("ECDSA-P256", lambda: ecc.sign(msg, algorithm), lambda sig: p256.verify(sig, msg, algorithm)),
    ("Ed25519", lambda: ed.sign(msg), lambda sig: pub.verify(sig, msg)),
]:
    sig = sign()
    sample(name, "sign", len(msg), sign)
    sample(name, "verify", len(msg), lambda: verify(sig))

kek = os.urandom(32)
aad = canonical(["LNH-private-v1", 42, 1, 3])
for size in [1024, 16384, 65536]:
    body = "x" * size
    payload = body.encode()
    fields = {"title": "Study", "summary": "notes", "body": body}
    for bits in [128, 256]:
        cipher = AESGCM(AESGCM.generate_key(bits))
        iv = os.urandom(12)
        encrypted = cipher.encrypt(iv, payload, aad)
        assert cipher.decrypt(iv, encrypted, aad) == payload
        nonces = iter(os.urandom(12) for _ in range(2000))
        name = f"AES-{bits}-GCM"
        sample(name, "encrypt", size, lambda: cipher.encrypt(next(nonces), payload, aad))
        sample(name, "decrypt", size, lambda: cipher.decrypt(iv, encrypted, aad))

    def prepared():
        return canonical(
            {
                "protocol": "LNH-Ed25519-1",
                "article": 42,
                "author": 1,
                "version": 3,
                "visibility": "public",
                "published_at": "2026-12-15T00:00:00.000000+00:00",
                "title": "Study",
                "body_sha256": hashlib.sha256(body.encode()).hexdigest(),
                "category": "Bench",
                "tags": [],
                "cover": None,
            }
        )

    def envelope():
        dek = os.urandom(32)
        nonce = os.urandom(12)
        return aes_key_wrap(kek, dek), nonce, AESGCM(dek).encrypt(nonce, canonical(fields), aad)

    wrapped, nonce, ciphertext = envelope()

    def read():
        return json.loads(AESGCM(aes_key_unwrap(kek, wrapped)).decrypt(nonce, ciphertext, aad))

    assert read() == fields
    for name, func in [
        ("digest+encode", prepared),
        ("digest+encode+sign", lambda: ed.sign(prepared())),
        ("encode", lambda: canonical(fields)),
        ("envelope", envelope),
        ("open", read),
    ]:
        sample(name, "pipeline", size, func)
with (OUT / "crypto.csv").open("w", newline="", encoding="utf8") as f:
    writer = csv.writer(f)
    writer.writerow(["algorithm", "operation", "bytes", "round", "batch", "elapsed_ns", "us_per_op"])
    writer.writerows(rows)
print(len(rows), "batch observations")
