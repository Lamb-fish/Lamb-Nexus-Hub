"""Atomically update the local keyring. Run with the project virtual environment."""

import argparse
import base64
import os
import re
import secrets
import tempfile
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from dotenv import dotenv_values


def rotate(path, purpose):
    config = dotenv_values(path)
    signing = purpose == "signing"
    active = "HUB_SIGNING_KEY" if signing else "HUB_VAULT_KEK"
    history = "HUB_PAST_SIGNING_PUBLIC_KEYS" if signing else "HUB_PAST_VAULT_KEKS"
    old = base64.b64decode(config[active], validate=True)
    if len(old) != 32:
        raise ValueError("Invalid active key length")
    historical = (
        Ed25519PrivateKey.from_private_bytes(old).public_key().public_bytes_raw() if signing else old
    )
    previous = list(filter(None, (config.get(history) or "").split(",")))
    previous.append(base64.b64encode(historical).decode())
    values = {
        active: base64.b64encode(secrets.token_bytes(32)).decode(),
        history: ",".join(dict.fromkeys(previous)),
    }
    data = path.read_text(encoding="utf8")
    for name, value in values.items():
        pattern = rf"^{name}=.*$"
        if re.search(pattern, data, flags=re.M):
            data = re.sub(pattern, name + "=" + value, data, flags=re.M)
        else:
            data += "\n" + name + "=" + value + "\n"
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".env.rotate-")
    try:
        with os.fdopen(fd, "w", encoding="utf8") as output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("purpose", choices=["signing", "vault"])
    rotate(Path(__file__).resolve().parents[1] / ".env", parser.parse_args().purpose)
