import os
import runpy
from datetime import timedelta
from unittest.mock import patch

from django.contrib.sessions.models import Session
from django.test import TestCase
from django.utils import timezone

from .models import Audit, OperationSignal, Registration, SheetPull, Tournament
from .retention import CUTOFF, preview
from .test_organizer import sign_in_organizer


class HardeningTests(TestCase):
    def test_production_config(self):
        env = dict(
            VERCEL_ENV="production",
            SECRET_KEY="test",
            DATABASE_URL="postgresql://localhost/example",
        )
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(RuntimeError, "Turnstile"):
                runpy.run_path("arena/settings.py")
            os.environ.update(TURNSTILE_SITE_KEY="site", TURNSTILE_SECRET_KEY="test")
            production = runpy.run_path("arena/settings.py")
            db = production["DATABASES"]["default"]
            self.assertEqual(production["PUBLIC_URL"], "https://www.tekronesports.online")
            for host in [
                "www.tekronesports.online",
                "tekronesports.online",
                "tekron-vortex.vercel.app",
            ]:
                self.assertIn(host, production["ALLOWED_HOSTS"])
            self.assertIn(production["PUBLIC_URL"], production["CSRF_TRUSTED_ORIGINS"])
            self.assertEqual(db["OPTIONS"]["sslmode"], "require")
            os.environ["DATABASE_URL"] += "?sslmode=prefer"
            with self.assertRaisesRegex(RuntimeError, "TLS"):
                runpy.run_path("arena/settings.py")
            os.environ["DEBUG"] = "1"
            with self.assertRaisesRegex(RuntimeError, "DEBUG"):
                runpy.run_path("arena/settings.py")

    def test_submission_limits(self):
        for path in [
            "/register/bgmi/squad",
            "/lookup",
            "/register/real-cricket/solo",
            "/register/free-fire/squad",
        ]:
            res = self.client.post(path, {"team": "x" * 65537})
            self.assertEqual(res.status_code, 413)
        self.assertEqual(
            self.client.post("/lookup", {str(i): "a" for i in range(101)}).status_code, 400
        )

    def test_styles_external(self):
        for path in ["/", "/lookup", "/tournament", "/tournament/1"]:
            page = self.client.get(path)
            self.assertNotIn("unsafe-inline", page["Content-Security-Policy"])
            self.assertNotContains(page, " style=")

    def test_dispute_preview_only(self):
        event = Tournament.objects.get(game="bgmi")
        entry = Registration.objects.create(
            tournament=event, email="test@example.org", team="Example"
        )
        url = "/admin/registrations"
        fields = dict(id=str(entry.pk), action="dispute", decision="hold")
        self.assertEqual(self.client.post(url, fields).status_code, 302)
        self.assertFalse(Audit.objects.filter(action__startswith="Dispute ").exists())
        sign_in_organizer(self)
        self.assertEqual(preview()["eligible"], 1)
        self.assertContains(self.client.get(url), "Hold for unresolved dispute")
        self.assertEqual(self.client.post(url, fields).status_code, 302)
        self.assertEqual(preview()["held"], 1)
        self.assertContains(self.client.get(url), "Release dispute hold")
        self.assertEqual(self.client.post(url, dict(fields, decision="release")).status_code, 302)
        with patch("league.retention.timezone.now", return_value=CUTOFF + timedelta(days=1)):
            self.assertTrue(preview()["due"])
            self.assertEqual(preview()["eligible"], 1)
            self.assertTrue(Registration.objects.filter(pk=entry.pk).exists())
        self.assertContains(self.client.get("/admin"), "Automatic registration deletion is off")

    def test_session_cleanup_and_sync_probe(self):
        now = timezone.now()
        for key, delta in [("expired", -1), ("active", 1)]:
            Session.objects.create(
                session_key=key, session_data="", expire_date=now + timedelta(days=delta)
            )
        self.assertEqual(self.client.post("/admin/sheet-check", {"state": "ok"}).status_code, 403)
        self.assertEqual(Session.objects.count(), 2)
        with patch("league.monitoring.authorized_script", return_value=True):
            self.client.post("/admin/sheet-check", {"state": "ok"})
            self.assertEqual(
                list(Session.objects.values_list("session_key", flat=True)), ["active"]
            )
            SheetPull.objects.create(pk=1, registrations=0, players=0)
            self.client.post("/admin/sheet-check", {"state": "ok", "kind": "backup"})
        self.assertEqual(self.client.get("/health?check=sync").json(), {"status": "ok"})
        OperationSignal.objects.filter(name="sheet_ok").update(updated=now - timedelta(minutes=13))
        with self.assertLogs("league.monitoring", level="ERROR"):
            result = self.client.get("/health?check=sync")
        self.assertEqual(result.status_code, 503)
        self.assertEqual(result.json(), {"status": "unavailable"})
        self.assertEqual(self.client.get("/health").status_code, 200)
