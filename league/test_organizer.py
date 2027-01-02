import hashlib
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from .organizer import CALLBACK

EMAIL = "club@example.org"
TEST_DIGEST = hashlib.sha256(EMAIL.encode()).hexdigest()


def sign_in_organizer(case):
    """Exercise the same callback and permissions as production, with a test identity."""
    allowed = patch("league.organizer.OWNER_DIGEST", TEST_DIGEST)
    allowed.start()
    case.addCleanup(allowed.stop)
    with override_settings(GOOGLE_ADMIN_CLIENT_ID="client", GOOGLE_ADMIN_CLIENT_SECRET="secret"):
        case.client.get("/login")
        flow = case.client.session["google_flow"]
        with patch(
            "league.organizer.verified_claims",
            return_value={
                "email": EMAIL,
                "email_verified": True,
                "sub": "club",
                "nonce": flow["nonce"],
            },
        ):
            result = case.client.get(CALLBACK, {"code": "example", "state": flow["state"]})
        case.assertRedirects(result, "/admin", fetch_redirect_response=False)
    return User.objects.get(pk=case.client.session["organizer_id"])


@override_settings(GOOGLE_ADMIN_CLIENT_ID="client", GOOGLE_ADMIN_CLIENT_SECRET="secret")
class OrganizerTests(TestCase):
    def test_custom_domain_preserves_oauth_session_and_canonical_links(self):
        hosts = ("www.tekronesports.online", "tekron-vortex.vercel.app")
        public = "https://" + hosts[0]
        with self.settings(OAUTH_HOSTS=hosts, ALLOWED_HOSTS=list(hosts), PUBLIC_URL=public):
            for host in hosts:
                response = self.client.get("/login", HTTP_HOST=host, secure=True)
                uri = "https://" + host + CALLBACK
                self.assertEqual(parse_qs(urlsplit(response.url).query)["redirect_uri"], [uri])
                self.assertEqual(self.client.session["google_flow"]["redirect_uri"], uri)
                self.assertContains(
                    self.client.get("/tournament", HTTP_HOST=host, secure=True),
                    public + "/tournament",
                )

    def test_silent_check_and_explicit_fallback(self):
        self.assertEqual(self.client.get("/admin").url, "/login")
        url = urlsplit(self.client.get("/login").url)
        self.assertEqual(url.hostname, "accounts.google.com")
        query = parse_qs(url.query)
        self.assertEqual(query["prompt"], ["none"])
        self.assertEqual(query["scope"], ["openid email"])
        self.assertNotIn("secret", url.query)
        response = self.client.get(
            CALLBACK, {"state": query["state"][0], "error": "login_required"}
        )
        self.assertContains(response, "Continue with Google")
        self.assertIn("prompt=select_account", self.client.get("/login?choose=1").url)
        self.assertFalse(User.objects.exists())

    @patch("league.organizer.OWNER_DIGEST", TEST_DIGEST)
    @patch("league.organizer.verified_claims")
    def test_deny_wrong_identity_and_invalid_nonce(self, verify):
        for change in [{"email": "other@example.org"}, {"nonce": "bad"}, {"email_verified": False}]:
            self.client.get("/login")
            flow = self.client.session["google_flow"]
            verify.return_value = {
                "email": EMAIL,
                "email_verified": True,
                "sub": "club",
                "nonce": flow["nonce"],
                **change,
            }
            result = self.client.get(CALLBACK, {"code": "sample", "state": flow["state"]})
            self.assertEqual(result.status_code, 403)
        self.assertFalse(User.objects.exists())

    @patch("league.organizer.verified_claims")
    def test_wrong_state_does_not_exchange_code(self, verify):
        self.client.get("/login")
        result = self.client.get(CALLBACK, {"code": "sample", "state": "wrong"})
        self.assertEqual(result.status_code, 403)
        verify.assert_not_called()

    def test_returning_browser_rechecks_google_without_granting_access(self):
        sign_in_organizer(self)
        self.client.cookies.pop("sessionid")
        self.assertEqual(self.client.get("/").url, "/login")
        self.assertEqual(self.client.get("/admin/export").url, "/login")
        self.client.get("/login")
        state = self.client.session["google_flow"]["state"]
        self.client.get(CALLBACK, {"state": state, "error": "login_required"})
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_owner_redirect_and_logout(self):
        owner = sign_in_organizer(self)
        self.assertFalse(owner.has_usable_password())
        self.assertFalse(owner.is_superuser)
        self.assertRedirects(self.client.get("/"), "/admin")
        self.assertEqual(self.client.get("/admin/export").status_code, 200)
        self.assertEqual(self.client.get("/?site=1").status_code, 200)
        self.client.post("/logout")
        self.assertEqual(self.client.get("/admin").url, "/login")
        self.assertEqual(self.client.get("/").status_code, 200)

    @patch("league.organizer.OWNER_DIGEST", TEST_DIGEST)
    def test_matching_local_address_does_not_authorize(self):
        self.client.force_login(User.objects.create_superuser("old", EMAIL))
        for route in ["/admin", "/admin/tournaments", "/admin/registrations", "/admin/export"]:
            self.assertEqual(self.client.get(route).status_code, 403)
        self.assertEqual(self.client.post("/admin/jobs/1/retry").status_code, 403)


@override_settings(SHEET_SCRIPT_AUDIENCE="club-script")
class SheetSyncTests(TestCase):
    path = "/admin/sheet-snapshot"

    @patch("league.organizer.OWNER_DIGEST", TEST_DIGEST)
    @patch("league.registration_sheet.verify_identity")
    def test_requires_club_identity_and_script_audience(self, verify):
        self.assertEqual(self.client.get(self.path).status_code, 403)
        verify.assert_not_called()
        headers = {"HTTP_AUTHORIZATION": "Bearer test-token"}
        claims = {"aud": "club-script", "email_verified": True, "email": EMAIL}
        for change in [{"aud": "other"}, {"email_verified": False}, {"email": "other@example.org"}]:
            verify.return_value = {**claims, **change}
            self.assertEqual(self.client.get(self.path, **headers).status_code, 403)
        verify.return_value = claims
        result = self.client.get(self.path, **headers)
        from .models import SheetPull

        self.assertEqual(set(result.json()), {"Teams", "Players"})
        self.assertEqual(SheetPull.objects.get(pk=1).players, len(result.json()["Players"]) - 1)
        self.assertIn("no-store", result["Cache-Control"])
        verify.assert_called_with("test-token", "club-script")
        verify.side_effect = ValueError("expired")
        self.assertEqual(self.client.get(self.path, **headers).status_code, 403)
        with self.settings(SHEET_SCRIPT_AUDIENCE=""):
            verify.reset_mock()
            self.assertEqual(self.client.get(self.path, **headers).status_code, 403)
            verify.assert_not_called()
