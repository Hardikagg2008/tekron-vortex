import uuid
from datetime import timedelta
from django.core.validators import validate_email
import csv, json, hashlib, time, urllib.request, urllib.parse, base64
from functools import wraps
from django.conf import settings
from django.contrib import auth, messages
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.cache import cache
from django.db.models import Prefetch
from django.db import transaction, IntegrityError, connection
from django.http import HttpResponse, JsonResponse, HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from .models import *
from .services import *

def registration_target(request):
    mode = request.session.get("registration_mode")
    game = request.session.get("registration_game","bgmi")
    if mode != "squad" or game not in dict(Tournament.GAMES):
        return None
    event_id = request.session.get("registration_event")
    path = f"/register/{game}/{mode}"
    return f"{path}?event={event_id}" if event_id else path


def page(request,title,**ctx):
    if registration_target(request) and title in ("Sign in", "Create account", "Verify email"):
        ctx["pending_mode"] = request.session["registration_mode"]
        ctx["pending_event"] = Tournament.objects.filter(pk=request.session.get("registration_event")).first()
    return render(request,"league/page.html",{"title":title,"content":published_content(),**ctx})

def limited(request,key,limit=12):
    if settings.LOAD_TEST_RATE_MULTIPLIER > 1: limit *= settings.LOAD_TEST_RATE_MULTIPLIER
    bucket=f"rate:{key}:{request.META.get('REMOTE_ADDR','unknown')}:{int(time.time())//60}"
    if cache.add(bucket,1,65): return False
    try: return cache.incr(bucket)>limit
    except ValueError: return True

def authenticated(fn):
    @wraps(fn)
    def inner(request,*a,**kw):
        if not request.user.is_authenticated: return redirect("/login")
        return fn(request,*a,**kw)
    return inner

def admin(role):
    def decorate(fn):
        @wraps(fn)
        def inner(request,*a,**kw):
            if not request.user.is_authenticated: return redirect("/login")
            if not request.user.is_active or not request.user.is_staff or not (request.user.is_superuser or request.user.has_perm("league."+role)):
                return HttpResponseForbidden()
            return fn(request,*a,**kw)
        return inner
    return decorate

def entry_events():
    from django.db.models import Q
    now = timezone.now()
    return festival_events().filter(open=True, mode="squad", starts__gt=now).filter(
        Q(registration_deadline__isnull=True) | Q(registration_deadline__gt=now)
    )


def availability(request):
    rows = entry_events().values_list("pk","slots","allocated")
    response = JsonResponse({str(pk): total-used for pk,total,used in rows})
    response["Cache-Control"] = "no-store"
    return response


def published_content():
    from pathlib import Path
    from urllib.parse import urlsplit
    data = json.loads(Path(__file__).with_name("public_content.json").read_text(encoding="utf-8"))
    for section in ("community", "highlights", "sponsors"):
        approved = []
        for entry in data.get(section, []):
            if not isinstance(entry, dict) or not entry.get("name"):
                continue
            item = entry.copy()
            url = item.get("url", "")
            try:
                if not (isinstance(url, str) and url.startswith("https://") and urlsplit(url).hostname):
                    item.pop("url", None)
            except ValueError:
                item.pop("url", None)
            for key in ("image", "logo"):
                filename = item.pop(key, None)
                if not isinstance(filename, str) or not filename or Path(filename).name != filename:
                    continue
                asset = Path("league/media") / filename
                if asset.suffix.lower() in {".jpg", ".jpeg", ".webp", ".avif", ".png", ".svg"} and (Path(__file__).parent / "static" / asset).is_file():
                    item[key] = asset.as_posix()
            if item.get("url") or (section == "highlights" and item.get("image")):
                approved.append(item)
        data[section] = approved
    return data


def festival_events():
    return Tournament.objects.filter(mode__in=("squad","tba"),game__in=dict(Tournament.GAMES)).order_by("game")


FESTIVAL_PRIZE = "₹80,000"

def home(request):
    events = festival_events()
    return render(request,"league/home.html",{"content":published_content(),
        "festival_prize":FESTIVAL_PRIZE,"events":events,"title":"TEKRON 3.0 · Vortex Club",
        "video_webm":settings.CINEMA_VIDEO_WEBM,"video_mp4":settings.CINEMA_VIDEO_MP4,
        "cinema_poster":settings.CINEMA_POSTER})

@never_cache
def matches(request):
    events = festival_events().order_by("game", "starts", "pk")
    if request.GET.get("fragment") == "1":
        return render(request, "league/boards.html", {"boards": events})
    return page(request, "Match centre", boards=events)


def tournament_detail(request,pk):
    event=get_object_or_404(festival_events(),pk=pk)
    if request.GET.get("download") == "rules":
        rules = event.rules or "Use your own game account. One entry per player per tournament."
        response = HttpResponse(f"{event.name} — {event.get_mode_display().upper()}\n\n{rules}\n",content_type="text/plain; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="tekron-rules-{event.pk}.txt"'
        return response
    return render(request,"league/detail.html",{"title":event.name,"content":published_content(),"event":event,"festival_prize":FESTIVAL_PRIZE})


def info(request,page_name=None,page=None):
    name=page or page_name
    content={"about":"Vortex Club presents TEKRON 3.0 at Newton School of Technology, Ajeenkya DY Patil University, Pune. BGMI, Free Fire and Real Cricket · Sponsored by KRAFTON · 29–31 January 2027.",
    "tournament":"Explore upcoming competitive events and secure your place.",
    "rules":"Use your own game account. One entry per player per tournament. Follow organizer instructions and fair-play rules.",
    "schedule":"All tournament times are in India Standard Time (IST).",
    "contact":"For tournament support, email "+settings.DEFAULT_FROM_EMAIL}
    if name not in content: return HttpResponse(status=404)
    return globals()["page"](request,name.title(),description=content[name],events=festival_events() if name in ("tournament","schedule") else [])

def signup(request):
    if request.method=="POST":
        if limited(request,"signup"): return HttpResponse(status=429)
        email=request.POST.get("email","").strip().lower()
        password=request.POST.get("password","")
        try:
            from django.core.validators import validate_email
            validate_email(email)
            domain=email.rsplit("@",1)[-1]
            if domain in {"mailinator.com","10minutemail.com","guerrillamail.com","temp-mail.org"}: raise ValidationError("Please use a permanent email address.")
            validate_password(password)
            with transaction.atomic():
                if User.objects.filter(username=email).exists(): raise ValidationError("Account already exists.")
                user=User.objects.create_user(username=email,email=email,password=password)
                Account.objects.create(user=user)
                issue_token(user,"verify")
            if registration_target(request):
                auth.login(request,user)
            return redirect("/verify-email")
        except (ValidationError,IntegrityError) as e: messages.error(request,str(e))
    return page(request,"Create account",fields=["email","password"])

def signin(request):
    if request.method=="POST":
        if limited(request,"login"): return HttpResponse(status=429)
        user=auth.authenticate(request,username=request.POST.get("email","").strip().lower(),password=request.POST.get("password",""))
        if user:
            auth.login(request,user)
            invite = request.session.pop("squad_invite", None)
            if invite:
                return redirect(f"/invite/{invite}")
            target = registration_target(request)
            if target:
                return redirect(target)
            return redirect("/admin" if user.is_staff else "/dashboard")
        messages.error(request,"Invalid email or password.")
    return page(request,"Sign in",fields=["email","password"])

@require_POST
def signout(request):
    auth.logout(request)
    return redirect("/")

def verify(request):
    raw=request.POST.get("token","")
    if request.method=="POST":
        if raw:
            verified = consume_token(raw, "verify")
            if verified:
                messages.success(request, "Mailbox access verified.")
                if request.user == verified and registration_target(request):
                    return redirect(registration_target(request))
                if not request.user.is_authenticated:
                    return redirect("/login")
            else: messages.error(request,"Link expired or already used.")
        elif request.user.is_authenticated:
            if not limited(request,"resend",4): issue_token(request.user,"verify")
        if registration_target(request):
            return redirect("/verify-email")
        return redirect("/dashboard" if request.user.is_authenticated else "/verify-email")
    return page(request,"Verify email",token=request.GET.get("token",""),description="Verification confirms access to your mailbox.",verify=True)

def forgot(request):
    if request.method=="POST":
        if limited(request,"forgot",5): return HttpResponse(status=429)
        user=User.objects.filter(username=request.POST.get("email","").strip().lower(),is_active=True).first()
        if user: issue_token(user,"reset")
        messages.success(request,"If the account exists, a reset link will be sent.")
    return page(request,"Reset password",fields=["email"])

def reset(request):
    if request.method=="POST":
        password=request.POST.get("password","")
        try: validate_password(password)
        except ValidationError as e:
            messages.error(request,str(e))
            return page(request,"Choose password",token=request.POST.get("token",""),fields=["password"])
        with transaction.atomic():
            user=consume_token(request.POST.get("token",""),"reset")
            if user:
                user.set_password(password); user.save()
                return redirect("/login")
        messages.error(request,"Invalid or expired link.")
    return page(request,"Choose password",token=request.GET.get("token",""),fields=["password"])

def modes(request):
    return page(request,"Choose your game",events=festival_events())

def register(request,game,mode):
    if mode != "squad" or game not in dict(Tournament.GAMES): return HttpResponse(status=404)
    events = entry_events().filter(game=game).order_by("starts")
    selected = request.POST.get("event") or request.GET.get("event")
    if selected and (not selected.isascii() or not selected.isdigit() or len(selected)>18):
        return HttpResponse(status=404)
    if selected and not events.filter(pk=selected).exists():
        messages.error(request, "This tournament is no longer available. Choose another event.")
        request.session.pop("registration_mode", None)
        request.session.pop("registration_event", None)
        request.session.pop("registration_game", None)
        return redirect("/tournament")
    if not events.exists():
        return redirect("/tournament")
    request.session["registration_game"] = game
    request.session["registration_mode"] = mode
    request.session["registration_event"] = int(selected) if selected else None
    if not request.user.is_authenticated:
        return redirect("/login")
    if not Account.objects.filter(user=request.user,verified=True).exists():
        return redirect("/verify-email")
    if request.method=="POST":
        if limited(request,"register",30): return HttpResponse(status=429)
        try:
            event=get_object_or_404(events,pk=request.POST.get("event"))
            players=[(request.POST.get(f"name{i}","").strip()[:80],request.POST.get(f"uid{i}","").strip()) for i in range(4)]
            reg, created = register_team(request.user,event.pk,request.POST.get("team","").strip()[:100] or players[0][0],players)
            request.session.pop("registration_mode", None)
            request.session.pop("registration_event", None)
            request.session.pop("registration_game", None)
            messages.success(request, "Roster saved." if created else "You already registered for this tournament.")
            return redirect("/payments" if reg.status=="pending" else "/dashboard")
        except (ValueError,TypeError) as e: messages.error(request,str(e))
    return page(request,dict(Tournament.GAMES)[game]+" squad",game_name=dict(Tournament.GAMES)[game],events=events,register_count=range(4),registration=True,selected_id=int(selected) if selected else None)

@authenticated
@never_cache
def dashboard(request):
    regs = list(Registration.objects.filter(user=request.user).select_related("tournament")
                .prefetch_related(Prefetch("players", queryset=Player.objects.order_by("pk"))).order_by("-created"))
    memberships = list(Player.objects.filter(member=request.user).select_related("registration", "tournament"))
    for r in regs:
        r.can_invite = r.status in ("confirmed", "approved") and r.tournament.ends > timezone.now()
    ready = sum(r.status in ("confirmed", "approved") for r in regs)
    return page(request, "Player dashboard", account=Account.objects.filter(user=request.user).first(),
                regs=regs, memberships=memberships, ready_count=ready,
                player_name=request.user.first_name or request.user.username.partition("@")[0])


@authenticated
@require_POST
@never_cache
def manage_invite(request, pk):
    if limited(request, "invite", 30):
        return HttpResponse(status=429)
    with transaction.atomic():
        player = get_object_or_404(Player.objects.select_for_update(), pk=pk, registration__user=request.user,
                                   member__isnull=True)
        if player.pk == player.registration.players.order_by("pk").first().pk:
            return HttpResponseForbidden()
        if request.POST.get("action") == "cancel":
            player.invite_key = player.invite_expires = None
            player.invite_email = ""
        else:
            if player.registration.status not in ("approved", "confirmed") or player.tournament.ends <= timezone.now():
                return HttpResponseForbidden()
            email = request.POST.get("email", "").strip().lower()
            try:
                validate_email(email)
            except ValidationError:
                messages.error(request, "Enter a valid teammate email.")
                return redirect("/dashboard")
            if email == request.user.email.lower():
                messages.error(request, "Use a teammate’s email, not your own.")
                return redirect("/dashboard")
            player.invite_email = email
            player.invite_key = uuid.uuid4()
            player.invite_expires = min(timezone.now() + timedelta(hours=48), player.tournament.ends)
        player.save(update_fields=["invite_email", "invite_key", "invite_expires"])
    return redirect(f"/dashboard#player-{pk}")


@never_cache
def accept_invite(request, key):
    if not request.user.is_authenticated:
        request.session["squad_invite"] = str(key)
        return page(request, "Squad invitation", invite_login=True)
    if not Account.objects.filter(user=request.user, verified=True).exists():
        return page(request, "Squad invitation", invite_verify=True)
    if request.method == "POST" and limited(request, "accept-invite", 15):
        return HttpResponse(status=429)
    with transaction.atomic():
        # Lock in the same order as registration so one account cannot join two squads.
        candidates = Player.objects.filter(invite_key=key, invite_email__iexact=request.user.email,
                                            member__isnull=True, registration__status__in=("confirmed", "approved"))
        event_id = get_object_or_404(candidates, invite_expires__gt=timezone.now()).tournament_id
        event = get_object_or_404(Tournament.objects.select_for_update(), pk=event_id, ends__gt=timezone.now())
        player = get_object_or_404(candidates.select_for_update(), tournament=event, invite_expires__gt=timezone.now())
        if request.method == "POST":
            if request.POST.get("uid", "").strip() != player.uid:
                messages.error(request, "The game UID must match the invited roster slot.")
            elif (Registration.objects.filter(user=request.user, tournament=event).exists()
                  or Player.objects.filter(member=request.user, tournament=event).exists()):
                messages.error(request, "You already belong to a squad in this tournament.")
            else:
                player.member = request.user
                player.invite_key = player.invite_expires = None
                player.invite_email = ""
                player.save(update_fields=["member", "invite_key", "invite_expires", "invite_email"])
                messages.success(request, "Squad joined.")
                return redirect("/dashboard")
    return page(request, "Join squad", invited_player=player)


@authenticated
def payments(request):
    return page(request,"Payments",pays=Payment.objects.filter(registration__user=request.user).select_related("registration__tournament"))

@authenticated
def receipt(request,pk):
    p=get_object_or_404(Payment,pk=pk,registration__user=request.user,state="paid")
    response=HttpResponse(f"Tekron Vortex receipt\nPayment: {p.pk}\nRegistration: {p.registration_id}\nAmount: INR {p.amount/100:.2f}\nTransaction: {p.transaction}\n",content_type="text/plain")
    response["Content-Disposition"]=f'attachment; filename="receipt-{p.pk}.txt"'
    return response

def gateway(path,data):
    credentials=base64.b64encode(f"{settings.RAZORPAY_KEY_ID}:{settings.RAZORPAY_KEY_SECRET}".encode()).decode()
    req=urllib.request.Request("https://api.razorpay.com/v1/"+path,data=json.dumps(data).encode(),headers={"Authorization":"Basic "+credentials,"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=10) as response: return json.load(response)

@authenticated
@require_POST
def start_payment(request,pk):
    with transaction.atomic():
        p=get_object_or_404(Payment.objects.select_for_update(),pk=pk,registration__user=request.user)
        if not Account.objects.filter(user=request.user,verified=True).exists(): return HttpResponseForbidden()
        if p.state!="pending": return redirect("/payments")
        if settings.PAYMENT_MODE=="test":
            p.order_ref=p.order_ref or "test_"+str(p.pk)
            p.save()
            return page(request,"Test payment",test_payment=p)
        if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET: return HttpResponse(status=503)
        if not p.order_ref:
            try: p.order_ref=gateway("orders",{"amount":p.amount,"currency":"INR","receipt":str(p.pk)})["id"]
            except Exception: return HttpResponse("Gateway unavailable",status=503)
            p.save()
        return page(request,"Checkout",checkout=p,key_id=settings.RAZORPAY_KEY_ID)

@authenticated
@require_POST
def verify_payment(request,pk):
    p=get_object_or_404(Payment,pk=pk,registration__user=request.user)
    try:
        if settings.PAYMENT_MODE=="test":
            if not p.order_ref.startswith("test_"): raise ValueError()
            settle(p.pk,p.order_ref,"test_tx_"+str(p.pk),p.amount)
        else:
            order=request.POST.get("razorpay_order_id","")
            txn=request.POST.get("razorpay_payment_id","")
            if not signature_ok(settings.RAZORPAY_KEY_SECRET,f"{order}|{txn}".encode(),request.POST.get("razorpay_signature","")): raise ValueError()
            credentials=base64.b64encode(f"{settings.RAZORPAY_KEY_ID}:{settings.RAZORPAY_KEY_SECRET}".encode()).decode()
            req=urllib.request.Request("https://api.razorpay.com/v1/payments/"+urllib.parse.quote(txn,safe=""),headers={"Authorization":"Basic "+credentials})
            try:
                with urllib.request.urlopen(req,timeout=10) as response: item=json.load(response)
            except Exception: return HttpResponse("Payment verification unavailable. Retry shortly.",status=503)
            if item.get("status")!="captured" or item.get("currency")!="INR" or item.get("order_id")!=order: raise ValueError()
            settle(p.pk,order,txn,item["amount"])
    except ValueError: return HttpResponseForbidden()
    return redirect("/dashboard")

@csrf_exempt
@require_POST
def webhook(request):
    if not signature_ok(settings.RAZORPAY_WEBHOOK_SECRET,request.body,request.headers.get("X-Razorpay-Signature","")): return HttpResponseForbidden()
    try:
        data=json.loads(request.body)
        event=request.headers.get("X-Razorpay-Event-Id") or hashlib.sha256(request.body).hexdigest()
        with transaction.atomic():
            _,created=Webhook.objects.get_or_create(event=event)
            if not created: return HttpResponse("duplicate")
            if data["event"]=="payment.captured":
                item=data["payload"]["payment"]["entity"]
                p=Payment.objects.get(order_ref=item["order_id"])
                if item["currency"]!="INR": raise ValueError()
                settle(p.pk,item["order_id"],item["id"],item["amount"])
            elif data["event"]=="refund.processed":
                item=data["payload"]["refund"]["entity"]
                refunded=Payment.objects.filter(transaction=item["payment_id"],amount=item["amount"],state="paid")
                registrations=list(refunded.values_list("registration_id",flat=True))
                refunded.update(state="refunded")
                Registration.objects.filter(pk__in=registrations).update(status="refunded")
                for reg_id in registrations: enqueue("sheets",{"registration":str(reg_id)})
        return HttpResponse("ok")
    except (KeyError,ValueError,Payment.DoesNotExist,Payment.MultipleObjectsReturned): return HttpResponse(status=400)

def audit(user,action): Audit.objects.create(actor=user,action=action)

@admin("view_tournament")
def admin_home(request):
    return page(request,"Organizer console",events=Tournament.objects.all(),summary=f"{Registration.objects.count()} registrations · {Payment.objects.filter(state='paid').count()} paid",jobs=Job.objects.exclude(state="done"),audits=Audit.objects.order_by("-created")[:20])

@admin("view_registration")
def admin_regs(request):
    if request.method=="POST":
        if not (request.user.is_superuser or request.user.has_perm("league.change_registration")): return HttpResponseForbidden()
        reg=get_object_or_404(Registration,pk=request.POST.get("id"))
        status=request.POST.get("status")
        if status not in ("approved","rejected","confirmed"): return HttpResponse(status=400)
        if reg.tournament.fee and not reg.payments.filter(state="paid").exists() and status!="rejected": return HttpResponse(status=400)
        team=request.POST.get("team","").strip()
        if team: reg.team=team[:100]
        reg.status=status; reg.save(); audit(request.user,f"Registration {reg.pk}: {status}")
        enqueue("sheets",{"registration":str(reg.pk)})
        return redirect("/admin/registrations")
    regs=Registration.objects.select_related("tournament").filter(team__icontains=request.GET.get("q",""))
    return page(request,"Registrations",regs=regs,admin_regs=True)

@admin("view_tournament")
@timezone.override("Asia/Kolkata")
def admin_tournaments(request):
    if request.method=="POST":
        if not (request.user.is_superuser or request.user.has_perm("league.change_tournament")): return HttpResponseForbidden()
        from .forms import TournamentForm
        obj=get_object_or_404(Tournament,pk=request.POST["id"]) if request.POST.get("id") else None
        if obj is None and not (request.user.is_superuser or request.user.has_perm("league.add_tournament")): return HttpResponseForbidden()
        form=TournamentForm(request.POST,instance=obj)
        if form.is_valid():
            event=form.save(); audit(request.user,f"Tournament {event.pk} updated")
            return redirect("/admin/tournaments")
    else:
        from .forms import TournamentForm
        obj=get_object_or_404(Tournament,pk=request.GET["id"]) if request.GET.get("id") else None
        form=TournamentForm(instance=obj)
    return page(request,"Manage tournaments",events=Tournament.objects.all(),form=form)

@admin("view_payment")
def admin_payments(request):
    return page(request,"Payment ledger",pays=Payment.objects.select_related("registration__tournament"))

@admin("view_registration")
def export(request):
    response=HttpResponse(content_type="text/csv")
    response["Content-Disposition"]='attachment; filename="registrations.csv"'
    writer=csv.writer(response); writer.writerow(["ID","Tournament","Team","Email","Status"])
    for r in Registration.objects.select_related("tournament"):
        safe=lambda s: "'"+s if s and s[0] in "=+-@\t\r" else s
        writer.writerow([r.pk,safe(r.tournament.name),safe(r.team),safe(r.email),r.status])
    audit(request.user,"Registration CSV exported")
    return response

@admin("change_tournament")
@require_POST
def retry_job(request,pk):
    job=get_object_or_404(Job,pk=pk,state="failed")
    job.state="pending"; job.next_run=timezone.now(); job.save()
    audit(request.user,f"Job {pk} retried")
    return redirect("/admin")

def health(request):
    try:
        with connection.cursor() as c: c.execute("SELECT 1")
        cache.set("health",1,10); cache.get("health")
        return JsonResponse({"status":"ok"})
    except Exception: return JsonResponse({"status":"unavailable"},status=503)
