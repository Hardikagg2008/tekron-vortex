import os
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.getenv("DEBUG", "0") == "1"
SECRET_KEY = os.getenv("SECRET_KEY", "")
PRODUCTION = os.getenv("VERCEL_ENV") == "production"
if PRODUCTION and DEBUG:
    raise RuntimeError("DEBUG is forbidden in production")
if not SECRET_KEY:
    if not DEBUG:
        raise RuntimeError("Set SECRET_KEY or enable DEBUG locally")
    SECRET_KEY = "local-development-only"
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")
    if host.strip()
]
VERCEL = os.getenv("VERCEL") == "1"
if VERCEL and os.getenv("VERCEL_URL"):
    ALLOWED_HOSTS.append(os.environ["VERCEL_URL"])
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "league",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "arena.middleware.SecurityHeadersMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "arena.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "league.presentation.share_meta",
            ]
        },
    }
]
WSGI_APPLICATION = "arena.wsgi.application"
url = urlparse(os.getenv("DATABASE_URL", ""))
if url.scheme in ("postgres", "postgresql"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": url.path[1:],
            "USER": unquote(url.username or ""),
            "PASSWORD": unquote(url.password or ""),
            "HOST": url.hostname,
            "PORT": url.port or 5432,
            "CONN_MAX_AGE": 0,
            "OPTIONS": {"pool": {"min_size": 1, "max_size": int(os.getenv("DB_POOL_SIZE", "8"))}},
        }
    }
    options = DATABASES["default"]["OPTIONS"]
    if VERCEL:
        # Use the provider's pooled PostgreSQL endpoint for serverless instances.
        options.pop("pool", None)
        options["prepare_threshold"] = None
    if "sslmode" in parse_qs(url.query):
        options["sslmode"] = parse_qs(url.query)["sslmode"][0]
    if not DEBUG:
        mode = options.setdefault("sslmode", "require")
        if mode not in ("require", "verify-ca", "verify-full"):
            raise RuntimeError("Production PostgreSQL must use TLS")
elif DEBUG:
    DATABASES = {
        "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "dev.sqlite3"}
    }
else:
    raise RuntimeError("PostgreSQL DATABASE_URL required")
REDIS_URL = os.getenv("REDIS_URL", "")
CACHES = (
    {"default": {"BACKEND": "django_redis.cache.RedisCache", "LOCATION": REDIS_URL}}
    if REDIS_URL
    else {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
# Keep anonymous landing HTML close to the worker without a Redis round trip.
CACHES["landing"] = {
    "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    "LOCATION": "landing",
    "TIMEOUT": 15,
    "OPTIONS": {"MAX_ENTRIES": 16},
}
CACHE_LANDING = not DEBUG
CELERY_BROKER_URL = REDIS_URL or "memory://"
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"
DATA_UPLOAD_MAX_NUMBER_FIELDS = 100
DATA_UPLOAD_MAX_NUMBER_FILES = 0
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SECURE_SSL_REDIRECT = not DEBUG
SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
CSRF_TRUSTED_ORIGINS = (
    os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",") if os.getenv("CSRF_TRUSTED_ORIGINS") else []
)
EMAIL_ENABLED = os.getenv("EMAIL_ENABLED", "0") == "1"
EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend"
    if DEBUG
    else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = os.getenv("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "1") == "1"
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "Tekron Vortex <noreply@localhost>")
PUBLIC_URL = os.getenv("PUBLIC_URL", "http://localhost:8000").rstrip("/")
# Keep the existing integration host available for the club's Apps Script.
OAUTH_HOSTS = ()
if PRODUCTION:
    OAUTH_HOSTS = ("www.tekronesports.online", "tekron-vortex.vercel.app")
    PUBLIC_URL = "https://" + OAUTH_HOSTS[0]
    ALLOWED_HOSTS.extend((*OAUTH_HOSTS, "tekronesports.online"))
    CSRF_TRUSTED_ORIGINS.extend([PUBLIC_URL, "https://tekronesports.online"])

ADMIN_ALLOWED_IPS = [
    ip.strip() for ip in os.getenv("ADMIN_ALLOWED_IPS", "").split(",") if ip.strip()
]
SHEET_ID = os.getenv("SHEET_ID", "")
GOOGLE_APPLICATION_CREDENTIALS = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")
CELERY_BEAT_SCHEDULE = {"drain": {"task": "league.tasks.drain_jobs", "schedule": 5.0}}
LOAD_TEST_RATE_MULTIPLIER = int(os.getenv("LOAD_TEST_RATE_MULTIPLIER", "1"))
if LOAD_TEST_RATE_MULTIPLIER != 1 and (
    not DEBUG or VERCEL or os.getenv("ISOLATED_LOAD_TEST") != "1"
):
    raise RuntimeError("Rate limit override requires ISOLATED_LOAD_TEST=1")
# Optional paths relative to STATIC_URL. Leave empty to use the procedural scene.
CINEMA_VIDEO_WEBM = os.getenv("CINEMA_VIDEO_WEBM", "")
CINEMA_VIDEO_MP4 = os.getenv("CINEMA_VIDEO_MP4", "")
CINEMA_POSTER = os.getenv("CINEMA_POSTER", "league/skyline.svg")

TURNSTILE_SITE_KEY = os.getenv("TURNSTILE_SITE_KEY", "").strip()
TURNSTILE_SECRET_KEY = os.getenv("TURNSTILE_SECRET_KEY", "").strip()
if PRODUCTION and not TURNSTILE_SITE_KEY:
    raise RuntimeError("Production requires Turnstile keys")
if bool(TURNSTILE_SITE_KEY) != bool(TURNSTILE_SECRET_KEY):
    raise RuntimeError("Configure both Turnstile keys or leave both unset.")

GOOGLE_ADMIN_CLIENT_ID = os.getenv("GOOGLE_ADMIN_CLIENT_ID", "").strip()
GOOGLE_ADMIN_CLIENT_SECRET = os.getenv("GOOGLE_ADMIN_CLIENT_SECRET", "").strip()
# Public OAuth client ID of the club's Apps Script, separate from browser sign-in.
SHEET_SCRIPT_AUDIENCE = os.getenv(
    "SHEET_SCRIPT_AUDIENCE",
    "210877729731-nanv7p5dl9r18d4vcgjp7ruj2nhghbcj.apps.googleusercontent.com"
    if os.getenv("VERCEL_ENV") == "production"
    else "",
).strip()
