import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import IntegrityError, connection, connections, transaction
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from .models import Job, Player, Registration, Tournament
from .services import enqueue, register_team, save_squad
from .tasks import drain_jobs
from .test_organizer import sign_in_organizer


class PlatformTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="player@example.com", email="player@example.com", password="LongPassword!123"
        )
        now = timezone.now()
        self.event = Tournament.objects.create(
            name="Cup",
            description="Finals",
            starts=now + timedelta(hours=1),
            ends=now + timedelta(days=1),
            slots=1,
            mode="squad",
            open=True,
        )

    @override_settings(SHEET_ID="")
    def test_disabled_sheets(self):
        register_team(self.user, self.event.pk, "Team", [("P", str(123456 + j)) for j in range(4)])
        self.assertFalse(Job.objects.filter(kind="sheets").exists())

    @override_settings(SHEET_ID="test-sheet")
    def test_enabled_sheets(self):
        players = [("P", str(123456 + j)) for j in range(4)]
        reg, _ = register_team(self.user, self.event.pk, "Team", players)
        register_team(self.user, self.event.pk, "Team", players)
        self.assertEqual(Job.objects.get(kind="sheets").payload, {"registration": str(reg.pk)})

    def test_health_requires_cache_round_trip(self):
        self.assertEqual(self.client.get("/health").status_code, 200)
        with patch("league.views.cache.get", return_value=None):
            result = self.client.get("/health")
        self.assertEqual(result.status_code, 503)
        self.assertIn("no-store", result["Cache-Control"])

    def test_duplicate_with_spare_capacity(self):
        self.event.slots = 2
        self.event.save()
        players = [("P", str(123456 + j)) for j in range(4)]
        register_team(self.user, self.event.pk, "Team", players)
        other = User.objects.create_user(username="other", email="other@example.com")
        with self.assertRaisesMessage(ValueError, "A player UID is already registered"):
            register_team(other, self.event.pk, "Other", players)
        self.event.refresh_from_db()
        self.assertEqual(self.event.allocated, 1)
        self.assertEqual(Player.objects.count(), 4)

    def test_duplicate_uid_and_capacity(self):
        r, created = register_team(
            self.user, self.event.pk, "Team", [("P", str(123456 + j)) for j in range(4)]
        )
        self.assertTrue(created)
        self.assertEqual(
            register_team(
                self.user, self.event.pk, "Team", [("P", str(123456 + j)) for j in range(4)]
            )[0],
            r,
        )
        other = User.objects.create_user(username="other", email="other@example.com")
        with self.assertRaises(ValueError):
            register_team(other, self.event.pk, "Other", [("P", str(123456 + j)) for j in range(4)])
        self.event.refresh_from_db()
        self.assertEqual(self.event.allocated, 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Player.objects.create(registration=r, tournament=self.event, uid="123456", name="P")

    def test_public_accounts_disabled(self):
        for url in ["/signup", "/verify-email", "/forgot-password", "/reset-password"]:
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url, {}).status_code, 404)
        self.assertEqual(self.client.post("/login", {}).status_code, 405)

    def test_device_rules(self):
        for path in [
            "/rules",
            f"/tournament/{self.event.pk}",
            f"/tournament/{self.event.pk}?download=rules",
        ]:
            self.assertContains(
                self.client.get(path),
                "Only mobile phones and tablets are allowed. No emulators or triggers.",
            )

    def test_closed_event_still_has_free_entry(self):
        self.event.open = False
        self.event.save()
        detail = self.client.get(f"/tournament/{self.event.pk}")
        self.assertContains(detail, "<strong>Free</strong>")
        self.assertContains(detail, "Closed")
        self.event.registration_deadline = timezone.now() - timedelta(minutes=10)
        self.event.save()
        self.assertContains(self.client.get(f"/tournament/{self.event.pk}"), "Closed")

    def test_public_contact(self):
        for route in ("/contact", "/"):
            response = self.client.get(route)
            for name in ("Harvender Singh Rawat", "Prateek Jaiswal", "Mustafa"):
                self.assertContains(response, name)
            self.assertNotContains(response, "noreply@localhost")
            for email in (
                "harvendersinghrawat7336@gmail.com",
                "prateekwork27@gmail.com",
                "Hero2zero786@gmail.com",
            ):
                self.assertContains(response, "mailto:" + email)
            self.assertContains(response, "https://www.instagram.com/tekronfest/")

    def test_private_cards_and_staff_scan(self):
        squad, _ = register_team(
            self.user,
            self.event.pk,
            "Silver <Stars>",
            [("Pilot " + str(i), str(123456 + i)) for i in range(4)],
        )
        player = squad.players.order_by("pk").last()
        path = f"/admin/pass/{squad.pk}/{player.pk}"
        self.assertRedirects(self.client.get(path), "/login")
        self.client.force_login(self.user)
        dashboard = self.client.get("/dashboard")
        self.assertContains(dashboard, 'data-pass="', count=4)
        self.assertContains(dashboard, 'data-team="Silver &lt;Stars&gt;"')
        self.assertContains(dashboard, path)
        self.assertEqual(self.client.get(path).status_code, 403)

        member = User.objects.create_user(username="teammate")
        player.member = member
        player.save()
        self.client.force_login(member)
        dashboard = self.client.get("/dashboard")
        self.assertContains(dashboard, 'data-pass="', count=1)
        self.assertContains(dashboard, path)
        sign_in_organizer(self)
        scan = self.client.get(path)
        self.assertContains(scan, "Valid registration")
        self.assertContains(scan, player.name)
        self.assertNotContains(scan, player.uid)
        self.assertIn("no-store", scan["Cache-Control"])
        self.assertEqual(
            self.client.get(f"/admin/pass/{uuid.uuid4()}/{player.pk}").status_code, 404
        )
        squad.status = "rejected"
        squad.save()
        self.assertContains(self.client.get(path), "Not valid for entry")
        self.client.force_login(self.user)
        self.assertNotContains(self.client.get("/dashboard"), "data-pass=")

    def test_bracket_groups_published_lobbies(self):
        self.event.fixtures = (
            "Qualifier | Lobby A | 10:00\nFinal | Top squads | Pending\nQualifier | Lobby B | 11:00"
        )
        self.event.save()
        for route in ("/matches", "/matches?fragment=1"):
            response = self.client.get(route)
            article = response.content.split(f'id="event-{self.event.pk}"'.encode())[1].split(
                b"</article>"
            )[0]
            self.assertEqual(article.count(b'class="bracket-stage"'), 2)
            self.assertContains(response, "data-fixture", count=3)
            self.assertContains(response, 'type="search"')
            self.assertLess(
                response.content.index(b"Lobby B"), response.content.index(b"Top squads")
            )

    def test_admin_denied(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/admin").status_code, 403)
        self.assertEqual(self.client.post("/admin/tournaments", {}).status_code, 403)

    def test_sheets_retry(self):
        j = enqueue("sheets", {"registration": "missing"})
        drain_jobs()
        j.refresh_from_db()
        self.assertEqual(j.state, "pending")
        self.assertEqual(j.attempts, 1)

    def test_account_holder_can_still_register_without_linking_account(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(self.event.registration_url), "Team name")
        self.assertNotContains(self.client.get(self.event.registration_url), 'name="password"')

    @override_settings(PUBLIC_URL="https://tekron.example")
    def test_preview_metadata(self):
        for path in ("/", "/matches", f"/tournament/{self.event.pk}"):
            response = self.client.get(path + "?ref=test")
            self.assertContains(
                response, f'property="og:url" content="https://tekron.example{path}"'
            )
            self.assertContains(
                response,
                'property="og:image" content="https://tekron.example/static/league/tekron-preview.jpg"',
            )
            self.assertContains(response, 'name="twitter:card" content="summary_large_image"')
        private = self.client.get("/login?next=private")
        self.assertContains(private, 'property="og:url" content="https://tekron.example/"')
        self.assertContains(private, 'name="robots" content="noindex, nofollow"')

    @override_settings(DEBUG=False)
    def test_branded_not_found(self):
        for path in ("/missing", "/missing/page", "/tournament/999999"):
            response = self.client.get(path)
            self.assertContains(response, "Outside the zone.", status_code=404)
            self.assertContains(response, 'href="/#showcase"', status_code=404)

    def test_pass_privacy_and_access(self):
        self.assertRedirects(self.client.get("/dashboard"), "/login")
        self.client.force_login(self.user)
        self.assertContains(self.client.get("/dashboard"), "No registrations yet")
        self.event.match_info = "Private room 921"
        self.event.save()
        squad, _ = register_team(
            self.user, self.event.pk, "Test Squad", [("Player", str(123456 + j)) for j in range(4)]
        )
        squad.status = "pending"
        squad.save()
        other = User.objects.create_user(username="other")
        Registration.objects.create(
            user=other, tournament=self.event, team="Other Squad", email="other@example.org"
        )
        pending = self.client.get("/dashboard")
        self.assertNotContains(pending, "Private room 921")
        self.assertNotContains(pending, "data-copy-pass")
        squad.status = "approved"
        squad.save()
        ready = self.client.get("/dashboard")
        self.assertIn("no-store", ready["Cache-Control"])
        self.assertContains(ready, "Private room 921")
        self.assertContains(ready, 'data-copy-pass="Test Squad · Cup · Approved"')
        self.assertContains(ready, "My roster · 4 players")
        self.assertNotContains(ready, "Other Squad")

    def test_retired_invite_routes(self):
        for url in ("/roster/1/invite", f"/invite/{uuid.uuid4()}"):
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url).status_code, 404)

    def test_archive_and_sponsors(self):
        with patch("pathlib.Path.read_text", return_value="{}"):
            page = self.client.get("/")
        self.assertNotContains(page, 'id="highlights"')
        self.assertNotContains(page, 'id="partners"')
        content = {
            "highlights": [
                {
                    "name": "Season replay",
                    "url": "https://example.org/clip",
                    "winner": "Example Squad",
                },
                {"name": "Unsafe", "url": "javascript:alert(1)", "image": "../icon.svg"},
                {"name": "Photo", "image": "stage.webp"},
            ],
            "sponsors": [
                {
                    "name": "Test partner",
                    "url": "https://example.org",
                    "logo": "company.svg",
                    "role": "Venue partner",
                }
            ],
        }
        from .presentation import published_content

        with (
            patch("pathlib.Path.read_text", return_value=json.dumps(content)),
            patch("pathlib.Path.is_file", return_value=True),
        ):
            filtered = published_content()
        with patch("league.views.published_content", return_value=filtered):
            page = self.client.get("/")
        for text in (
            "Season replay",
            "Example Squad",
            "/static/league/media/stage.webp",
            "company.svg",
            "Venue partner",
        ):
            self.assertContains(page, text)
        self.assertNotContains(page, "Unsafe")

    def test_admin_console(self):
        sign_in_organizer(self)
        for route in ["/admin", "/admin/registrations", "/admin/tournaments"]:
            self.assertEqual(self.client.get(route).status_code, 200)

    def test_cinematic_event_detail(self):
        response = self.client.get(f"/tournament/{self.event.pk}")
        self.assertContains(response, self.event.name)
        self.assertContains(response, "Player requirements")
        self.assertEqual(self.client.get("/tournament/999999").status_code, 404)

    def test_home_cinematic_sections(self):
        response = self.client.get("/")
        for label in [
            "TEKRON",
            "Choose your game",
            "Combined prize pool",
            "Fest schedule",
            "150+",
            "102",
            "Free Fire",
        ]:
            self.assertContains(response, label)

    def test_game_backgrounds_and_festival_footer(self):
        home = self.client.get("/")
        for game in ("bgmi", "free-fire", "real-cricket"):
            self.assertContains(home, f'data-game="{game}"')
        self.assertNotContains(home, "Pause rotation")
        self.assertContains(home, "league/scenery.js")
        for response in (
            home,
            self.client.get("/rules"),
            self.client.get(f"/tournament/{self.event.pk}"),
        ):
            self.assertTemplateUsed(response, "league/footer.html")
            self.assertContains(response, 'href="#top"')
            self.assertContains(response, 'id="top"')

    def test_deadline_closes_every_entry_path(self):
        self.event.registration_deadline = timezone.now() + timedelta(minutes=30)
        self.event.save()
        for url in ("/", f"/tournament/{self.event.pk}"):
            self.assertContains(self.client.get(url), "data-deadline=")
        self.assertIn(str(self.event.pk), self.client.get("/availability").json())
        with patch("django.utils.timezone.now", return_value=self.event.registration_deadline):
            self.assertNotIn(str(self.event.pk), self.client.get("/availability").json())
            self.assertNotContains(self.client.get("/"), "data-deadline=")
            self.assertRedirects(self.client.get(self.event.registration_url), "/tournament")
            with self.assertRaisesMessage(ValueError, "closed or full"):
                register_team(
                    self.user, self.event.pk, "Roster", [("P", str(123456 + j)) for j in range(4)]
                )

    def test_public_scores_and_private_instructions(self):
        self.event.public_notice = "Round two postponed"
        self.event.announcement = "Private bulletin"
        self.event.match_info = "Private lobby code"
        self.event.fixtures = "Final | A vs B | 18:00"
        self.event.standings = "2 | Team B | 20\n1 | Team A | 25"
        self.event.save()
        for url in ("/matches", "/matches?fragment=1"):
            response = self.client.get(url)
            self.assertContains(response, "Round two postponed")
            self.assertContains(response, "A vs B")
            self.assertContains(response, "Team B")
            self.assertContains(response, "Team A")
            self.assertLess(response.content.index(b"Team A"), response.content.index(b"Team B"))
            self.assertNotContains(response, "Private")

    def test_organizer_validates_results_and_dates(self):
        from .forms import TournamentForm

        form = TournamentForm(
            {
                "standings": "1 | Blue | 4\n2 | blue | 3",
                "fixtures": "Incomplete",
                "starts": self.event.starts,
                "registration_deadline": self.event.ends,
            },
            instance=self.event,
        )
        for field in ("standings", "fixtures", "registration_deadline"):
            self.assertIn(field, form.errors)

    def test_prizes_and_stages_without_javascript(self):
        Tournament.objects.filter(game="bgmi").update(prize="₹1,25,000")
        Tournament.objects.filter(game="free-fire").update(prize="")
        response = self.client.get("/")
        self.assertContains(response, "₹80,000", count=1)
        self.assertContains(response, "data-prize>₹80,000</strong>")
        self.assertNotContains(response, 'id="replay"')
        self.assertContains(response, 'id="enter-arena"')
        self.assertNotContains(response, "₹1,25,000")
        self.assertContains(response, "KRAFTON")
        self.assertContains(response, 'class="intro-logo" aria-label="TEKRON 3.0"')
        self.assertContains(response, "Individual entry")
        for amount in ("₹60,000", "₹15,000", "₹5,000"):
            self.assertContains(response, amount)
        self.assertContains(response, "<li>Grand finals</li>")
        self.assertNotContains(response, "Play intro")
        self.assertNotContains(response, "drive.google.com")
        self.assertContains(response, 'class="krafton-art"')
        self.assertContains(response, 'data-start="2027-01-29T00:00:00+05:30"')
        self.assertContains(response, "league/rewards.js")
        self.assertContains(response, 'aria-label="Rotate trophy"')
        self.assertContains(response, 'class="scene-light"')
        self.assertNotContains(response, 'aria-label="Select Free Fire"')
        self.assertContains(response, 'class="air" aria-hidden="true"')

    def test_festival_dates_and_rounds(self):
        from zoneinfo import ZoneInfo

        festival = Tournament.objects.filter(name__startswith="TEKRON 3.0")
        self.assertEqual(festival.count(), 3)
        for event in festival:
            self.assertEqual(
                event.starts.astimezone(ZoneInfo("Asia/Kolkata")).isoformat(),
                "2027-01-29T00:00:00+05:30",
            )
        for path in ("/", "/schedule"):
            html = self.client.get(path).content.decode()
            for game in ("bgmi", "free-fire", "real-cricket"):
                plan = html.split(f'<details class="event-plan {game}">', 1)[1].split(
                    "</details>", 1
                )[0]
                self.assertIn("29–31 Jan 2027", plan)
                self.assertEqual("Online qualifiers" in plan, game != "real-cricket")

    def test_schedule_uses_only_dated_fixture_windows(self):
        from datetime import datetime

        from .timeline import IST

        self.event.fixtures = (
            "Final | A & B | 2027-01-31 16:00-18:00\nLobby | Waiting | 12:00\nRound | Blue | 2-0"
        )
        self.event.save()
        with patch(
            "django.utils.timezone.now", return_value=datetime(2027, 1, 31, 16, 15, tzinfo=IST)
        ):
            for path in ("/schedule", "/"):
                response = self.client.get(path)
                self.assertContains(response, "calendar.google.com/calendar/render", count=1)
                self.assertContains(response, "A+%26+B")
                self.assertContains(response, "20270131T103000Z%2F20270131T123000Z")
                self.assertContains(response, "16:00–18:00 IST")
                self.assertContains(response, "Scheduled now")
        with patch("django.utils.timezone.now", return_value=datetime(2027, 1, 31, 18, tzinfo=IST)):
            self.assertEqual(self.event.schedule_days[2]["matches"][0]["status"], "Past")

    def test_invalid_calendar_windows(self):
        from .forms import TournamentForm

        for window in (
            "2027-01-30 14:00-12:00",
            "2027-01-30 25:00-26:00",
            "2027-02-01 10:00-12:00",
        ):
            form = TournamentForm({"fixtures": f"Final | Lobby A | {window}"})
            self.assertIn("fixtures", form.errors)
        self.assertNotContains(self.client.get("/schedule"), "calendar.google.com")

    def test_account_dropdown(self):
        self.assertNotContains(self.client.get("/"), 'class="account-menu"')
        self.client.force_login(self.user)
        response = self.client.get("/dashboard")
        self.assertContains(response, '<details class="account-menu">')
        self.assertContains(response, 'method="post" action="/logout"')
        self.assertNotContains(response, 'href="/admin"')

    def test_real_cricket_individual_format(self):
        event = Tournament.objects.get(game="real-cricket")
        self.assertFalse(event.open)
        self.assertEqual(event.mode, "solo")
        self.assertContains(self.client.get("/"), "Game details for Real Cricket")
        self.assertContains(self.client.get("/rules"), "05 / Real Cricket")
        self.assertContains(self.client.get("/register/real-cricket"), event.name)
        self.assertRedirects(self.client.get("/register/real-cricket/squad"), "/tournament")
        detail = self.client.get(f"/tournament/{event.pk}")
        self.assertContains(detail, "₹80,000 combined")
        self.assertNotContains(detail, "FOUR-PLAYER SQUADS")
        self.assertNotContains(detail, "Register now")
        self.assertNotIn(
            b"SQUAD", self.client.get(f"/tournament/{event.pk}?download=rules").content
        )

    @override_settings(
        CINEMA_VIDEO_WEBM="league/media/test.webm", CINEMA_VIDEO_MP4="league/media/test.mp4"
    )
    def test_optional_video_sources(self):
        response = self.client.get("/")
        self.assertContains(response, "league/media/test.webm")
        self.assertContains(response, "league/media/test.mp4")
        self.assertContains(response, "playsinline")

    @override_settings(EMAIL_ENABLED=True)
    def test_pages(self):
        for path in [
            "/",
            "/about",
            "/tournament",
            "/rules",
            "/schedule",
            "/register",
            "/register/bgmi",
            "/login",
            "/contact",
        ]:
            self.assertEqual(self.client.get(path).status_code, 200, path)


@skipUnless(connection.vendor == "postgresql", "Row-lock concurrency requires PostgreSQL")
class ConcurrentSlotsTest(TransactionTestCase):
    def test_atomic_submission_limit(self):
        from .antispam import limited

        def submit(_):
            try:
                return limited("192.0.2.2")
            finally:
                connections.close_all()

        with patch("league.antispam.time") as clock:
            clock.time.return_value = 600
            with ThreadPoolExecutor(max_workers=8) as pool:
                self.assertEqual(sum(pool.map(submit, range(40))), 10)

    def test_last_slot(self):
        self.run_race(slots=1, shared_player=False, reason="Registration is closed or full.")

    def test_same_uid_with_open_slots(self):
        self.run_race(slots=8, shared_player=True, reason="A player UID is already registered.")

    def test_multiple_slots(self):
        self.run_race(slots=4, shared_player=False, reason="Registration is closed or full.")

    def test_captain_resubmits(self):
        self.run_race(
            slots=8,
            shared_player=False,
            reason="Captain email is already registered for this tournament.",
            same_captain=True,
        )

    def run_race(self, slots, shared_player, reason, same_captain=False):
        now = timezone.now()
        event = Tournament.objects.create(
            name="Final",
            description="Final",
            starts=now + timedelta(hours=1),
            ends=now + timedelta(hours=2),
            slots=slots,
            mode="squad",
            open=True,
        )
        start = Barrier(8, timeout=15)
        expected = 1 if shared_player or same_captain else slots

        def attempt(i):
            try:
                players = [
                    {
                        "name": "Player",
                        "full_name": "Sample Player",
                        "email": f"pilot{i}-{j}@example.com",
                        "uid": str(100000 + i * 4 + j),
                        "phone": "9000000000",
                    }
                    for j in range(4)
                ]
                if shared_player:
                    players[0]["uid"] = "999999"
                if same_captain:
                    players[0]["email"] = "captain@example.org"
                start.wait()
                _, created = save_squad(event.pk, "Team", players, game="bgmi")
                return int(created)
            except ValueError as exc:
                self.assertEqual(str(exc), reason)
                return 0
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(attempt, range(8))), expected)
        self.assertEqual(Registration.objects.filter(tournament=event).count(), expected)
        self.assertEqual(Player.objects.filter(tournament=event).count(), 4 * expected)
        event.refresh_from_db()
        self.assertEqual(event.allocated, expected)


class RegistrationJourney(TestCase):
    def setUp(self):
        self.enterContext(patch("league.antispam.MIN_FORM_SECONDS", 0))
        start = timezone.now() + timedelta(days=2)
        self.event = Tournament.objects.create(
            name="Squad Cup",
            starts=start,
            ends=start + timedelta(hours=3),
            slots=5,
            mode="squad",
            open=True,
        )
        self.path = f"/register/bgmi/squad?event={self.event.pk}"
        self.credentials = {"email": "roster@example.com", "password": "LongRoster!234"}

    def entry(self, size=4, offset=0, client=None):
        form = (client or self.client).get(self.path)
        data = {
            "ticket": form.context["ticket"] if form.status_code == 200 else "",
            "event": self.event.pk,
            "team": "Falcons",
            "consent": "on",
        }
        for i in range(1, size + 1):
            fields = {
                "full_name": f"Test Player {i}",
                "phone": "9000000000",
                "email": f"pilot{i + offset}@example.org",
                "uid": str(120000 + i + offset),
                "name": f"Pilot {i}",
            }
            data.update({f"p{i}-{name}": value for name, value in fields.items()})
        return data

    def test_rejection_releases_only_once_and_reinstatement_checks_capacity(self):
        self.event.slots = 1
        self.event.save()
        self.client.post(self.path, self.entry())
        original = Registration.objects.get()
        sign_in_organizer(self)

        def change(status):
            return self.client.post("/admin/registrations", {"id": original.pk, "status": status})

        for _ in range(2):
            self.assertEqual(change("rejected").status_code, 302)
            self.event.refresh_from_db()
            self.assertEqual(self.event.allocated, 0)
        visitor = Client()
        visitor.post(self.path, {**self.entry(offset=10, client=visitor), "team": "Ravens"})
        self.assertEqual(Registration.objects.count(), 2)
        change("confirmed")
        original.refresh_from_db()
        self.assertEqual(original.status, "rejected")
        self.event.refresh_from_db()
        self.assertEqual(self.event.allocated, 1)
        self.event.slots = 2
        self.event.save()
        change("approved")
        original.refresh_from_db()
        self.event.refresh_from_db()
        self.assertEqual(original.status, "approved")
        self.assertEqual(self.event.allocated, 2)

    def test_private_lookup(self):
        self.client.post(self.path, self.entry(5))
        entry = Registration.objects.get()
        visitor = Client()
        data = dict(
            ticket=visitor.get("/lookup").context["ticket"],
            game="bgmi",
            email="Pilot1@example.org",
            phone="9000000000",
            uid="120001",
        )
        for wrong in (
            {"game": "free-fire"},
            {"email": "other@example.org"},
            {"phone": "9000000001"},
            {"uid": "120005"},
            {"ticket": ""},
        ):
            self.assertNotContains(visitor.post("/lookup", {**data, **wrong}), str(entry.pk))
        result = visitor.post("/lookup", data)
        self.assertContains(result, str(entry.pk))
        self.assertContains(result, "Confirmed")
        self.assertIn("no-store", result["Cache-Control"])
        for secret in ("pilot1@example.org", "Test Player", "9000000000", "Falcons", "120001"):
            self.assertNotContains(result, secret)
        self.assertEqual(visitor.post("/lookup", data).status_code, 429)
        self.assertNotContains(visitor.get("/lookup"), str(entry.pk))

    def test_private_backup(self):
        self.client.post(self.path, self.entry(5))
        path = "/admin/sheet-snapshot?backup=1"
        self.assertEqual(self.client.get(path).status_code, 403)
        with patch("league.registration_sheet.authorized_script", return_value=True):
            result = self.client.get(path)
        self.assertIn("no-store", result["Cache-Control"])
        row = result.json()["records"][0]
        self.assertEqual(row["id"], str(Registration.objects.get().pk))
        self.assertEqual(row["players"][4]["uid"], "120005")
        self.assertEqual(row["players"][4]["position"], 5)
        self.assertEqual(row["game"], "bgmi")

    def test_registration_privacy_notice(self):
        policy = self.client.get("/privacy")
        for text in (
            "2 March 2027",
            "dispute",
            "vortextekron@gmail.com",
            "Google Sheet",
            "Turnstile",
        ):
            self.assertContains(policy, text)
        self.assertContains(self.client.get("/"), 'href="/privacy"')
        self.assertContains(self.client.get(self.path), 'href="/privacy" target="_blank"', count=2)

    def test_ticket_required_and_bound_to_browser(self):
        data = self.entry()
        self.client.post(self.path, {**data, "ticket": ""})
        Client().post(self.path, data)
        with patch("league.antispam.MIN_FORM_SECONDS", 60):
            self.client.post(self.path, data)
        self.assertFalse(Registration.objects.exists())

    def test_shared_limit_and_minute_rollover(self):
        from .antispam import limited
        from .models import RegistrationBucket

        with patch("league.antispam.time") as clock:
            clock.time.return_value = 600
            self.assertEqual([limited("192.0.2.1") for _ in range(31)], [False] * 30 + [True])
            self.assertNotIn("192.0.2.1", RegistrationBucket.objects.get().pk)
            clock.time.return_value = 720
            self.assertFalse(limited("192.0.2.1"))
            self.assertEqual(RegistrationBucket.objects.count(), 1)

    def test_console_settings_keep_fields_and_separate_navigation(self):
        sign_in_organizer(self)
        for route in ("/admin", "/admin/registrations", "/admin/tournaments"):
            response = self.client.get(route)
            self.assertTemplateUsed(response, "league/console.html")
            self.assertNotContains(response, "festival-footer")
            self.assertNotContains(response, "event-summary")
        for name in response.context["form"].fields:
            self.assertContains(response, f'name="{name}"', count=1)
        self.assertTrue(response.context["form"].instance.pk)
        self.assertIsNone(self.client.get("/admin/tournaments?new=1").context["form"].instance.pk)

    def test_console_reports_and_filters(self):
        self.client.post(self.path, self.entry(size=5))
        sign_in_organizer(self)
        dashboard = self.client.get("/admin")
        self.assertContains(dashboard, "Falcons")
        self.assertEqual(dashboard.context["people"], 5)
        self.assertEqual(dashboard.context["total"], 1)
        self.assertEqual(dashboard.context["trend"][-1][1], 1)
        self.assertContains(dashboard, "4 slots left")
        redirected = self.client.post(
            "/admin/registrations",
            {
                "action": "search",
                "q": "pilot5",
                "game": "bgmi",
                "status": "confirmed",
                "sort": "oldest",
            },
        )
        self.assertNotIn("pilot5", redirected.url)
        query = "?" + redirected.url.split("?", 1)[1]
        listing = self.client.get("/admin/registrations" + query)
        for text in ["Substitute", "Test Player 5", "pilot5@example.org", "9000000000", "120005"]:
            self.assertContains(listing, text)
        export = self.client.get("/admin/export" + query)
        self.assertEqual(len(export.content.splitlines()), 6)
        self.assertContains(export, "Substitute")
        self.assertNotContains(self.client.get("/admin/export?game=real-cricket"), "Falcons")
        self.assertRedirects(Client().get("/admin/export"), "/login", fetch_redirect_response=False)

    @override_settings(CACHE_LANDING=True)
    def test_controls_override_open_forms(self):
        visitor = Client()
        sign_in_organizer(self)
        self.assertContains(visitor.get("/"), self.path)
        for action, status in [
            ("pause", "Temporarily paused"),
            ("stop", "Closed"),
            ("resume", "Open"),
        ]:
            self.assertRedirects(
                self.client.post("/admin/state", {"id": self.event.pk, "action": action}),
                "/admin",
                fetch_redirect_response=False,
            )
            state = visitor.get("/availability?states=1").json()[str(self.event.pk)]
            self.assertEqual(state["status"], status)
            self.assertContains(visitor.get("/"), "Registration · " + status)
            if status != "Open":
                visitor.post(self.path, self.entry(client=visitor))
                self.assertFalse(Registration.objects.exists())
        visitor.post(self.path, self.entry(client=visitor))
        self.assertEqual(Registration.objects.count(), 1)

    def test_paging_and_filtered_export(self):
        Registration.objects.bulk_create(
            [
                Registration(tournament=self.event, team=f"Team {i:02}", email=f"{i}@example.org")
                for i in range(16)
            ]
        )
        sign_in_organizer(self)
        url = "/admin/registrations?sort=name&status=pending&game=bgmi&page=2"
        listing = self.client.get(url)
        self.assertContains(listing, "Team 15")
        self.assertNotContains(listing, "Team 14")
        self.assertContains(listing, "Page 2 of 2")
        self.assertEqual(
            len(self.client.get(url.replace("/registrations", "/export")).content.splitlines()), 17
        )

    def test_ist_schedule_and_unlimited(self):
        sign_in_organizer(self)
        payload = dict(
            id=self.event.pk,
            game="bgmi",
            name="Cup",
            description="Test",
            prize="₹60,000",
            open="on",
            unlimited="on",
            opens_at="2030-01-20T12:30",
            registration_deadline="2030-01-24T23:59",
            starts="2030-01-29T12:30",
            ends="2030-01-31T12:30",
        )
        result = self.client.post("/admin/tournaments", payload)
        self.assertEqual(result.status_code, 302, result.context and result.context["form"].errors)
        self.event.refresh_from_db()
        self.assertEqual(self.event.opens_at.hour, 7)
        self.assertEqual(self.event.registration_status, "Opening soon")
        self.assertIsNone(self.event.slots)
        visitor = Client()
        visitor.post(self.path, self.entry(client=visitor))
        self.assertFalse(Registration.objects.exists())
        with patch("django.utils.timezone.now", return_value=self.event.opens_at):
            self.assertContains(visitor.get("/"), "Unlimited slots")
            visitor.post(self.path, self.entry(client=visitor))
            self.assertEqual(Registration.objects.count(), 1)
        with patch("django.utils.timezone.now", return_value=self.event.closes_at):
            self.assertEqual(self.event.registration_status, "Closed")

    def test_full_and_reopen_by_raising_limit(self):
        self.event.slots = 1
        self.event.save()
        self.client.post(self.path, self.entry())
        self.assertContains(self.client.get("/"), "Maximum capacity reached")
        self.client.post(self.path, self.entry(offset=10))
        self.assertEqual(Registration.objects.count(), 1)
        Tournament.objects.filter(pk=self.event.pk).update(slots=2)
        self.client.post(self.path, self.entry(offset=10))
        self.assertEqual(Registration.objects.count(), 2)

    def test_open_real_cricket_and_register_individual(self):
        event = Tournament.objects.get(game="real-cricket")
        sign_in_organizer(self)
        response = self.client.post(
            "/admin/tournaments",
            {
                "id": event.pk,
                "game": event.game,
                "name": event.name,
                "description": "Individual entry.",
                "rules": event.rules,
                "prize": event.prize,
                "slots": 100,
                "open": "on",
                "starts": "2027-01-29T00:00",
                "ends": "2027-02-01T00:00",
            },
        )
        self.assertRedirects(response, f"/admin/tournaments?id={event.pk}")
        event.refresh_from_db()
        self.assertEqual(event.mode, "solo")
        visitor = Client()
        form = visitor.get(event.registration_url)
        self.assertContains(form, "data-player=", count=1)
        for field in ('name="team"', 'name="p2-name"', "data-substitute", "p1-dob"):
            self.assertNotContains(form, field)
        self.assertRedirects(visitor.get("/register/real-cricket/squad"), event.registration_url)
        data = {**self.entry(1), "event": event.pk, "ticket": form.context["ticket"]}
        data.pop("team")
        self.assertEqual(visitor.post("/register/real-cricket/squad", data).status_code, 404)
        self.assertContains(
            visitor.post(event.registration_url, {**data, "p2-name": "Extra"}), "exactly one player"
        )
        self.assertRedirects(visitor.post(event.registration_url, data), "/register/confirmed")
        self.assertContains(visitor.get("/register/confirmed"), "Player registered")
        self.assertEqual(Registration.objects.get(tournament=event).team, "Pilot 1")
        self.assertEqual(Player.objects.filter(tournament=event).count(), 1)
        self.assertEqual(visitor.get("/availability").json()[str(event.pk)], 99)
        self.assertContains(visitor.post(event.registration_url, data), "already registered")
        from .registration_sheet import snapshot

        self.assertEqual(snapshot()["Players"][1][2], "Individual")

    def test_registration_sheet_snapshot(self):
        from .registration_sheet import snapshot

        self.assertEqual(len(snapshot()["Teams"]), 1)
        self.client.post(self.path, self.entry(5))
        reg = Registration.objects.get()
        reg.players.filter(position=5).update(uid="00123456789012345678")
        with self.assertNumQueries(2):
            data = snapshot()
        self.assertEqual(len(data["Teams"]), 2)
        self.assertEqual(len(data["Players"]), 6)
        self.assertEqual(data["Teams"][1][3:6], [5, "Test Player 1", "pilot1@example.org"])
        self.assertEqual(data["Players"][1][2], "Captain")
        self.assertEqual(data["Players"][5][2], "Substitute")
        self.assertEqual(data["Players"][5][7:9], ["00123456789012345678", ""])
        self.assertEqual(data["Players"][5][-1], str(reg.pk))

    def test_captain_form_and_receipt(self):
        self.assertContains(self.client.get("/"), self.path)
        response = self.client.get(self.path)
        self.assertContains(response, "data-player=", count=5)
        self.assertNotContains(response, 'href="/signup"')
        self.assertNotContains(response, "p1-dob")
        self.assertRedirects(self.client.post(self.path, self.entry()), "/register/confirmed")
        reg = Registration.objects.get(tournament=self.event)
        self.assertIsNone(reg.user)
        self.assertEqual(reg.email, "pilot1@example.org")
        self.assertEqual(reg.players.count(), 4)
        self.assertEqual(reg.players.get(position=1).full_name, "Test Player 1")
        self.assertFalse(User.objects.exists())
        self.assertFalse(Job.objects.filter(kind__in=["email", "confirmation"]).exists())
        receipt = self.client.get("/register/confirmed")
        self.assertContains(receipt, str(reg.pk))
        self.assertNotContains(receipt, reg.email)
        self.assertRedirects(Client().get("/register/confirmed"), "/tournament")

    def test_optional_substitute_counts_as_one_team(self):
        self.assertRedirects(self.client.post(self.path, self.entry(5)), "/register/confirmed")
        self.event.refresh_from_db()
        self.assertEqual(self.event.allocated, 1)
        fifth = Player.objects.get(position=5)
        self.assertFalse(hasattr(fifth, "dob"))
        self.assertEqual(fifth.phone, "9000000000")
        self.assertEqual(fifth.name, "Pilot 5")
        other = self.entry(offset=10)
        other["p2-uid"] = fifth.uid
        self.assertContains(self.client.post(self.path, other), "already registered")
        self.assertEqual(Player.objects.count(), 5)

    def test_invalid_entries_are_atomic(self):
        for replacement in [
            {"team": " "},
            {"consent": ""},
            {"p5-uid": "234567"},
            {"p2-phone": "abc"},
            {"p3-email": "not-an-email"},
            {"p4-name": ""},
            {"p4-full_name": ""},
            {"p4-uid": "120001"},
            {"website_url": "spam"},
        ]:
            with self.subTest(replacement=replacement):
                response = self.client.post(self.path, {**self.entry(), **replacement})
                self.assertEqual(response.status_code, 200)
                self.assertFalse(Registration.objects.exists())
                self.assertFalse(Player.objects.exists())
        self.event.refresh_from_db()
        self.assertEqual(self.event.allocated, 0)

    def test_staff_roster_visibility(self):
        self.client.post(self.path, self.entry(5))
        self.assertRedirects(self.client.get("/admin/registrations"), "/login")
        sign_in_organizer(self)
        response = self.client.get("/admin/registrations")
        self.assertContains(response, "Substitute")
        self.assertContains(response, "pilot5@example.org")
        self.assertIn("no-store", response["Cache-Control"])

    def test_no_account_creation(self):
        self.assertEqual(self.client.post("/signup", self.credentials).status_code, 404)
        self.assertFalse(User.objects.exists())
        self.assertEqual(self.client.get("/admin").status_code, 302)

    def test_database_failure_is_not_a_duplicate(self):
        with patch.object(
            Player.objects, "bulk_create", side_effect=IntegrityError("private details")
        ):
            with self.assertLogs("league.services", level="ERROR") as logs:
                response = self.client.post(self.path, self.entry())
        self.assertContains(response, "save your registration")
        self.assertNotContains(response, "already registered")
        self.assertNotIn("private details", str(logs.output))
        self.assertFalse(Registration.objects.exists())
        self.event.refresh_from_db()
        self.assertEqual(self.event.allocated, 0)

    @override_settings(EMAIL_ENABLED=True)
    def test_distinct_guests_and_duplicate_captain(self):
        for offset in (0, 10):
            self.assertRedirects(
                self.client.post(self.path, self.entry(offset=offset)), "/register/confirmed"
            )
        duplicate = self.entry(offset=20)
        duplicate["p1-email"] = "PILOT1@example.org"
        self.assertContains(self.client.post(self.path, duplicate), "already registered")
        self.assertEqual(Registration.objects.count(), 2)
        self.assertFalse(User.objects.exists())

    @override_settings(TURNSTILE_SITE_KEY="public", TURNSTILE_SECRET_KEY="private")
    @patch("league.antispam.requests.post")
    def test_antispam(self, verify):
        response = self.client.get(self.path)
        self.assertContains(response, 'data-action="register"')
        self.assertNotContains(response, 'data-sitekey="private"')
        self.assertContains(self.client.post(self.path, self.entry()), "security check")
        verify.assert_not_called()
        verify.return_value.status_code = 200
        data = {**self.entry(), "cf-turnstile-response": "example"}
        for action in ("login", "register"):
            verify.return_value.json.return_value = {
                "success": True,
                "hostname": "testserver",
                "action": action,
            }
            response = self.client.post(self.path, data)
            if action == "login":
                self.assertFalse(Registration.objects.exists())
            else:
                self.assertRedirects(response, "/register/confirmed")

    def test_availability(self):
        self.assertEqual(self.client.get("/availability").json(), {str(self.event.pk): 5})
        self.event.open = False
        self.event.save()
        self.assertEqual(self.client.get("/availability").json(), {})
        self.assertRedirects(self.client.get(self.path), "/tournament")

    def test_squad_only_and_game_isolation(self):
        for mode in ("solo", "duo"):
            self.assertEqual(self.client.post("/register/bgmi/" + mode).status_code, 404)
        self.assertRedirects(
            self.client.get("/register/free-fire/squad?event=" + str(self.event.pk)), "/tournament"
        )
        self.event.game = "free-fire"
        self.event.save()
        path = self.path.replace("bgmi", "free-fire")
        self.assertContains(self.client.get(path), "Free Fire")
        self.assertRedirects(self.client.post(self.path, self.entry()), "/tournament")
        self.assertFalse(Registration.objects.exists())
        self.assertRedirects(
            self.client.post(
                path, {**self.entry(), "ticket": self.client.get(path).context["ticket"]}
            ),
            "/register/confirmed",
        )
        self.assertEqual(Registration.objects.get().tournament.game, "free-fire")

    def test_rules_without_placements(self):
        self.assertNotContains(self.client.get("/"), "Leaderboard")
        self.assertContains(self.client.get("/rules"), "Miramar")
        self.assertNotContains(self.client.get(f"/tournament/{self.event.pk}"), "Leaderboard")
        download = self.client.get(f"/tournament/{self.event.pk}?download=rules")
        self.assertIn("attachment", download["Content-Disposition"])

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    @override_settings(EMAIL_ENABLED=True)
    def test_confirmation_email(self):
        from django.core import mail

        user = User.objects.create_user(username=self.credentials["email"], **self.credentials)
        players = [(str(i), str(123456 + i)) for i in range(4)]
        team, _ = register_team(user, self.event.pk, "Team", players)
        register_team(user, self.event.pk, "Team", players)
        drain_jobs()
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(str(team.pk), mail.outbox[0].body)

    def test_security_headers_and_admin_hardening(self):
        response = self.client.get("/")
        self.assertIn("script-src 'self'", response["Content-Security-Policy"])
        self.assertEqual(response["Referrer-Policy"], "strict-origin-when-cross-origin")
        self.assertEqual(response["Permissions-Policy"], "camera=(), microphone=(), geolocation=()")

        staff = sign_in_organizer(self)
        with override_settings(ADMIN_ALLOWED_IPS=["10.0.0.1"], VERCEL=False):
            self.assertEqual(self.client.get("/admin").status_code, 403)
            headers = {"HTTP_X_REAL_IP": "10.0.0.1", "HTTP_X_FORWARDED_FOR": "10.0.0.1"}
            self.assertEqual(self.client.get("/admin", **headers).status_code, 403)
            self.assertEqual(self.client.get("/admin", REMOTE_ADDR="10.0.0.1").status_code, 200)
            with override_settings(VERCEL=True):
                self.assertEqual(self.client.get("/admin", **headers).status_code, 200)
                headers["HTTP_X_VERCEL_FORWARDED_FOR"] = "10.0.0.2"
                self.assertEqual(self.client.get("/admin", **headers).status_code, 403)
        User.objects.filter(pk=staff.pk).update(is_staff=False)
        self.assertEqual(self.client.get("/admin").status_code, 403)
