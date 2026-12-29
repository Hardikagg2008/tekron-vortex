import os

# Vercel only writes jobs to the database. The separate worker loads Celery.
if os.getenv("VERCEL") != "1":
    from .celery import app as celery_app

    __all__ = ("celery_app",)
