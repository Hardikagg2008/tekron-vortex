from datetime import timedelta

from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from .models import Player, Registration, Tournament
from .test_organizer import sign_in_organizer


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

    def test_retired_branding(self):
        self.assertEqual(self.client.post(self.path, {"motto": "sample"}).status_code, 404)

    def test_notices_are_public_only(self):
        response = self.client.get("/notices?player=1")
        self.assertContains(response, "Public message")
        self.assertNotContains(response, "Private code")
        self.assertNotContains(response, "Players only")
        self.assertEqual(response.json()["private"], {})
        self.assertIn("no-store", response["Cache-Control"])

    def test_retired_certificate(self):
        self.assertEqual(self.client.get(f"/squad/{self.squad.pk}/certificate").status_code, 404)

    def test_admin_roster_queries_do_not_grow_per_team(self):
        sign_in_organizer(self)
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

    def test_no_player_dashboard(self):
        for user in (self.member, self.captain, self.other):
            self.client.force_login(user)
            self.assertEqual(self.client.get("/dashboard").status_code, 404)

    def test_worker_and_manifest(self):
        self.assertContains(self.client.get("/"), "manifest.webmanifest")
        response = self.client.get("/worker.js")
        self.assertEqual(response["Content-Type"], "application/javascript")
        self.assertIn(b"offline.html", b"".join(response.streaming_content))
