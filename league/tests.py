from unittest.mock import patch
from django.test import TestCase, override_settings, Client
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
from django.db import IntegrityError, transaction
from .models import *
from .services import *
from .tasks import drain_jobs
import hashlib, hmac, json

class PlatformTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user(username="player@example.com",email="player@example.com",password="LongPassword!123")
        Account.objects.create(user=self.user,verified=True)
        now=timezone.now()
        self.event=Tournament.objects.create(name="Cup",description="Finals",starts=now+timedelta(hours=1),ends=now+timedelta(days=1),slots=1,mode="squad",open=True,fee=100)
    def test_duplicate_uid_and_capacity(self):
        r,created=register_team(self.user,self.event.pk,"Team",[("P",str(123456+j)) for j in range(4)])
        self.assertTrue(created)
        self.assertEqual(register_team(self.user,self.event.pk,"Team",[("P",str(123456+j)) for j in range(4)])[0],r)
        other=User.objects.create_user(username="other",email="other@example.com")
        Account.objects.create(user=other,verified=True)
        with self.assertRaises(ValueError): register_team(other,self.event.pk,"Other",[("P",str(123456+j)) for j in range(4)])
        self.event.refresh_from_db()
        self.assertEqual(self.event.allocated,1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Player.objects.create(registration=r,tournament=self.event,uid="123456",name="P")
    def test_unverified(self):
        Account.objects.filter(user=self.user).update(verified=False)
        with self.assertRaises(ValueError): register_team(self.user,self.event.pk,"Team",[("P",str(123456+j)) for j in range(4)])
    def test_token_single_use(self):
        issue_token(self.user,"verify")
        raw=Job.objects.get(kind="email").payload["url"].split("token=")[1]
        self.assertIsNotNone(consume_token(raw,"verify"))
        self.assertIsNone(consume_token(raw,"verify"))
    def test_admin_denied(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/admin").status_code,403)
        self.assertEqual(self.client.post("/admin/tournaments",{}).status_code,403)
    def test_settlement(self):
        r,_=register_team(self.user,self.event.pk,"Team",[("P",str(123456+j)) for j in range(4)])
        p=r.payments.get(); p.order_ref="order"; p.save()
        with self.assertRaises(ValueError): settle(p.pk,"wrong","tx",100)
        settle(p.pk,"order","tx",100)
        settle(p.pk,"order","tx",100)
        r.refresh_from_db(); self.assertEqual(r.status,"confirmed")
        self.assertFalse(signature_ok("secret",b"data","bad"))
    @override_settings(RAZORPAY_WEBHOOK_SECRET="test-secret")
    def test_webhook_retry(self):
        r,_=register_team(self.user,self.event.pk,"Team",[("P",str(123456+j)) for j in range(4)])
        p=r.payments.get(); p.order_ref="order"; p.save()
        body=json.dumps({"event":"payment.captured","payload":{"payment":{"entity":{"order_id":"order","id":"tx","amount":100,"currency":"INR"}}}}).encode()
        sig=hmac.new(b"test-secret",body,hashlib.sha256).hexdigest()
        for _ in range(2):
            self.assertEqual(self.client.post("/webhooks/razorpay",body,content_type="application/json",HTTP_X_RAZORPAY_SIGNATURE=sig).status_code,200)
        self.assertEqual(Webhook.objects.count(),1)
        self.assertEqual(Job.objects.filter(kind="sheets").count(),2)
    @override_settings(SHEET_ID="")
    def test_sheets_retry(self):
        j=enqueue("sheets",{"registration":"missing"})
        drain_jobs()
        j.refresh_from_db()
        self.assertEqual(j.state,"pending")
        self.assertEqual(j.attempts,1)
    @override_settings(PAYMENT_MODE="test")
    def test_player_dashboard_and_test_checkout(self):
        self.client.force_login(self.user)
        response=self.client.post("/register/bgmi/squad",{
            "event":self.event.pk,"team":"Team",**{f"name{i}":"Player" for i in range(4)},**{f"uid{i}":str(123456+i) for i in range(4)}})
        self.assertEqual(response.status_code,302)
        reg=Registration.objects.get(user=self.user)
        payment=reg.payments.get()
        self.assertEqual(self.client.get("/dashboard").status_code,200)
        self.assertEqual(self.client.post(f"/payment/{payment.pk}/start").status_code,200)
        self.assertEqual(self.client.post(f"/payment/{payment.pk}/verify").status_code,302)
        reg.refresh_from_db()
        self.assertEqual(reg.status,"confirmed")
        self.assertEqual(self.client.get(f"/receipt/{payment.pk}").status_code,200)
    def test_pass_privacy_and_access(self):
        self.assertRedirects(self.client.get("/dashboard"), "/login")
        self.client.force_login(self.user)
        self.assertContains(self.client.get("/dashboard"), "No registrations yet")
        self.event.match_info = "Private room 921"
        self.event.save()
        squad, _ = register_team(self.user, self.event.pk, "Test Squad",
            [("Player",str(123456+j)) for j in range(4)])
        other = User.objects.create_user(username="other")
        Registration.objects.create(user=other, tournament=self.event, team="Other Squad", email="other@example.org")
        pending = self.client.get("/dashboard")
        self.assertNotContains(pending, "Private room 921")
        self.assertNotContains(pending, "data-copy-pass")
        self.assertContains(pending, "Review payment")
        squad.status = "approved"
        squad.save()
        ready = self.client.get("/dashboard")
        self.assertIn("no-store", ready["Cache-Control"])
        self.assertContains(ready, "Private room 921")
        self.assertContains(ready, 'data-copy-pass="Test Squad · Cup · Approved"')
        self.assertContains(ready, "My roster · 4 players")
        self.assertNotContains(ready, "Other Squad")

    def test_archive_and_sponsors(self):
        with patch("pathlib.Path.read_text", return_value="{}"):
            page = self.client.get("/")
        self.assertNotContains(page, 'id="highlights"')
        self.assertNotContains(page, 'id="partners"')
        content = {
            "highlights":[{"name":"Season replay","url":"https://example.org/clip","winner":"Example Squad"},
                          {"name":"Unsafe","url":"javascript:alert(1)","image":"../icon.svg"},
                          {"name":"Photo","image":"stage.webp"}],
            "sponsors":[{"name":"Test partner","url":"https://example.org","logo":"company.svg","role":"Venue partner"}]
        }
        from .views import published_content
        with patch("pathlib.Path.read_text",return_value=json.dumps(content)), patch("pathlib.Path.is_file",return_value=True):
            filtered = published_content()
        with patch("league.views.published_content",return_value=filtered):
            page = self.client.get("/")
        for text in ("Season replay","Example Squad","/static/league/media/stage.webp","company.svg","Venue partner"):
            self.assertContains(page,text)
        self.assertNotContains(page, "Unsafe")

    def test_admin_console(self):
        self.user.is_staff=True
        self.user.is_superuser=True
        self.user.save()
        self.client.force_login(self.user)
        for route in ["/admin","/admin/registrations","/admin/tournaments","/admin/payments"]:
            self.assertEqual(self.client.get(route).status_code,200)
    def test_cinematic_event_detail(self):
        response=self.client.get(f"/tournament/{self.event.pk}")
        self.assertContains(response,self.event.name)
        self.assertContains(response,"Player requirements")
        self.assertEqual(self.client.get("/tournament/999999").status_code,404)
    def test_home_cinematic_sections(self):
        response=self.client.get("/")
        for label in ["TEKRON","Choose your game","Prize pools","Fest schedule","150+","102","Free Fire"]:
            self.assertContains(response,label)
    def test_prizes_and_stages_without_javascript(self):
        Tournament.objects.filter(game="bgmi").update(prize="₹1,25,000")
        Tournament.objects.filter(game="free-fire").update(prize="")
        response = self.client.get("/")
        self.assertContains(response, '<strong data-prize>₹1,25,000</strong>')
        self.assertContains(response, '<strong data-prize>To be announced</strong>')
        self.assertContains(response, 'Vortex Club will announce the match format')
        self.assertContains(response, '<span>03</span>Grand finals')
        self.assertContains(response, 'league/rewards.js')

    @override_settings(CINEMA_VIDEO_WEBM="league/media/test.webm",CINEMA_VIDEO_MP4="league/media/test.mp4")
    def test_optional_video_sources(self):
        response=self.client.get("/")
        self.assertContains(response,"league/media/test.webm")
        self.assertContains(response,"league/media/test.mp4")
        self.assertContains(response,"playsinline")
    def test_pages(self):
        for path in ["/","/about","/tournament","/rules","/schedule","/register","/register/bgmi","/signup","/login","/verify-email","/forgot-password","/contact"]:
            self.assertEqual(self.client.get(path).status_code,200,path)

from django.test import TransactionTestCase
from django.db import connection, connections
from concurrent.futures import ThreadPoolExecutor
from unittest import skipUnless

@skipUnless(connection.vendor=="postgresql","Row-lock concurrency requires PostgreSQL")
class ConcurrentSlotsTest(TransactionTestCase):
    def test_last_slot(self):
        now=timezone.now()
        event=Tournament.objects.create(name="Final",description="Final",starts=now+timedelta(hours=1),ends=now+timedelta(hours=1),slots=1,mode="squad",open=True)
        users=[]
        for i in range(8):
            u=User.objects.create_user(username=f"u{i}",email=f"u{i}@example.com")
            Account.objects.create(user=u,verified=True)
            users.append(u.pk)
        def attempt(i):
            try:
                user=User.objects.get(pk=users[i])
                register_team(user,event.pk,"Team",[("Player",str(100000+i*4+j)) for j in range(4)])
                return 1
            except ValueError: return 0
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(attempt,range(8))),1)
        event.refresh_from_db()
        self.assertEqual(event.allocated,1)

class RegistrationJourney(TestCase):
    def setUp(self):
        start=timezone.now()+timedelta(days=2)
        self.event=Tournament.objects.create(name="Squad Cup",starts=start,ends=start+timedelta(hours=3),slots=5,mode="squad",open=True)
        self.path=f"/register/bgmi/squad?event={self.event.pk}"
        self.credentials={"email":"roster@example.com","password":"LongRoster!234"}

    def test_login_keeps_selection(self):
        player=User.objects.create_user(username=self.credentials["email"],**self.credentials)
        Account.objects.create(user=player,verified=True)
        self.assertRedirects(self.client.get(self.path),"/login")
        self.assertRedirects(self.client.post("/login",self.credentials),self.path)
        self.assertContains(self.client.get(self.path), f'value="{self.event.pk}" selected')

    def test_lobby_roster_and_status(self):
        player = User.objects.create_user(username=self.credentials["email"], **self.credentials)
        Account.objects.create(user=player, verified=True)
        self.client.force_login(player)
        self.assertContains(self.client.get("/"), self.path)
        self.assertContains(self.client.get(self.path), "<fieldset>", count=4)
        data = {"event": self.event.pk, "team": "Test squad"}
        for i in range(4):
            data[f"name{i}"] = f"Player {i}"
            data[f"uid{i}"] = str(123456+i)
        self.assertContains(self.client.post(self.path, {**data, "uid3":data["uid0"]}), "repeated UID")
        self.assertRedirects(self.client.post(self.path, data), "/dashboard")
        self.assertContains(self.client.get("/dashboard"), "Match ready")
        player.registration_set.update(status="pending")
        self.assertNotContains(self.client.get("/dashboard"), "Match ready")

    def test_new_account_returns_after_verification(self):
        self.client.get(self.path)
        self.assertRedirects(self.client.post("/signup",self.credentials),"/verify-email")
        self.assertRedirects(self.client.get(self.path),"/verify-email")
        token=Job.objects.get(kind="email").payload["url"].split("token=")[1]
        self.assertRedirects(self.client.post("/verify-email",{"token":token}),self.path)

    def test_availability(self):
        self.assertEqual(self.client.get("/availability").json(),{str(self.event.pk):5})
        self.event.open=False
        self.event.save()
        self.assertEqual(self.client.get("/availability").json(),{})
        self.assertRedirects(self.client.get(self.path),"/tournament")

    def test_squad_only_and_game_isolation(self):
        for mode in ("solo","duo"):
            self.assertEqual(self.client.post("/register/bgmi/"+mode).status_code,404)
        self.assertRedirects(self.client.get("/register/free-fire/squad?event="+str(self.event.pk)), "/tournament")
        self.event.game = "free-fire"
        self.event.save()
        path = self.path.replace("bgmi","free-fire")
        self.assertRedirects(self.client.get(path), "/login")
        player=User.objects.create_user(username=self.credentials["email"],**self.credentials)
        Account.objects.create(user=player,verified=True)
        self.assertRedirects(self.client.post("/login",self.credentials), path)
        self.assertContains(self.client.get(path),"Free Fire UID",count=4)
        data = {"event":self.event.pk, **{f"name{i}":"P" for i in range(4)}, **{f"uid{i}":str(123456+i) for i in range(4)}}
        self.assertRedirects(self.client.post(self.path,data),"/tournament")
        self.assertFalse(Registration.objects.exists())
        self.assertRedirects(self.client.post(path,data),"/dashboard")
        self.assertEqual(Registration.objects.get().tournament.game,"free-fire")

    def test_rules_without_placements(self):
        self.assertNotContains(self.client.get("/"), "Leaderboard")
        self.assertContains(self.client.get("/rules"), "Miramar")
        self.assertNotContains(self.client.get(f"/tournament/{self.event.pk}"),"Leaderboard")
        download=self.client.get(f"/tournament/{self.event.pk}?download=rules")
        self.assertIn("attachment", download["Content-Disposition"])

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_confirmation_email(self):
        from django.core import mail
        user=User.objects.create_user(username=self.credentials["email"],**self.credentials)
        Account.objects.create(user=user,verified=True)
        players=[(str(i),str(123456+i)) for i in range(4)]
        team,_=register_team(user,self.event.pk,"Team",players)
        register_team(user,self.event.pk,"Team",players)
        drain_jobs()
        self.assertEqual(len(mail.outbox),1)
        self.assertIn(str(team.pk),mail.outbox[0].body)
