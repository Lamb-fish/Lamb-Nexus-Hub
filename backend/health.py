"""Container-local HTTPS proxy health probe, with no outbound connections."""

import os
from http.client import HTTPConnection

conn = HTTPConnection("127.0.0.1", 8000, timeout=3)
conn.request(
    "GET", "/api/session/", headers={"Host": os.environ["HUB_HOST"], "X-Forwarded-Proto": "https"}
)
response = conn.getresponse()
if response.status != 200 or not response.getheader("Strict-Transport-Security"):
    raise SystemExit(1)
conn.close()
