"""Guard the Django static paths and page-specific bundles without a JS build step."""

import re
from pathlib import Path

from django.contrib.auth.models import User
from django.contrib.staticfiles import finders
from django.core.cache import caches
from django.test import Client, SimpleTestCase, TestCase, override_settings

from .models import Tournament

ROOT = Path(__file__).parent / "static" / "league"


class StaticAssetTests(SimpleTestCase):
    def test_template_paths(self):
        for template in (ROOT.parents[1] / "templates" / "league").glob("*.html"):
            for name in re.findall(r"""{% static ['"]([^'"]+)['"] %}""", template.read_text()):
                if not name.endswith("/"):
                    with self.subTest(template=template.name, path=name):
                        self.assertTrue(finders.find(name), name)

    def test_stylesheet_urls(self):
        for css in (ROOT / "styles").glob("*.css"):
            for name in re.findall(r"""url\(['"]?([^'")]+)""", css.read_text()):
                if not name.startswith(("data:", "https:", "#")):
                    with self.subTest(css=css.name, path=name):
                        self.assertTrue((css.parent / name).is_file(), name)

    def test_dynamic_artwork(self):
        for game, _ in Tournament.GAMES:
            self.assertTrue((ROOT / "artwork" / f"{game}.webp").is_file(), game)
            self.assertTrue((ROOT / f"{game}.jpg").is_file(), game)
        for frame in range(7):
            self.assertTrue((ROOT / "artwork" / f"drop-{frame}.webp").is_file(), frame)


class PageAssetTests(TestCase):
    def test_home_effects_and_match_updates_are_scoped(self):
        for path in ("/", "/login", "/rules", "/matches", "/schedule", "/tournament"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertContains(response, "league/ui.js", count=1)
                self.assertContains(response, "league/landing.js", count=int(path == "/"))
                self.assertContains(response, "league/styles/entry.css", count=int(path == "/"))
                self.assertContains(
                    response, "league/matches.js", count=int(path in {"/", "/matches", "/schedule"})
                )
                self.assertNotContains(response, "league/passes.js")
                self.assertNotContains(response, "league/roster.js")


@override_settings(CACHE_LANDING=True)
class LandingSpeedTests(TestCase):
    def setUp(self):
        caches["landing"].clear()
        self.addCleanup(caches["landing"].clear)

    def test_anonymous_repeat_checks_live_settings(self):
        with self.assertNumQueries(1):
            first = self.client.get("/")
        with self.assertNumQueries(1):
            repeat = self.client.get("/")
        self.assertEqual(first.content, repeat.content)
        self.assertIn("no-store", repeat["Cache-Control"])
        self.assertContains(first, "league/home.js", count=1)
        self.assertContains(first, "data-prefilled")
        self.assertContains(first, 'rel="modulepreload"', count=2)

    def test_account_menu_stays_private(self):
        guest = Client()
        self.assertNotContains(guest.get("/"), 'action="/logout"')
        self.client.force_login(User.objects.create_user(username="captain"))
        self.assertContains(self.client.get("/"), 'action="/logout"')
        self.assertNotContains(guest.get("/"), 'action="/logout"')

    def test_notices_never_include_lobby_details(self):
        event = Tournament.objects.first()
        self.assertIsNotNone(event)
        event.public_notice = "Opening round"
        event.match_info = "Private room info"
        event.announcement = "Players only"
        event.save()
        response = self.client.get("/")
        self.assertContains(response, "Opening round")
        self.assertNotContains(response, "Private room info")
        self.assertNotContains(response, "Players only")
