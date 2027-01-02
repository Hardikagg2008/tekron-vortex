"""Layered checks for account-free registration."""

import time
from urllib.parse import urlsplit

import requests
from django.conf import settings
from django.core import signing
from django.db import connection
from django.middleware.csrf import get_token
from django.utils.crypto import salted_hmac

from .models import RegistrationBucket

VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
RETRY = "We couldn't verify this submission. Please try again."
TICKET_SALT = "league.registration.form"
MIN_FORM_SECONDS = 2


def limited(address, *, scope="registration", maximum=30):
    """One atomic counter across workers. PostgreSQL and SQLite support RETURNING."""
    minute = int(time.time()) // 60
    key = salted_hmac(f"{scope}.limit", f"{minute}:{address}", algorithm="sha256").hexdigest()
    limit = maximum * settings.LOAD_TEST_RATE_MULTIPLIER
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO league_registrationbucket (key, minute, attempts)
            VALUES (%s, %s, 1)
            ON CONFLICT (key) DO UPDATE
            SET attempts = league_registrationbucket.attempts + 1
            WHERE league_registrationbucket.attempts < %s
            RETURNING attempts
            """,
            [key, minute, limit],
        )
        row = cursor.fetchone()
    if row and row[0] == 1:
        RegistrationBucket.objects.filter(minute__lt=minute - 1).delete()
    return row is None


def form_ticket(request, event_id):
    # Bind to the current CSRF secret without disclosing it in the signed payload.
    get_token(request)
    return signing.dumps(
        [event_id, int(time.time())], salt=TICKET_SALT + request.META["CSRF_COOKIE"]
    )


def submission_error(request, action, event_id):
    if request.POST.get("website_url"):
        return RETRY
    ticket = request.POST.get("ticket", "")
    if not ticket or len(ticket) > 256:
        return RETRY
    try:
        event, issued = signing.loads(
            ticket, salt=TICKET_SALT + request.META.get("CSRF_COOKIE", ""), max_age=7200
        )
    except signing.BadSignature:
        return "The form expired. Review your details and submit again."
    if event != event_id or time.time() - issued < MIN_FORM_SECONDS:
        return RETRY
    if not settings.TURNSTILE_SITE_KEY and not settings.TURNSTILE_SECRET_KEY:
        return None

    token = request.POST.get("cf-turnstile-response", "").strip()
    if not token or len(token) > 2048:
        return "Complete the security check and try again."
    try:
        response = requests.post(
            VERIFY_URL,
            data={"secret": settings.TURNSTILE_SECRET_KEY, "response": token},
            timeout=(2, 4),
            allow_redirects=False,
        )
        response.raise_for_status()
        result = response.json()
    except (requests.RequestException, ValueError):
        return "Security check temporarily unavailable. Please try again."
    hostname = urlsplit(request.build_absolute_uri("/")).hostname
    if (
        response.status_code != 200
        or not isinstance(result, dict)
        or result.get("success") is not True
        or result.get("hostname") != hostname
        or result.get("action") != action
    ):
        return RETRY
    return None
