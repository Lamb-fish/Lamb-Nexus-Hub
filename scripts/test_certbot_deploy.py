"""Exercise the deploy hook on Linux with temporary keys and a simulated Nginx."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest import skipUnless


@skipUnless(sys.platform.startswith("linux") and Path("/usr/bin/openssl").exists(), "Requires Linux and OpenSSL")
def test_hook():
    source = Path(__file__).resolve().parents[1] / "deploy/certbot-deploy.sh"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        host = "renewal.example.org"
        live = root / "live" / host
        tls = root / ".runtime/production/tls"
        live.mkdir(parents=True)
        tls.mkdir(parents=True)
        (tls.parent / "compose.env").write_text(f"HUB_HOST={host}\n")
        hook = root / "hook.sh"
        hook.write_text(
            source.read_text().replace("cd /srv/lamb-hub", 'cd "$TEST_ROOT"')
            .replace("live=/etc/letsencrypt/live/", 'live="$TEST_ROOT"/live/')
        )
        env = dict(os.environ, TEST_ROOT=tmp, RENEWED_LINEAGE=str(live),
                   SSL_CERT_FILE=str(live / "chain.pem"), PATH=f"{tmp}:/usr/bin:/bin")

        def executable(name, script):
            path = root / name
            path.write_text("#!/bin/sh\nset -eu\n" + script)
            path.chmod(0o700)

        # The TLS client sees the certificate installed by the last successful reload.
        executable("openssl", """
if [ "$1" = s_client ]; then cat "$TEST_ROOT/served.pem"; exit 0; fi
exec /usr/bin/openssl "$@"
""")
        executable("curl", 'exit 0\n')
        executable("hub-compose", """
if [ "$5" = "-t" ]; then
    if [ -e reject-once ]; then mv reject-once rejected; exit 1; fi
    exit 0
fi
test "$5" = "-s" && test "$6" = reload
cp .runtime/production/tls/fullchain.pem served.pem
echo reload >> reloads
""")

        def issue():
            subprocess.run(
                ["/usr/bin/openssl", "req", "-x509", "-nodes", "-newkey", "ec",
                 "-pkeyopt", "ec_paramgen_curve:prime256v1", "-days", "7",
                 "-subj", f"/CN={host}", "-addext", f"subjectAltName=DNS:{host}",
                 "-keyout", "privkey.pem", "-out", "cert.pem"],
                cwd=live, check=True, stderr=subprocess.PIPE,
            )
            cert = (live / "cert.pem").read_bytes()
            (live / "chain.pem").write_bytes(cert)
            (live / "fullchain.pem").write_bytes(cert + cert)

        def run(*args, success=True):
            result = subprocess.run(["bash", hook, *args], cwd=root, env=env, capture_output=True)
            assert (result.returncode == 0) == success, result.stderr

        issue()
        for name in ("privkey.pem", "fullchain.pem"):
            shutil.copy(live / name, tls / name)
        shutil.copy(tls / "fullchain.pem", root / "served.pem")
        run("--init")
        previous = (tls / "current").resolve()
        run("--reconcile")
        assert not (root / "reloads").exists()
        issue()
        (root / "reject-once").touch()
        run(success=False)
        assert (root / "rejected").exists()
        assert (tls / "current").resolve() == previous
        assert (root / "served.pem").read_bytes() == (previous / "fullchain.pem").read_bytes()
        run("--reconcile")
        assert (root / "served.pem").read_bytes() == (live / "fullchain.pem").read_bytes()
        assert (tls / "current").resolve() != previous
        shutil.copy(previous / "privkey.pem", live / "privkey.pem")
        run(success=False)
        assert (root / "reloads").read_text().splitlines() == ["reload", "reload"]
        print("PASS unchanged certificate, failed validation rollback, retry, mismatched key rejection")


if __name__ == "__main__":
    test_hook()
