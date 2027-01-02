"""Google OpenID Connect sign-in for the single tournament organizer."""

import base64
import hashlib
import secrets
import time
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.models import Permission, User
from django.db import transaction
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

# Pin the normalized club address without publishing it in the sign-in page or URLs.
OWNER_DIGEST = "f475a76dd2322878920f455acbaa0081b38853f9336e3ae4337b8bb5edc2468e"
CALLBACK = "/admin/google/callback"
ACCESS_SECONDS = 3600
RETURN_COOKIE = "tekron_organizer_browser"


def returning_browser(request):
    # A hint to try Google again, never a credential or proof of access.
    return (
        configured()
        and request.get_signed_cookie(RETURN_COOKIE, default="", max_age=30 * 86400) == "1"
    )


def allowed_email(email):
    return (
        isinstance(email, str)
        and hashlib.sha256(email.lower().encode()).hexdigest() == OWNER_DIGEST
    )


def authorized(request):
    user = request.user
    return (
        user.is_authenticated
        and user.is_active
        and user.is_staff
        and allowed_email(user.email)
        and request.session.get("organizer_id") == user.pk
        and request.session.get("organizer_until", 0) > time.time()
    )


def configured():
    return bool(settings.GOOGLE_ADMIN_CLIENT_ID and settings.GOOGLE_ADMIN_CLIENT_SECRET)


def access_page(request, message, status=200):
    response = render(
        request,
        "league/page.html",
        {
            "title": "Organizer access",
            "description": message,
            "google_signin": configured(),
        },
        status=status,
    )
    response.delete_cookie(RETURN_COOKIE)
    response["Referrer-Policy"] = "no-referrer"
    return response


@never_cache
@require_GET
def signin(request):
    if authorized(request):
        return redirect("/admin")
    if not configured():
        return access_page(request, "Organizer sign-in is not configured.")
    # The OAuth state cookie belongs to the initiating host. Only use registered origins.
    host = request.get_host()
    origin = "https://" + host if host in settings.OAUTH_HOSTS else settings.PUBLIC_URL
    if settings.OAUTH_HOSTS and host not in settings.OAUTH_HOSTS:
        return redirect(
            origin + ("/login?choose=1" if request.GET.get("choose") == "1" else "/login")
        )
    verifier = secrets.token_urlsafe(48)
    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    request.session["google_flow"] = {
        "state": state,
        "nonce": nonce,
        "verifier": verifier,
        "started": time.time(),
        "redirect_uri": origin + CALLBACK,
    }
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode()
    query = urlencode(
        {
            "client_id": settings.GOOGLE_ADMIN_CLIENT_ID,
            "redirect_uri": origin + CALLBACK,
            "scope": "openid email",
            "response_type": "code",
            "prompt": "select_account" if request.GET.get("choose") == "1" else "none",
            "state": state,
            "nonce": nonce,
            "code_challenge": challenge.rstrip("="),
            "code_challenge_method": "S256",
        }
    )
    return redirect("https://accounts.google.com/o/oauth2/v2/auth?" + query)


def verified_claims(code, flow):
    from google.auth.transport.requests import Request
    from google.oauth2.id_token import verify_oauth2_token

    response = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "grant_type": "authorization_code",
            "client_id": settings.GOOGLE_ADMIN_CLIENT_ID,
            "client_secret": settings.GOOGLE_ADMIN_CLIENT_SECRET,
            "redirect_uri": flow.get("redirect_uri", settings.PUBLIC_URL + CALLBACK),
            "code_verifier": flow["verifier"],
            "code": code,
        },
        timeout=(3, 6),
        allow_redirects=False,
    )
    response.raise_for_status()
    token = response.json()["id_token"]
    return verify_oauth2_token(token, Request(), settings.GOOGLE_ADMIN_CLIENT_ID)


@transaction.atomic
def organizer_user(claims):
    # Use the verified Google subject, never an existing player record matched by email.
    username = "google-" + hashlib.sha256(claims["sub"].encode()).hexdigest()
    user, created = User.objects.get_or_create(
        username=username, defaults={"email": claims["email"].lower(), "is_staff": True}
    )
    if created:
        user.set_unusable_password()
        user.save(update_fields=["password"])
        user.user_permissions.set(
            Permission.objects.filter(
                content_type__app_label="league",
                codename__in=[
                    "view_tournament",
                    "change_tournament",
                    "add_tournament",
                    "view_registration",
                    "change_registration",
                ],
            )
        )
    if not user.is_active or not user.is_staff or not allowed_email(user.email):
        return None
    return user


@never_cache
@require_GET
def callback(request):
    flow = request.session.pop("google_flow", None)
    if (
        not configured()
        or not flow
        or time.time() - flow["started"] > 600
        or flow["state"] != request.GET.get("state")
    ):
        return access_page(request, "This sign-in request expired. Please try again.", 403)
    code = request.GET.get("code")
    if not code or "error" in request.GET:
        return access_page(request, "Choose the organizer’s Google account to continue.")
    from google.auth.exceptions import GoogleAuthError

    try:
        claims = verified_claims(code, flow)
    except (GoogleAuthError, requests.RequestException, ValueError, TypeError, KeyError):
        return access_page(request, "Google sign-in could not be verified. Please try again.", 403)
    if (
        not isinstance(claims, dict)
        or claims.get("nonce") != flow["nonce"]
        or claims.get("email_verified") is not True
        or not allowed_email(claims.get("email"))
        or not isinstance(claims.get("sub"), str)
        or not claims["sub"]
    ):
        return access_page(request, "This Google account does not have organizer access.", 403)
    user = organizer_user(claims)
    if user is None:
        return access_page(request, "Organizer access is disabled.", 403)
    login(request, user)
    request.session["organizer_id"] = user.pk
    request.session["organizer_until"] = time.time() + ACCESS_SECONDS
    request.session.set_expiry(ACCESS_SECONDS)
    response = redirect("/admin")
    response.set_signed_cookie(
        RETURN_COOKIE,
        "1",
        max_age=30 * 86400,
        secure=not settings.DEBUG,
        httponly=True,
        samesite="Lax",
    )
    response["Referrer-Policy"] = "no-referrer"
    return response
