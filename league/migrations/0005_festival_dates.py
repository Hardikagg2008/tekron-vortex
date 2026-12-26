from datetime import datetime
from zoneinfo import ZoneInfo

from django.db import migrations


def change_dates(apps, schema_editor, old_day, new_day):
    events = apps.get_model("league", "Tournament").objects.using(schema_editor.connection.alias)
    ist = ZoneInfo("Asia/Kolkata")
    for slug, title in (("bgmi", "BGMI"), ("free-fire", "Free Fire"), ("real-cricket", "Real Cricket")):
        event = events.filter(game=slug, name="TEKRON 3.0 · " + title)
        event.filter(starts=datetime(2027, 1, old_day, tzinfo=ist)).update(
            starts=datetime(2027, 1, new_day, tzinfo=ist)
        )
        if slug == "free-fire":
            old = "Four-player squads. Vortex Club will announce the match format and maps."
            new = "Four-player squads. Online qualifiers, semi-finals and grand finals follow the BGMI schedule."
            if new_day == 30:
                old, new = new, old
            event.filter(description=old).update(description=new)


def forwards(apps, schema_editor):
    change_dates(apps, schema_editor, 30, 29)


def backwards(apps, schema_editor):
    change_dates(apps, schema_editor, 29, 30)


class Migration(migrations.Migration):
    dependencies = [("league", "0004_match_centre")]
    operations = [migrations.RunPython(forwards, backwards)]
