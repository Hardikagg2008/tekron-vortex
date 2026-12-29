import base64
from datetime import timedelta

from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from .models import Account, Player, Registration, SquadProfile, Tournament


class CommandCentreTests(TestCase):
    def setUp(self):
        self.captain = User.objects.create_user("captain")
        self.other = User.objects.create_user("unrelated")
        self.member = User.objects.create_user("member")
        self.event = Tournament.objects.create(
            name="Squad event",
            slots=12,
            starts=timezone.now() + timedelta(days=1),
            ends=timezone.now() + timedelta(days=2),
            announcement="Players only",
            public_notice="Public message",
            match_info="Private code",
            standings="1 | Squad | 25",
            fixtures="Final | Lobby A | 2027-01-31 15:30-16:30",
        )
        self.squad = Registration.objects.create(
            user=self.captain,
            tournament=self.event,
            email="team@example.com",
            team="Squad",
            status="confirmed",
        )
        Player.objects.create(
            name="Captain", uid="119911", registration=self.squad, tournament=self.event
        )
        Player.objects.create(
            name="Member",
            uid="229922",
            registration=self.squad,
            tournament=self.event,
            member=self.member,
        )
        self.path = f"/squad/{self.squad.pk}/customize"
        self.client.force_login(self.captain)

    def test_logo_and_motto(self):
        pixels = base64.b64encode(bytes(65536)).decode()
        self.assertEqual(self.client.post(self.path, {"pixels": "eA=="}).status_code, 400)
        self.assertEqual(
            self.client.post(self.path, {"pixels": pixels, "motto": "A < B"}).status_code, 302
        )
        self.client.force_login(self.member)
        page = self.client.get("/dashboard")
        for label in (
            "A &lt; B",
            "data-crest",
            "Vortex ID",
            "Lobby A",
            "calendar.google.com",
            "Tournament standings",
            "Create Instagram Story",
        ):
            self.assertContains(page, label)
        self.assertNotContains(page, "119911")
        self.assertNotContains(page, "Customise squad")
        self.assertEqual(self.client.post(self.path, {"remove": "on"}).status_code, 404)
        self.client.force_login(self.captain)
        self.client.post(self.path, {"remove": "on"})
        self.assertFalse(SquadProfile.objects.get().logo)

    def test_notices_are_scoped(self):
        for user, allowed in [(self.captain, True), (self.member, True), (self.other, False)]:
            self.client.force_login(user)
            result = self.client.get("/notices?player=1")
            self.assertContains(result, "Public message")
            self.assertNotContains(result, "Private code")
            self.assertIn("no-store", result["Cache-Control"])
            self.assertEqual(bool(result.json()["private"]), allowed)
        self.client.logout()
        self.assertEqual(self.client.get("/notices?player=1").json()["private"], {})
        self.client.force_login(self.captain)
        self.squad.status = "rejected"
        self.squad.save()
        self.assertEqual(self.client.get("/notices?player=1").json()["private"], {})
        self.assertNotContains(self.client.get("/dashboard"), "Players only")

    def test_certificate_requires_release_and_completed_event(self):
        url = f"/squad/{self.squad.pk}/certificate"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.event.ends = timezone.now() - timedelta(hours=1)
        self.event.save()
        self.assertEqual(self.client.get(url).status_code, 404)
        staff = User.objects.create_superuser("organizer", "staff@example.org", "Pass1234!")
        Account.objects.create(user=staff, verified=True)
        self.client.force_login(staff)
        self.assertEqual(
            self.client.post(
                "/admin/registrations",
                {
                    "id": self.squad.pk,
                    "status": "approved",
                    "certificate": "release",
                },
            ).status_code,
            302,
        )
        self.client.force_login(self.member)
        self.assertContains(self.client.get(url), "Certificate of participation")
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_admin_roster_queries_do_not_grow_per_team(self):
        staff = User.objects.create_superuser("staff", "staff@example.org")
        Account.objects.create(user=staff, verified=True)
        self.client.force_login(staff)
        with CaptureQueriesContext(connection) as first:
            response = self.client.get("/admin/registrations")
        self.assertContains(response, "229922")
        second = Registration.objects.create(
            user=self.other, tournament=self.event, team="Falcons", email="falcons@example.org"
        )
        Player.objects.create(name="Wing", uid="339933", registration=second, tournament=self.event)
        with self.assertNumQueries(len(first)):
            response = self.client.get("/admin/registrations")
        self.assertContains(response, "339933")
        self.assertContains(response, "229922")

    def test_private_match_details_follow_registration_status(self):
        for status in ("pending", "rejected", "approved", "confirmed"):
            with self.subTest(status=status):
                self.squad.status = status
                self.squad.save(update_fields=["status"])
                response = self.client.get("/dashboard")
                if status in ("approved", "confirmed"):
                    self.assertContains(response, "Private code")
                else:
                    self.assertNotContains(response, "Private code")

    def test_worker_and_manifest(self):
        self.assertContains(self.client.get("/"), "manifest.webmanifest")
        response = self.client.get("/worker.js")
        self.assertEqual(response["Content-Type"], "application/javascript")
        self.assertIn(b"offline.html", b"".join(response.streaming_content))
