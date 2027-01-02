from datetime import timedelta
from unittest.mock import patch

from django.http import HttpResponse
from django.test import RequestFactory, TestCase
from django.urls import resolve
from django.utils import timezone

from arena.middleware import SecurityHeadersMiddleware

from .models import OperationSignal, SheetPull
from .monitoring import overview


class MonitoringTests(TestCase):
    def test_failure_recovery_and_missed_trigger(self):
        endpoint = "/admin/sheet-check"
        self.assertEqual(self.client.post(endpoint, {"state": "ok"}).status_code, 403)
        self.assertTrue(overview()["sheet_problem"])
        SheetPull.objects.create(pk=1, registrations=1, players=5)
        with patch("league.monitoring.authorized_script", return_value=True):
            self.assertEqual(self.client.post(endpoint, {"state": "invalid"}).status_code, 400)
            for state in ("ok", "failed", "ok"):
                response = self.client.post(endpoint, {"state": state})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(bool(overview()["sheet_problem"]), state == "failed")
            self.client.post(endpoint, {"state": "ok", "kind": "backup"})
            self.assertFalse(overview()["backup_problem"])
            self.client.post(endpoint, {"state": "failed", "kind": "backup"})
            self.assertTrue(overview()["backup_problem"])
        OperationSignal.objects.update(updated=timezone.now() - timedelta(hours=27))
        self.assertTrue(overview()["sheet_problem"])
        self.assertTrue(overview()["backup_problem"])

    def test_redacted_server_error_counts(self):
        req = RequestFactory().get("/lookup?email=private@example.org")
        req.resolver_match = resolve("/lookup")
        middleware = SecurityHeadersMiddleware(lambda request: HttpResponse(status=503))
        with self.assertLogs("league.monitoring", level="ERROR") as logs:
            for _ in range(2):
                self.assertEqual(middleware(req).status_code, 503)
        self.assertNotIn("private", str(logs.output))
        self.assertNotIn("private", OperationSignal.objects.get().name)
        self.assertEqual(overview()["error_count"], 2)
        with patch("league.monitoring.authorized_script", return_value=True):
            self.assertTrue(
                self.client.post("/admin/sheet-check", {"state": "ok"}).json()["recent_error"]
            )
