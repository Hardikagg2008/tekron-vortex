import csv, json, hashlib, time, urllib.request, urllib.parse, base64
from functools import wraps
from django.conf import settings
from django.contrib import auth, messages
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.cache import cache
from django.db import transaction, IntegrityError, connection
from django.http import HttpResponse, JsonResponse, HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from .models import *
from .services import *

def page(request,title,**ctx):
    return render(request,"league/page.html",{"title":title,**ctx})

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

def home(request):
    upcoming=Tournament.objects.filter(open=True,starts__gt=timezone.now()).order_by("starts")
    return render(request,"league/home.html",{"title":"Tekron Vortex Esports","home":True,
        "events":upcoming,"next_event":upcoming.first(),
        "video_webm":settings.CINEMA_VIDEO_WEBM,"video_mp4":settings.CINEMA_VIDEO_MP4,
        "cinema_poster":settings.CINEMA_POSTER})

def tournament_detail(request,pk):
    event=get_object_or_404(Tournament,pk=pk)
    return render(request,"league/detail.html",{"title":event.name,"event":event})

def info(request,page_name=None,page=None):
    name=page or page_name
    content={"about":"Tekron Vortex brings competitive BGMI players together for organized tournaments.",
    "tournament":"Explore upcoming competitive events and secure your place.",
    "rules":"Use your own BGMI account. One entry per player per tournament. Follow organizer instructions and fair-play rules.",
    "schedule":"Tournament times are shown in UTC.",
    "contact":"For tournament support, email "+settings.DEFAULT_FROM_EMAIL}
    if name not in content: return HttpResponse(status=404)
    return globals()["page"](request,name.title(),description=content[name],events=Tournament.objects.all() if name in ("tournament","schedule") else [])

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
            return redirect("/verify-email")
        except (ValidationError,IntegrityError) as e: messages.error(request,str(e))
    return page(request,"Create account",fields=["email","password"])

def signin(request):
    if request.method=="POST":
        if limited(request,"login"): return HttpResponse(status=429)
        user=auth.authenticate(request,username=request.POST.get("email","").strip().lower(),password=request.POST.get("password",""))
        if user:
            auth.login(request,user)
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
            if consume_token(raw,"verify"): messages.success(request,"Mailbox access verified.")
            else: messages.error(request,"Link expired or already used.")
        elif request.user.is_authenticated:
            if not limited(request,"resend",4): issue_token(request.user,"verify")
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
    return page(request,"Choose your format",modes=True)

@authenticated
def register(request,mode):
    if mode not in ("solo","duo","squad"): return HttpResponse(status=404)
    events=Tournament.objects.filter(mode=mode,open=True)
    if request.method=="POST":
        if limited(request,"register",30): return HttpResponse(status=429)
        try:
            event=get_object_or_404(Tournament,pk=request.POST.get("event"),mode=mode)
            players=[(request.POST.get(f"name{i}","").strip()[:80],request.POST.get(f"uid{i}","").strip()) for i in range({"solo":1,"duo":2,"squad":4}[mode])]
            register_team(request.user,event.pk,request.POST.get("team","").strip()[:100] or players[0][0],players)
            return redirect("/dashboard")
        except (ValueError,TypeError) as e: messages.error(request,str(e))
    return page(request,mode.title()+" registration",events=events,register_count=range({"solo":1,"duo":2,"squad":4}[mode]),registration=True)

@authenticated
def dashboard(request):
    return page(request,"Player dashboard",account=Account.objects.filter(user=request.user).first(),regs=Registration.objects.filter(user=request.user).select_related("tournament"))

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
