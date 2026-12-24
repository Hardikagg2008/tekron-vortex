from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.utils import timezone
from datetime import timedelta
from league.models import Tournament
class Command(BaseCommand):
    help="Add sample events for local UI development."
    def handle(self,*args,**kwargs):
        if not settings.DEBUG: raise CommandError("Development mode required.")
        now=timezone.now()
        for mode in ("solo","duo","squad"):
            Tournament.objects.get_or_create(name=f"Tekron Vortex {mode.title()} Series",mode=mode,defaults={
                "description":"An open BGMI competitive series. Register your roster to secure a slot.",
                "rules":"One entry per player. Follow organizer instructions.",
                "starts":now+timedelta(days=7),"ends":now+timedelta(days=8),
                "fee":0,"prize":"To be announced","slots":100,"open":True})
        self.stdout.write("Development events ready.")
