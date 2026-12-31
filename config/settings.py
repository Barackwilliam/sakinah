import os
from pathlib import Path
import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

ON_RENDER = bool(os.getenv("RENDER"))  # Render sets RENDER=true on every service
# Any other host (the DigitalOcean Droplet: deploy/droplet/) sets PRODUCTION=True: the same safe defaults as on Render
LIVE = ON_RENDER or os.getenv("PRODUCTION", "False") == "True"
DEBUG = os.getenv("DEBUG", "False" if LIVE else "True") == "True"
SECRET_KEY = os.getenv("SECRET_KEY", "" if LIVE else "dev-key")
if not SECRET_KEY: raise RuntimeError("Set the SECRET_KEY environment variable.")
ALLOWED_HOSTS = [h.strip() for h in os.getenv("ALLOWED_HOSTS", "*" if DEBUG else "").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() if "://" in o else f"https://{o.strip()}" for o in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]
if os.getenv("RENDER_EXTERNAL_HOSTNAME"):  # the *.onrender.com address
    ALLOWED_HOSTS.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])
    CSRF_TRUSTED_ORIGINS.append(f"https://{os.environ['RENDER_EXTERNAL_HOSTNAME']}")

INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles", "django.contrib.humanize",
    "storages", "core", "dashboard", "members",
]
MIDDLEWARE = [
    "core.middleware.TimingMiddleware",      # Server-Timing header: how long the server itself took
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "core.middleware.GZipPagesMiddleware",   # pages shrink to about a fifth on the wire (static files are pre-compressed by WhiteNoise)
    "django.contrib.sessions.middleware.SessionMiddleware",
    "core.lang.SiteLocaleMiddleware",               # picks the language: the visitor's choice (cookie), else Kiswahili
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.lang.MemberLanguageMiddleware",
    "core.verify.EmailVerifiedMiddleware",
    "core.middleware.AccountTypeMiddleware",   # advertisers stay in their own dashboard, members in theirs     # new accounts confirm their email (code or link) before going further       # a member's saved language follows them to new devices
    "core.middleware.LeavingAccountMiddleware",   # an account waiting to be deleted only sees the page that lets them keep it
    "core.middleware.ProfileGateMiddleware",   # no searching, messages or calls until the profile is complete
    "core.middleware.IdleLogoutMiddleware",    # 5 minutes without a tap or a key: asked, then signed out
    "core.middleware.LastSeenMiddleware",
    "core.middleware.HideDjangoAdminMiddleware",
    "core.middleware.AdminHostMiddleware",     # the dashboard lives on admin.sakinah.co.tz (when ADMIN_HOST is set)
    "core.meta_capi.ClickIdMiddleware",       # keeps a Meta ad click id (?fbclid=) in the _fbc cookie, only when Meta is set up
]
ROOT_URLCONF = "config.urls"
# The admin dashboard on its own address, e.g. admin.sakinah.co.tz. Set ADMIN_HOST on the server only once that address
# points at this site (DNS + Render custom domain); until then the dashboard stays at /dashboard/ on the main address.
ADMIN_HOST = os.getenv("ADMIN_HOST", "").strip().lower()
SITE_URL = (os.getenv("SITE_URL", "").strip() or "https://www.sakinah.co.tz").rstrip("/")   # an empty SITE_URL= in the env file used to leave email links without the address
if ADMIN_HOST:
    if ALLOWED_HOSTS and "*" not in ALLOWED_HOSTS: ALLOWED_HOSTS.append(ADMIN_HOST)
    CSRF_TRUSTED_ORIGINS.append(f"https://{ADMIN_HOST}")
# Django's built-in admin is for the developer only: it lives at a secret path and answers 404 to everyone
# who is not a superuser. Set DJANGO_ADMIN_URL on the server to your own hard-to-guess value.
ADMIN_URL = (os.getenv("DJANGO_ADMIN_URL", "").strip().strip("/") or "devadmin") + "/"   # never empty: that would take over the home page
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"], "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request", "django.template.context_processors.i18n",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
        "core.context.site",
    ]},
}]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"   # production runs ASGI (uvicorn) so live updates can use WebSockets
# Live updates (core/live.py): Redis carries them between server processes; without REDIS_URL they stay in one process.
REDIS_URL = os.getenv("REDIS_URL", "").strip()
CHANNEL_LAYERS = {"default": {"BACKEND": "channels_redis.core.RedisChannelLayer", "CONFIG": {"hosts": [REDIS_URL]}} if REDIS_URL
                  else {"BACKEND": "channels.layers.InMemoryChannelLayer"}}

# --- Supabase Postgres ---
DB_URL = os.getenv("DATABASE_URL", "").strip()
DATABASES = {"default": dj_database_url.parse(DB_URL or f"sqlite:///{BASE_DIR/'db.sqlite3'}",
                                              ssl_require=bool(DB_URL) and os.getenv("DB_SSL", "True") == "True")}
if DATABASES["default"]["ENGINE"].endswith("postgresql"):
    # The site runs on ASGI, where each request may use a new thread: kept-open connections would pile up one per thread.
    # A small shared pool (psycopg 3) keeps connections warm instead; Supabase's session pooler allows only a few clients.
    DATABASES["default"]["CONN_MAX_AGE"] = 0
    DATABASES["default"].setdefault("OPTIONS", {})["pool"] = {"min_size": 1, "max_size": int(os.getenv("DB_POOL_MAX", "8")), "timeout": 20}

# Voice and video calls: a TURN relay lets calls connect on mobile networks. Cloudflare (1,000 GB free a month) or any TURN
# service with fixed credentials (e.g. metered.ca). Without one, calls still work on most Wi-Fi but often fail on mobile data.
CLOUDFLARE_TURN_KEY_ID = os.getenv("CLOUDFLARE_TURN_KEY_ID", "").strip()
CLOUDFLARE_TURN_API_TOKEN = os.getenv("CLOUDFLARE_TURN_API_TOKEN", "").strip()
TURN_URLS = os.getenv("TURN_URLS", "")
TURN_USERNAME = os.getenv("TURN_USERNAME", "")
TURN_CREDENTIAL = os.getenv("TURN_CREDENTIAL", "")

# Payments: Pesapal API 3.0 (live). Keys from the Pesapal merchant dashboard; without them the site uses the manual
# "enter the transaction reference" form instead. PESAPAL_SANDBOX=True points at Pesapal's test server.
PESAPAL_CONSUMER_KEY = os.getenv("PESAPAL_CONSUMER_KEY", "").strip()
PESAPAL_CONSUMER_SECRET = os.getenv("PESAPAL_CONSUMER_SECRET", "").strip()
PESAPAL_SANDBOX = os.getenv("PESAPAL_SANDBOX", "False") == "True"

# Meta Conversions API (core/meta_capi.py): signups and confirmed payments go to Meta for ad measurement.
# Nothing is sent until META_PIXEL_ID (Events Manager dataset id) and META_CAPI_TOKEN are set. META_TEST_EVENT_CODE
# sends to Events Manager > Test events instead. META_CAPI_EXTRA_FIELDS=True also sends gender and date of birth (hashed).
META_PIXEL_ID = os.getenv("META_PIXEL_ID", "").strip()
META_CAPI_TOKEN = os.getenv("META_CAPI_TOKEN", "").strip()
META_TEST_EVENT_CODE = os.getenv("META_TEST_EVENT_CODE", "").strip()
META_CAPI_EXTRA_FIELDS = os.getenv("META_CAPI_EXTRA_FIELDS", "False") == "True"
META_GRAPH_VERSION = os.getenv("META_GRAPH_VERSION", "v24.0").strip()

# Text stamped on every uploaded picture (members, adverts, events, honeymoon, articles). Empty turns it off.
WATERMARK_TEXT = os.getenv("WATERMARK_TEXT", "sakinah.co.tz")

# --- Supabase Storage bucket (S3-compatible) ---
STORAGES = {
    "default": {"BACKEND": "core.storage.WatermarkFileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage" if not DEBUG
                    else "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
REF = os.getenv("SUPABASE_PROJECT_REF", "")
BUCKET = os.getenv("SUPABASE_BUCKET", "nusrah-media")
if REF and os.getenv("SUPABASE_S3_KEY"):
    STORAGES["default"] = {"BACKEND": "core.storage.WatermarkS3Storage"}
    AWS_ACCESS_KEY_ID = os.getenv("SUPABASE_S3_KEY")
    AWS_SECRET_ACCESS_KEY = os.getenv("SUPABASE_S3_SECRET")
    AWS_STORAGE_BUCKET_NAME = BUCKET
    AWS_S3_ENDPOINT_URL = f"https://{REF}.supabase.co/storage/v1/s3"
    AWS_S3_REGION_NAME = os.getenv("SUPABASE_REGION", "eu-central-1")
    AWS_S3_ADDRESSING_STYLE = "path"
    AWS_S3_CUSTOM_DOMAIN = f"{REF}.supabase.co/storage/v1/object/public/{BUCKET}"
    AWS_QUERYSTRING_AUTH = False
    AWS_DEFAULT_ACL = None
else:
    MEDIA_URL = "/media/"; MEDIA_ROOT = Path(os.getenv("MEDIA_ROOT", BASE_DIR / "media"))
    # Without Supabase Storage the app serves uploaded pictures itself, also with DEBUG=False (set SERVE_MEDIA=False to turn off).
    SERVE_MEDIA = os.getenv("SERVE_MEDIA", "True") == "True"

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
LANGUAGE_CODE = "en"; TIME_ZONE = "Africa/Dar_es_Salaam"; USE_TZ = True
# The site speaks four languages. Visitors pick one from the language menu; the choice is kept in a cookie for a year.
# Translations live in locale/<code>/LC_MESSAGES/django.po; the compiled .mo files are committed, so a deploy needs no gettext.
USE_I18N = True
LANGUAGES = [("en", "English"), ("sw", "Kiswahili"), ("ar", "العربية"), ("fr", "Français")]
# What everyone sees until they pick a language themselves (the browser's language is not used). LANGUAGE_CODE stays
# "en" because the texts in the code are written in English. Kiswahili is the default (client's request, Dec 2026).
SITE_LANGUAGE = os.getenv("SITE_LANGUAGE", "sw")
LOCALE_PATHS = [BASE_DIR / "locale"]
TEST_RUNNER = "config.test_runner.Runner"
FORMAT_MODULE_PATH = ["core.formats"]   # number formats for Kiswahili and Arabic
LANGUAGE_COOKIE_AGE = 365 * 24 * 3600
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTHENTICATION_BACKENDS = ["core.backends.EmailOrUsernameBackend"]
LOGIN_URL = "login"; LOGIN_REDIRECT_URL = "home"; LOGOUT_REDIRECT_URL = "home"

# --- email (password reset, broadcasts). Render's free plan blocks SMTP, so an HTTPS email API is preferred there:
# BREVO_API_KEY (Brevo, 300 free emails a day) or RESEND_API_KEY (Resend). EMAIL_HOST uses plain SMTP (paid Render plans,
# or your own server). With none of them, emails are only printed to the log. ---
BREVO_API_KEY = os.getenv("BREVO_API_KEY", "").strip()
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "").strip()
EMAIL_TIMEOUT = 15   # never let a slow mail server hang a page
if BREVO_API_KEY:
    EMAIL_BACKEND = "core.email_backends.BrevoBackend"
elif RESEND_API_KEY:
    EMAIL_BACKEND = "core.email_backends.ResendBackend"
elif os.getenv("EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = os.environ["EMAIL_HOST"]
    EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
    EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
    EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
    EMAIL_USE_SSL = EMAIL_PORT == 465
    EMAIL_USE_TLS = not EMAIL_USE_SSL and os.getenv("EMAIL_USE_TLS", "True") == "True"
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
EMAIL_LIVE = "console" not in EMAIL_BACKEND
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "Sakinah <no-reply@sakinah.co.tz>")
# the team inbox told at once about every new sign-up and support ticket (core/team_alert.py); empty = off
TEAM_ALERT_EMAIL = os.getenv("TEAM_ALERT_EMAIL", "info@sakinah.co.tz")
# new people a member may discover each day (members/daily.py); 0 = no limit
DAILY_PEOPLE = int(os.getenv("DAILY_PEOPLE", "5") or 5)

# --- production hardening (Render or DigitalOcean terminates HTTPS in front of the app) ---
# HTTPS-only settings are on by default only when the site is served over HTTPS (Render). Running locally with
# DEBUG=False over http://127.0.0.1 would otherwise redirect every page and static file to https and nothing would load.
HTTPS_ONLY = os.getenv("HTTPS_ONLY", "True" if LIVE else "False") == "True"
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = os.getenv("SECURE_SSL_REDIRECT", str(HTTPS_ONLY)) == "True"
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = LANGUAGE_COOKIE_SECURE = HTTPS_ONLY
    SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "3600" if HTTPS_ONLY else "0"))
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"

LOGGING = {"version": 1, "disable_existing_loggers": False, "handlers": {"console": {"class": "logging.StreamHandler"}},
           "root": {"handlers": ["console"], "level": "WARNING"}}
