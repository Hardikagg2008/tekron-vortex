"""Read-only retention forecast. Dispute decisions are recorded in the admin audit log."""

from datetime import datetime
from uuid import UUID

from django.utils import timezone

from .console import IST
from .models import Audit, Registration, Tournament

CUTOFF = datetime(2027, 3, 2, tzinfo=IST)


def holds():
    latest = {}
    for action in (
        Audit.objects.filter(action__startswith="Dispute ")
        .order_by("-pk")
        .values_list("action", flat=True)
    ):
        _, key, state = action.split()
        latest.setdefault(UUID(key), state)
    return {key for key, state in latest.items() if state == "hold"}


def preview():
    entries = Registration.objects.filter(
        tournament__game__in=dict(Tournament.GAMES),
        tournament__name__startswith="TEKRON 3.0",
        tournament__starts__gte=datetime(2027, 1, 29, tzinfo=IST),
        tournament__starts__lt=datetime(2027, 2, 1, tzinfo=IST),
    )
    ids = set(entries.values_list("pk", flat=True))
    protected = ids & holds()
    return {
        "cutoff": CUTOFF,
        "due": timezone.now() >= CUTOFF,
        "held": len(protected),
        "eligible": len(ids - protected),
        "excluded": Registration.objects.exclude(pk__in=ids).count(),
    }
