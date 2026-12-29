from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    help = "Grant staff access to an existing verified account with explicit permissions."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("permissions", nargs="+", help="e.g. view_tournament change_tournament")

    @transaction.atomic
    def handle(self, *args, **opts):
        from django.contrib.auth.models import Permission

        from league.models import Audit

        user = User.objects.filter(
            username=opts["email"].lower(), account__verified=True, is_active=True
        ).first()
        if not user:
            raise CommandError("Verified active account required")
        perms = Permission.objects.filter(
            content_type__app_label="league", codename__in=opts["permissions"]
        )
        if perms.count() != len(set(opts["permissions"])):
            raise CommandError("Unknown permission")
        user.is_staff = True
        user.save(update_fields=["is_staff"])
        user.user_permissions.set(perms)
        Audit.objects.create(
            actor=user, action="CLI provisioned permissions: " + ",".join(opts["permissions"])
        )
        self.stdout.write("Staff permissions updated.")
