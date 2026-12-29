import json
import os
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from league.models import Account, Tournament


class Command(BaseCommand):
    help = "Create isolated load-test accounts and a free squad event. Never run in production."

    def handle(self, *args, **kwargs):
        if os.getenv("ALLOW_LOAD_SEED") != "1":
            raise CommandError("Set ALLOW_LOAD_SEED=1 on an isolated test database.")
        password = os.getenv("LOAD_PASSWORD", "")
        if len(password) < 12:
            raise CommandError("Set a temporary LOAD_PASSWORD of at least 12 characters.")
        users = []
        for i in range(2000):
            email = f"load-{i}@example.com"
            if User.objects.filter(username=email).exists():
                raise CommandError("Use a fresh database.")
            u = User.objects.create_user(username=email, email=email, password=password)
            Account.objects.create(user=u, verified=True)
            users.append({"email": email, "password": password})
        now = timezone.now()
        e = Tournament.objects.create(
            name="Load test",
            description="Isolated test",
            starts=now + timedelta(hours=1),
            ends=now + timedelta(days=1),
            slots=2000,
            mode="squad",
            open=True,
        )
        path = os.getenv("USERS_FILE", "/tmp/bgmi-load-users.json")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(users, f)
        self.stdout.write(f"Event {e.pk}; credentials written to {path}")
