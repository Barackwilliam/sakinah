"""Remove for good the accounts whose 30 days of waiting are over (members/leaving.py).

Runs once a day on the Droplet (systemd timer sakinah-purge.timer, deploy/droplet/timers.sh). Safe to run any time.
"""
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Delete for good the member accounts that asked to be deleted more than 30 days ago."

    def handle(self, *args, **opts):
        from members.leaving import purge
        n = purge()
        self.stdout.write(f"Deleted {n} account(s) whose 30 days were over.")
