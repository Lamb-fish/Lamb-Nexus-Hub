import os
import time

SERVICE_START = time.monotonic()
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
MODE = os.getenv("HUB_ENV", "development")
if MODE not in {"development", "production"}:
    raise ImproperlyConfigured("Invalid HUB_ENV")
PRODUCTION = MODE == "production"
if PRODUCTION:
    # The production container receives only read-only files. Never fall back to a developer .env.
    from dotenv import dotenv_values

    secret_dir = Path("/run/secrets")
    values = dotenv_values(secret_dir / "api_env", interpolate=False)
    for name in ("DJANGO_SECRET_KEY", "HUB_SIGNING_KEY", "HUB_ENCRYPTION_KEY", "HUB_VAULT_KEK",
                 "HUB_PAST_SIGNING_PUBLIC_KEYS", "HUB_PAST_VAULT_KEKS"):
        os.environ[name] = values.get(name) or ""
    os.environ["POSTGRES_PASSWORD"] = (secret_dir / "db_app").read_text().strip()
    if not os.environ["POSTGRES_PASSWORD"] or len(os.environ["DJANGO_SECRET_KEY"]) < 50:
        raise ImproperlyConfigured("Missing production secrets")
else:
    load_dotenv(ROOT / ".env")
COLUMN_KEY_DIR = Path("/home/hub/column-keys") if PRODUCTION else Path(
    os.getenv("HUB_COLUMN_KEY_DIR", str(ROOT / ".runtime" / "column-keys"))
)
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = False
HUB_ICP_NUMBER = os.getenv("HUB_ICP_NUMBER", "").strip() if PRODUCTION else ""
TRUST_FRONT_PROXY = os.getenv("TRUST_FRONT_PROXY", "0") == "1"
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
if PRODUCTION:
    import re

    host = os.environ["HUB_HOST"]
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", host):
        raise ImproperlyConfigured("HUB_HOST must be one hostname without scheme or port")
    ALLOWED_HOSTS = [host]
    # Nginx forwards the canonical host and HTTPS port for same-origin CSRF checks.
    CSRF_TRUSTED_ORIGINS = []
    SESSION_COOKIE_NAME = "__Host-lnh-session"
    CSRF_COOKIE_NAME = "__Host-lnh-csrf"
    SESSION_COOKIE_DOMAIN = CSRF_COOKIE_DOMAIN = None
    SESSION_COOKIE_PATH = CSRF_COOKIE_PATH = "/"
    SESSION_COOKIE_HTTPONLY = CSRF_COOKIE_HTTPONLY = True
    TRUST_FRONT_PROXY = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = int(os.environ["HUB_HSTS_SECONDS"])
    if not 1 <= SECURE_HSTS_SECONDS <= 63072000:
        raise ImproperlyConfigured("Invalid HSTS duration")
    HSTS_POLICY = os.getenv("HUB_HSTS_POLICY", "host")
    if HSTS_POLICY not in ("host", "subdomains", "preload"):
        raise ImproperlyConfigured("Invalid HSTS policy")
    SECURE_HSTS_INCLUDE_SUBDOMAINS = HSTS_POLICY in ("subdomains", "preload")
    SECURE_HSTS_PRELOAD = HSTS_POLICY == "preload"
    if SECURE_HSTS_PRELOAD and SECURE_HSTS_SECONDS < 31536000:
        raise ImproperlyConfigured("Preload requires at least a year of HTTPS")
    LOGGING = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {"safe": {"()": "hub.log.SafeFormatter"}},
        "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "safe"}},
        "loggers": {"django": {"handlers": ["console"], "level": "WARNING", "propagate": False}},
        "root": {"handlers": ["console"], "level": "WARNING"},
    }
INSTALLED_APPS = [
    "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "django.contrib.admin", "django.contrib.messages", "django.contrib.staticfiles",
    "rest_framework", "community",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "community.security.SecurityMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
STATIC_URL = "/maintenance/static/"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
ROOT_URLCONF = "hub.urls"
WSGI_APPLICATION = "hub.wsgi.application"
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": os.getenv("POSTGRES_DB", "lambhub"),
    "USER": os.getenv("POSTGRES_USER", "lambhub"),
    "PASSWORD": os.environ["POSTGRES_PASSWORD"],
    "HOST": os.getenv("POSTGRES_HOST", "127.0.0.1"),
    "PORT": os.getenv("POSTGRES_PORT", "55432"),
}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher"]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + name}
    for name in ["UserAttributeSimilarityValidator", "MinimumLengthValidator",
                 "CommonPasswordValidator", "NumericPasswordValidator"]
]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "zh-hans"
USE_TZ = True
TIME_ZONE = "Asia/Shanghai"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = PRODUCTION or os.getenv("COOKIE_SECURE", "0") == "1"
CSRF_FAILURE_VIEW = "community.accounts.csrf_failure"
SESSION_ENGINE = "community.sessions"
SESSION_COOKIE_SAMESITE = "Lax"
SECURE_CONTENT_TYPE_NOSNIFF = True
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["community.parsers.ObjectJSONParser"],
}
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
