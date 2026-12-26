from datetime import datetime
from zoneinfo import ZoneInfo
from django.db import migrations, models


def festival(apps, schema_editor):
    events = apps.get_model("league", "Tournament").objects.using(schema_editor.connection.alias)
    ist = ZoneInfo("Asia/Kolkata")
    for game, name, description, prize in [
        ("bgmi", "BGMI", "Online qualifiers, semi-finals and grand finals. Map pool for qualifiers and semi-finals: Rondo, Miramar and Erangel.", "₹1,00,000"),
        ("free-fire", "Free Fire", "Four-player squads. Match format, maps and prize details will be announced by Vortex Club.", "To be announced"),
    ]:
        events.create(game=game, name="TEKRON 3.0 · "+name, description=description,
                      rules="Four players per squad. Use your own game account. One entry per player per game.",
                      mode="squad", starts=datetime(2027,1,30,tzinfo=ist), ends=datetime(2027,2,1,tzinfo=ist),
                      prize=prize, slots=0, open=False)


class Migration(migrations.Migration):
    dependencies = [("league","0001_initial")]
    operations = [
        # Leave legacy records and their payments intact outside the new game listings.
        migrations.AddField(model_name="tournament",name="game",field=models.CharField(max_length=12,default=""),preserve_default=False),
        migrations.AlterField(model_name="tournament",name="game",field=models.CharField(max_length=12,choices=[("bgmi","BGMI"),("free-fire","Free Fire")],default="bgmi")),
        migrations.AlterField(model_name="tournament",name="mode",field=models.CharField(max_length=8,choices=[("squad","Squad")],default="squad")),
        migrations.RunPython(festival),
    ]
