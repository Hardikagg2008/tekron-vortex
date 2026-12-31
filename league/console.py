"""Organizer-only reporting and filters. Never expose player rows through public status."""

from datetime import timedelta
from zoneinfo import ZoneInfo

from django.core.paginator import Paginator
from django.db.models import Count, Prefetch, Q
from django.db.models.functions import TruncDate
from django.utils import timezone

from .models import Player, Registration, SheetPull, Tournament

IST = ZoneInfo("Asia/Kolkata")
SORTS = {
    "newest": ("Newest first", "-created"),
    "oldest": ("Oldest first", "created"),
    "name": ("Team or player", "team"),
    "game": ("Game", "tournament__game"),
    "status": ("Status", "status"),
}
STATUSES = ("confirmed", "approved", "pending", "rejected")


def registrations(params):
    rows = (
        Registration.objects.select_related("tournament", "profile")
        .defer("profile__logo")
        .prefetch_related(Prefetch("players", queryset=Player.objects.order_by("position", "pk")))
    )
    if params.get("game") in dict(Tournament.GAMES):
        rows = rows.filter(tournament__game=params["game"])
    if params.get("status") in STATUSES:
        rows = rows.filter(status=params["status"])
    term = params.get("q", "").strip()[:254]
    if term:
        rows = rows.filter(
            Q(team__icontains=term)
            | Q(email__icontains=term)
            | Q(pk__icontains=term)
            | Q(players__full_name__icontains=term)
            | Q(players__phone__icontains=term)
            | Q(players__uid__icontains=term)
            | Q(players__email__icontains=term)
            | Q(players__name__icontains=term)
        ).distinct()
    return rows.order_by(SORTS.get(params.get("sort"), SORTS["newest"])[1], "pk")


def listing(params):
    return dict(
        regs=Paginator(registrations(params), 15).get_page(params.get("page")),
        games=Tournament.GAMES,
        filters=STATUSES,
        sorts=SORTS.items(),
        statuses=Registration.ADMIN_STATUSES,
        now=timezone.now(),
        admin_regs=True,
    )


def overview(events):
    now = timezone.now()
    today = now.astimezone(IST).date()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    rows = Registration.objects.all()
    counts = dict(
        rows.annotate(day=TruncDate("created", tzinfo=IST))
        .filter(day__gte=days[0])
        .values("day")
        .annotate(total=Count("pk"))
        .values_list("day", "total")
    )
    pull = SheetPull.objects.filter(pk=1).first()
    return dict(
        overview=True,
        stats=events.annotate(
            entries=Count("registration", distinct=True), people=Count("registration__players")
        ),
        total=rows.count(),
        people=Player.objects.count(),
        recent=rows.select_related("tournament").order_by("-created")[:6],
        trend=[(day, counts.get(day, 0)) for day in days],
        peak=max([1, *counts.values()]),
        pull=pull,
        overdue=pull and now - pull.fetched_at > timedelta(minutes=12),
    )
