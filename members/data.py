"""Shared queries for the member area."""
from django.utils.translation import gettext_lazy as _l
from datetime import timedelta
from django.db.models import Count, Q
from django.utils import timezone
from core.models import Block, Like, Member, Message, Shortlist

def blocked_ids(user):
    return set(Block.objects.filter(user=user).values_list("member_id", flat=True))

def liked_me(member):
    """Users who liked this member, as Member rows (members without a login cannot like)."""
    if member is None: return Member.objects.none()
    return Member.objects.filter(user__likes__member=member).exclude(status="deleting").exclude(gender=member.gender).distinct()

def i_liked(user):
    qs = Member.objects.filter(likes__user=user).exclude(status="deleting")   # accounts waiting to be deleted are hidden
    mine = getattr(user, "member", None)
    if mine is not None: qs = qs.exclude(gender=mine.gender)                 # members see only the other gender
    return qs.distinct()

def mutual(user, member):
    if member is None: return Member.objects.none()
    return i_liked(user).filter(user__likes__member=member).distinct()

def all_matches(user, member):
    ids = set(i_liked(user).values_list("pk", flat=True)) | set(liked_me(member).values_list("pk", flat=True))
    return Member.objects.filter(pk__in=ids)

def counts(user, member):
    """Sidebar and header badges for every member page: three small queries, done once per request."""
    if not hasattr(user, "_member_counts"): user._member_counts = _counts(user, member)
    return user._member_counts

def _counts(user, member):
    unread = Message.objects.filter(to__user=user, read=False).exclude(sender__member__status="deleting").count()
    n_notes = user.notifications.filter(read=False).count()
    if member is None: return {"unread": unread, "new_likes": 0, "n_notes": n_notes, "n_matches": 0}
    since = member.likes_seen_at
    matched, new_likes = set(), 0
    # likes I gave and likes I received, in one query
    likes = Like.objects.filter(Q(user=user) | Q(member=member)).exclude(member__status="deleting").exclude(user__member__status="deleting")
    for liker, liked, liker_member, created in likes.values_list("user_id", "member_id", "user__member", "created"):
        if liker == user.id: matched.add(liked)
        if liked == member.pk and liker != user.id:
            if liker_member: matched.add(liker_member)
            if not since or created > since: new_likes += 1
    return {"unread": unread, "new_likes": new_likes, "n_notes": n_notes, "n_matches": len(matched)}

def photo_count(member):
    """Profile photo plus gallery photos, counted once per request."""
    if not hasattr(member, "_photo_count"): member._photo_count = member.photos.count()
    return member._photo_count

def period_counts(qs, field="created"):
    """{"all", "7", "month", "90"} counts for the period tabs, in one query."""
    now = timezone.now()
    since = {"7": now - timedelta(days=7), "month": now.replace(day=1, hour=0, minute=0, second=0, microsecond=0), "90": now - timedelta(days=90)}
    return qs.aggregate(n_all=Count("pk"), **{f"n_{k}": Count("pk", filter=Q(**{f"{field}__gte": v})) for k, v in since.items()})

# (section, label, test, essential). The essentials are what a member needs before messaging, calling or searching;
# together they make up ESSENTIAL_PCT of the profile meter, so a member with only the essentials reads 90-91% (client's request, Dec 2026;
# languages are filled in by default, which adds one point).
ESSENTIAL_PCT = 90
PACKAGES_PCT = 92   # packages and the payment buttons are shown only from here: the essentials plus education (client's request)
COMPLETION = [
    (_l("Basic Information"), _l("name, age, city and occupation"), lambda m: all([m.name, m.age, m.city, m.occupation]), True),
    (_l("Basic Information"), _l("education"), lambda m: bool(m.education), False),
    (_l("Basic Information"), _l("height"), lambda m: bool(m.height_cm), False),
    (_l("Basic Information"), _l("languages"), lambda m: bool(m.languages), False),
    (_l("Photos"), _l("profile photo"), lambda m: bool(m.photo), True),
    (_l("Photos"), _l("at least 3 more photos"), lambda m: photo_count(m) >= 3, False),
    (_l("About Me"), _l("about me"), lambda m: len(m.bio) >= 40, True),
    (_l("About Me"), _l("interests"), lambda m: bool(m.interests), False),
    (_l("About Me"), _l("religion & values"), lambda m: bool(m.prayer or m.values), True),
    (_l("About Me"), _l("family background"), lambda m: bool(m.father_status or m.family_type), False),
    (_l("Partner Preferences"), _l("preferred age"), lambda m: bool(m.pref_age_min and m.pref_age_max), True),
    (_l("Partner Preferences"), _l("preferred location"), lambda m: bool(m.pref_location), False),
    (_l("Verification"), _l("verified profile"), lambda m: m.verified, False),
]

def completion(member):
    if member is None: return {"pct": 0, "sections": [], "missing": []}
    done = [(sec, label, bool(test(member))) for sec, label, test, _ in COMPLETION]
    need = [bool(test(member)) for _, _, test, req in COMPLETION if req]
    extra = [bool(test(member)) for _, _, test, req in COMPLETION if not req]
    sections = []
    for sec in dict.fromkeys(s for s, *_ in COMPLETION):
        items = [ok for s, _, ok in done if s == sec]
        sections.append({"name": sec, "done": all(items)})
    photos = (1 if member.photo else 0) + photo_count(member)
    for s in sections:
        if s["name"] == "Photos": s["name"] = f"Photos ({min(photos, 6)}/6)"
    pct = ESSENTIAL_PCT * sum(need) / len(need) + (100 - ESSENTIAL_PCT) * sum(extra) / len(extra)
    return {"pct": round(pct), "sections": sections,
            "missing": [label for _, label, ok in done if not ok]}

def packages_open(member):
    """Whether the member may see the packages and pay for one: the profile meter must be at PACKAGES_PCT or more."""
    return member is not None and completion(member)["pct"] >= PACKAGES_PCT

def missing_required(member):
    """The parts of the profile still needed before the member may message, call or search (empty when ready)."""
    if member is None: return [label for _, label, _, required in COMPLETION if required]
    return [label for _, label, test, required in COMPLETION if required and not test(member)]

def check_complete(member):
    """Record the moment the profile first has every required part; True if that happened just now."""
    if member is None or member.profile_completed_at or missing_required(member): return False
    from django.utils import timezone
    member.profile_completed_at = timezone.now()
    type(member).objects.filter(pk=member.pk).update(profile_completed_at=member.profile_completed_at)
    return True

def by_preference(qs, member):
    """Partner preferences first (client's request, 29 Dec 2026): people in the member's preferred place come first.
    Returns (queryset, True) when it added the `pref_place` sort key, (queryset, False) when there is no preferred place."""
    from django.db.models import Case, IntegerField, Value, When
    loc = (getattr(member, "pref_location", "") or "").strip()
    if not loc or loc.lower() in ("anywhere", "popote", "any", "yoyote", "mahali popote"): return qs, False
    return qs.annotate(pref_place=Case(When(city__iexact=loc, then=Value(0)), default=Value(1), output_field=IntegerField())), True

def suggestions(user, member, limit=8):
    qs = Member.objects.exclude(pk=getattr(member, "pk", None)).exclude(pk__in=blocked_ids(user)).exclude(profile_visibility="hidden")
    qs = qs.filter(show_in_search=True, status="active")
    if member:
        qs = qs.filter(gender="M" if member.gender == "F" else "F", religion=member.religion).exclude(pk__in=i_liked(user).values("pk"))
        if member.pref_age_min: qs = qs.filter(age__gte=member.pref_age_min)
        if member.pref_age_max: qs = qs.filter(age__lte=member.pref_age_max)
    qs, pref = by_preference(qs, member)
    return qs.order_by(*(["pref_place"] if pref else []), "-verified", "-compatibility", "-joined")[:limit]

def period_filter(qs, field, key):
    now = timezone.now()
    days = {"7": 7, "week": 7, "30": 30, "month": 30, "90": 90}.get(key)
    if key == "month": return qs.filter(**{f"{field}__gte": now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)})
    return qs.filter(**{f"{field}__gte": now - timedelta(days=days)}) if days else qs
