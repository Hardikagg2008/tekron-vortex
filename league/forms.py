from django.forms import ModelForm
from .models import Tournament
class TournamentForm(ModelForm):
    class Meta:
        model=Tournament
        fields=["name","description","rules","banner","starts","ends","fee","prize","slots","mode","open","match_info","announcement"]
    def clean(self):
        data=super().clean()
        if data.get("starts") and data.get("ends") and data["ends"]<=data["starts"]: self.add_error("ends","End must follow start.")
        if self.instance.pk and data.get("slots",0)<self.instance.allocated: self.add_error("slots","Below allocated slots.")
        return data
