"""PostgreSQL backups for compose.production.yaml. Restore only into a new database."""

import argparse
import base64
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
from datetime import datetime, timezone

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from dotenv import dotenv_values

from production import ROOT, directory

HEADER = b"LNH-PG-1"
CHUNK = 1024 * 1024


def stream(src, dst, transform, remaining=None):
    transform.authenticate_additional_data(HEADER)
    while remaining is None or remaining > 0:
        part = src.read(CHUNK if remaining is None else min(remaining, CHUNK))
        if not part:
            if remaining:
                raise ValueError("Truncated archive")
            break
        dst.write(transform.update(part))
        if remaining is not None:
            remaining -= len(part)
    dst.write(transform.finalize())


def backup(dc, db, folder, key):
    name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + secrets.token_hex(4) + ".pgenc"
    target = folder / name
    temp = target.with_suffix(".partial")
    nonce = secrets.token_bytes(12)
    encryptor = Cipher(algorithms.AES(key), modes.GCM(nonce)).encryptor()
    cmd = dc + [
        "exec",
        "-T",
        "db",
        "pg_dump",
        "-U",
        "postgres",
        "-Fc",
        "--no-acl",
        "--no-owner",
        "-d",
        db,
    ]
    try:
        with temp.open("xb") as f, subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
            f.write(HEADER + nonce)
            try:
                stream(proc.stdout, f, encryptor)
            finally:
                proc.stdout.close()
            if proc.wait():
                raise SystemExit("pg_dump failed")
            f.write(encryptor.tag)
            f.flush()
            os.fsync(f.fileno())
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)
    print(target.relative_to(ROOT))


def restore(dc, source, folder, key, target):
    if not re.fullmatch(r"hub_restore_[a-z0-9_]{1,45}", target):
        raise SystemExit("Use a fresh database name beginning with hub_restore_")
    # pg_restore receives no bytes until the entire GCM tag has been verified.
    with tempfile.TemporaryFile(dir=folder) as plain:
        with source.open("rb") as f:
            size = os.fstat(f.fileno()).st_size
            if size <= len(HEADER) + 28 or f.read(len(HEADER)) != HEADER:
                raise SystemExit("Unknown or incomplete archive")
            nonce = f.read(12)
            f.seek(-16, os.SEEK_END)
            tag = f.read(16)
            f.seek(len(HEADER) + 12)
            decryptor = Cipher(algorithms.AES(key), modes.GCM(nonce, tag)).decryptor()
            try:
                stream(f, plain, decryptor, size - len(HEADER) - 28)
            except InvalidTag:
                raise SystemExit("Archive authentication failed before database creation") from None
        plain.seek(0)
        db = dc + ["exec", "-T", "db"]
        subprocess.run(db + ["createdb", "-U", "postgres", "--owner=hub_app", target], check=True)
        subprocess.run(
            db
            + [
                "pg_restore",
                "-U",
                "postgres",
                "--no-owner",
                "--no-acl",
                "--single-transaction",
                "--role=hub_app",
                "-d",
                target,
            ],
            stdin=plain,
            check=True,
        )
    subprocess.run(
        db
        + [
            "psql",
            "-U",
            "postgres",
            "-v",
            "ON_ERROR_STOP=1",
            "-d",
            target,
            "-c",
            "TRUNCATE django_session",
        ],
        check=True,
    )
    api = dc + [
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "-e",
        f"POSTGRES_DB={target}",
        "api",
        "python",
        "manage.py",
    ]
    subprocess.run(api + ["migrate", "--check"], check=True)
    subprocess.run(api + ["verify_storage"], check=True)
    print("Restored and checked", target, "(active database unchanged)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["backup", "restore"])
    parser.add_argument("--drill", action="store_true")
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--target")
    parser.add_argument("--key-file", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    os.chdir(ROOT)
    dest = directory(args.drill)
    config = dest / "compose.env"
    settings = dotenv_values(config)
    expected = "lnh-drill" if args.drill else "lnh-production"
    if settings["HUB_PROJECT"] != expected or any(k in os.environ for k in settings):
        raise SystemExit("Unexpected project or shell overrides. Use the generated compose.env only.")
    dc = [
        "docker",
        "compose",
        "-p",
        expected,
        "--env-file",
        str(config),
        "-f",
        "compose.production.yaml",
    ]
    key = base64.b64decode((args.key_file or dest / "backup.key").read_text().strip(), validate=True)
    if len(key) != 32:
        raise SystemExit("Invalid backup key")
    if args.action == "backup":
        backup(dc, settings["HUB_DATABASE"], dest / "backups", key)
    elif args.archive and args.target:
        restore(dc, args.archive, dest / "backups", key, args.target)
    else:
        parser.error("restore needs --archive and --target")
