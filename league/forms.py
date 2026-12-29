from zoneinfo import ZoneInfo

from django import forms
from django.utils import timezone
from django.forms import DateTimeInput, ModelForm

from .models import Tournament


class TournamentForm(ModelForm):
    class Meta:
        model = Tournament
        fields = [
            "name",
            "description",
            "rules",
            "banner",
            "starts",
            "ends",
            "registration_deadline",
            "prize",
            "slots",
            "game",
            "open",
            "match_info",
            "announcement",
            "public_notice",
            "fixtures",
            "standings",
        ]
        help_texts = {
            "fixtures": "Public. Round | Match or lobby | Result or confirmed IST time. For calendar links use YYYY-MM-DD HH:MM-HH:MM on 29–31 January 2027. One match per line."
        }
        widgets = {
            key: DateTimeInput(
                format="%Y-%m-%dT%H:%M:%S", attrs={"type": "datetime-local", "step": 1}
            )
            for key in ("starts", "ends", "registration_deadline")
        }
        labels = {
            "starts": "Starts (IST)",
            "ends": "Ends (IST)",
            "registration_deadline": "Registration deadline (IST)",
            "announcement": "Player announcement",
            "public_notice": "Public announcement",
        }

    def clean_fixtures(self):
        return self.clean_rows("fixtures")

    def clean_standings(self):
        return self.clean_rows("standings")

    def clean_rows(self, field):
        from django.core.exceptions import ValidationError

        value = self.cleaned_data[field]
        teams = set()
        for i, row in enumerate(Tournament._rows(value), 1):
            if len(row) != 3 or not all(row):
                raise ValidationError(f"Row {i} needs three values separated by |.")
            if field == "fixtures":
                from .timeline import fixture_window

                try:
                    fixture_window(row[2])
                except ValueError:
                    raise ValidationError(
                        f"Row {i} needs a valid start and later end time on 29–31 January 2027 in YYYY-MM-DD HH:MM-HH:MM format."
                    )
            if field == "standings":
                if (
                    not row[0].isascii()
                    or not row[0].isdigit()
                    or len(row[0]) > 6
                    or int(row[0]) < 1
                ):
                    raise ValidationError(f"Enter a positive rank on row {i}.")
                if row[1].casefold() in teams:
                    raise ValidationError(f"Duplicate team on row {i}.")
                teams.add(row[1].casefold())
        return value

    def clean(self):
        data = super().clean()
        if (
            data.get("registration_deadline")
            and data.get("starts")
            and data["registration_deadline"] > data["starts"]
        ):
            self.add_error(
                "registration_deadline", "Registration must close by the tournament start."
            )
        if data.get("starts") and data.get("ends") and data["ends"] <= data["starts"]:
            self.add_error("ends", "End must follow start.")
        if self.instance.pk and data.get("slots", 0) < self.instance.allocated:
            self.add_error("slots", "Below allocated slots.")
        if data.get("open") and not data.get("slots"):
            self.add_error("slots", "Set a squad capacity before opening registration.")
        if self.instance.pk and self.instance.game != data.get("game"):
            self.add_error("game", "The game cannot be changed for an existing event.")
        if data.get("game") == "real-cricket":
            self.instance.mode = "tba"
            if data.get("open"):
                self.add_error(
                    "open", "Confirm the Real Cricket format before opening registration."
                )
        return data


class PlayerEntry(forms.Form):
    full_name = forms.CharField(label="Full name", max_length=120)
    email = forms.EmailField(max_length=254)
    phone = forms.RegexField(
        label="Phone number",
        regex=r"^\+?[0-9]{10,15}\Z",
        max_length=16,
        widget=forms.TextInput(attrs={"type": "tel", "pattern": r"\+?[0-9]{10,15}", "placeholder": "10–15 digits"}),
        error_messages={"invalid": "Enter 10–15 digits, optionally starting with +."},
    )
    name = forms.CharField(label="In-game name", max_length=80)
    uid = forms.RegexField(
        label="UID",
        regex=r"^[0-9]{6,20}\Z",
        max_length=20,
        widget=forms.TextInput(attrs={"inputmode": "numeric", "pattern": "[0-9]{6,20}", "placeholder": "6–20 digits"}),
        error_messages={"invalid": "Enter 6–20 digits."},
    )
    dob = forms.DateField(
        label="Date of birth",
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.today = timezone.localdate(timezone=ZoneInfo("Asia/Kolkata"))
        self.fields["dob"].widget.attrs["max"] = self.today.isoformat()

    def clean_dob(self):
        value = self.cleaned_data["dob"]
        if value > self.today:
            raise forms.ValidationError("Date of birth cannot be in the future.")
        return value

    def clean_email(self):
        return self.cleaned_data["email"].lower()
