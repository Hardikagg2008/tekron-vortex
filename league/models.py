import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Tournament(models.Model):
    name = models.CharField(max_length=160)
    description = models.TextField()
    rules = models.TextField(blank=True)
    banner = models.URLField(blank=True)
    starts = models.DateTimeField()
    ends = models.DateTimeField()
    opens_at = models.DateTimeField(null=True, blank=True)
    paused = models.BooleanField(default=False)
    registration_deadline = models.DateTimeField(
        blank=True, null=True, help_text="Optional. Registration closes at kickoff if left blank."
    )
    public_notice = models.TextField(
        blank=True, help_text="Visible to everyone in Match Centre. Never include lobby codes."
    )
    fixtures = models.TextField(
        blank=True, help_text="Public. One per line: Round | Match or lobby | Time (IST) or result"
    )
    standings = models.TextField(
        blank=True,
        help_text="Public. One per line: Rank | Team | Score. Apply official penalties and tie rules before publishing.",
    )

    @property
    def closes_at(self):
        return min(self.starts, self.registration_deadline or self.starts)

    @property
    def registration_status(self):
        now = timezone.now()
        if now >= self.closes_at:
            return "Closed"
        if self.mode == "tba":
            return "Date to be announced"
        if not self.open:
            return "Closed" if self.slots != 0 else "Date to be announced"
        if self.paused:
            return "Temporarily paused"
        if self.opens_at and now < self.opens_at:
            return "Opening soon"
        if self.slots is not None and self.allocated >= self.slots:
            return "Maximum capacity reached"
        return "Open"

    @property
    def accepting_entries(self):
        return self.registration_status == "Open"

    @property
    def capacity_left(self):
        return None if self.slots is None else max(0, self.slots - self.allocated)

    @property
    def slot_label(self):
        left = self.capacity_left
        if left is None:
            return "Unlimited slots"
        return f"{left} slot{'s' if left != 1 else ''} left"

    @property
    def fixture_rows(self):
        return self._rows(self.fixtures)

    @property
    def bracket_rounds(self):
        # Public lobby fixtures can have more than two teams. Preserve the
        # organizer's stage order without inferring seeds or qualification.
        rounds = {}
        for stage, match, result in self.fixture_rows:
            rounds.setdefault(stage, []).append((match, result))
        if not rounds and self.game in ("bgmi", "free-fire"):
            rounds = dict.fromkeys(("Online qualifiers", "Semi-finals", "Grand finals"), ())
        return rounds.items()

    @property
    def schedule_days(self):
        from .timeline import schedule_days

        return schedule_days(self)

    @property
    def standing_rows(self):
        return sorted(self._rows(self.standings), key=lambda row: int(row[0]))

    @staticmethod
    def _rows(text):
        return [
            [part.strip() for part in line.split("|")] for line in text.splitlines() if line.strip()
        ]

    prize = models.CharField(max_length=80)
    slots = models.PositiveIntegerField(null=True, blank=True)
    allocated = models.PositiveIntegerField(default=0)
    GAMES = (("bgmi", "BGMI"), ("free-fire", "Free Fire"), ("real-cricket", "Real Cricket"))
    game = models.CharField(max_length=12, choices=GAMES, default="bgmi")
    mode = models.CharField(
        max_length=8,
        choices=[("squad", "Squad"), ("solo", "Individual"), ("tba", "Format to be announced")],
        default="squad",
    )

    @property
    def individual(self):
        return self.game == "real-cricket"

    @property
    def registration_url(self):
        mode = "solo" if self.individual else "squad"
        return f"/register/{self.game}/{mode}?event={self.pk}"

    open = models.BooleanField(default=False)
    match_info = models.TextField(blank=True)
    announcement = models.TextField(blank=True)

    @property
    def remaining(self):
        return self.capacity_left if self.accepting_entries else 0

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(allocated__lte=models.F("slots")), name="slot_capacity"
            )
        ]


class Account(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    verified = models.BooleanField(default=False)


class Token(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    digest = models.CharField(max_length=64, unique=True)
    purpose = models.CharField(max_length=12)
    expires = models.DateTimeField()


class Registration(models.Model):
    SQUAD_SIZE = 4
    READY_STATUSES = ("confirmed", "approved")
    ADMIN_STATUSES = ("approved", "rejected", "confirmed")

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tournament = models.ForeignKey(Tournament, on_delete=models.PROTECT)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    email = models.EmailField()
    team = models.CharField(max_length=100)
    status = models.CharField(max_length=12, default="pending")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tournament", "user"], name="one_user_per_event"),
            models.UniqueConstraint(fields=["tournament", "email"], name="one_email_per_event"),
        ]

    @property
    def ready(self):
        """A confirmed roster keeps its pass and results after the event ends."""
        return self.status in self.READY_STATUSES


class Player(models.Model):
    registration = models.ForeignKey(Registration, related_name="players", on_delete=models.CASCADE)
    tournament = models.ForeignKey(Tournament, on_delete=models.PROTECT)
    uid = models.CharField(max_length=20)
    name = models.CharField(max_length=80)
    position = models.PositiveSmallIntegerField(null=True, blank=True)
    full_name = models.CharField(max_length=120, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=16, blank=True)
    dob = models.DateField(null=True, blank=True)
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    invite_key = models.UUIDField(null=True, blank=True, unique=True)
    invite_email = models.EmailField(blank=True)
    invite_expires = models.DateTimeField(null=True, blank=True)

    @property
    def invitation_url(self):
        if self.invite_key and self.invite_expires and self.invite_expires > timezone.now():
            return f"{settings.PUBLIC_URL}/invite/{self.invite_key}"
        return ""

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["registration", "position"], name="one_roster_slot"),
            models.UniqueConstraint(fields=["tournament", "uid"], name="one_uid_per_event"),
            models.UniqueConstraint(fields=["tournament", "member"], name="one_member_per_event"),
        ]


class Job(models.Model):
    kind = models.CharField(max_length=20)
    payload = models.JSONField()
    state = models.CharField(max_length=12, default="pending")
    attempts = models.PositiveIntegerField(default=0)
    next_run = models.DateTimeField()
    error = models.TextField(blank=True)


class Audit(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=200)
    created = models.DateTimeField(auto_now_add=True)


class SheetRow(models.Model):
    registration = models.OneToOneField(Registration, on_delete=models.PROTECT)


class SquadProfile(models.Model):
    registration = models.OneToOneField(
        Registration, related_name="profile", on_delete=models.CASCADE
    )
    motto = models.CharField(max_length=60, blank=True)
    # Fixed-size RGBA pixels only. Never store or serve the original upload.
    logo = models.BinaryField(blank=True, default=bytes)
    certificate_released = models.BooleanField(default=False)

class SheetPull(models.Model):
    fetched_at = models.DateTimeField(auto_now=True)
    registrations = models.PositiveIntegerField()
    players = models.PositiveIntegerField()
