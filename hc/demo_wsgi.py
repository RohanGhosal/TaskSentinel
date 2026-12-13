"""Read-only resume demo. No monitoring credentials or database required."""
import os

os.environ["DJANGO_SETTINGS_MODULE"] = "hc.demo_settings"
from django.core.wsgi import get_wsgi_application

application = get_wsgi_application()
