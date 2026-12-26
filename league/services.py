import hashlib, secrets, hmac, json
from datetime import timedelta
from django.conf import settings
from django.db import transaction, IntegrityError
from django.utils import timezone
from .models import *

def enqueue(kind,payload):
    return Job.objects.create(kind=kind,payload=payload,next_run=timezone.now())

def issue_token(user,purpose):
    raw = secrets.token_urlsafe(32)
    Token.objects.filter(user=user,purpose=purpose).delete()
    Token.objects.create(user=user,purpose=purpose,digest=hashlib.sha256(raw.encode()).hexdigest(),expires=timezone.now()+timedelta(minutes=30))
    route = "verify-email" if purpose=="verify" else "reset-password"
    enqueue("email",{"to":user.email,"url":f"{settings.PUBLIC_URL}/{route}?token={raw}","purpose":purpose})

def consume_token(raw,purpose):
    digest = hashlib.sha256(raw.encode()).hexdigest()
    with transaction.atomic():
        token = Token.objects.select_for_update().filter(digest=digest,purpose=purpose,expires__gt=timezone.now()).first()
        if not token: return None
        user = token.user
        token.delete()
        if purpose=="verify": Account.objects.filter(user=user).update(verified=True)
        return user

@transaction.atomic
def register_team(user,event_id,team,players):
    if not Account.objects.filter(user=user,verified=True).exists(): raise ValueError("Verify your email first.")
    event = Tournament.objects.select_for_update().get(pk=event_id)
    existing = Registration.objects.filter(tournament=event,user=user).first()
    if existing: return existing, False
    if Player.objects.filter(tournament=event, member=user).exists():
        raise ValueError("You already joined a squad in this tournament.")
    if event.mode != "squad" or event.game not in dict(Tournament.GAMES):
        raise ValueError("Only squad events accept registrations.")
    required = 4
    if len(players)!=required or len({uid for _,uid in players})!=required: raise ValueError("Invalid team size or repeated UID.")
    if any(not uid.isdigit() or not 6<=len(uid)<=20 or not name for name,uid in players): raise ValueError("Enter valid player names and numeric UIDs.")
    if not event.accepting_entries or event.allocated>=event.slots: raise ValueError("Registration is closed or full.")
    if Player.objects.filter(tournament=event,uid__in=[u for _,u in players]).exists(): raise ValueError("A player UID is already registered.")
    try:
        with transaction.atomic():
            reg = Registration.objects.create(tournament=event,user=user,email=user.email.lower(),team=team,status="confirmed" if not event.fee else "pending")
            Player.objects.bulk_create([Player(registration=reg,tournament=event,name=n,uid=u) for n,u in players])
    except IntegrityError:
        raise ValueError("Email or player UID already registered.")
    event.allocated += 1
    event.save(update_fields=["allocated"])
    if event.fee: Payment.objects.create(registration=reg,amount=event.fee)
    else: enqueue("confirmation",{"registration":str(reg.pk)})
    enqueue("sheets",{"registration":str(reg.pk)})
    return reg, True

def signature_ok(secret,body,signature):
    return bool(secret) and hmac.compare_digest(hmac.new(secret.encode(),body,hashlib.sha256).hexdigest(),signature or "")

@transaction.atomic
def settle(payment_id,order,txn,amount):
    p = Payment.objects.select_for_update().get(pk=payment_id)
    if p.order_ref != order or p.amount != amount or not txn: raise ValueError("Payment mismatch")
    if p.state=="paid":
        if p.transaction != txn: raise ValueError("Transaction mismatch")
        return
    if p.state!="pending": raise ValueError("Payment no longer pending")
    p.state="paid"; p.transaction=txn; p.save()
    Registration.objects.filter(pk=p.registration_id).update(status="confirmed")
    enqueue("confirmation",{"registration":str(p.registration_id)})
    enqueue("sheets",{"registration":str(p.registration_id)})
