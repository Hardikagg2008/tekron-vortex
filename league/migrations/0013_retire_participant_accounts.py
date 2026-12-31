from django.db import migrations
from django.db.models import Q


def require_empty_legacy_data(apps, schema_editor):
    alias = schema_editor.connection.alias
    for name in ("Token", "Account"):
        if apps.get_model("league", name).objects.using(alias).exists():
            raise RuntimeError(f"Review existing {name} records before retiring this table.")
    players = apps.get_model("league", "Player").objects.using(alias)
    if players.filter(
        Q(dob__isnull=False) | Q(invite_key__isnull=False)
        | Q(invite_expires__isnull=False) | ~Q(invite_email="")
    ).exists():
        raise RuntimeError("Review existing DOB or invitation data before removing fields.")


class Migration(migrations.Migration):
    dependencies = [("league", "0012_registration_protection")]
    operations = [
        migrations.RunPython(require_empty_legacy_data, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='token',
            name='user',
        ),
        migrations.RemoveField(
            model_name='player',
            name='dob',
        ),
        migrations.RemoveField(
            model_name='player',
            name='invite_email',
        ),
        migrations.RemoveField(
            model_name='player',
            name='invite_expires',
        ),
        migrations.RemoveField(
            model_name='player',
            name='invite_key',
        ),
        migrations.DeleteModel(
            name='Account',
        ),
        migrations.DeleteModel(
            name='Token',
        ),
    ]
