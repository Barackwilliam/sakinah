"""Helpers shared by the test modules."""


def ready_all(test=None):
    """Tests that message, call or search act as members who have completed their profile (ProfileGateMiddleware).
    Members kept on the test case (self.mine, self.her...) are updated too, so they match the database."""
    from django.db.models import F
    from core.models import Member
    Member.objects.filter(profile_completed_at=None).update(profile_completed_at=F("joined"))
    for v in vars(test).values() if test is not None else ():
        for m in (v if isinstance(v, (list, tuple)) else [v]):
            if isinstance(m, Member) and m.profile_completed_at is None: m.profile_completed_at = m.joined
