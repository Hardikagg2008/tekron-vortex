from django import forms
from django.forms import DateTimeInput, ModelForm

from .models import Tournament


class TournamentForm(ModelForm):
    unlimited = forms.BooleanField(required=False, label="Unlimited registrations")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slots"].max_value = 2147483647
        self.fields["unlimited"].initial = bool(self.instance.pk and self.instance.slots is None)
        self.order_fields(
            ["game", "open", "paused", "opens_at", "registration_deadline", "slots", "unlimited"]
        )

    def setting_groups(self):
        sections = {
            "Event details": ("name", "prize", "starts", "ends", "description", "rules", "banner"),
            "Player updates": ("match_info", "announcement"),
            "Public match centre": ("public_notice", "fixtures", "standings"),
        }
        for title, names in sections.items():
            yield title, [self[name] for name in names]

    class Meta:
        model = Tournament
        fields = [
            "name",
            "description",
            "rules",
            "banner",
            "starts",
            "ends",
            "opens_at",
            "paused",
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
            "opens_at": "Leave blank to allow immediate registration.",
            "fixtures": "Public. Round | Match or lobby | Result or confirmed IST time. For calendar links use YYYY-MM-DD HH:MM-HH:MM on 29–31 January 2027. One match per line.",
        }
        widgets = {
            key: DateTimeInput(
                format="%Y-%m-%dT%H:%M:%S", attrs={"type": "datetime-local", "step": 1}
            )
            for key in ("starts", "ends", "opens_at", "registration_deadline")
        }
        labels = {
            "open": "Enable registrations",
            "paused": "Temporarily pause registration",
            "slots": "Maximum entries",
            "opens_at": "Registration opens (IST)",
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
        end = data.get("registration_deadline") or data.get("starts")
        if data.get("opens_at") and end and data["opens_at"] >= end:
            self.add_error("opens_at", "Opening time must be before closing time.")
        if data.get("unlimited"):
            data["slots"] = None
        elif data.get("slots") is None or (data["slots"] == 0 and data.get("open")):
            self.add_error("slots", "Set a positive limit or choose unlimited.")
        elif data["slots"] > 2147483647:
            self.add_error("slots", "Choose a smaller limit or use unlimited registrations.")
        elif data["slots"] < self.instance.allocated:
            self.add_error("slots", "Below allocated slots.")
        if self.instance.pk and self.instance.game != data.get("game"):
            self.add_error("game", "The game cannot be changed for an existing event.")
        if data.get("open") or self.instance.mode != "tba":
            self.instance.mode = "solo" if data.get("game") == "real-cricket" else "squad"
        return data


class PlayerEntry(forms.Form):
    full_name = forms.CharField(label="Full name", max_length=120)
    email = forms.EmailField(max_length=254)
    phone = forms.RegexField(
        label="Phone number",
        regex=r"^\+?[0-9]{10,15}\Z",
        max_length=16,
        widget=forms.TextInput(
            attrs={"type": "tel", "pattern": r"\+?[0-9]{10,15}", "placeholder": "10–15 digits"}
        ),
        error_messages={"invalid": "Enter 10–15 digits, optionally starting with +."},
    )
    name = forms.CharField(label="In-game name", max_length=80)
    uid = forms.RegexField(
        label="UID",
        regex=r"^[0-9]{6,20}\Z",
        max_length=20,
        widget=forms.TextInput(
            attrs={"inputmode": "numeric", "pattern": "[0-9]{6,20}", "placeholder": "6–20 digits"}
        ),
        error_messages={"invalid": "Enter 6–20 digits."},
    )

    def clean_email(self):
        return self.cleaned_data["email"].lower()


class RegistrationLookup(forms.Form):
    game = forms.ChoiceField(choices=[("", "Choose a game"), *Tournament.GAMES])
    email = forms.EmailField(max_length=254)
    phone = forms.RegexField(
        label="Phone number",
        regex=r"^\+?[0-9]{10,15}\Z",
        max_length=16,
        widget=forms.TextInput(attrs={"type": "tel", "pattern": r"\+?[0-9]{10,15}"}),
    )
    uid = forms.RegexField(
        label="Game UID",
        regex=r"^[0-9]{6,20}\Z",
        max_length=20,
        widget=forms.TextInput(attrs={"inputmode": "numeric", "pattern": "[0-9]{6,20}"}),
    )
