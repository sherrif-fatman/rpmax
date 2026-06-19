import os
from pathlib import Path
from celery.schedules import crontab

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-secret")
DEBUG = os.getenv("DJANGO_DEBUG", "0") == "1"
ALLOWED_HOSTS = [h.strip() for h in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost").split(",")]

NHS_ODP_API_BASE_URL = os.environ.get(
    "NHS_ODP_API_BASE_URL",
    "https://opendata.nhsbsa.net/api/3/action/"
)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    "rest_framework",
    "corsheaders",
    "channels",
    "dmd",
    'nhs_odp',
    "profitability",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": [
            "django.template.context_processors.debug",
            "django.template.context_processors.request",
            "django.contrib.auth.context_processors.auth",
            "django.contrib.messages.context_processors.messages",
        ]},
    }
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("POSTGRES_DB", "rpmax"),
        "USER": os.getenv("POSTGRES_USER", "rpmax"),
        "PASSWORD": os.getenv("POSTGRES_PASSWORD", "rpmax"),
        "HOST": os.getenv("POSTGRES_HOST", "db"),
        "PORT": os.getenv("POSTGRES_PORT", "5432"),
    }
}

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

# Channels: Redis channel layer
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [REDIS_URL]},
    }
}

# CORS: allow Next dev server
CORS_ALLOWED_ORIGINS = [o.strip() for o in os.getenv("CORS_ALLOWED_ORIGINS", "").split(",") if o.strip()]

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# DRF defaults (simple)
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework.authentication.BasicAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticatedOrReadOnly",
    ],
}

# Celery
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_TIMEZONE = "Europe/London"

CELERY_BEAT_SCHEDULE = {

    # Daily concessions
    "ingest-concessions-daily": {
        "task": "dmd.tasks.run_concession_ingest",
        "schedule": crontab(hour=6, minute=0),
    },

    # Weekly dm+d core refresh
    "dmd-weekly-refresh": {
        "task": "dmd.tasks.run_dmd_pipeline",
        "schedule": crontab(minute=0, hour=0, day_of_week=1),
    },

    # 🔥 NEW: Monthly DT reporting pipeline
    "dt-monthly-refresh-daily": {
        "task": "dmd.tasks.run_dt_monthly_pipeline",
        "schedule": crontab(minute=30, hour=1),
    },

    # 🔥 OPTIONAL: full refresh (cleanest approach)
    # "dmd-full-refresh-weekly": {
    #     "task": "dmd.tasks.run_full_dmd_refresh",
    #     "schedule": crontab(minute=0, hour=1, day_of_week=1),
    # },
}
