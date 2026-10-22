import os

# Default to local settings unless DJANGO_SETTINGS_MODULE specifies production
env_setting = os.getenv('DJANGO_ENV', 'local').lower()

if env_setting == 'production':
    from .production import *
else:
    from .local import *

