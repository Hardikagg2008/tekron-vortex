import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q

class Tournament(models.Model):
    name = models.CharField(max_length=160)
    description = models.TextField()
    rules = models.TextField(blank=True)
    banner = models.URLField(blank=True)
    starts = models.DateTimeField()
    ends = models.DateTimeField()
    fee = models.PositiveIntegerField(default=0, help_text="INR paise")
    prize = models.CharField(max_length=80)
    slots = models.PositiveIntegerField()
    allocated = models.PositiveIntegerField(default=0)
    GAMES = (("bgmi", "BGMI"), ("free-fire", "Free Fire"))
    game = models.CharField(max_length=12, choices=GAMES, default="bgmi")
    mode = models.CharField(max_length=8, choices=[("squad","Squad")], default="squad")

    @property
    def registration_url(self):
        return f"/register/{self.game}/squad?event={self.pk}"

    open = models.BooleanField(default=False)
    match_info = models.TextField(blank=True)
    announcement = models.TextField(blank=True)
    @property
    def remaining(self):
        return self.slots - self.allocated if self.open else 0

    @property
    def fee_rupees(self):
        from decimal import Decimal
        return Decimal(self.fee) / 100
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(allocated__lte=models.F("slots")), name="slot_capacity")]

class Account(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    verified = models.BooleanField(default=False)

class Token(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    digest = models.CharField(max_length=64, unique=True)
    purpose = models.CharField(max_length=12)
    expires = models.DateTimeField()

class Registration(models.Model):
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    tournament = models.ForeignKey(Tournament,on_delete=models.PROTECT)
    user = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    email = models.EmailField()
    team = models.CharField(max_length=100)
    status = models.CharField(max_length=12,default="pending")
    created = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tournament","user"],name="one_user_per_event"),
            models.UniqueConstraint(fields=["tournament","email"],name="one_email_per_event")]

class Player(models.Model):
    registration = models.ForeignKey(Registration,related_name="players",on_delete=models.CASCADE)
    tournament = models.ForeignKey(Tournament,on_delete=models.PROTECT)
    uid = models.CharField(max_length=20)
    name = models.CharField(max_length=80)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["tournament","uid"],name="one_uid_per_event")]

class Payment(models.Model):
    registration = models.ForeignKey(Registration,related_name="payments",on_delete=models.PROTECT)
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    amount = models.PositiveIntegerField()
    state = models.CharField(max_length=12,default="pending")
    order_ref = models.CharField(max_length=100,blank=True)
    transaction = models.CharField(max_length=100,blank=True)
    created = models.DateTimeField(auto_now_add=True)

class Webhook(models.Model):
    event = models.CharField(max_length=150,unique=True)
    created = models.DateTimeField(auto_now_add=True)

class Job(models.Model):
    kind = models.CharField(max_length=20)
    payload = models.JSONField()
    state = models.CharField(max_length=12,default="pending")
    attempts = models.PositiveIntegerField(default=0)
    next_run = models.DateTimeField()
    error = models.TextField(blank=True)

class Audit(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    action = models.CharField(max_length=200)
    created = models.DateTimeField(auto_now_add=True)

class SheetRow(models.Model):
    registration = models.OneToOneField(Registration,on_delete=models.PROTECT)
