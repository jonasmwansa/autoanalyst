"""
Django settings module for local development.
Override values here, or use environment variables.
"""

from .settings import *

# DEBUG is True by default from env var, but can be overridden below
# DEBUG = True

# Extend ALLOWED_HOSTS for local development
ALLOWED_HOSTS = ['localhost', '127.0.0.1', '*.autoanalyst.local']

# Log database queries during development
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'loggers': {
        'django.db.backends': {
            'handlers': ['console'],
            'level': 'DEBUG' if DEBUG else 'INFO',
        },
    },
}
