"""Five new people a day (client's request, 31 Dec 2026).

A member discovers at most per_day() people a day: the same ones all day, picked at random, never someone already shown on
an earlier day (once everyone has been shown, the round starts again). Find a Match, the public matches page, the
dashboard suggestions and the home page show only today's people, and a profile page opens only for them.

People the member is already in touch with stay open as before: anyone they liked or who liked them, their shortlist,
anyone they have messages with, and anyone who viewed their profile. Staff and advertisers are not limited.
The day is the site's day (Africa/Dar_es_Salaam), so new people come at midnight EAT.
"""
import random
from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

DAILY = 5   # the default; settings.DAILY_PEOPLE (env DAILY_PEOPLE) changes it, 0 switches the limit off


def per_day():
    n = getattr(settings, "DAILY_PEOPLE", DAILY)
    return n if isinstance(n, int) and n >= 0 else DAILY


def limited(user):
    """True for a signed-in member (not staff) while the limit is on."""
    return bool(per_day() and user and user.is_authenticated and not user.is_staff and getattr(user, "member", None) is not None)


def pool(user, me):
    """Everyone this member could ever be shown: active, other gender, in search, not hidden from them, no block."""
    from core.models import Member
    from . import data
    qs = (Member.objects.filter(status="active", show_in_search=True).exclude(pk=me.pk).exclude(gender=me.gender)
          .exclude(profile_visibility="hidden").exclude(pk__in=data.blocked_ids(user)))
    qs = qs.exclude(user__blocks__member=me)                      # people who blocked me
    if not me.verified: qs = qs.exclude(profile_visibility="verified")
    if not me.is_premium: qs = qs.exclude(profile_visibility="premium")
    return qs


def _pick(user, me, need, today):
    from core.models import DailyPick
    from . import data
    seen = DailyPick.objects.filter(user=user).values("member_id")
    base = pool(user, me).exclude(pk__in=data.i_liked(user).values("pk"))     # no slot spent on someone already liked
    fresh = base.exclude(pk__in=seen)
    if not fresh.exists() and DailyPick.objects.filter(user=user).exclude(day=today).exists():
        DailyPick.objects.filter(user=user).exclude(day=today).delete()        # everyone was shown once: a new round
        fresh = base.exclude(pk__in=DailyPick.objects.filter(user=user).values("member_id"))
    ids = list(fresh.values_list("pk", "age", "city"))
    lo, hi, loc = me.pref_age_min, me.pref_age_max, (me.pref_location or "").strip().lower()
    random.shuffle(ids)
    # partner preferences first (age range, then preferred region), at random inside each group
    def rank(row):
        _pk, age, city = row
        in_age = (not lo or (age or 0) >= lo) and (not hi or (age or 0) <= hi)
        return (0 if in_age else 1, 0 if loc and (city or "").strip().lower() == loc else 1)
    ids.sort(key=rank)
    return [pk for pk, _a, _c in ids[:need]]


def today_ids(user, me):
    """Today's people for this member, in a steady order, picking them the first time they are asked for today."""
    from core.models import DailyPick
    if me is None: return []
    if hasattr(me, "_daily_ids"): return me._daily_ids
    today = timezone.localdate()
    have = list(DailyPick.objects.filter(user=user, day=today).order_by("pk").values_list("member_id", flat=True))
    n = per_day()
    if len(have) < n:
        for pk in _pick(user, me, n - len(have), today):
            try:
                with transaction.atomic(): DailyPick.objects.create(user=user, member_id=pk, day=today)
            except IntegrityError: continue                    # two tabs at once: the other one saved it
        have = list(DailyPick.objects.filter(user=user, day=today).order_by("pk").values_list("member_id", flat=True))
    have = have[:n]
    alive = set(pool(user, me).filter(pk__in=have).values_list("pk", flat=True))    # someone may have left or blocked since
    me._daily_ids = [pk for pk in have if pk in alive]
    return me._daily_ids


def today(user, me):
    """Today's people as Member rows, in today's order."""
    from core.models import Member
    ids = today_ids(user, me)
    found = Member.objects.in_bulk(ids)
    return [found[pk] for pk in ids if pk in found]


def in_touch_ids(user, me):
    """People already connected with this member, who stay open whatever today's picks are."""
    from core.models import Member, Message, ProfileView
    from . import data
    ids = set(data.i_liked(user).values_list("pk", flat=True)) | set(data.liked_me(me).values_list("pk", flat=True))
    ids |= set(Member.objects.filter(shortlisted_by__user=user).values_list("pk", flat=True))
    ids |= data.blocked_ids(user)                                  # so the chat can say "you blocked them"
    ids |= set(Message.objects.filter(sender=user).values_list("to_id", flat=True))
    ids |= set(Member.objects.filter(Q(user__sent_messages__to=me) | Q(user__profile_views_made__member=me)).values_list("pk", flat=True))
    return ids


def may_see(user, me, other):
    """Whether a limited member may open this profile (or start talking to this person) today."""
    if not limited(user) or me is None or other is None or other.pk == me.pk: return True
    return other.pk in today_ids(user, me) or other.pk in in_touch_ids(user, me)
