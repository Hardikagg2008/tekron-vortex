"""Keep external verification optional until both deployment keys are configured."""

from urllib.parse import urlsplit

import requests
from django.conf import settings

VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
RETRY = "We couldn't verify this submission. Please try again."


def submission_error(request, action):
    if request.POST.get("website_url"):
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
