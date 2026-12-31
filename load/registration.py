"""Isolated HTTP benchmark. Run with sh load/test-postgres.sh --load."""

import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from math import ceil
from time import perf_counter
from unittest.mock import patch

import requests
from django.conf import settings
from django.core.servers.basehttp import ThreadedWSGIServer
from django.test import LiveServerTestCase, override_settings
from django.test.testcases import LiveServerThread
from django.utils import timezone

from league.models import Player, Registration, Tournament
from league.registration_sheet import snapshot


class BurstServer(ThreadedWSGIServer):
    # Django's default backlog of ten can drop simultaneous local connections.
    request_queue_size = 128


class BurstThread(LiveServerThread):
    server_class = BurstServer


@override_settings(
    EMAIL_ENABLED=False,
    SHEET_ID="",
    TURNSTILE_SITE_KEY="",
    TURNSTILE_SECRET_KEY="",
    LOAD_TEST_RATE_MULTIPLIER=100,
    ALLOWED_HOSTS=["127.0.0.1"],
)
class RegistrationLoad(LiveServerTestCase):
    server_thread_class = BurstThread
    host = "127.0.0.1"

    def submit(self, item):
        event, number, conflict = item
        url = self.live_server_url + event.registration_url
        with requests.Session() as client:
            client.trust_env = False
            form = client.get(url, timeout=20, allow_redirects=False)
            if form.status_code == 302 and form.headers["Location"] == "/tournament":
                return "closed", None
            self.assertEqual(form.status_code, 200)
            data = dict(
                ticket=re.search(r'name="ticket" value="([^"]+)"', form.text).group(1),
                event=event.pk,
                team=f"Test {number}",
                consent="on",
                csrfmiddlewaretoken=client.cookies["csrftoken"],
            )
            if event.individual:
                data.pop("team")
            for slot in range(1, 2 if event.individual else 5 + number % 2):
                fields = dict(
                    full_name=f"Test Player {slot}",
                    name=f"Pilot {slot}",
                    phone="9000000000",
                    email=f"pilot{number}-{slot}@example.invalid",
                    uid=f"{number:08d}{slot}",
                )
                if conflict == "email" and slot == 1:
                    fields["email"] = "same@example.invalid"
                if conflict == "uid" and slot == 2:
                    fields["uid"] = "999999999"
                data.update({f"p{slot}-{key}": value for key, value in fields.items()})
            response = client.post(url, data=data, allow_redirects=False, timeout=30)
            ms = response.elapsed.total_seconds() * 1000
            if response.status_code == 302:
                if response.headers["Location"] == "/tournament":
                    return "closed", ms
                self.assertEqual(response.headers["Location"], "/register/confirmed")
                receipt = client.get(
                    self.live_server_url + "/register/confirmed", timeout=20, allow_redirects=False
                )
                self.assertEqual(receipt.status_code, 200)
                self.assertIn("Registration confirmed", receipt.text)
                return "confirmed", ms
            self.assertEqual(response.status_code, 200)
            if "already registered" in response.text:
                return "duplicate", ms
            if "closed or full" in response.text:
                return "closed", ms
            self.fail(f"Unexpected response for squad {number}")

    def test_bursts(self):
        self.enterContext(patch("league.antispam.MIN_FORM_SECONDS", 0))
        self.assertEqual(
            settings.CACHES["default"]["BACKEND"], "django.core.cache.backends.locmem.LocMemCache"
        )
        start = timezone.now() + timedelta(days=2)
        events = [
            Tournament.objects.create(
                name="Load trial",
                game=game,
                starts=start,
                ends=start + timedelta(days=1),
                mode="solo" if game == "real-cricket" else "squad",
                slots=100,
                open=True,
            )
            for game, _ in Tournament.GAMES
        ]

        def burst(items, workers, expected):
            begin = perf_counter()
            with ThreadPoolExecutor(max_workers=workers) as pool:
                results = list(pool.map(self.submit, items))
            elapsed = perf_counter() - begin
            counts = Counter(status for status, _ in results)
            times = sorted(ms for _, ms in results if ms is not None)
            print(
                f"{workers} workers, {len(items)} visits, {counts}, {elapsed:.2f}s, "
                f"{len(times)} POSTs, p50 {times[len(times) // 2]:.0f}ms, "
                f"p95 {times[ceil(0.95 * len(times)) - 1]:.0f}ms",
                flush=True,
            )
            self.assertEqual(counts, expected)

        for i, conflict in enumerate(("email", "uid")):
            burst(
                [(events[i], 5000 + j, conflict) for j in range(10)],
                10,
                {"confirmed": 1, "duplicate": 9},
            )
        for lo, hi, workers in [(0, 10, 5), (10, 40, 10), (40, 90, 20)]:
            burst(
                [(e, n, None) for n in range(lo, hi) for e in events],
                workers,
                {"confirmed": 3 * (hi - lo)},
            )
        burst(
            [(e, n, None) for n in range(90, 110) for e in events],
            20,
            {"confirmed": 28, "closed": 32},
        )
        for event in events:
            event.refresh_from_db()
            self.assertEqual(event.allocated, 100)
            self.assertEqual(Registration.objects.filter(tournament=event).count(), 100)
        rows = snapshot()
        self.assertEqual(len(rows["Teams"]) - 1, 300)
        self.assertEqual(len(rows["Players"]) - 1, Player.objects.count())
        self.assertEqual(sum(team[3] for team in rows["Teams"][1:]), Player.objects.count())
        self.assertTrue(
            all(
                team[3] in ((1,) if team[1] == "Real Cricket" else (4, 5))
                for team in rows["Teams"][1:]
            )
        )
        print("Snapshot checked: 300 teams,", Player.objects.count(), "players", flush=True)
