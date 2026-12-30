import csv
import time
import uuid
from datetime import timedelta
from functools import wraps
from ipaddress import ip_address

from django.conf import settings
from django.contrib import auth, messages
from django.core.cache import cache, caches
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import connection, transaction
from django.db.models import F, Prefetch
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_POST

from . import organizer
from .antispam import submission_error
from .command import prepare_squad
from .forms import PlayerEntry, TournamentForm
from .models import Account, Audit, Job, Player, Registration, SquadProfile, Tournament
from .presentation import published_content
from .services import can_play, enqueue_sheet, save_squad


def page(request, title, **ctx):
    request.turnstile_widget = bool(ctx.get("challenge_action") and settings.TURNSTILE_SITE_KEY)
    return render(
        request,
        "league/page.html",
        {
            "title": title,
            "content": published_content(),
            "email_enabled": settings.EMAIL_ENABLED,
            "turnstile_key": settings.TURNSTILE_SITE_KEY,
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
            if not organizer.authorized(request) or not request.user.has_perm("league." + role):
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
    if "site" not in request.GET:
        if organizer.authorized(request):
            return redirect("/admin")
        if organizer.returning_browser(request):
            return redirect("/login")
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


DEVICE_RULE = "Only mobile phones and tablets are allowed. No emulators or triggers."


def tournament_detail(request, pk):
    event = get_object_or_404(festival_events(), pk=pk)
    if request.GET.get("download") == "rules":
        rules = event.rules or "Use your own game account. One entry per player per tournament."
        response = HttpResponse(
            f"{event.name} — {event.get_mode_display().upper()}\n\n{DEVICE_RULE}\n{rules}\n",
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
            "device_rule": DEVICE_RULE,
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
        device_rule=DEVICE_RULE,
        events=festival_events() if name in ("tournament", "schedule") else [],
    )


@require_POST
def signout(request):
    auth.logout(request)
    response = redirect("/")
    response.delete_cookie(organizer.RETURN_COOKIE)
    return response


def modes(request):
    return page(request, "Choose your game", events=festival_events())


@never_cache
def receipt(request):
    reference = request.session.get("squad_receipt")
    if not reference:
        return redirect("/tournament")
    return page(request, "Registration confirmed", receipt=reference)


@sensitive_post_parameters()
@never_cache
def register(request, game, mode):
    if mode != "squad" or game not in dict(Tournament.GAMES):
        return not_found(request)
    post = request.POST if request.method == "POST" else None
    if post is not None and limited(request, "register", 30):
        return HttpResponse("Too many submissions. Please wait a minute.", status=429)
    selected = request.GET.get("event") or request.POST.get("event")
    if selected and (not selected.isascii() or not selected.isdigit() or len(selected) > 18):
        return not_found(request)
    events = entry_events().filter(game=game, allocated__lt=F("slots")).order_by("starts")
    if selected:
        events = events.filter(pk=selected)
    event = events.first()
    if not event or not event.remaining:
        messages.error(request, "Registration is closed or full. Choose another tournament.")
        return redirect("/tournament")

    team = request.POST.get("team", "").strip()
    players = [
        PlayerEntry(post, prefix=f"p{i}", empty_permitted=i == 5, use_required_attribute=i != 5)
        for i in range(1, 6)
    ]
    if post is not None:
        valid = all([player.is_valid() for player in players])
        if not team or len(team) > 100:
            messages.error(request, "Enter a team name of up to 100 characters.")
        elif post.get("event") != str(event.pk):
            messages.error(request, "Check the selected tournament and submit again.")
        elif valid:
            roster = [player.cleaned_data for player in players if player.cleaned_data]
            if not post.get("consent"):
                messages.error(request, "Confirm permission to share player details.")
            elif error := submission_error(request, "register"):
                messages.error(request, error)
            else:
                try:
                    reg, _ = save_squad(event.pk, team, roster, game=game)
                except Tournament.DoesNotExist:
                    return redirect("/tournament")
                except ValueError as exc:
                    messages.error(request, str(exc))
                else:
                    request.session["squad_receipt"] = str(reg.pk)
                    return redirect("/register/confirmed")
    return page(
        request, event.get_game_display() + " squad", registration=True,
        game_slug=game, game_name=event.get_game_display(), tournament=event,
        players=players, team=team, challenge_action="register",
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
@never_cache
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


@never_cache
@require_GET
def sheet_snapshot(request):
    from .registration_sheet import authorized_script, snapshot

    if not authorized_script(request):
        return HttpResponseForbidden()
    return JsonResponse(snapshot())
