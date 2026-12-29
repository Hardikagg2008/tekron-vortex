import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Account, Job, Player, Registration, Token, Tournament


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


@transaction.atomic
def register_team(user, event_id, team, players):
    if not can_play(user):
        raise ValueError("Verify your email first.")
    event = Tournament.objects.select_for_update().get(pk=event_id)
    existing = Registration.objects.filter(tournament=event, user=user).first()
    if existing:
        return existing, False
    if Player.objects.filter(tournament=event, member=user).exists():
        raise ValueError("You already joined a squad in this tournament.")
    if event.mode != "squad" or event.game not in dict(Tournament.GAMES):
        raise ValueError("Only squad events accept registrations.")
    required = Registration.SQUAD_SIZE
    if len(players) != required or len({uid for _, uid in players}) != required:
        raise ValueError("Invalid team size or repeated UID.")
    if any(not uid.isdigit() or not 6 <= len(uid) <= 20 or not name for name, uid in players):
        raise ValueError("Enter valid player names and numeric UIDs.")
    if not event.accepting_entries or event.allocated >= event.slots:
        raise ValueError("Registration is closed or full.")
    if Player.objects.filter(tournament=event, uid__in=[u for _, u in players]).exists():
        raise ValueError("A player UID is already registered.")
    try:
        with transaction.atomic():
            reg = Registration.objects.create(
                tournament=event, user=user, email=user.email.lower(), team=team, status="confirmed"
            )
            Player.objects.bulk_create(
                [Player(registration=reg, tournament=event, name=n, uid=u) for n, u in players]
            )
    except IntegrityError:
        raise ValueError("Email or player UID already registered.")
    event.allocated += 1
    event.save(update_fields=["allocated"])
    if settings.EMAIL_ENABLED:
        enqueue("confirmation", {"registration": str(reg.pk)})
    enqueue_sheet(reg)
    return reg, True
