from pathlib import Path
import os
import tempfile
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')


def _env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {'1', 'true', 'yes', 'on'}

SECRET_KEY = os.environ.get('SECRET_KEY', 'django-insecure-pt0s^+9uv*!nw6t+!!-jr!*e#&a)uo^6a91q^*!v_557_w1bz2')

DEBUG = os.environ.get('DEBUG', 'True') == 'True'

# Krokodil boshqaruv qismlarini markazlashgan holda yoqish/o'chirish.
SHOW_CROCODILE = _env_bool('SHOW_CROCODILE', True)

ALLOWED_HOSTS = ['*']
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')


INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'bot',
    'main',
    'krok',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'mafiadash.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'bot' / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'mafiadash.context_processors.feature_flags',
            ],
        },
    },
]

WSGI_APPLICATION = 'mafiadash.wsgi.application'


# Database
_ssl_cert = os.environ.get('SSL_ROOT_CERT', '')
if _ssl_cert:
    _cert_file = tempfile.NamedTemporaryFile(delete=False, suffix='.crt', mode='w')
    _cert_file.write(_ssl_cert)
    _cert_file.close()
    _sslrootcert = _cert_file.name
    _sslmode = 'verify-full'
else:
    _sslrootcert = os.path.expanduser('~/.cloud-certs/root.crt')
    _sslmode = 'verify-full' if os.path.exists(os.path.expanduser('~/.cloud-certs/root.crt')) else 'require'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('DB_NAME', 'mafia_db'),
        'USER': os.environ.get('DB_USER', 'gen_user'),
        'PASSWORD': os.environ.get('DB_PASSWORD', '1'),
        'HOST': os.environ.get('DB_HOST', ''),
        'PORT': os.environ.get('DB_PORT', '5432'),
        'OPTIONS': {
            'sslmode': 'require',          # SSL ishlatilsin
            'sslrootcert': 'disable',      # Lekin sertifikat tekshirilmasin
        }
    }
}


AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# Top o'yinchilar hisobini va boshqa mavjud panel ma'lumotlarini keshlash.
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'mafiadash-default-cache',
        'TIMEOUT': 900,
        'OPTIONS': {'MAX_ENTRIES': 500},
    }
}
TOP_PLAYERS_CACHE_TIMEOUT = int(os.environ.get('TOP_PLAYERS_CACHE_TIMEOUT', '900'))
TOP_PLAYERS_CACHE_LOCK_TIMEOUT = int(os.environ.get('TOP_PLAYERS_CACHE_LOCK_TIMEOUT', '120'))

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedStaticFilesStorage'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = '/panel/login/'
LOGIN_REDIRECT_URL = '/panel/'
BOT_URL = os.environ.get('BOT_URL', 'https://t.me/bloodymafiauzbot').rstrip('/')
LOGOUT_REDIRECT_URL = '/panel/login/'
