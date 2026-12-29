from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .models import Job, Registration, SheetRow


def sync_sheet(reg_id):
    if not settings.SHEET_ID:
        raise RuntimeError("Sheets credentials not configured")
    from googleapiclient.discovery import build

    r = Registration.objects.select_related("tournament").get(pk=reg_id)
    row, _ = SheetRow.objects.get_or_create(registration=r)
    import google.auth

    credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/spreadsheets"])
    api = build("sheets", "v4", credentials=credentials, cache_discovery=False)
    values = [[str(r.pk), r.tournament.name, r.team, r.email, r.status]]
    api.spreadsheets().values().update(
        spreadsheetId=settings.SHEET_ID,
        range=f"Registrations!A{row.pk + 1}:E{row.pk + 1}",
        valueInputOption="RAW",
        body={"values": values},
    ).execute()


@shared_task
def drain_jobs():
    # Claim with a lease so a crashed worker can retry.
    for _ in range(100):
        with transaction.atomic():
            jobs = Job.objects.select_for_update(skip_locked=True)
            if not settings.EMAIL_ENABLED:
                jobs = jobs.exclude(kind__in=("email", "confirmation"))
            job = (
                jobs.filter(state__in=["pending", "running"], next_run__lte=timezone.now())
                .order_by("pk")
                .first()
            )
            if not job:
                return
            job.state = "running"
            job.attempts += 1
            job.next_run = timezone.now() + timedelta(minutes=10)
            job.save()
        try:
            if job.kind == "email":
                send_mail(
                    "Tekron Vortex account " + job.payload["purpose"],
                    "Open this link within 30 minutes:\n" + job.payload["url"],
                    settings.DEFAULT_FROM_EMAIL,
                    [job.payload["to"]],
                    fail_silently=False,
                )
            elif job.kind == "confirmation":
                reg = Registration.objects.select_related("tournament").get(
                    pk=job.payload["registration"]
                )
                if reg.ready:
                    send_mail(
                        "Tekron Vortex registration confirmed",
                        f"{reg.team} is registered for {reg.tournament.name}.\nTeam ID: {reg.pk}\n"
                        f"Match updates: {settings.PUBLIC_URL}/dashboard",
                        settings.DEFAULT_FROM_EMAIL,
                        [reg.email],
                        fail_silently=False,
                    )
            elif job.kind == "sheets":
                sync_sheet(job.payload["registration"])
            else:
                raise ValueError("Unknown job")
        except Exception as e:
            job.error = type(e).__name__
            job.state = "failed" if job.attempts >= 8 else "pending"
            job.next_run = timezone.now() + timedelta(seconds=min(3600, 2**job.attempts))
        else:
            job.state = "done"
            job.error = ""
            if job.kind == "email":
                job.payload = {}
        job.save()
