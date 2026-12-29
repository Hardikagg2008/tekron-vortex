import csv
import time
import uuid
from datetime import timedelta
from functools import wraps
from ipaddress import ip_address

from django.conf import settings
from django.contrib import auth, messages
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache, caches
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, connection, transaction
from django.db.models import Prefetch
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .command import prepare_squad
from .forms import TournamentForm
from .models import Account, Audit, Job, Player, Registration, SquadProfile, Tournament
from .presentation import published_content
from .services import can_play, consume_token, enqueue_sheet, issue_token, register_team


def clear_registration_target(request):
    for key in ("registration_mode", "registration_event", "registration_game"):
        request.session.pop(key, None)


def registration_target(request):
    mode = request.session.get("registration_mode")
    game = request.session.get("registration_game", "bgmi")
    if mode != "squad" or game not in dict(Tournament.GAMES):
        return None
    event_id = request.session.get("registration_event")
    path = f"/register/{game}/{mode}"
    return f"{path}?event={event_id}" if event_id else path


def page(request, title, **ctx):
    if registration_target(request) and title in ("Sign in", "Create account", "Verify email"):
        ctx["pending_mode"] = request.session["registration_mode"]
        ctx["pending_event"] = Tournament.objects.filter(
            pk=request.session.get("registration_event")
        ).first()
    return render(
        request,
        "league/page.html",
        {
            "title": title,
            "content": published_content(),
            "email_enabled": settings.EMAIL_ENABLED,
            **ctx,
        },
    )


def client_ip(request):
    # Only the Vercel edge is trusted to supply forwarded addresses.
    address = request.META.get("REMOTE_ADDR")
    if settings.VERCEL:
        address = request.META.get("HTTP_X_VERCEL_FORWARDED_FOR") or request.META.get(
            "HTTP_X_FORWARDED_FOR"
        )
    try:
        return str(ip_address((address or "").strip()))
    except ValueError:
        return "unknown"


def limited(request, key, limit=12):
    if settings.LOAD_TEST_RATE_MULTIPLIER > 1:
        limit *= settings.LOAD_TEST_RATE_MULTIPLIER
    bucket = f"rate:{key}:{client_ip(request)}:{int(time.time()) // 60}"
    if cache.add(bucket, 1, 65):
        return False
    try:
        return cache.incr(bucket) > limit
    except ValueError:
        return True


def authenticated(fn):
    @wraps(fn)
    def inner(request, *a, **kw):
        if not request.user.is_authenticated:
            return redirect("/login")
        return fn(request, *a, **kw)

    return inner


def admin(role):
    def decorate(fn):
        @wraps(fn)
        def inner(request, *a, **kw):
            if not request.user.is_authenticated:
                return redirect("/login")
            if settings.ADMIN_ALLOWED_IPS and client_ip(request) not in settings.ADMIN_ALLOWED_IPS:
                return HttpResponseForbidden()
            if not request.user.is_active or not request.user.is_staff:
                return HttpResponseForbidden()
            verified = (
                Account.objects.filter(user=request.user).values_list("verified", flat=True).first()
            )
            if verified is None and settings.EMAIL_ENABLED:
                return redirect("/verify-email")
            if not verified or not (
                request.user.is_superuser or request.user.has_perm("league." + role)
            ):
                return HttpResponseForbidden()
            return fn(request, *a, **kw)

        return inner

    return decorate


def entry_events():
    from django.db.models import Q

    now = timezone.now()
    return (
        festival_events()
        .filter(open=True, mode="squad", starts__gt=now)
        .filter(Q(registration_deadline__isnull=True) | Q(registration_deadline__gt=now))
    )


def availability(request):
    rows = entry_events().values_list("pk", "slots", "allocated")
    response = JsonResponse({str(pk): total - used for pk, total, used in rows})
    response["Cache-Control"] = "no-store"
    return response


def festival_events():
    return Tournament.objects.filter(
        mode__in=("squad", "tba"), game__in=dict(Tournament.GAMES)
    ).order_by("game")


FESTIVAL_PRIZE = "₹80,000"


@never_cache
def home(request):
    # Never share a session, account menu, flash message or CSRF token.
    anonymous = (
        settings.CACHE_LANDING
        and request.method == "GET"
        and not request.headers.get("Cookie")
        and not request.headers.get("Authorization")
        and not request.user.is_authenticated
    )
    if anonymous:
        key = f"{request.scheme}://{request.get_host()}/"
        html = caches["landing"].get(key)
        if html is not None:
            return HttpResponse(html)
    events = list(festival_events().defer("match_info", "announcement", "rules", "standings"))
    response = render(
        request,
        "league/home.html",
        {
            "content": published_content(),
            "festival_prize": FESTIVAL_PRIZE,
            "events": events,
            "title": "TEKRON 3.0 · Vortex Club",
            "video_webm": settings.CINEMA_VIDEO_WEBM,
            "video_mp4": settings.CINEMA_VIDEO_MP4,
            "cinema_poster": settings.CINEMA_POSTER,
            "notices": [event for event in events if event.public_notice],
        },
    )
    if anonymous and not response.cookies and not request.META.get("CSRF_COOKIE_NEEDS_UPDATE"):
        caches["landing"].set(key, response.content)
    return response


@never_cache
def matches(request):
    events = festival_events().order_by("game", "starts", "pk")
    if request.GET.get("fragment") == "1":
        return render(request, "league/boards.html", {"boards": events})
    return page(request, "Match centre", boards=events)


def tournament_detail(request, pk):
    event = get_object_or_404(festival_events(), pk=pk)
    if request.GET.get("download") == "rules":
        rules = event.rules or "Use your own game account. One entry per player per tournament."
        response = HttpResponse(
            f"{event.name} — {event.get_mode_display().upper()}\n\n{rules}\n",
            content_type="text/plain; charset=utf-8",
        )
        response["Content-Disposition"] = f'attachment; filename="tekron-rules-{event.pk}.txt"'
        return response
    return render(
        request,
        "league/detail.html",
        {
            "title": event.name,
            "content": published_content(),
            "event": event,
            "festival_prize": FESTIVAL_PRIZE,
        },
    )


def not_found(request, exception=None):
    return render(request, "league/not_found.html", status=404)


def info(request, name):
    content = {
        "about": "Vortex Club presents TEKRON 3.0 at Newton School of Technology, Ajeenkya DY Patil University, Pune. BGMI, Free Fire and Real Cricket · Sponsored by KRAFTON · 29–31 January 2027.",
        "tournament": "Compare games, formats and registration status.",
        "rules": "Use your own game account. One entry per player per tournament. Follow organizer instructions and fair-play rules.",
        "schedule": "All tournament times are in India Standard Time (IST).",
        "contact": "Meet the Vortex Club tournament coordinators.",
    }
    if name not in content:
        return not_found(request)
    return page(
        request,
        name.title(),
        description=content[name],
        events=festival_events() if name in ("tournament", "schedule") else [],
    )


def after_login(request):
    invite = request.session.pop("squad_invite", None)
    if invite:
        return redirect(f"/invite/{invite}")
    target = registration_target(request)
    if target:
        return redirect(target)
    if request.user.is_staff and not can_play(request.user):
        return redirect("/verify-email")
    return redirect("/admin" if request.user.is_staff else "/dashboard")


def signup(request):
    if request.method == "POST":
        if limited(request, "signup"):
            return HttpResponse(status=429)
        email = request.POST.get("email", "").strip().lower()
        password = request.POST.get("password", "")
        try:
            validate_email(email)
            domain = email.rsplit("@", 1)[-1]
            if domain in {
                "mailinator.com",
                "10minutemail.com",
                "guerrillamail.com",
                "temp-mail.org",
            }:
                raise ValidationError("Please use a permanent email address.")
            validate_password(password)
            with transaction.atomic():
                if User.objects.filter(username=email).exists():
                    raise ValidationError("Account already exists.")
                user = User.objects.create_user(username=email, email=email, password=password)
                Account.objects.create(user=user)
                if settings.EMAIL_ENABLED:
                    issue_token(user, "verify")
            if not settings.EMAIL_ENABLED:
                auth.login(request, user)
                return after_login(request)
            if registration_target(request):
                auth.login(request, user)
            return redirect("/verify-email")
        except (ValidationError, IntegrityError) as e:
            messages.error(request, str(e))
    return page(request, "Create account", fields=["email", "password"])


def signin(request):
    if request.method == "POST":
        if limited(request, "login"):
            return HttpResponse(status=429)
        user = auth.authenticate(
            request,
            username=request.POST.get("email", "").strip().lower(),
            password=request.POST.get("password", ""),
        )
        if user:
            auth.login(request, user)
            return after_login(request)
        messages.error(request, "Invalid email or password.")
    return page(request, "Sign in", fields=["email", "password"])


@require_POST
def signout(request):
    auth.logout(request)
    return redirect("/")


def verify(request):
    if not settings.EMAIL_ENABLED:
        return redirect("/dashboard" if request.user.is_authenticated else "/login")
    raw = request.POST.get("token", "")
    if request.method == "POST":
        if raw:
            verified = consume_token(raw, "verify")
            if verified:
                messages.success(request, "Mailbox access verified.")
                if request.user == verified and registration_target(request):
                    return redirect(registration_target(request))
                if request.user == verified and verified.is_staff:
                    return redirect("/admin")
                if not request.user.is_authenticated:
                    return redirect("/login")
            else:
                messages.error(request, "Link expired or already used.")
        elif request.user.is_authenticated:
            if not request.user.email:
                messages.error(
                    request, "Ask an organizer to set an email address for this account."
                )
            elif limited(request, "resend", 4):
                return HttpResponse(status=429)
            else:
                issue_token(request.user, "verify")
                messages.success(request, "Verification email queued. Open the link in your inbox.")
            return redirect("/verify-email")
        if registration_target(request):
            return redirect("/verify-email")
        return redirect("/dashboard" if request.user.is_authenticated else "/verify-email")
    return page(
        request,
        "Verify email",
        token=request.GET.get("token", ""),
        description="Verification confirms access to your mailbox.",
        verify=True,
    )


def forgot(request):
    if not settings.EMAIL_ENABLED:
        return redirect("/dashboard" if request.user.is_authenticated else "/login")
    if request.method == "POST":
        if limited(request, "forgot", 5):
            return HttpResponse(status=429)
        user = User.objects.filter(
            username=request.POST.get("email", "").strip().lower(), is_active=True
        ).first()
        if user:
            issue_token(user, "reset")
        messages.success(request, "If the account exists, a reset link will be sent.")
    return page(request, "Reset password", fields=["email"])


def reset(request):
    if not settings.EMAIL_ENABLED:
        return redirect("/dashboard" if request.user.is_authenticated else "/login")
    if request.method == "POST":
        if limited(request, "reset", 10):
            return HttpResponse(status=429)
        password = request.POST.get("password", "")
        try:
            validate_password(password)
        except ValidationError as e:
            messages.error(request, str(e))
            return page(
                request, "Choose password", token=request.POST.get("token", ""), fields=["password"]
            )
        with transaction.atomic():
            user = consume_token(request.POST.get("token", ""), "reset")
            if user:
                user.set_password(password)
                user.save()
                return redirect("/login")
        messages.error(request, "Invalid or expired link.")
    return page(request, "Choose password", token=request.GET.get("token", ""), fields=["password"])


def modes(request):
    return page(request, "Choose your game", events=festival_events())


def register(request, game, mode):
    if mode != "squad" or game not in dict(Tournament.GAMES):
        return not_found(request)
    events = entry_events().filter(game=game).order_by("starts")
    selected = request.POST.get("event") or request.GET.get("event")
    if selected and (not selected.isascii() or not selected.isdigit() or len(selected) > 18):
        return not_found(request)
    if selected and not events.filter(pk=selected).exists():
        messages.error(request, "This tournament is no longer available. Choose another event.")
        clear_registration_target(request)
        return redirect("/tournament")
    if not events.exists():
        return redirect("/tournament")
    request.session["registration_game"] = game
    request.session["registration_mode"] = mode
    request.session["registration_event"] = int(selected) if selected else None
    if not request.user.is_authenticated:
        return redirect("/login")
    if not can_play(request.user):
        return redirect("/verify-email")
    if request.method == "POST":
        if limited(request, "register", 30):
            return HttpResponse(status=429)
        try:
            event = get_object_or_404(events, pk=request.POST.get("event"))
            players = [
                (
                    request.POST.get(f"name{i}", "").strip()[:80],
                    request.POST.get(f"uid{i}", "").strip(),
                )
                for i in range(Registration.SQUAD_SIZE)
            ]
            reg, created = register_team(
                request.user,
                event.pk,
                request.POST.get("team", "").strip()[:100] or players[0][0],
                players,
            )
            clear_registration_target(request)
            if created:
                messages.success(
                    request, f"{reg.team} · {event.get_game_display()}", extra_tags="squad-created"
                )
            else:
                messages.info(request, "You already registered for this tournament.")
            return redirect("/dashboard")
        except (ValueError, TypeError) as e:
            messages.error(request, str(e))
    return page(
        request,
        dict(Tournament.GAMES)[game] + " squad",
        game_slug=game,
        game_name=dict(Tournament.GAMES)[game],
        events=events,
        register_count=range(Registration.SQUAD_SIZE),
        registration=True,
        selected_id=int(selected) if selected else None,
    )


@authenticated
@never_cache
def dashboard(request):
    regs = list(
        Registration.objects.filter(user=request.user)
        .select_related("tournament", "profile")
        .prefetch_related(Prefetch("players", queryset=Player.objects.order_by("pk")))
        .order_by("-created")
    )
    memberships = list(
        Player.objects.filter(member=request.user)
        .select_related("registration__profile", "registration__tournament", "tournament")
        .prefetch_related(Prefetch("registration__players", queryset=Player.objects.order_by("pk")))
    )
    for squad in regs + [player.registration for player in memberships]:
        prepare_squad(squad)
    for r in regs:
        r.can_invite = r.ready and not r.ended
    ready = sum(r.ready for r in regs)
    return page(
        request,
        "Vortex Command Centre",
        vortex_id=f"VTX-{request.user.pk:06d}",
        account=Account.objects.filter(user=request.user).first(),
        regs=regs,
        memberships=memberships,
        ready_count=ready,
        player_name=request.user.first_name or request.user.username.partition("@")[0],
    )


@authenticated
@require_POST
@never_cache
def manage_invite(request, pk):
    if limited(request, "invite", 30):
        return HttpResponse(status=429)
    with transaction.atomic():
        player = get_object_or_404(
            Player.objects.select_for_update(),
            pk=pk,
            registration__user=request.user,
            member__isnull=True,
        )
        if player.pk == player.registration.players.order_by("pk").first().pk:
            return HttpResponseForbidden()
        if request.POST.get("action") == "cancel":
            player.invite_key = player.invite_expires = None
            player.invite_email = ""
        else:
            if not player.registration.ready or player.tournament.ends <= timezone.now():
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
            player.invite_expires = min(
                timezone.now() + timedelta(hours=48), player.tournament.ends
            )
        player.save(update_fields=["invite_email", "invite_key", "invite_expires"])
    return redirect(f"/dashboard#player-{pk}")


@never_cache
def accept_invite(request, key):
    if not request.user.is_authenticated:
        request.session["squad_invite"] = str(key)
        return page(request, "Squad invitation", invite_login=True)
    if not can_play(request.user):
        return page(request, "Squad invitation", invite_verify=True)
    if request.method == "POST" and limited(request, "accept-invite", 15):
        return HttpResponse(status=429)
    with transaction.atomic():
        # Lock in the same order as registration so one account cannot join two squads.
        candidates = Player.objects.filter(
            invite_key=key,
            invite_email__iexact=request.user.email,
            member__isnull=True,
            registration__status__in=Registration.READY_STATUSES,
        )
        event_id = get_object_or_404(candidates, invite_expires__gt=timezone.now()).tournament_id
        event = get_object_or_404(
            Tournament.objects.select_for_update(), pk=event_id, ends__gt=timezone.now()
        )
        player = get_object_or_404(
            candidates.select_for_update(), tournament=event, invite_expires__gt=timezone.now()
        )
        if request.method == "POST":
            if request.POST.get("uid", "").strip() != player.uid:
                messages.error(request, "The game UID must match the invited roster slot.")
            elif (
                Registration.objects.filter(user=request.user, tournament=event).exists()
                or Player.objects.filter(member=request.user, tournament=event).exists()
            ):
                messages.error(request, "You already belong to a squad in this tournament.")
            else:
                player.member = request.user
                player.invite_key = player.invite_expires = None
                player.invite_email = ""
                player.save(
                    update_fields=["member", "invite_key", "invite_expires", "invite_email"]
                )
                messages.success(request, "Squad joined.")
                return redirect("/dashboard")
    return page(request, "Join squad", invited_player=player)


def audit(user, action):
    Audit.objects.create(actor=user, action=action)


@admin("view_tournament")
def admin_home(request):
    return page(
        request,
        "Organizer console",
        events=Tournament.objects.all(),
        summary=f"{Registration.objects.count()} registrations",
        jobs=Job.objects.exclude(state="done"),
        audits=Audit.objects.order_by("-created")[:20],
    )


@never_cache
@admin("view_registration")
def verify_pass(request, registration, player):
    person = get_object_or_404(
        Player.objects.select_related("registration__tournament"),
        pk=player,
        registration_id=registration,
    )
    squad = person.registration
    ready = squad.ready and squad.tournament.ends > timezone.now()
    return page(request, "Player pass", holder=person, pass_valid=ready)


@admin("view_registration")
def admin_regs(request):
    if request.method == "POST":
        if not (request.user.is_superuser or request.user.has_perm("league.change_registration")):
            return HttpResponseForbidden()
        reg = get_object_or_404(Registration, pk=request.POST.get("id"))
        status = request.POST.get("status")
        if status not in Registration.ADMIN_STATUSES:
            return HttpResponse(status=400)
        team = request.POST.get("team", "").strip()
        if team:
            reg.team = team[:100]
        if reg.tournament.ends <= timezone.now() and "certificate" in request.POST:
            SquadProfile.objects.update_or_create(
                registration=reg,
                defaults={
                    "certificate_released": request.POST["certificate"] == "release"
                    and status in Registration.READY_STATUSES
                },
            )
        reg.status = status
        reg.save()
        audit(request.user, f"Registration {reg.pk}: {status}")
        enqueue_sheet(reg)
        return redirect("/admin/registrations")
    regs = (
        Registration.objects.select_related("tournament", "profile")
        .defer("profile__logo")
        .prefetch_related("players")
        .filter(team__icontains=request.GET.get("q", ""))
    )
    return page(
        request,
        "Registrations",
        regs=regs,
        admin_regs=True,
        statuses=Registration.ADMIN_STATUSES,
        now=timezone.now(),
    )


@admin("view_tournament")
@timezone.override("Asia/Kolkata")
@transaction.atomic
def admin_tournaments(request):
    if request.method == "POST":
        if not (request.user.is_superuser or request.user.has_perm("league.change_tournament")):
            return HttpResponseForbidden()
        obj = (
            get_object_or_404(Tournament.objects.select_for_update(), pk=request.POST["id"])
            if request.POST.get("id")
            else None
        )
        if obj is None and not (
            request.user.is_superuser or request.user.has_perm("league.add_tournament")
        ):
            return HttpResponseForbidden()
        form = TournamentForm(request.POST, instance=obj)
        if form.is_valid():
            event = form.save()
            transaction.on_commit(caches["landing"].clear)
            audit(request.user, f"Tournament {event.pk} updated")
            return redirect("/admin/tournaments")
    else:
        obj = get_object_or_404(Tournament, pk=request.GET["id"]) if request.GET.get("id") else None
        form = TournamentForm(instance=obj)
    return page(request, "Manage tournaments", events=Tournament.objects.all(), form=form)


def csv_cell(value):
    """Escape spreadsheet formula prefixes in user-supplied text."""
    return "'" + value if value and value[0] in "=+-@\t\r" else value


@admin("view_registration")
def export(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="registrations.csv"'
    writer = csv.writer(response)
    writer.writerow(["ID", "Tournament", "Team", "Email", "Status"])
    for r in Registration.objects.select_related("tournament"):
        writer.writerow(
            [r.pk, csv_cell(r.tournament.name), csv_cell(r.team), csv_cell(r.email), r.status]
        )
    audit(request.user, "Registration CSV exported")
    return response


@admin("change_tournament")
@require_POST
def retry_job(request, pk):
    job = get_object_or_404(Job, pk=pk, state="failed")
    job.state = "pending"
    job.next_run = timezone.now()
    job.save()
    audit(request.user, f"Job {pk} retried")
    return redirect("/admin")


@never_cache
def health(request):
    try:
        with connection.cursor() as c:
            c.execute("SELECT 1")
        probe = uuid.uuid4().hex
        key = f"health:{probe}"
        cache.set(key, probe, 10)
        if cache.get(key) != probe:
            return JsonResponse({"status": "unavailable"}, status=503)
        return JsonResponse({"status": "ok"})
    except Exception:
        return JsonResponse({"status": "unavailable"}, status=503)
