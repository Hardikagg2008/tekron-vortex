import csv
import hashlib
import uuid
from functools import wraps
from ipaddress import ip_address
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import auth, messages
from django.core.cache import cache, caches
from django.db import connection, transaction
from django.db.models import Prefetch, Q
from django.http import Http404, HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import console, monitoring, organizer
from .antispam import form_ticket, limited, submission_error
from .command import prepare_squad
from .forms import PlayerEntry, RegistrationLookup, TournamentForm
from .models import Audit, Job, Player, Registration, SheetPull, SquadProfile, Tournament
from .presentation import published_content
from .services import enqueue_sheet, save_squad


def page(request, title, **ctx):
    request.turnstile_widget = bool(ctx.get("challenge_action") and settings.TURNSTILE_SITE_KEY)
    return render(
        request,
        "league/console.html" if ctx.get("console_page") else "league/page.html",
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
    now = timezone.now()
    return (
        festival_events()
        .filter(open=True, paused=False, mode__in=("squad", "solo"), starts__gt=now)
        .filter(Q(opens_at__isnull=True) | Q(opens_at__lte=now))
        .filter(Q(registration_deadline__isnull=True) | Q(registration_deadline__gt=now))
    )


@never_cache
def availability(request):
    if request.GET.get("states") == "1":
        return JsonResponse(
            {
                str(e.pk): dict(
                    status=e.registration_status,
                    slots=e.slot_label,
                    allocated=e.allocated,
                    limit=e.slots,
                    opening=e.opens_at,
                    deadline=e.closes_at,
                )
                for e in festival_events()
            }
        )
    return JsonResponse({str(e.pk): e.capacity_left for e in entry_events()})


def festival_events():
    return Tournament.objects.filter(
        mode__in=("squad", "solo", "tba"), game__in=dict(Tournament.GAMES)
    ).order_by("game")


FESTIVAL_PRIZE = "₹80,000"


@never_cache
def home(request):
    if "site" not in request.GET:
        if organizer.authorized(request):
            return redirect("/admin")
        if organizer.returning_browser(request):
            return redirect("/login")
    events = list(festival_events().defer("match_info", "announcement", "rules", "standings"))
    # Never share a session, account menu, flash message or CSRF token.
    anonymous = (
        settings.CACHE_LANDING
        and request.method == "GET"
        and not request.headers.get("Cookie")
        and not request.headers.get("Authorization")
        and not request.user.is_authenticated
    )
    if anonymous:
        # A second worker may have changed the window or taken the last slot.
        version = [
            (
                e.pk,
                e.game,
                e.mode,
                e.registration_status,
                e.slots,
                e.allocated,
                e.opens_at,
                e.closes_at,
                e.registration_deadline,
                e.public_notice,
                e.name,
                e.starts,
            )
            for e in events
        ]
        digest = hashlib.sha256(repr(version).encode()).hexdigest()
        key = f"{request.scheme}://{request.get_host()}/{digest}"
        html = caches["landing"].get(key)
        if html is not None:
            return HttpResponse(html)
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
        "privacy": "How Vortex Club handles your TEKRON 3.0 registration details.",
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
    entry = Registration.objects.select_related("tournament").filter(pk=reference).first()
    if not entry:
        return redirect("/tournament")
    return page(
        request, "Registration confirmed", receipt=reference, solo=entry.tournament.individual
    )


@sensitive_post_parameters()
@never_cache
def register(request, game, mode):
    solo = game == "real-cricket"
    if solo and mode == "squad" and request.method == "GET":
        event = entry_events().filter(game=game).first()
        return redirect(event.registration_url if event else "/tournament")
    if mode != ("solo" if solo else "squad") or game not in dict(Tournament.GAMES):
        return not_found(request)
    post = request.POST if request.method == "POST" else None
    if post is not None and limited(client_ip(request)):
        return HttpResponse("Too many submissions. Please wait a minute.", status=429)
    selected = request.GET.get("event") or request.POST.get("event")
    if selected and (not selected.isascii() or not selected.isdigit() or len(selected) > 18):
        return not_found(request)
    events = festival_events().filter(game=game).order_by("starts")
    if selected:
        events = events.filter(pk=selected)
    available = list(events)
    event = next((e for e in available if e.accepting_entries), None)
    if not event:
        if available:
            messages.error(
                request,
                f"{available[0].get_game_display} registration · {available[0].registration_status}",
            )
        return redirect("/tournament")

    team = request.POST.get("team", "").strip()
    players = [
        PlayerEntry(post, prefix=f"p{i}", empty_permitted=i == 5, use_required_attribute=i != 5)
        for i in range(1, 2 if solo else 6)
    ]
    if post is not None:
        valid = all([player.is_valid() for player in players])
        if solo and any(key.startswith(("p2-", "p3-", "p4-", "p5-")) for key in post):
            messages.error(request, "Real Cricket requires exactly one player.")
        elif not solo and (not team or len(team) > 100):
            messages.error(request, "Enter a team name of up to 100 characters.")
        elif post.get("event") != str(event.pk):
            messages.error(request, "Check the selected tournament and submit again.")
        elif valid:
            roster = [player.cleaned_data for player in players if player.cleaned_data]
            if not post.get("consent"):
                messages.error(request, "Confirm permission to share player details.")
            elif error := submission_error(request, "register", event.pk):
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
        request,
        event.get_game_display() + (" registration" if solo else " squad"),
        registration=True,
        solo=solo,
        game_slug=game,
        game_name=event.get_game_display(),
        tournament=event,
        players=players,
        team=team,
        challenge_action="register",
        ticket=form_ticket(request, event.pk),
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
    ready = sum(r.ready for r in regs)
    return page(
        request,
        "Vortex Command Centre",
        vortex_id=f"VTX-{request.user.pk:06d}",
        regs=regs,
        memberships=memberships,
        ready_count=ready,
        player_name=request.user.first_name or request.user.username.partition("@")[0],
    )


def audit(user, action):
    Audit.objects.create(actor=user, action=action)


@admin("view_registration")
@never_cache
def admin_home(request):
    return page(
        request,
        "Overview",
        console_page="overview",
        **console.overview(festival_events()),
        **monitoring.overview(),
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


def event_id(value):
    if (
        not value
        or len(value) > 19
        or not value.isascii()
        or not value.isdigit()
        or not 0 < int(value) < 2**63
    ):
        raise Http404
    return int(value)


def search_params(request):
    params = request.GET.copy()
    params.pop("q", None)
    if "search" in params:
        term = request.session.get("registration_searches", {}).get(params["search"])
        if not term:
            # Never silently broaden an expired filtered export.
            raise Http404
        params["q"] = term
    return params


def start_search(request):
    params = request.POST.copy()
    filters = {
        k: params[k]
        for k, allowed in (
            ("game", dict(Tournament.GAMES)),
            ("sort", console.SORTS),
            ("status", console.STATUSES),
        )
        if params.get(k) in allowed
    }
    term = params.get("q", "").strip()[:254]
    if term:
        searches = request.session.get("registration_searches", {})
        key = uuid.uuid4().hex
        searches[key] = term
        request.session["registration_searches"] = dict(list(searches.items())[-8:])
        filters["search"] = key
    return redirect("/admin/registrations" + ("?" + urlencode(filters) if filters else ""))


@transaction.atomic
def update_registration(request):
    if not request.user.has_perm("league.change_registration"):
        return HttpResponseForbidden()
    try:
        reg_id = uuid.UUID(request.POST.get("id", ""))
    except ValueError:
        return HttpResponse(status=400)
    status = request.POST.get("status")
    team = request.POST.get("team", "").strip()
    if (
        status not in Registration.ADMIN_STATUSES
        or len(team) > 100
        or (
            "certificate" in request.POST and request.POST["certificate"] not in ("hold", "release")
        )
    ):
        return HttpResponse(status=400)
    # Same lock order as signup. A repeated rejection must never free a second slot.
    event_pk = get_object_or_404(
        Registration.objects.only("tournament_id"), pk=reg_id
    ).tournament_id
    event = get_object_or_404(Tournament.objects.select_for_update(), pk=event_pk)
    reg = get_object_or_404(Registration.objects.select_for_update(), pk=reg_id, tournament=event)
    delta = int(status != "rejected") - int(reg.status != "rejected")
    if delta:
        if delta > 0 and event.capacity_left == 0:
            messages.error(
                request, "No slots left. Increase the limit or release a slot before reinstating."
            )
            return redirect("/admin/registrations")
        if event.allocated + delta < 0:
            return HttpResponse(
                "Check the tournament slot count before changing status.", status=409
            )
        event.allocated += delta
        event.save(update_fields=["allocated"])
    if team and not event.individual:
        reg.team = team
    if event.ends <= timezone.now() and "certificate" in request.POST:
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
    messages.success(request, "Registration updated.")
    return redirect("/admin/registrations")


@admin("view_registration")
@never_cache
@sensitive_post_parameters()
@require_http_methods(["GET", "POST"])
def admin_regs(request):
    if request.method == "POST":
        if request.POST.get("action") == "search":
            return start_search(request)
        return update_registration(request)
    if "q" in request.GET:
        return redirect("/admin/registrations")
    params = search_params(request)
    return page(
        request,
        "Registrations",
        console_page="registrations",
        search_term=params.get("q", ""),
        **console.listing(params),
    )


@admin("change_tournament")
@require_POST
@transaction.atomic
def change_state(request):
    event = get_object_or_404(
        Tournament.objects.select_for_update(), pk=event_id(request.POST.get("id"))
    )
    action = request.POST.get("action")
    if action not in ("pause", "stop", "resume"):
        return HttpResponse(status=400)
    if action == "resume" and (
        event.closes_at <= timezone.now() or event.slots == 0 or event.mode == "tba"
    ):
        messages.error(request, "Edit the tournament dates and limit before reopening.")
    else:
        event.open = action != "stop"
        event.paused = action == "pause"
        event.save(update_fields=["open", "paused"])
        audit(request.user, f"{event.name} · {action}")
        messages.success(request, f"{event.name} · {event.registration_status}")
        transaction.on_commit(caches["landing"].clear)
    return redirect("/admin")


@admin("view_tournament")
@never_cache
@require_http_methods(["GET", "POST"])
@timezone.override("Asia/Kolkata")
@transaction.atomic
def admin_tournaments(request):
    events = Tournament.objects.order_by("game", "pk")
    if request.method == "POST":
        if not (request.user.is_superuser or request.user.has_perm("league.change_tournament")):
            return HttpResponseForbidden()
        obj = (
            get_object_or_404(
                Tournament.objects.select_for_update(), pk=event_id(request.POST["id"])
            )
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
            messages.success(request, f"Saved {event.name}.")
            return redirect(f"/admin/tournaments?id={event.pk}")
    else:
        obj = None
        if request.GET.get("id"):
            obj = get_object_or_404(events, pk=event_id(request.GET["id"]))
        elif "new" not in request.GET:
            obj = events.first()
        form = TournamentForm(instance=obj)
    return page(request, "Tournaments", console_page="tournaments", events=events, form=form)


def csv_cell(value):
    """Escape spreadsheet formula prefixes in user-supplied text."""
    return "'" + value if value and value.lstrip().startswith(("=", "+", "-", "@")) else value


@admin("view_registration")
@never_cache
@require_GET
def export(request):
    if "q" in request.GET:
        return HttpResponse(status=400)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="registrations.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "ID",
            "Tournament",
            "Game",
            "Team or player",
            "Contact email",
            "Status",
            "Registered (IST)",
            "Position",
            "Role",
            "Full name",
            "Player email",
            "Phone",
            "In-game name",
            "UID",
        ]
    )
    for r in console.registrations(search_params(request)):
        base = [
            str(r.pk),
            r.tournament.name,
            r.tournament.get_game_display(),
            r.team,
            r.email,
            r.status,
            r.created.astimezone(console.IST).strftime("%Y-%m-%d %H:%M:%S"),
        ]
        for player in r.players.all() or [None]:
            details = [""] * 7
            if player:
                role = (
                    "Individual"
                    if r.tournament.individual
                    else {1: "Captain", 5: "Substitute"}.get(player.position, "Player")
                )
                details = [
                    str(player.position or ""),
                    role,
                    player.full_name,
                    player.email,
                    player.phone,
                    player.name,
                    player.uid,
                ]
            writer.writerow([csv_cell(cell) for cell in base + details])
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
    from .registration_sheet import authorized_script, backup_snapshot, snapshot

    if not authorized_script(request):
        return HttpResponseForbidden()
    if request.GET.get("backup") == "1":
        return JsonResponse(backup_snapshot())
    data = snapshot()
    SheetPull.objects.update_or_create(
        pk=1,
        defaults={
            "registrations": len(data["Teams"]) - 1,
            "players": len(data["Players"]) - 1,
        },
    )
    return JsonResponse(data)


@never_cache
@sensitive_post_parameters()
@require_http_methods(["GET", "POST"])
def lookup(request):
    form = RegistrationLookup()
    entry = error = None
    if request.method == "POST":
        if limited(client_ip(request), scope="lookup", maximum=6):
            return HttpResponse("Too many attempts. Try again in a minute.", status=429)
        error = submission_error(request, "lookup", "lookup")
        if not error:
            submitted = RegistrationLookup(request.POST)
            if submitted.is_valid():
                data = submitted.cleaned_data
                entry = (
                    Registration.objects.filter(
                        tournament__game=data["game"],
                        email=data["email"].lower(),
                        players__position=1,
                        players__uid=data["uid"],
                        players__phone=data["phone"],
                    )
                    .order_by("-created")
                    .values("id", "status")
                    .first()
                )
            if not entry:
                error = (
                    "No matching entry. Check the game and the exact details used at registration."
                )
    return page(
        request,
        "Find your registration",
        lookup_form=form,
        lookup_entry=entry,
        lookup_error=error,
        challenge_action="lookup" if not entry else None,
        ticket=form_ticket(request, "lookup") if not entry else None,
    )
