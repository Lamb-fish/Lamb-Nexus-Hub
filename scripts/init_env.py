"""Create installation-specific secrets once. Existing configuration is preserved."""
import base64
import os
import secrets
from pathlib import Path

path = Path(__file__).resolve().parents[1] / ".env"


def random_key():
    return base64.b64encode(secrets.token_bytes(32)).decode()


if __name__ == "__main__":
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        from dotenv import dotenv_values
        if not dotenv_values(path).get("HUB_VAULT_KEK"):
            with path.open("a", encoding="utf8") as output:
                output.write("\nHUB_VAULT_KEK=" + random_key() + "\n")
        print("Local configuration ready.")
    else:
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            for name, value in {
                "DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
                "POSTGRES_PASSWORD": secrets.token_urlsafe(32),
                "HUB_VAULT_KEK": random_key(), "HUB_ENCRYPTION_KEY": random_key(), "HUB_SIGNING_KEY": random_key(),
            }.items():
                output.write(f"{name}={value}\n")
        print("Created .env.")
