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
        self.event=Tournament.objects.create(name="Cup",description="Finals",starts=now,ends=now+timedelta(days=1),slots=1,mode="solo",open=True,fee=100)
    def test_duplicate_uid_and_capacity(self):
        r,created=register_team(self.user,self.event.pk,"Team",[("P","123456")])
        self.assertTrue(created)
        self.assertEqual(register_team(self.user,self.event.pk,"Team",[("P","123456")])[0],r)
        other=User.objects.create_user(username="other",email="other@example.com")
        Account.objects.create(user=other,verified=True)
        with self.assertRaises(ValueError): register_team(other,self.event.pk,"Other",[("P","123456")])
        self.event.refresh_from_db()
        self.assertEqual(self.event.allocated,1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Player.objects.create(registration=r,tournament=self.event,uid="123456",name="P")
    def test_unverified(self):
        Account.objects.filter(user=self.user).update(verified=False)
        with self.assertRaises(ValueError): register_team(self.user,self.event.pk,"Team",[("P","123456")])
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
        r,_=register_team(self.user,self.event.pk,"Team",[("P","123456")])
        p=r.payments.get(); p.order_ref="order"; p.save()
        with self.assertRaises(ValueError): settle(p.pk,"wrong","tx",100)
        settle(p.pk,"order","tx",100)
        settle(p.pk,"order","tx",100)
        r.refresh_from_db(); self.assertEqual(r.status,"confirmed")
        self.assertFalse(signature_ok("secret",b"data","bad"))
    @override_settings(RAZORPAY_WEBHOOK_SECRET="test-secret")
    def test_webhook_retry(self):
        r,_=register_team(self.user,self.event.pk,"Team",[("P","123456")])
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
        response=self.client.post("/register/bgmi/solo",{
            "event":self.event.pk,"team":"Team","name0":"Player","uid0":"123456"})
        self.assertEqual(response.status_code,302)
        reg=Registration.objects.get(user=self.user)
        payment=reg.payments.get()
        self.assertEqual(self.client.get("/dashboard").status_code,200)
        self.assertEqual(self.client.post(f"/payment/{payment.pk}/start").status_code,200)
        self.assertEqual(self.client.post(f"/payment/{payment.pk}/verify").status_code,302)
        reg.refresh_from_db()
        self.assertEqual(reg.status,"confirmed")
        self.assertEqual(self.client.get(f"/receipt/{payment.pk}").status_code,200)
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
        for label in ["Enter the","Choose your formation","Reach the podium","Road to the finals"]:
            self.assertContains(response,label)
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
        event=Tournament.objects.create(name="Final",description="Final",starts=now,ends=now+timedelta(hours=1),slots=1,mode="solo",open=True)
        users=[]
        for i in range(8):
            u=User.objects.create_user(username=f"u{i}",email=f"u{i}@example.com")
            Account.objects.create(user=u,verified=True)
            users.append(u.pk)
        def attempt(i):
            try:
                user=User.objects.get(pk=users[i])
                register_team(user,event.pk,"Team",[("Player",str(100000+i))])
                return 1
            except ValueError: return 0
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(attempt,range(8))),1)
        event.refresh_from_db()
        self.assertEqual(event.allocated,1)
