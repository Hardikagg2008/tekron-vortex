"""Read-only registration snapshot for the club's private Google Sheet."""

from zoneinfo import ZoneInfo

from django.db.models import Prefetch

from .models import Player, Registration

IST = ZoneInfo("Asia/Kolkata")


def snapshot():
    teams = [
        [
            "Team",
            "Game",
            "Status",
            "Players",
            "Captain",
            "Contact email",
            "Phone",
            "Tournament",
            "Registered (IST)",
            "Team ID",
        ]
    ]
    players = [
        [
            "Team",
            "Game",
            "Role",
            "Full name",
            "Email",
            "Phone",
            "In-game name",
            "UID",
            "Date of birth",
            "Status",
            "Team ID",
        ]
    ]
    registrations = (
        Registration.objects.select_related("tournament")
        .prefetch_related(
            Prefetch(
                "players", queryset=Player.objects.order_by("position", "pk"), to_attr="roster"
            )
        )
        .order_by("-created", "pk")
    )
    for entry in registrations:
        game = entry.tournament.get_game_display()
        captain = next((p for p in entry.roster if p.position == 1), None)
        teams.append(
            [
                entry.team,
                game,
                entry.status,
                len(entry.roster),
                captain.full_name if captain else "",
                entry.email,
                captain.phone if captain else "",
                entry.tournament.name,
                entry.created.astimezone(IST).strftime("%Y-%m-%d %H:%M"),
                str(entry.pk),
            ]
        )
        for player in entry.roster:
            role = {1: "Captain", 5: "Substitute"}.get(player.position, "Player")
            if entry.tournament.individual:
                role = "Individual"
            players.append(
                [
                    entry.team,
                    game,
                    role,
                    player.full_name,
                    player.email,
                    player.phone,
                    player.name,
                    player.uid,
                    "",
                    entry.status,
                    str(entry.pk),
                ]
            )
    return {"Teams": teams, "Players": players}


def verify_identity(token, audience):
    from google.auth.transport.requests import Request
    from google.oauth2.id_token import verify_oauth2_token

    return verify_oauth2_token(token, Request(), audience=audience)


def authorized_script(request):
    from django.conf import settings
    from google.auth.exceptions import GoogleAuthError

    from .organizer import allowed_email

    audience = settings.SHEET_SCRIPT_AUDIENCE
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if not audience or scheme != "Bearer" or not token or len(token) > 8192:
        return False
    try:
        claims = verify_identity(token, audience)
    except (GoogleAuthError, ValueError, TypeError, KeyError):
        return False
    return (
        isinstance(claims, dict)
        and claims.get("email_verified") is True
        and allowed_email(claims.get("email"))
        and claims.get("aud") == audience
    )


def backup_snapshot():
    """One registration and its ordered roster per JSON record, including original IDs."""
    from django.utils import timezone

    rows = (
        Registration.objects.select_related("tournament")
        .prefetch_related(
            Prefetch(
                "players", queryset=Player.objects.order_by("position", "pk"), to_attr="roster"
            )
        )
        .order_by("created", "pk")
    )
    return {
        "version": 1,
        "captured": timezone.now().isoformat(),
        "records": [
            {
                "id": str(r.pk),
                "game": r.tournament.game,
                "tournament_id": r.tournament_id,
                "tournament": r.tournament.name,
                "created": r.created.isoformat(),
                "status": r.status,
                "team": r.team,
                "email": r.email,
                "players": [
                    {
                        key: getattr(p, key)
                        for key in ("id", "position", "full_name", "email", "phone", "name", "uid")
                    }
                    for p in r.roster
                ],
            }
            for r in rows
        ],
    }
