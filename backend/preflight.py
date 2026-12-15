"""Report all checks, allowing only the operator's explicit HSTS rollout scope."""

import os
import django
from django.conf import settings
from django.core.checks import WARNING, run_checks

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "hub.settings")
django.setup()
if not settings.PRODUCTION:
    raise SystemExit("Production settings required")
advisories = {
    "host": {"security.W005", "security.W021"},
    "subdomains": {"security.W021"},
    "preload": set(),
}
issues = run_checks(include_deployment_checks=True)
for issue in issues:
    print(issue, flush=True)
if any(i.level >= WARNING and i.id not in advisories[settings.HSTS_POLICY] for i in issues):
    raise SystemExit("Deployment checks failed")
print("Deployment checks passed for HSTS policy", settings.HSTS_POLICY)
