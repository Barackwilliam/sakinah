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


def packages_ready(*members):
    """Fill in enough of these members' profiles (85% or more) for the packages and payment buttons to show."""
    from core.models import Member
    Member.objects.filter(pk__in=[m.pk for m in members]).update(
        photo="members/x.jpg", prayer="Always", bio="A calm and honest person who loves family and faith.",
        pref_age_min=20, pref_age_max=40, education="Degree", interests="Reading", family_type="Nuclear")
    for m in members: m.refresh_from_db()
