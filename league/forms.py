from django.forms import ModelForm
from .models import Tournament
class TournamentForm(ModelForm):
    class Meta:
        model=Tournament
        fields=["name","description","rules","banner","starts","ends","fee","prize","slots","game","open","match_info","announcement"]
    def clean(self):
        data=super().clean()
        if data.get("starts") and data.get("ends") and data["ends"]<=data["starts"]: self.add_error("ends","End must follow start.")
        if self.instance.pk and data.get("slots",0)<self.instance.allocated: self.add_error("slots","Below allocated slots.")
        if data.get("open") and not data.get("slots"):
            self.add_error("slots","Set a squad capacity before opening registration.")
        if self.instance.pk and self.instance.game != data.get("game"):
            self.add_error("game","The game cannot be changed for an existing event.")
        return data
