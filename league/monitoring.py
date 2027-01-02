"""Bounded operational metrics shared by all serverless workers."""

import logging
from datetime import timedelta

from django.contrib.sessions.models import Session
from django.db import DatabaseError, connection, transaction
from django.http import HttpResponseForbidden, JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import OperationSignal, SheetPull
from .registration_sheet import authorized_script

logger = logging.getLogger(__name__)
MAX_LAG = timedelta(minutes=12)


def record(name):
    with connection.cursor() as cursor:
        cursor.execute(
            """INSERT INTO league_operationsignal (name, updated, count) VALUES (%s, %s, 1)
            ON CONFLICT (name) DO UPDATE SET updated=EXCLUDED.updated,
            count=league_operationsignal.count+1""",
            [name, timezone.now()],
        )


def report_error(request, status):
    match = getattr(request, "resolver_match", None)
    # Only route templates, never request paths or query strings.
    route = getattr(match, "route", None) or "unknown"
    label = f"{status} {route}"[:55]
    logger.error("TEKRON server error %s", label)
    try:
        with transaction.atomic():
            hour = timezone.now().strftime("%Y%m%d%H")
            record(f"error:{hour}:{label}")
            OperationSignal.objects.filter(
                name__startswith="error:", updated__lt=timezone.now() - timedelta(days=7)
            ).delete()
    except DatabaseError:
        logger.error("TEKRON metrics store unavailable")


@transaction.atomic
def clean_sessions():
    # Heartbeats share one daily lock across all Vercel workers.
    signal, created = OperationSignal.objects.select_for_update().get_or_create(
        name="sessions_cleaned", defaults={"updated": timezone.now()}
    )
    if created or timezone.now() - signal.updated >= timedelta(days=1):
        Session.objects.filter(expire_date__lt=timezone.now()).delete()
        record("sessions_cleaned")


def sync_healthy():
    signals = OperationSignal.objects.in_bulk(
        ["sheet_ok", "sheet_failed", "backup_ok", "backup_failed"]
    )
    now = timezone.now()
    for kind, lag in (("sheet", MAX_LAG), ("backup", timedelta(hours=26))):
        ok = signals.get(kind + "_ok")
        failed = signals.get(kind + "_failed")
        if not ok or now - ok.updated > lag or (failed and failed.updated > ok.updated):
            return False
    return SheetPull.objects.filter(pk=1, fetched_at__gte=now - MAX_LAG).exists()


def overview():
    now = timezone.now()
    pull = SheetPull.objects.filter(pk=1).first()
    signals = OperationSignal.objects.in_bulk(
        ["sheet_ok", "sheet_failed", "backup_ok", "backup_failed"]
    )
    backup = signals.get("backup_ok")
    backup_failure = signals.get("backup_failed")
    backup_problem = (
        not backup
        or now - backup.updated > timedelta(hours=26)
        or (backup_failure and backup_failure.updated > backup.updated)
    )
    written = signals.get("sheet_ok")
    failed = signals.get("sheet_failed")
    if failed and (not written or failed.updated > written.updated):
        problem = "The spreadsheet check failed. Review the club script execution log."
    elif not pull or now - pull.fetched_at > MAX_LAG:
        problem = "No spreadsheet fetch in 12 minutes. Check the five-minute trigger."
    elif not written or now - written.updated > MAX_LAG:
        problem = "Sheet writes are unverified. Check the Roster, Teams and Players tabs."
    else:
        problem = ""
    errors = list(
        OperationSignal.objects.filter(
            name__startswith="error:", updated__gte=now - timedelta(hours=24)
        ).order_by("-updated")
    )
    return dict(
        backup=backup,
        backup_problem=backup_problem,
        sheet_problem=problem,
        sheet_written=written,
        incidents=errors[:5],
        error_count=sum(e.count for e in errors),
    )


# Only the verified Google script identity can call this endpoint. No session auth.
@csrf_exempt
@never_cache
@require_POST
def heartbeat(request):
    if not authorized_script(request):
        return HttpResponseForbidden()
    state = request.POST.get("state")
    kind = request.POST.get("kind", "sheet")
    if kind not in ("sheet", "backup") or state not in ("ok", "failed"):
        return JsonResponse({"error": "invalid state"}, status=400)
    if kind == "sheet":
        clean_sessions()
    record(kind + "_" + state)
    latest = (
        OperationSignal.objects.filter(
            name__startswith="error:", updated__gte=timezone.now() - timedelta(minutes=15)
        )
        .order_by("-updated")
        .first()
    )
    return JsonResponse({"recent_error": latest.updated.isoformat() if latest else None})
