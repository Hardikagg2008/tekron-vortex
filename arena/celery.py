import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "arena.settings")
from celery import Celery

app = Celery("arena")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
