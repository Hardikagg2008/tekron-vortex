import hashlib
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Account, Job, Player, Registration, Token, Tournament

logger = logging.getLogger(__name__)


def enqueue(kind, payload):
    return Job.objects.create(kind=kind, payload=payload, next_run=timezone.now())


def enqueue_sheet(registration):
    if settings.SHEET_ID:
        enqueue("sheets", {"registration": str(registration.pk)})


def can_play(user):
    return not settings.EMAIL_ENABLED or Account.objects.filter(user=user, verified=True).exists()


def issue_token(user, purpose):
    raw = secrets.token_urlsafe(32)
    Token.objects.filter(user=user, purpose=purpose).delete()
    Token.objects.create(
        user=user,
        purpose=purpose,
        digest=hashlib.sha256(raw.encode()).hexdigest(),
        expires=timezone.now() + timedelta(minutes=30),
    )
    route = "verify-email" if purpose == "verify" else "reset-password"
    enqueue(
        "email",
        {"to": user.email, "url": f"{settings.PUBLIC_URL}/{route}?token={raw}", "purpose": purpose},
    )


def consume_token(raw, purpose):
    digest = hashlib.sha256(raw.encode()).hexdigest()
    with transaction.atomic():
        token = (
            Token.objects.select_for_update()
            .filter(digest=digest, purpose=purpose, expires__gt=timezone.now())
            .first()
        )
        if not token:
            return None
        user = token.user
        token.delete()
        if purpose == "verify":
            Account.objects.update_or_create(user=user, defaults={"verified": True})
        return user


def register_team(user, event_id, team, players):
    """Existing account rosters and imports."""
    if not can_play(user):
        raise ValueError("Verify your email first.")
    return save_squad(event_id, team, [dict(name=n, uid=u) for n, u in players], user=user)


@transaction.atomic
def save_squad(event_id, team, players, *, user=None, game=None):
    event = Tournament.objects.select_for_update().get(pk=event_id)
    if user is not None:
        existing = Registration.objects.filter(tournament=event, user=user).first()
        if existing:
            return existing, False
        if Player.objects.filter(tournament=event, member=user).exists():
            raise ValueError("You already joined a squad in this tournament.")
    elif game != event.game:
        raise ValueError("Please select the correct tournament.")
    if event.mode not in ("solo", "squad") or event.game not in dict(Tournament.GAMES):
        raise ValueError("This tournament is not accepting registrations.")
    if event.individual:
        if len(players) != 1:
            raise ValueError("Real Cricket requires exactly one player.")
        team = players[0]["name"]
    required = Registration.SQUAD_SIZE
    uids = [p["uid"] for p in players]
    if not event.individual and (len(players) not in (required, required + 1) or len(set(uids)) != len(players)):
        raise ValueError("Invalid team size or repeated UID.")
    if any(not uid.isascii() or not uid.isdigit() or not 6 <= len(uid) <= 20 for uid in uids):
        raise ValueError("Enter valid numeric UIDs.")
    if not team.strip() or any(not p["name"].strip() for p in players):
        raise ValueError("Enter the team and player names.")
    email = (user.email if user else players[0]["email"]).lower()
    if not event.accepting_entries:
        raise ValueError("Registration is closed or full.")
    if Player.objects.filter(tournament=event, uid__in=uids).exists():
        raise ValueError("A player UID is already registered.")
    try:
        with transaction.atomic():
            reg = Registration.objects.create(
                tournament=event, user=user, email=email, team=team, status="confirmed"
            )
            Player.objects.bulk_create(
                [
                    Player(registration=reg, tournament=event, position=i, **player)
                    for i, player in enumerate(players, 1)
                ]
            )
    except IntegrityError as exc:
        # The inner savepoint has rolled back. Only report confirmed conflicts.
        if Registration.objects.filter(tournament=event, email=email).exists():
            if event.individual:
                raise ValueError("Email is already registered for this tournament.") from exc
            raise ValueError("Captain email is already registered for this tournament.") from exc
        if Player.objects.filter(tournament=event, uid__in=uids).exists():
            raise ValueError("A player UID is already registered.") from exc
        cause = exc.__cause__
        logger.error(
            "Squad save failed for event %s (SQLSTATE %s)",
            event.pk, getattr(cause, "sqlstate", "unknown"),
        )
        raise ValueError("We couldn’t save your registration. Please try again or contact the organizers.") from exc
    event.allocated += 1
    event.save(update_fields=["allocated"])
    if user and settings.EMAIL_ENABLED:
        enqueue("confirmation", {"registration": str(reg.pk)})
    enqueue_sheet(reg)
    return reg, True
