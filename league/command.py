"""Public announcements and offline support."""

from pathlib import Path

from django.conf import settings
from django.http import FileResponse, JsonResponse
from django.views.decorators.cache import never_cache

from .models import Tournament


@never_cache
def notices(request):
    # Public announcements are separate from organizer messages for players.
    events = Tournament.objects.filter(game__in=dict(Tournament.GAMES))
    public = list(
        events.exclude(public_notice="")
        .order_by("game", "pk")
        .values("id", "name", "public_notice")
    )
    return JsonResponse({"public": public, "private": {}})


@never_cache
def worker(request):
    path = Path(settings.BASE_DIR) / "league/static/league/worker.js"
    return FileResponse(path.open("rb"), content_type="application/javascript")
