"""Player-facing tournament data and private squad branding."""

import base64
import binascii
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.db.models import Q
from django.http import FileResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .models import Registration, SquadProfile, Tournament


def prepare_squad(squad):
    event = squad.tournament
    squad.lineup = list(squad.players.all())
    squad.fixtures = [match for day in event.schedule_days for match in day["matches"]]
    squad.ended = event.ends <= timezone.now()
    profile = getattr(squad, "profile", None)
    if profile and profile.logo:
        squad.logo_pixels = base64.b64encode(profile.logo).decode("ascii")
    squad.has_certificate = squad.ready and squad.ended and profile and profile.certificate_released


@require_POST
def customize(request, registration):
    squad = get_object_or_404(Registration, pk=registration, user=request.user)
    motto = request.POST.get("motto", "").strip()
    if len(motto) > 60:
        return HttpResponseBadRequest("Use a motto of 60 characters or fewer.")
    changes = {"motto": motto}
    raw = request.POST.get("pixels", "")
    if request.POST.get("remove"):
        changes["logo"] = b""
    elif raw:
        try:
            pixels = base64.b64decode(raw, validate=True)
        except (ValueError, binascii.Error):
            return HttpResponseBadRequest("Invalid logo.")
        if len(pixels) != 128 * 128 * 4:
            return HttpResponseBadRequest("Invalid logo size.")
        changes["logo"] = pixels
    SquadProfile.objects.update_or_create(registration=squad, defaults=changes)
    messages.success(request, "Squad branding saved.")
    return redirect("/dashboard")


@never_cache
def certificate(request, registration):
    squad = get_object_or_404(
        Registration.objects.select_related("tournament")
        .filter(
            Q(user=request.user) | Q(players__member=request.user),
            status__in=Registration.READY_STATUSES,
            tournament__ends__lte=timezone.now(),
            profile__certificate_released=True,
        )
        .distinct(),
        pk=registration,
    )
    return render(request, "league/certificate.html", {"squad": squad})


@never_cache
def notices(request):
    # Public announcements are separate from organizer messages for players.
    events = Tournament.objects.filter(game__in=dict(Tournament.GAMES))
    public = list(
        events.exclude(public_notice="")
        .order_by("game", "pk")
        .values("id", "name", "public_notice")
    )
    private = {}
    if request.GET.get("player") and request.user.is_authenticated:
        squads = Registration.objects.filter(
            Q(user=request.user) | Q(players__member=request.user),
            status__in=Registration.READY_STATUSES,
        )
        private = dict(events.filter(registration__in=squads).values_list("pk", "announcement"))
    return JsonResponse({"public": public, "private": private})


@never_cache
def worker(request):
    path = Path(settings.BASE_DIR) / "league/static/league/worker.js"
    return FileResponse(path.open("rb"), content_type="application/javascript")
