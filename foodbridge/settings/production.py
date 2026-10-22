import os
import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from .base import *

DEBUG = False

# Enforce secure SECRET_KEY in production
DEV_INSECURE_KEYS = (
    'foodbridge-insecure-dev-key-change-in-production',
    'foodbridge-dev-secret-key-replace-with-secure-random-in-prod',
)
prod_secret_key = os.getenv('SECRET_KEY')

if not prod_secret_key or not prod_secret_key.strip():
    raise ImproperlyConfigured("SECRET_KEY environment variable is missing or empty in production.")

if (
    prod_secret_key.strip() in DEV_INSECURE_KEYS
    or prod_secret_key.startswith('django-insecure-')
    or 'insecure' in prod_secret_key.lower()
    or 'dev-key' in prod_secret_key.lower()
    or 'dev-secret' in prod_secret_key.lower()
):
    raise ImproperlyConfigured("SECRET_KEY in production cannot use a development or insecure fallback key.")

if len(prod_secret_key.strip()) < 32:
    raise ImproperlyConfigured("SECRET_KEY in production must be at least 32 characters long.")

SECRET_KEY = prod_secret_key.strip()

# Host and CSRF configuration for Render and custom domains
ALLOWED_HOSTS = [host.strip() for host in os.getenv('ALLOWED_HOSTS', '').split(',') if host.strip()]
render_external_hostname = os.getenv('RENDER_EXTERNAL_HOSTNAME')
if render_external_hostname and render_external_hostname not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(render_external_hostname)

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv('CSRF_TRUSTED_ORIGINS', '').split(',')
    if origin.strip()
]
if render_external_hostname:
    render_origin = f'https://{render_external_hostname}'
    if render_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(render_origin)

# Database: requires PostgreSQL DATABASE_URL in production
ssl_require = os.getenv('DATABASE_SSL_REQUIRE', 'True').lower() in ('true', '1')
DATABASES = {
    'default': dj_database_url.config(
        default=os.getenv('DATABASE_URL'),
        conn_max_age=600,
        ssl_require=ssl_require
    )
}

# Security hardening
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = os.getenv('SECURE_SSL_REDIRECT', 'True').lower() in ('true', '1')
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
SECURE_CROSS_ORIGIN_OPENER_POLICY = 'same-origin'

# Media Storage: Cloud storage (S3 / Cloudflare R2) when configured, fallback to FileSystemStorage
USE_S3 = os.getenv('USE_S3', 'False').lower() in ('true', '1') or bool(os.getenv('AWS_STORAGE_BUCKET_NAME'))

if USE_S3:
    STORAGES = {
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
        },
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
        },
    }
    AWS_STORAGE_BUCKET_NAME = os.getenv('AWS_STORAGE_BUCKET_NAME')
    AWS_ACCESS_KEY_ID = os.getenv('AWS_ACCESS_KEY_ID')
    AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY')
    AWS_S3_REGION_NAME = os.getenv('AWS_S3_REGION_NAME', 'auto')
    AWS_S3_ENDPOINT_URL = os.getenv('AWS_S3_ENDPOINT_URL')  # e.g., for Cloudflare R2: https://<account_id>.r2.cloudflarestorage.com
    AWS_S3_CUSTOM_DOMAIN = os.getenv('AWS_S3_CUSTOM_DOMAIN')
    AWS_DEFAULT_ACL = None
    AWS_S3_FILE_OVERWRITE = False
    AWS_QUERYSTRING_AUTH = False
else:
    STORAGES = {
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
        },
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
        },
    }

# Email configuration
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = os.getenv('EMAIL_HOST')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', 587))
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD')
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'FoodBridge Ilorin <noreply@foodbridge.ng>')

