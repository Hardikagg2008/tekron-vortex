from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from league.models import Tournament


class Command(BaseCommand):
    help = "Enable sample squad slots for local UI development only."

    def handle(self, *args, **kwargs):
        if (
            not settings.DEBUG
            or settings.DATABASES["default"]["ENGINE"] != "django.db.backends.sqlite3"
        ):
            raise CommandError("Local SQLite development only.")
        count = Tournament.objects.filter(
            name__startswith="TEKRON 3.0 · ", mode="squad", slots=0, open=False, allocated=0
        ).update(slots=10, open=True)
        self.stdout.write(f"Demo events enabled: {count}")
