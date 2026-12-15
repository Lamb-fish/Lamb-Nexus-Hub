"""Create an isolated deployment directory. No secrets are printed or replaced."""

import argparse
import base64
import ipaddress
import os
from pathlib import Path
import re
import secrets
from datetime import datetime, timedelta, timezone

ROOT = Path(__file__).resolve().parents[1]


def directory(drill):
    return ROOT / ".runtime" / ("drill" if drill else "production")


def write(path, value, exposed=False):
    with path.open("x", encoding="utf8", newline="\n") as f:
        f.write(value)
    # Docker Compose implements file secrets as bind mounts. Only the selected file
    # is exposed inside each container. Its host parent remains owner-only.
    if os.name != "nt":
        path.chmod(0o444 if exposed else 0o600)


def local_cert(folder):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=7))
        .add_extension(
            x509.SubjectAlternativeName(
                [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
            ),
            critical=False,
        )
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(key, hashes.SHA256())
    )
    pem = serialization.Encoding.PEM
    write(
        folder / "privkey.pem",
        key.private_bytes(pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode(),
    )
    write(folder / "fullchain.pem", cert.public_bytes(pem).decode())


def create(drill, host):
    if drill:
        host = "localhost"
    elif not host or not re.fullmatch(r"(?:[a-z0-9][a-z0-9-]*\.)+[a-z]{2,63}", host):
        raise SystemExit("Provide --host with a lowercase DNS name")
    dest = directory(drill)
    dest.mkdir(parents=True, mode=0o700, exist_ok=False)
    (dest / "tls").mkdir(mode=0o700)
    (dest / "backups").mkdir(mode=0o700)
    if drill:
        local_cert(dest / "tls")
    for name in ["db_app", "db_admin"]:
        write(dest / name, secrets.token_urlsafe(48), True)
    write(dest / "backup.key", base64.b64encode(secrets.token_bytes(32)).decode())
    keys = {"DJANGO_SECRET_KEY": secrets.token_urlsafe(64)}
    for name in ("HUB_SIGNING_KEY", "HUB_ENCRYPTION_KEY", "HUB_VAULT_KEK"):
        keys[name] = base64.b64encode(secrets.token_bytes(32)).decode()
    write(dest / "api.env", "".join(f"{name}={value}\n" for name, value in keys.items()), True)
    config = {
        "HUB_PROJECT": "lnh-drill" if drill else "lnh-production",
        "HUB_DIR": "./" + dest.relative_to(ROOT).as_posix(),
        "HUB_HOST": host,
        "HUB_BIND": "127.0.0.1",
        "HUB_HTTP_PORT": 18080 if drill else 80,
        "HUB_HTTPS_PORT": 18443 if drill else 443,
        "HUB_PORT_SUFFIX": ":18443" if drill else "",
        "HUB_HSTS_POLICY": "host",
        "HUB_HSTS_SECONDS": 300 if drill else 3600,
        "HUB_DATABASE": "lambhub",
    }
    write(dest / "compose.env", "".join(f"{name}={value}\n" for name, value in config.items()))
    print("Created", dest.relative_to(ROOT))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["init", "rotate-signing", "rotate-vault"])
    parser.add_argument("--host")
    parser.add_argument("--drill", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    if args.action == "init":
        create(args.drill, args.host)
    else:
        from rotate_keys import rotate

        path = directory(args.drill) / "api.env"
        rotate(path, args.action.split("-")[1])
        if os.name != "nt":
            path.chmod(0o444)
        print("Recreate the api service to reload the rotated keyring.")
