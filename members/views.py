from django.utils.translation import gettext_lazy as _l
from django.utils.translation import gettext as _, ngettext
import json
from datetime import date, timedelta
from django.contrib import messages
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from core.forms import PasswordChangeForm
from django import forms
from django.contrib.sessions.models import Session
from django.core.paginator import Paginator
from django.db.models import Count, Max, Q
from django.http import Http404, HttpResponse, JsonResponse, QueryDict
from django.utils.datastructures import MultiValueDict
from urllib.parse import urlsplit
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import resolve, reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from core.forms import ConversationForm, LOCATIONS
from core.places import COUNTRY_CODES, country_choices, country_name, filter_place
from core.models import (Block, ConversationState, Event, EventCategory, EventRegistration, EventSave, Like, Member, MemberPhoto,
                         Message, Notification, Payment, Plan, PremiumPerk, ProfileView, SearchLog, Shortlist, SiteSetting, SupportTicket)
from core.views import safe_next
from . import data, daily, leaving
from .forms import (PlanCheckoutForm, AccountForm, MemberProfileForm, PaymentRequestForm, PhotoForm, PreferencesForm, PrivacyForm, ProfileSettingsForm, SettingsPrefsForm,
                    TicketForm, NotifyForm, AppearanceForm, VerificationForm)

AGES = [("18", "18"), ("20", "20"), ("25", "25"), ("30", "30"), ("35", "35"), ("40", "40"), ("45", "45"), ("50", "50"), ("60", "60+")]

def me_or_create(request):
    m = getattr(request.user, "member", None)
    if m is None:
        m = Member.objects.create(user=request.user, name=request.user.get_full_name() or request.user.get_username(), age=18, gender="M",
                                  city=LOCATIONS[0], occupation="")
    return m

def plan_ended(request, me):
    """Tell the member once, on their next visit, that their paid plan has ended (they are back on the free plan)."""
    if not (me.plan_id and me.premium_until and me.plan.price) or me.is_premium or me.plan_end_noticed == me.premium_until: return
    me.plan_end_noticed = me.premium_until; me.save(update_fields=["plan_end_noticed"])
    text = _("Your %(plan)s ended on %(date)s. You are now on the free plan. Renew any time to get its features back.") % {
        "plan": me.plan.name, "date": me.premium_until.strftime("%d/%m/%Y")}
    Notification.objects.create(user=me.user, title=_("Your package has ended"), body=text, link=reverse("m_membership"))
    messages.warning(request, text)

def page(request, template, ctx, nav, **opts):
    me = ctx.get("me") or me_or_create(request)
    plan_ended(request, me)
    if me.is_leaving:                                                # waiting to be deleted: only the page that offers to keep it
        template, ctx, nav = "members/deleting_account.html", {"me": me, "delete_on": leaving.when(me),
                                                               "days_left": max((me.delete_after - timezone.now()).days, 0) if me.delete_after else 0}, "leaving"
    elif me.status != "active" and nav not in ("help", "settings"):   # suspended / rejected accounts only reach support and settings
        template, ctx, nav = "members/blocked_account.html", {"me": me}, "blocked"
    base = {"site": SiteSetting.load(), "me": me, "nav": nav, "header_nav": opts.get("header", "main"), **data.counts(request.user, me),
            "msg_why": message_block_en(me), "call_why": call_block_en(me),       # what the member cards may offer today
            "profile_missing": [] if me.profile_complete else data.missing_required(me)}
    base.update({k: v for k, v in opts.items() if k != "header"})
    return render(request, template, {**base, **ctx})

def decorate(members, request, me):
    """Attach the flags member cards need (liked by me, mutual, photo visible) without extra queries per card."""
    members = list(members)
    liked = set(request.user.likes.values_list("member_id", flat=True))
    liked_me = set(data.liked_me(me).values_list("pk", flat=True))
    for m in members:
        m.i_liked, m.likes_me = m.pk in liked, m.pk in liked_me
        m.is_mutual = m.i_liked and m.likes_me
        rule = m.photo_visibility
        m.can_see_photo = rule == "all" or (rule == "verified" and me.verified) or (rule == "premium" and me.is_premium)
    return members

def visible(qs, request, me):
    qs = qs.filter(status="active").exclude(pk=me.pk).exclude(pk__in=data.blocked_ids(request.user)).exclude(profile_visibility="hidden")
    qs = qs.exclude(gender=me.gender)                              # members see only the other gender (client's request)
    if me.user_id: qs = qs.exclude(user__blocks__member=me)        # people who blocked me
    if not me.verified: qs = qs.exclude(profile_visibility="verified")
    if not me.is_premium: qs = qs.exclude(profile_visibility="premium")
    return qs

# ---------- dashboard ----------
@login_required
def dashboard(request):
    me = me_or_create(request)
    comp = data.completion(me)
    c = data.counts(request.user, me)
    acts = [("heart", _l("People who liked you"), data.liked_me(me).count(), "m_liked"), ("eye", _l("Profile views"), me.profile_views.count(), "m_views"),
            ("chat", _l("New messages"), c["unread"], "m_messages"),
            ("people", _l("Mutual matches"), data.mutual(request.user, me).count(), "m_matches"),
            ("bell", _l("New notifications"), c["n_notes"], "m_notifications")]
    perks = list(PremiumPerk.objects.all()[:6])
    return page(request, "members/dashboard.html", {"me": me, "comp": comp, "acts": acts, "perks": perks,
        "verify_pending": None if me.verified else verify_pending(request.user),
        "suggested": decorate(daily.today(request.user, me) if daily.limited(request.user) else data.suggestions(request.user, me, 8), request, me),
        "events": Event.objects.filter(date__gte=date.today()).order_by("date")[:3]}, "dashboard", header="notify", hide_events_nav=True)

# ---------- find a match ----------
@login_required
def find(request):
    me, g = me_or_create(request), request.GET
    seek = "F" if me.gender == "M" else "M"                       # always the other gender
    qs = visible(Member.objects.filter(show_in_search=True), request, me).filter(gender=seek)
    a_min = int(g.get("age_min") or me.pref_age_min or 20); a_max = int(g.get("age_max") or me.pref_age_max or 40)
    qs = qs.filter(age__gte=a_min, age__lte=a_max if a_max < 60 else 120)
    if g.get("q"):
        q = g["q"].strip()
        qs = qs.filter(Q(name__icontains=q) | Q(city__icontains=q) | Q(occupation__icontains=q) | Q(age=q) if q.isdigit() else
                       Q(name__icontains=q) | Q(city__icontains=q) | Q(occupation__icontains=q) | Q(education__icontains=q))
    qs = filter_place(qs, g)
    for key, field in [("marital", "marital_status"), ("practice", "practice"), ("body", "body_type")]:
        if g.get(key): qs = qs.filter(**{field: g[key]})
    if g.get("education"): qs = qs.filter(education__icontains=g["education"])
    if g.get("profession"): qs = qs.filter(occupation__icontains=g["profession"])
    if g.get("photo") == "1": qs = qs.exclude(photo="")
    if g.get("verified") == "1": qs = qs.filter(verified=True)
    if g.get("online") == "1": qs = qs.filter(show_online=True, last_seen__gte=timezone.now() - timedelta(minutes=5))
    sort = g.get("sort", "newest")
    qs, pref = data.by_preference(qs, me) if not (g.get("city") or g.get("country")) else (qs, False)   # preferred place first
    qs = qs.order_by(*(["pref_place"] if pref else []), {"newest": "-joined", "age": "age", "compat": "-compatibility", "active": "-last_seen"}.get(sort, "-joined"), "pk")
    if "page" not in g and any(g.get(k) for k in ("q", "country", "city", "marital", "education", "profession", "practice", "body", "age_min")):
        parts = ([f"\u201c{g['q']}\u201d"] if g.get("q") else []) + [f"{g.get('age_min')}-{g.get('age_max', '')} yrs"] * bool(g.get("age_min"))
        if g.get("country") in COUNTRY_CODES: parts.append(country_name(g["country"]))
        parts += [str(dict(Member.MARITAL + Member.PRACTICE).get(g[k], g[k])) for k in ("city", "marital", "education", "profession", "practice", "body") if g.get(k)]  # labels are lazy translations
        SearchLog.objects.create(user=request.user, results=qs.count(), summary=", ".join(parts)[:200])
    limit = daily.limited(request.user)
    if limit:   # only today's 5 people (members/daily.py), whatever the filters say
        ids = daily.today_ids(request.user, me)
        found = Member.objects.in_bulk(ids)
        qs = [found[pk] for pk in ids if pk in found]
    pg = Paginator(qs, 20).get_page(g.get("page"))
    params = g.copy(); params.pop("page", None)
    return page(request, "members/find.html", {"daily": limit, "daily_n": daily.per_day(),"me": me, "page": pg, "members": decorate(pg.object_list, request, me), "f": g, "seek": seek,
        "a_min": a_min, "a_max": a_max, "locations": LOCATIONS, "countries": country_choices(), "marital": Member.MARITAL, "practice": Member.PRACTICE,
        "educations": ["Primary", "Secondary", "Certificate", "Diploma", "Bachelor", "Master", "PhD"],
        "professions": sorted(set(Member.objects.exclude(occupation="").values_list("occupation", flat=True)))[:40],
        "bodies": ["Slim", "Average", "Athletic", "Heavy"], "qs": params.urlencode(), "view": g.get("view", "grid"), "sort": sort,
        "pages": pg.paginator.get_elided_page_range(pg.number, on_each_side=2, on_ends=1),
        "n_filters": sum(bool(g.get(k)) for k in ("country", "city", "marital", "education", "profession", "practice", "body")) + (g.get("online") == "1")},
        "find", no_sidebar=True, no_search=True)

# ---------- my matches ----------
MATCH_TABS = [("all", _l("All Matches")), ("mutual", _l("Mutual Matches")), ("liked_you", _l("People Who Liked You")), ("you_liked", _l("You Liked")), ("shortlisted", _l("Shortlisted"))]

@login_required
def matches(request):
    me, g = me_or_create(request), request.GET
    # three id lists answer every tab and its count (instead of a COUNT query per tab)
    mine, theirs = set(data.i_liked(request.user).values_list("pk", flat=True)), set(data.liked_me(me).values_list("pk", flat=True))
    sets = {"all": mine | theirs, "mutual": mine & theirs, "liked_you": theirs, "you_liked": mine,
            "shortlisted": set(Member.objects.filter(shortlisted_by__user=request.user).exclude(status="deleting").values_list("pk", flat=True))}
    n = {k: len(v) for k, v in sets.items()}
    tab = g.get("tab") if g.get("tab") in sets else "all"
    qs = Member.objects.filter(pk__in=sets[tab]).exclude(pk__in=data.blocked_ids(request.user)).exclude(gender=me.gender)
    if g.get("show") == "online": qs = qs.filter(show_online=True, last_seen__gte=timezone.now() - timedelta(minutes=5))
    if g.get("show") == "verified": qs = qs.filter(verified=True)
    qs = filter_place(qs, g)
    if g.get("q"): qs = qs.filter(Q(name__icontains=g["q"]) | Q(city__icontains=g["q"]) | Q(occupation__icontains=g["q"]))
    qs = qs.order_by("joined" if g.get("sort") == "oldest" else "-joined")
    return page(request, "members/matches.html", {"me": me, "members": decorate(qs, request, me), "tabs": [(k, l, n[k]) for k, l in MATCH_TABS],
        "tab": tab, "n": n, "f": g, "locations": LOCATIONS, "countries": country_choices()}, "matches", header="notify")

# ---------- messages ----------
def conversations(user, me):
    """One row per person: last message, unread count and favourite/archived flags."""
    convos = {}
    q = Q(sender=user) | Q(to=me)
    for msg in Message.objects.filter(q).select_related("to", "sender__member").order_by("-created"):
        other = msg.to if msg.sender_id == user.id else getattr(msg.sender, "member", None)
        if other is None or other == me or other.is_leaving: continue      # an account waiting to be deleted is hidden
        if me.same_gender(other): continue                                  # only the other gender
        c = convos.setdefault(other.pk, {"member": other, "last": msg, "unread": 0})
        if msg.to_id == me.pk and not msg.read: c["unread"] += 1
    states = {s.member_id: s for s in ConversationState.objects.filter(user=user)}
    for pk, c in convos.items():
        s = states.get(pk); c["fav"], c["archived"] = (s.favorite, s.archived) if s else (False, False)
    return list(convos.values())

@login_required
def message_block_en(me, other=None):
    """Why this member may not write right now, or "" when they may.

    A plan buys the right to start a conversation and to keep writing in it. Without one you may
    still answer whoever wrote to you, one answer for each message they send.
    """
    if me is None or not me.profile_complete: return _l("Complete your profile before sending messages.")
    if me.same_gender(other): return _l("You can't message this member.")
    has_plan = me.allowance("daily_messages") != 0
    if not has_plan and me.free_messages_left: return ""          # the one-time free messages after the trial
    sent, got = Message.thread_counts(me.user, other) if other is not None else (0, 0)
    if other is not None and (sent or got):                       # the conversation is already going
        if has_plan or sent < got: return ""
        return f"You have answered their message. Wait for {other.first_name} to write again, or upgrade to write whenever you like."
    if not has_plan:
        if me.trial_over:
            return _l("Your 3-day free trial has ended. Choose a package to keep starting conversations - answering someone is always free.")
        return _l("Your plan cannot start a conversation. Upgrade to write first - answering someone is always free.")
    if me.on_trial and me.messages_left == 0:
        return _l("Your free trial lets you start conversations with 5 people, and you have reached them. Choose a package to write to more.")
    if me.messages_left == 0:
        return _l("You have started all of today's conversations. More in 24 hours, or upgrade for a bigger plan.")
    return ""

def call_block_en(me):
    """Why this member may not place a call right now, or "" when they may."""
    if me is None or not me.profile_complete: return _l("Complete your profile before calling.")
    if me.call_allowance == 0:
        if me.trial_over: return _l("Your 3-day free trial has ended. Choose a package to keep calling.")
        return _l("Your plan does not include calls. Upgrade to call other members.")
    if me.on_trial and me.call_seconds_left == 0:
        return _l("You have used today's free hour of calls. It starts again at midnight, or choose a package.")
    if me.free_calls and me.call_seconds_left == 0:
        return _l("You have used your free call minutes. Choose a package to keep calling.")
    if me.call_seconds_left == 0:
        return spent_text(me)
    return ""

def spent_text(me):
    """A paid plan's weekly call minutes are used up: say when they come back."""
    back = me.calls_back_at
    if back is None: return _("You have used all the call minutes on your plan. Renew or upgrade to call again.")
    from django.utils.formats import date_format
    return _("You have used this week's call minutes. They come back on %(when)s, or upgrade for more.") % {
        "when": date_format(timezone.localtime(back), "j M, H:i")}

def messages_page(request, pk=None):
    me, g = me_or_create(request), request.GET
    blocked = data.blocked_ids(request.user)
    if pk and request.method == "GET":       # opening a chat marks it read before the list counts are built
        if Message.objects.filter(sender__member__pk=pk, to=me, read=False).update(read=True):
            from core.live_signals import seen; seen(me, Member.objects.filter(pk=pk).values_list("user_id", flat=True).first())
    allc = [c for c in conversations(request.user, me) if c["member"].pk not in blocked]
    tab = g.get("tab", "all")
    shown = {"all": [c for c in allc if not c["archived"]], "unread": [c for c in allc if c["unread"] and not c["archived"]],
             "favorites": [c for c in allc if c["fav"]], "archived": [c for c in allc if c["archived"]]}.get(tab, allc)
    if g.get("q"):
        q = g["q"].lower(); shown = [c for c in shown if q in c["member"].name.lower() or q in c["last"].preview.lower()]
    other = Member.objects.filter(pk=pk).first() if pk else (shown[0]["member"] if shown else None)
    if pk and (other is None or other.is_leaving or me.same_gender(other)):   # e.g. an old notification about someone who has since deleted their account
        messages.info(request, _("This member is no longer on Sakinah."))
        return redirect("m_messages")
    if pk and not daily.may_see(request.user, me, other): return redirect("member", pk=other.pk)   # shows the daily-limit page
    form = ConversationForm(request.POST or None, request.FILES or None)
    if other and request.method == "POST":
        if other.pk in blocked or (other.user_id and Block.objects.filter(user=other.user, member=me).exists()):
            messages.error(request, _("You can't message this member."))
        elif not other.can_message(me):
            messages.error(request, _("%(name)s only accepts messages from %(lower)s.") % {"name": other.name, "lower": other.get_allow_messages_from_display().lower()})
        elif message_block_en(me, other):
            messages.error(request, message_block_en(me, other))
        elif form.is_valid():
            d = form.cleaned_data
            free = me.needs_free_message(other)
            msg = Message.objects.create(sender=request.user, to=other, body=d["body"], image=d.get("image"), audio=d.get("voice"),
                                         duration=min(d.get("duration") or 0, 120) if d.get("voice") else 0,
                                         opens=Message.starts_conversation(request.user, other))
            if free: me.spend_free_message()
            if other.user_id and other.notify_messages:
                Notification.objects.create(user=other.user, title=f"New {'voice message' if d.get('voice') else 'message'} from {me.name}",
                                            link=reverse("m_messages_with", args=[me.pk]))
            if request.headers.get("x-requested-with") == "fetch":      # voice notes and messages are posted by script
                return JsonResponse({"ok": True, "id": msg.pk, "html": render_to_string(
                    "members/_msg.html", {"msg": msg, "other": other, "me": me, "today": timezone.localdate(),
                                          "yesterday": timezone.localdate() - timedelta(days=1)}, request=request)})
            return redirect("m_messages_with", pk=other.pk)
        if request.headers.get("x-requested-with") == "fetch":
            errs = [str(m) for m in messages.get_messages(request)] + [e for v in form.errors.values() for e in v]
            return JsonResponse({"ok": False, "error": errs[0] if errs else _("The voice note could not be sent.")}, status=400)
    thread = []
    if other:
        thread = Message.objects.filter(Q(sender=request.user, to=other) | (Q(sender=other.user, to=me) if other.user_id else Q(pk__in=[]))).order_by("created")
    state = ConversationState.objects.filter(user=request.user, member=other).first() if other else None
    from .calls import call_permission
    call_ok, call_reason = call_permission(me, other) if other else (False, "")
    return page(request, "members/messages.html", {"me": me, "convos": shown, "other": other, "thread": thread, "form": form, "tab": tab, "f": g,
        "call_ok": call_ok, "call_reason": call_reason,
        "n_all": len([c for c in allc if not c["archived"]]), "n_unread": sum(1 for c in allc if c["unread"]), "state": state,
        "can_send": bool(other) and other.pk not in blocked and other.can_message(me) and not message_block_en(me, other),
        "no_send": message_block_en(me, other) if other else "", "msgs_left": me.messages_left,
        "emoji": "😊 🙂 😄 🤲 🙏 ❤️ 🌸 🌙 ⭐ 👍 👋 🤝 💐 😇 🕌 📿".split(), "blocked_ids": blocked,
        "today": timezone.localdate(), "yesterday": timezone.localdate() - timedelta(days=1)}, "messages")

@login_required
@require_POST
def conversation_action(request, pk):
    other = get_object_or_404(Member, pk=pk)
    s, _created = ConversationState.objects.get_or_create(user=request.user, member=other)
    act = request.POST.get("act")
    if act == "fav": s.favorite = not s.favorite
    elif act == "archive": s.archived = not s.archived
    s.save()
    return redirect(safe_next(request) or reverse("m_messages_with", args=[pk]))

# ---------- my profile ----------
def verify_pending(user):
    """The member's open request for the Verified Member badge, if any."""
    return SupportTicket.objects.filter(user=user, kind="verification", status="open").first()

@login_required
def profile(request):
    me = me_or_create(request)
    n_photos = (1 if me.photo else 0) + data.photo_count(me)
    return page(request, "members/profile.html", {"me": me, "comp": data.completion(me), "photos": me.photos.all()[:5], "tab": "overview",
        "verify_pending": None if me.verified else verify_pending(request.user),
        "n_photos": min(n_photos, 6), "empty_slots": range(max(0, 6 - n_photos)),
        "visibility_choices": [("all", _l("Show my profile to all members")), ("verified", _l("Show only to verified members")),
                               ("premium", _l("Show only to premium members")), ("hidden", _l("Hide my profile"))]}, "profile")

@login_required
def profile_edit(request):
    me = me_or_create(request)
    form = MemberProfileForm(request.POST or None, instance=me)
    if form.is_valid():
        form.save(); messages.success(request, _("Profile saved."))
        held_note(request, form)
        return redirect("m_profile")
    return page(request, "members/profile_edit.html", {"me": me, "form": form, "tab": "edit", "pending_changes": pending_list(me)}, "profile")

def held_note(request, form):
    if getattr(form, "held", None):
        messages.info(request, _("Sent for approval: %(what)s. Others keep seeing the old details until our team approves the change.")
                      % {"what": ", ".join(form.held)})

def pending_list(me):
    from core.profile_changes import label, shown
    rows = list(me.changes.filter(status="pending")) if me.pk else []
    for c in rows:
        c.label = label(c.field)
        c.old_shown, c.new_shown = (shown(c.field, c.old_value), shown(c.field, c.new_value)) if c.field != "photo" else ("", "")
    return rows

@login_required
def photos(request):
    me = me_or_create(request)
    form = PhotoForm(request.POST or None, request.FILES or None, hide_face=me.hide_face)
    if request.method == "POST":
        if (1 if me.photo else 0) + me.photos.count() >= 6:
            messages.error(request, _("You can have up to 6 photos. Remove one first."))
        elif form.is_valid():
            hidden = form.cleaned_data["hide_face"]
            if not me.photo: me.photo = form.cleaned_data["image"]
            else: MemberPhoto.objects.create(member=me, image=form.cleaned_data["image"], order=me.photos.count() + 2)
            me.hide_face = hidden; me.save(update_fields=["photo", "hide_face"])   # the switch stays as the member left it
            messages.success(request, _("Photo added with your face hidden.") if hidden else _("Photo added."))
            return redirect(safe_next(request) or "m_photos")
    return page(request, "members/photos.html", {"me": me, "form": form, "photos": me.photos.all(), "tab": "photos", "pending_changes": pending_list(me),
        "n_photos": (1 if me.photo else 0) + data.photo_count(me)}, "profile")

def hide_face_on(request, field):
    """Replace a stored photo with a copy whose faces are clouded, and delete the original file so it cannot be reached."""
    from django.core.files.base import ContentFile
    from core.faces import hide_faces
    try:
        with field.open("rb") as fh: data = fh.read()
        hidden, _faces = hide_faces(data)
    except Exception:
        hidden = None
    if not hidden:
        messages.error(request, _("We could not find a face in this photo, so it was left as it is.")); return
    old = field.name
    field.save(old.rsplit("/", 1)[-1].rsplit(".", 1)[0] + ".jpg", ContentFile(hidden), save=True)
    if field.name != old: field.storage.delete(old)
    messages.success(request, _("Your face is now hidden on this photo."))

@login_required
@require_POST
def photo_action(request, pk=None):
    me = me_or_create(request)
    act = request.POST.get("act")
    if act == "hide":       # cover the face on a photo that is already uploaded
        field = me.photo if pk is None else get_object_or_404(MemberPhoto, pk=pk, member=me).image
        if field: hide_face_on(request, field)
        return redirect(safe_next(request) or "m_photos")
    from core.profile_changes import hold
    sent = _("Sent for approval: %(what)s. Others keep seeing the old details until our team approves the change.") % {"what": _("Profile photo")}
    if pk is None:          # the main photo: removing it waits for approval, like changing it
        if act == "delete" and me.photo:
            hold(me, "photo", new_photo="", reason=request.POST.get("reason", "")); messages.info(request, sent)
    else:
        p = get_object_or_404(MemberPhoto, pk=pk, member=me)
        if act == "delete": p.delete()
        elif act == "main":
            if me.photo: hold(me, "photo", new_photo=p.image.name, reason=request.POST.get("reason", "")); messages.info(request, sent)
            else: me.photo = p.image; me.save(update_fields=["photo"]); p.delete()
    return redirect(safe_next(request) or "m_photos")

@login_required
def preferences(request):
    me = me_or_create(request)
    form = PreferencesForm(request.POST or None, instance=me)
    if form.is_valid(): form.save(); messages.success(request, _("Partner preferences saved.")); return redirect(safe_next(request) or "m_prefs")
    return page(request, "members/preferences.html", {"me": me, "form": form, "tab": "prefs"}, "profile")

@login_required
def verification(request):
    me = me_or_create(request)
    form = VerificationForm(request.POST or None, request.FILES or None)
    pending = verify_pending(request.user)
    if request.method == "POST" and form.is_valid() and not me.verified and not pending:
        t = form.save(commit=False); t.user, t.kind = request.user, "verification"; t.save()
        messages.success(request, _("Verification request sent. Our team will review it soon."))
        return redirect("m_verify")
    return page(request, "members/verification.html", {"me": me, "form": form, "pending": pending, "tab": "verify"}, "profile")

@login_required
@require_POST
def visibility(request):
    me = me_or_create(request)
    v = request.POST.get("profile_visibility")
    if v in dict(Member.VISIBILITY):
        me.profile_visibility = v; me.save(update_fields=["profile_visibility"]); messages.success(request, _("Profile visibility updated."))
    return redirect(safe_next(request) or "m_profile")

# ---------- profile views ----------
AGE_OPTS = [("18-24", "18 - 24"), ("25-29", "25 - 29"), ("30-34", "30 - 34"), ("35-39", "35 - 39"), ("40-49", "40 - 49"), ("50-99", "50+")]

def age_range(g):
    return next(((int(a.split("-")[0]), int(a.split("-")[1])) for a, _ in AGE_OPTS if a == g.get("age")), None)

@login_required
def views(request):
    me, g = me_or_create(request), request.GET
    base = me.profile_views.exclude(viewer=request.user).exclude(viewer__member__in=data.blocked_ids(request.user))
    tab = g.get("tab", "all")
    qs = data.period_filter(base, "created", {"recent": "7", "month": "month", "90": "90"}.get(tab, ""))
    rows = (qs.values("viewer").annotate(last=Max("created"), n=Count("id")).order_by("-last"))
    viewers = {m.user_id: m for m in Member.objects.filter(user__in=[r["viewer"] for r in rows]).exclude(status="deleting").exclude(gender=me.gender)}
    if g.get("show") == "verified": viewers = {k: v for k, v in viewers.items() if v.verified}
    if g.get("show") == "premium": viewers = {k: v for k, v in viewers.items() if v.is_premium}
    if g.get("city"): viewers = {k: v for k, v in viewers.items() if v.city == g["city"]}
    if age_range(g):
        lo, hi = age_range(g); viewers = {k: v for k, v in viewers.items() if lo <= v.age <= hi}
    items = []
    for r in rows:
        m = viewers.get(r["viewer"])
        if m: m.viewed_at, m.view_count = r["last"], r["n"]; items.append(m)
    now = timezone.now()
    pc = data.period_counts(base)
    counts = dict(base.values_list("viewer").annotate(n=Count("id")).order_by())   # one grouped query instead of two per viewer
    summary = [("eye", _l("Total Profile Views"), pc["n_all"]), ("cal", _l("This Week"), pc["n_7"]), ("cal", _l("This Month"), pc["n_month"]),
               ("cal", _l("Last 3 Months"), pc["n_90"]), ("people", _l("Unique Visitors"), len(counts))]
    top = sorted(Member.objects.filter(user__in=counts.keys()).exclude(status="deleting").exclude(gender=me.gender), key=lambda m: -counts[m.user_id])[:5]
    for m in top: m.view_count = counts[m.user_id]
    return page(request, "members/views.html", {"me": me, "members": decorate(items, request, me), "tab": tab, "f": g, "summary": summary, "top": top,
        "tabs": [("all", _l("All Views"), pc["n_all"], "eye"), ("recent", _l("Recent (7 days)"), pc["n_7"], "cal"),
                 ("month", _l("This Month"), pc["n_month"], "cal"), ("90", _l("Last 3 Months"), pc["n_90"], "cal")],
        "locations": LOCATIONS, "age_opts": AGE_OPTS, "now": now}, "views", header="notify")

# ---------- who liked me ----------
@login_required
def liked(request):
    me, g = me_or_create(request), request.GET
    base = Like.objects.filter(member=me).exclude(user=request.user).exclude(user__member__in=data.blocked_ids(request.user)).select_related("user__member")
    seen = me.likes_seen_at
    new = base.filter(created__gt=seen) if seen else base
    tab = g.get("tab", "all")
    qs = {"new": new, "week": data.period_filter(base, "created", "7"), "month": data.period_filter(base, "created", "month")}.get(tab, base)
    if g.get("show") == "verified": qs = qs.filter(user__member__verified=True)
    if g.get("city"): qs = qs.filter(user__member__city=g["city"])
    if age_range(g):
        lo, hi = age_range(g); qs = qs.filter(user__member__age__gte=lo, user__member__age__lte=hi)
    qs = qs.order_by("created" if g.get("sort") == "oldest" else "-created")
    items = []
    for lk in qs:
        m = getattr(lk.user, "member", None)
        if m: m.liked_at = lk.created; items.append(m)
    pc = data.period_counts(base)
    n = {"all": pc["n_all"], "new": new.count() if seen else pc["n_all"], "week": pc["n_7"], "month": pc["n_month"]}
    resp = page(request, "members/liked.html", {"me": me, "members": decorate(items, request, me), "tab": tab, "n": n, "f": g, "locations": LOCATIONS, "age_opts": AGE_OPTS,
        "locked": not me.is_premium, "perks": [_l("See who liked you"), _l("Get more profile views"), _l("Priority in search results"), _l("Advanced filters")]}, "liked")
    if me.is_premium:
        me.likes_seen_at = timezone.now(); me.save(update_fields=["likes_seen_at"])
    return resp

# ---------- my activities ----------
def activity_feed(user, me, kind="all", limit=40):
    items = []
    if kind in ("all", "views"):
        for v in me.profile_views.exclude(viewer=user).select_related("viewer__member")[:limit]:
            m = getattr(v.viewer, "member", None)
            if m: items.append({"t": v.created, "kind": "view", "icon": "eye", "color": "#2563eb", "m": m, "text": _l("viewed your profile")})
    if kind in ("all", "likes"):
        for lk in Like.objects.filter(member=me).exclude(user=user).select_related("user__member")[:limit]:
            m = getattr(lk.user, "member", None)
            if m: items.append({"t": lk.created, "kind": "like", "icon": "heart", "color": "#d61f45", "m": m, "text": _l("liked your profile")})
    if kind in ("all", "matches"):
        mutual_ids = set(data.mutual(user, me).values_list("pk", flat=True))
        backs = dict(Like.objects.filter(member=me, user__member__in=mutual_ids).values_list("user__member", "created"))
        for lk in Like.objects.filter(user=user, member__in=mutual_ids).select_related("member"):
            back = backs.get(lk.member_id)
            t = max(lk.created, back) if back else lk.created
            items.append({"t": t, "kind": "match", "icon": "people", "color": "#2b4fb8", "m": lk.member, "text": "mutual"})
    if kind in ("all", "messages"):
        for msg in Message.objects.filter(to=me).select_related("sender__member")[:limit]:
            m = getattr(msg.sender, "member", None)
            if m: items.append({"t": msg.created, "kind": "message", "icon": "chat", "color": "#2b6ed9", "m": m, "text": _l("sent you a message"), "quote": msg.body[:40]})
    if kind in ("all", "saved"):
        for s in Shortlist.objects.filter(user=user).select_related("member")[:limit]:
            items.append({"t": s.created, "kind": "saved", "icon": "bookmark", "color": "#1e3a8a", "m": s.member, "text": "saved"})
    if kind in ("all", "search"):
        for s in SearchLog.objects.filter(user=user)[:limit]:
            items.append({"t": s.created, "kind": "search", "icon": "search", "color": "#0f5a39", "m": None, "text": s.summary or _l("All members"), "n": s.results})
    items = [i for i in items if not (i["m"] and i["m"].is_leaving)]   # accounts waiting to be deleted are hidden
    return sorted(items, key=lambda i: i["t"], reverse=True)[:limit]

def nice_ticks(top):
    """Five evenly spaced y-axis labels (top first) for the activity bar chart."""
    step = max(1, -(-top // 4))
    return [step * i for i in range(4, -1, -1)]

@login_required
def activity(request):
    me = me_or_create(request)
    tab = request.GET.get("tab", "all")
    now = timezone.now(); week, month = now - timedelta(days=7), now - timedelta(days=30); prev = week - timedelta(days=7)
    def stats(qs, **extra):
        """Total, this week, last week and last 30 days in a single query."""
        return qs.aggregate(total=Count("pk"), wk=Count("pk", filter=Q(created__gte=week)), prev=Count("pk", filter=Q(created__gte=prev, created__lt=week)),
                            month=Count("pk", filter=Q(created__gte=month)), **extra)
    def wk(st): return round((st["wk"] - st["prev"]) * 100 / st["prev"]) if st["prev"] else (100 if st["wk"] else 0)
    views_qs, likes_qs = me.profile_views.exclude(viewer=request.user), Like.objects.filter(member=me).exclude(user=request.user)
    msgs_qs, saved_qs = Message.objects.filter(to=me), Shortlist.objects.filter(user=request.user)
    v, lk, sv = stats(views_qs), stats(likes_qs), stats(saved_qs)
    ms = stats(msgs_qs, unread=Count("pk", filter=Q(read=False)))
    n_mutual = data.mutual(request.user, me).count()
    cards = [("eye", _l("Profile Views"), v["total"], wk(v), "pink", "#a0123c"), ("heart", _l("People Who Liked Me"), lk["total"], wk(lk), "grn", "#0f7a45"),
             ("people", _l("Mutual Matches"), n_mutual, None, "blu", "#2b4fb8"), ("chat", _l("New Messages"), ms["unread"], wk(ms), "yel", "#b8741a"),
             ("bookmark", _l("Saved Profiles"), sv["total"], wk(sv), "pur", "#7c3aed")]
    bars = [(_l("Profile Views"), v["month"], "#a0123c"), (_l("Likes"), lk["month"], "#f472b6"),
            (_l("Matches"), n_mutual, "#16a34a"), (_l("Messages"), ms["month"], "#3b82f6"), (_l("Saved"), sv["month"], "#8b5cf6")]
    top_n = nice_ticks(max([b[1] for b in bars] + [1]))[0]
    bars = [{"label": l, "n": n, "h": round(n * 100 / top_n), "c": c} for l, n, c in bars]
    scores = {}
    for v in views_qs.values("viewer__member").annotate(n=Count("id")): scores.setdefault(v["viewer__member"], {"views": 0, "likes": 0, "msgs": 0})["views"] = v["n"]
    for v in likes_qs.values("user__member").annotate(n=Count("id")): scores.setdefault(v["user__member"], {"views": 0, "likes": 0, "msgs": 0})["likes"] = v["n"]
    for v in msgs_qs.values("sender__member").annotate(n=Count("id")): scores.setdefault(v["sender__member"], {"views": 0, "likes": 0, "msgs": 0})["msgs"] = v["n"]
    scores.pop(None, None)
    top = sorted(scores.items(), key=lambda kv: -(kv[1]["views"] + 2 * kv[1]["likes"] + 3 * kv[1]["msgs"]))[:5]
    tops = []
    found = Member.objects.in_bulk([pk for pk, _ in top])
    for pk, s in top:
        m = found.get(pk)
        if not m or m.is_leaving or me.same_gender(m): continue
        best = max(("views", "eye", "view"), ("likes", "heart", "like"), ("msgs", "chat", "message"), key=lambda k: s[k[0]])
        m.top_icon, m.top_text = best[1], f"{s[best[0]]} {best[2]}{'s' if s[best[0]] != 1 else ''}"
        tops.append(m)
    tabs = [("all", _l("All Activities")), ("views", _l("Profile Views")), ("likes", _l("Likes")), ("matches", _l("Matches")), ("messages", _l("Messages")), ("saved", _l("Saved Profiles")), ("search", _l("Search Activity"))]
    feed = Paginator(activity_feed(request.user, me, tab, limit=80), 8).get_page(request.GET.get("page"))
    return page(request, "members/activity.html", {"me": me, "cards": cards, "feed": feed, "tab": tab, "tabs": tabs,
        "bars": bars, "ticks": nice_ticks(top_n), "tops": tops}, "activity")

# ---------- events ----------
@login_required
def events(request):
    me, g = me_or_create(request), request.GET
    today = date.today()
    tab = g.get("tab", "all")
    qs = Event.objects.select_related("category").annotate(reg_count=Count("registrations"))
    mine_ids = set(EventRegistration.objects.filter(user=request.user).values_list("event_id", flat=True))
    qs = {"upcoming": qs.filter(date__gte=today), "mine": qs.filter(pk__in=mine_ids), "past": qs.filter(date__lt=today)}.get(tab, qs.filter(date__gte=today) if tab == "all" else qs)
    if g.get("q"): qs = qs.filter(Q(title__icontains=g["q"]) | Q(city__icontains=g["q"]) | Q(description__icontains=g["q"]) | Q(tags__icontains=g["q"]))
    if g.get("cat"): qs = qs.filter(category__slug=g["cat"])
    if g.get("city"): qs = qs.filter(city=g["city"])
    if g.get("type"): qs = qs.filter(tags__icontains=g["type"])
    qs = qs.order_by("-date" if tab == "past" else "date", "pk")
    import calendar as cal
    try: y, mth = map(int, g.get("month", "").split("-"))
    except ValueError:
        nxt = Event.objects.filter(date__gte=today).order_by("date").first(); y, mth = (nxt.date.year, nxt.date.month) if nxt else (today.year, today.month)
    days = {e.date.day: ("mine" if e.pk in mine_ids else "ev") for e in Event.objects.filter(date__year=y, date__month=mth)}
    prev_m = date(y - (mth == 1), 12 if mth == 1 else mth - 1, 1); next_m = date(y + (mth == 12), 1 if mth == 12 else mth + 1, 1)
    cities_tags = list(Event.objects.values_list("city", "tags"))
    types = sorted({t.strip() for _, tags in cities_tags for t in tags.split(",") if t.strip()})
    return page(request, "members/events.html", {"me": me, "events": qs, "tab": tab, "f": g, "mine": mine_ids,
        "saved": set(EventSave.objects.filter(user=request.user).values_list("event_id", flat=True)),
        "categories": EventCategory.objects.annotate(n=Count("events")).filter(n__gt=0).order_by("order", "pk"),
        "locations": sorted({c for c, _ in cities_tags}), "types": types,
        "cal": cal.Calendar(firstweekday=6).monthdayscalendar(y, mth), "cal_title": date(y, mth, 1), "cal_days": days,
        "today": today.day if (today.year, today.month) == (y, mth) else 0, "prev_month": prev_m.strftime("%Y-%m"), "next_month": next_m.strftime("%Y-%m"),
        "my_regs": EventRegistration.objects.filter(user=request.user).select_related("event").order_by("-event__date")[:3], "today_date": today},
        "events", search_hint=_l("Search events, topics, locations..."))

@login_required
def event_detail(request, pk):
    me = me_or_create(request)
    e = get_object_or_404(Event.objects.annotate(reg_count=Count("registrations")), pk=pk)
    return page(request, "members/event_detail.html", {"me": me, "e": e, "registered": EventRegistration.objects.filter(user=request.user, event=e).exists(),
        "saved": EventSave.objects.filter(user=request.user, event=e).exists(), "past": e.date < date.today()}, "events")

@login_required
@require_POST
def event_save(request, pk):
    e = get_object_or_404(Event, pk=pk)
    s, created = EventSave.objects.get_or_create(user=request.user, event=e)
    if not created: s.delete()
    return redirect(safe_next(request) or "m_events")

# ---------- membership ----------
PLAN_STYLE = ["basic", "silver", "gold", "platinum", "tanzanite"]
PLAN_NAME_STYLE = {"bronze": "bronze"}   # renamed plans keep a colour of their own

@login_required
def membership(request):
    me, tab = me_or_create(request), request.GET.get("tab", "plans")
    if not data.packages_open(me):   # no packages and no payment buttons until the profile is at PACKAGES_PCT (92%)
        comp = data.completion(me)
        return page(request, "members/membership_locked.html", {"me": me, "comp": comp, "need": data.PACKAGES_PCT,
            "gap": max(data.PACKAGES_PCT - comp["pct"], 0), "welcome": "welcome" in request.GET}, "membership",
            search_hint=_l("Search members, events, topics..."))
    plans = list(Plan.objects.all())
    for i, p in enumerate(plans):   # style by name when it is one of the mockup tiers, otherwise by rank
        n = p.name.lower()
        p.style = "ps-" + (PLAN_NAME_STYLE.get(n) or (n if n in PLAN_STYLE else PLAN_STYLE[min(i, 4)]))
        p.icon_n = 1 if n in PLAN_NAME_STYLE else PLAN_STYLE.index(p.style[3:]) + 1
    from core import pesapal
    online = pesapal.configured()
    for p in Payment.objects.filter(user=request.user, status="pending", gateway="pesapal").exclude(tracking_id="")[:3]:
        try: pesapal.refresh(p, request)      # catch up if Pesapal's notice was missed
        except pesapal.PesapalError: pass
    me.refresh_from_db()
    Form = PlanCheckoutForm if online else PaymentRequestForm
    form = Form(request.POST or None, plans=plans, initial={"plan": request.GET.get("pay"), "phone": me.phone})
    # "Upgrade Now" opens the pay page for that one plan (?pay=<id>): the plan is fixed there and the other packages are hidden
    want = request.POST.get("plan") if request.method == "POST" else request.GET.get("pay")
    chosen = next((p for p in plans if p.price and str(p.pk) == str(want)), None)
    if chosen: form.fields["plan"].widget = forms.HiddenInput()
    free = next((p for p in plans if not p.price), plans[0] if plans else None)
    current = next((p for p in plans if me.is_premium and p.pk == me.plan_id), free)
    if request.method == "POST" and online and form.is_valid():
        d = form.cleaned_data
        pay = Payment.objects.create(user=request.user, payer_name=me.name, payer_phone=me.phone, kind="premium", plan=d["plan"], months=d["months"],
                                     amount=d["plan"].price * d["months"], gateway="pesapal", status="pending",
                                     description=f"{d['plan'].name} plan, {d['months']} month(s)")
        try:
            pesapal.checkout(pay, request, email=request.user.email, phone=me.phone, name=me.name)
            return redirect(pesapal.pay_page(pay))
        except pesapal.PesapalError as e:
            pay.status = "failed"; pay.save(update_fields=["status"])
            import logging; logging.getLogger(__name__).error("Pesapal checkout failed for %s: %s", pay.invoice_no, e)
            messages.error(request, _("We could not open the payment page right now. Please try again in a moment."))
            return redirect(reverse("m_membership") + f"?pay={d['plan'].pk}")
    if request.method == "POST" and not online and form.is_valid():
        d = form.cleaned_data
        Payment.objects.create(user=request.user, payer_name=me.name, payer_phone=d["phone"], kind="premium", plan=d["plan"], months=d["months"],
            amount=d["plan"].price * d["months"], gateway=d["gateway"], reference=d["reference"], status="pending",
            description=f"{d['plan'].name} plan, {d['months']} month(s) (member request)")
        messages.success(request, _("Asante! We received your payment details. Your plan will be activated once our team confirms the payment."))
        return redirect(reverse("m_membership") + "?tab=history")
    faq = [(_l("How do I pay?"), SiteSetting.load().payment_instructions),
           (_l("When is my plan activated?"), _l("As soon as our team confirms your payment, usually within a few hours. You will get a notification.")),
           (_l("Does my plan renew automatically?"), _l("No. Plans do not renew automatically, so you are never charged without asking. Renew any time from this page.")),
           (_l("Can I change my plan?"), _l("Yes. Pay for the new plan and it starts after confirmation. Remaining time on a paid plan is kept."))]
    benefits = [("search", _l("Advanced Search"), _l("Find matches with detailed preferences"), "pink"), ("eye", _l("See Who Liked You"), _l("Know who is interested in you"), "grn"),
                ("chat", _l("Unlimited Messages"), _l("Chat without limits"), "blu"), ("star", _l("Featured Profile"), _l("Get more visibility"), "yel"),
                ("heart", _l("Priority in Search"), _l("Appear at the top"), "pur"), ("people", _l("Access to Premium Events"), _l("Join exclusive events"), "pink"),
                ("shield", _l("Verified Badge"), _l("Build trust and credibility"), "grn"), ("headset", _l("Dedicated Support"), _l("Get priority assistance"), "blu")]
    feats, included, prev = [], [], set()
    for p in plans:   # "All Gold features" means the plan includes everything the previous plan has
        own = {t for ok, t in p.feature_list if ok and not t.lower().startswith("all ")}
        inherits = any(ok and t.lower().startswith("all ") for ok, t in p.feature_list)
        prev = own | (prev if inherits else set()); included.append(prev)
        feats += [t for ok, t in p.feature_list if ok and t in own and t not in feats]
    compare = [(t, [t in inc for inc in included]) for t in feats]
    return page(request, "members/membership.html", {"me": me, "plans": plans, "tab": tab, "form": form, "faq": faq, "benefits": benefits,
        "history": Payment.objects.filter(user=request.user).select_related("plan"), "compare": compare, "show_pay": request.method == "POST" or "pay" in request.GET,
        "current": current, "chosen": chosen, "prices": {str(p.pk): p.price for p in plans}, "online": online, "pending": Payment.objects.filter(user=request.user, status="pending").select_related("plan").first()}, "membership", search_hint=_l("Search members, events, topics..."))

@login_required
def receipt(request, pk):
    return render(request, "dashboard/receipt.html", {"p": get_object_or_404(Payment.objects.select_related("plan"), pk=pk, user=request.user), "site": SiteSetting.load()})

# ---------- safety & privacy ----------
@login_required
def safety(request):
    me, tab = me_or_create(request), request.GET.get("tab", "overview")
    form = PrivacyForm(request.POST or None, instance=me)
    if request.method == "POST" and form.is_valid():
        form.save(); messages.success(request, _("Privacy settings saved."))
        return redirect(reverse("m_safety") + (f"?tab={tab}" if tab != "overview" else ""))
    report = TicketForm(initial={"subject": request.GET.get("subject", "")})
    return page(request, "members/safety.html", {"me": me, "form": form, "tab": tab, "report": report,
        "blocked": Block.objects.filter(user=request.user).exclude(member__status="deleting").select_related("member")}, "safety")

@login_required
@require_POST
def block(request, pk):
    m = get_object_or_404(Member, pk=pk)
    me = me_or_create(request)
    if m == me: return redirect("m_safety")
    b, created = Block.objects.get_or_create(user=request.user, member=m)
    if not created: b.delete()
    messages.success(request, (_("%(name)s blocked. They can no longer see or message you.") if created else _("%(name)s unblocked.")) % {"name": m.name})
    return redirect(safe_next(request) or reverse("m_safety") + "?tab=blocked")

# ---------- settings ----------
SETTINGS_FORMS = {"account": AccountForm, "profile": ProfileSettingsForm, "notify": NotifyForm, "prefs": SettingsPrefsForm, "look": AppearanceForm}

@login_required
def settings_page(request):
    me = me_or_create(request)
    section = request.POST.get("section")
    forms = {k: F(request.POST if section == k else None, request.FILES if section == k else None, instance=me, prefix=k) for k, F in SETTINGS_FORMS.items()}
    if section in forms and forms[section].is_valid():
        old_email = request.user.email
        forms[section].save()
        held_note(request, forms[section])
        request.user.refresh_from_db()
        if section == "account" and request.user.email.lower() != (old_email or "").lower():
            from core.verify import start
            if start(request, request.user, request.user.email):   # a new address is confirmed before it counts
                messages.info(request, _("We sent a code to your new email address. Enter it to confirm the change."))
                return redirect(reverse("verify_email") + "?next=" + reverse("m_settings"))
        if section == "look" and me.ui_language:   # the new language takes over at once, starting with this confirmation
            from django.utils import translation
            from core.lang import remember
            translation.activate(me.ui_language)
            messages.success(request, _("Settings saved."))
            return remember(redirect(reverse("m_settings") + f"#{section}"), me.ui_language)
        messages.success(request, _("Settings saved."))
        return redirect(reverse("m_settings") + f"#{section}")
    others = 0
    for s in Session.objects.filter(expire_date__gte=timezone.now()):
        if s.get_decoded().get("_auth_user_id") == str(request.user.pk) and s.session_key != request.session.session_key: others += 1
    return page(request, "members/settings.html", {"me": me, "forms": forms, "tab": request.GET.get("tab", "account"), "other_sessions": others,
                                                   "pending_changes": pending_list(me)}, "settings")

@login_required
def password(request):
    me = me_or_create(request)
    form = PasswordChangeForm(request.user, request.POST or None)
    if form.is_valid():
        update_session_auth_hash(request, form.save()); messages.success(request, _("Password changed."))
        return redirect("m_settings")
    return page(request, "members/password.html", {"me": me, "form": form}, "settings")

@login_required
@require_POST
def end_sessions(request):
    n = 0
    for s in Session.objects.filter(expire_date__gte=timezone.now()):
        if s.get_decoded().get("_auth_user_id") == str(request.user.pk) and s.session_key != request.session.session_key: s.delete(); n += 1
    messages.success(request, ngettext("Logged out of %(n)d other session.", "Logged out of %(n)d other sessions.", n) % {"n": n})
    return redirect("m_settings")

@login_required
def export(request):
    me = me_or_create(request)
    skip = {"user", "plan", "photo", "last_seen", "likes_seen_at"}
    profile = {f.name: str(getattr(me, f.name)) for f in Member._meta.fields if f.name not in skip}
    payload = {"account": {"username": request.user.get_username(), "email": request.user.email, "joined": str(request.user.date_joined)},
               "profile": profile, "likes_given": [m.name for m in data.i_liked(request.user)],
               "messages_sent": [{"to": m.to.name, "at": str(m.created), "text": m.body} for m in Message.objects.filter(sender=request.user).select_related("to")],
               "event_registrations": [r.event.title for r in EventRegistration.objects.filter(user=request.user).select_related("event")],
               "payments": [{"invoice": p.invoice_no, "amount": p.amount, "status": p.status} for p in Payment.objects.filter(user=request.user)]}
    resp = HttpResponse(json.dumps(payload, indent=2, ensure_ascii=False), content_type="application/json")
    resp["Content-Disposition"] = 'attachment; filename="sakinah-my-data.json"'
    return resp

@login_required
@require_POST
def deactivate(request):
    me = me_or_create(request)
    if me.profile_visibility == "hidden":
        me.profile_visibility, me.show_in_search = "all", True; messages.success(request, _("Welcome back! Your profile is visible again."))
    else:
        me.profile_visibility, me.show_in_search = "hidden", False; messages.success(request, _("Your account is deactivated. Your profile is hidden until you reactivate it."))
    me.save(update_fields=["profile_visibility", "show_in_search"])
    return redirect("m_settings")

@login_required
@require_POST
def delete_account(request):
    if not request.user.check_password(request.POST.get("password", "")):
        messages.error(request, _("Password is incorrect. Your account was not deleted.")); return redirect(reverse("m_settings") + "#actions")
    if request.user.is_staff:
        messages.error(request, _("Staff accounts can't be deleted here.")); return redirect("m_settings")
    me = me_or_create(request)
    me.schedule_deletion()                      # hidden from everyone now, removed for good after 30 days (members/leaving.py)
    leaving.tell(me)
    user = request.user; logout(request); leaving.end_sessions(user)
    messages.success(request, _("Your account will be deleted for good on %(date)s. Until then it is hidden from all members. "
                                "Changed your mind? Sign in before that day and choose Keep my account.") % {"date": leaving.when(me)})
    return redirect("home")

@login_required
def leaving_page(request):
    """Where an account waiting for deletion lands after signing in: the day it goes, and a way to keep it."""
    me = me_or_create(request)
    if not me.is_leaving: return redirect("m_dashboard")
    return page(request, "members/deleting_account.html", {"me": me}, "leaving")   # page() fills in the day

@login_required
@require_POST
def keep_account(request):
    me = me_or_create(request)
    if me.is_leaving:
        me.cancel_deletion()
        messages.success(request, _("Welcome back! Your account will not be deleted."))
    return redirect("m_dashboard")

# ---------- help & support ----------
FAQ = [("user", "#b4233f", _l("Getting Started"), _l("Learn how to create an account, complete your profile and start searching."), [
          (_l("How do I start?"), _l("Join free, complete your profile with a clear photo, set your partner preferences, then use Find a Match.")),
          (_l("Is Sakinah free?"), _l("Yes. Creating a profile, searching and sending likes are free. Premium plans add more features."))]),
       ("idcard", "#16a34a", _l("Profile & Verification"), _l("How to verify your profile, upload photos and keep your account safe."), [
          (_l("How do I get verified?"), _l("Go to My Profile > Verification and send a request with a photo of your ID. Our team reviews it.")),
          (_l("How many photos can I add?"), _l("Up to 6 photos. Use clear, recent and modest photos."))]),
       ("heart", "#d61f45", _l("Finding a Match"), _l("Tips on using search filters, likes, messages and matches."), [
          (_l("What is a mutual match?"), _l("When you like someone and they like you back, it becomes a mutual match.")),
          (_l("Why can't I message someone?"), _l("Some members only accept messages from verified or matched members. Check their profile."))]),
       ("star", "#c8902f", _l("Membership & Payments"), _l("Information about membership plans, payments and benefits."), [
          (_l("How do I upgrade?"), _l("Open Membership, choose a plan, pay by mobile money and enter the transaction reference.")),
          (_l("Do plans renew automatically?"), _l("No. You choose when to renew."))]),
       ("shield", "#16a34a", _l("Safety & Privacy"), _l("How we protect your information and keep the community safe."), [
          (_l("Who can see my profile?"), _l("You decide in Safety & Privacy: everyone, verified members, premium members, or hidden.")),
          (_l("How do I block someone?"), _l("Open their profile or conversation and choose Block. Manage blocked users in Safety & Privacy."))]),
       ("wrench", "#2563eb", _l("Technical Support"), _l("Help with login, password, errors and other technical issues."), [
          (_l("I forgot my password"), _l("Use 'Forgot password?' on the login page to get a reset link by email.")),
          (_l("The site is not working"), _l("Refresh the page or try another browser. If it continues, submit a ticket below."))]),
       ("people", "#d61f45", _l("Community Guidelines"), _l("Our rules for a respectful community that keeps faith and religious values."), [
          (_l("What is not allowed?"), _l("Fake profiles, inappropriate photos, harassment, asking for money and sharing contact details too early.")),
          (_l("What happens when I report someone?"), _l("Our team reviews every report privately and may warn or remove the member."))])]

@login_required
def help_page(request):
    me = me_or_create(request)
    kind = request.POST.get("kind") or request.GET.get("kind") or "contact"
    if kind not in dict(SupportTicket.KINDS) or kind == "verification": kind = "contact"
    form = TicketForm(request.POST or None, request.FILES or None, initial={"subject": request.GET.get("subject", "")})
    if request.method == "POST" and kind in dict(SupportTicket.KINDS) and form.is_valid():
        t = form.save(commit=False); t.user, t.kind = request.user, kind; t.save()
        messages.success(request, _("Asante! Our support team received your message and will reply by email or notification."))
        return redirect("m_help")
    kinds = [(k, v) for k, v in SupportTicket.KINDS if k != "verification"]
    return page(request, "members/help.html", {"me": me, "faq": FAQ, "form": form, "kind": kind, "kinds": kinds,
        "show_form": request.method == "POST" or "kind" in request.GET,
        "tickets": SupportTicket.objects.filter(user=request.user)[:5]}, "help", search_hint=_l("Search members, topics, or help articles..."))

# ---------- notifications ----------
@login_required
def notifications(request):
    me = me_or_create(request)
    notes = list(request.user.notifications.all()[:60])
    request.user.notifications.filter(read=False).update(read=True)
    return page(request, "members/notifications.html", {"me": me, "notes": notes}, "notifications", header="notify")


@login_required
def messages_feed(request, pk):
    """New messages in an open chat since ?after=, as bubbles for the member messages page (live.js asks the moment one arrives)."""
    me, other = me_or_create(request), get_object_or_404(Member, pk=pk)
    after = int(request.GET.get("after") or 0) if (request.GET.get("after") or "0").isdigit() else 0
    mine = Q(sender=request.user, to=other) | (Q(sender=other.user, to=me) if other.user_id else Q(pk__in=[]))
    msgs = list(Message.objects.filter(mine, pk__gt=after).order_by("pk")[:50])
    if other.user_id and Message.objects.filter(sender=other.user, to=me, read=False).update(read=True):
        from core.live_signals import seen; seen(me, other.user_id)
    today = timezone.localdate()
    html = "".join(render_to_string("members/_msg.html", {"msg": m, "other": other, "me": me, "user": request.user, "today": today,
                                                          "yesterday": today - timedelta(days=1)}, request=request) for m in msgs)
    seen_all = not Message.objects.filter(sender=request.user, to=other, read=False).exists()
    return JsonResponse({"html": html, "last": msgs[-1].pk if msgs else after, "seen": seen_all, "online": other.is_online})

# ---------- guided profile set-up ----------
@login_required
def setup(request, key=None):
    """The wizard page. The page's own script sends Next, Skip, Back and the photo uploads with fetch (header X-Wizard):
    then a move to another step is answered in the same request with that step's page (X-Wz-Url says where it is), so
    each tap costs one round trip and no full page load. Any other move (the end page) is answered with X-Wz-Go."""
    resp = _setup(request, key)
    if request.headers.get("X-Wizard") != "1": return resp
    if resp.status_code in (301, 302):
        to = resp["Location"]
        try: match = resolve(urlsplit(to).path)
        except Http404: match = None
        if not match or match.url_name != "m_setup_step":
            out = HttpResponse(status=200); out["X-Wz-Go"] = to; return out
        request.method = "GET"; request.POST = QueryDict(); request._files = MultiValueDict()
        resp = _setup(request, match.kwargs["key"])
        resp["X-Wz-Url"] = to
    else:
        resp["X-Wz-Url"] = request.path
    return resp

def _setup(request, key=None):
    """One step at a time (members/setup.py). The four required steps (90%) come first, in order, and cannot be skipped;
    the optional ones open after them and have a Skip button. Opening it without a step goes to the one to do now."""
    from . import setup as S
    me = me_or_create(request)
    skipped = request.session.get("setup_skipped", [])
    now = S.current(me, skipped)
    if key is None and now is None: now = S.current(me)   # "Complete my profile" later: back to what was skipped
    if key is None or S.step(key) is None or not S.reachable(key, me):
        return redirect("m_setup_step", now) if now else redirect("m_setup_done")
    s = S.step(key)
    title, tip, icon, fields = s[1], s[2], s[3], s[4]
    before = data.completion(me)["pct"]
    form, photo_form = S.step_form(key, me, request.POST or None), None
    if not fields:
        photo_form = PhotoForm(request.POST or None, request.FILES or None, hide_face=me.hide_face)
    if request.method == "POST" and request.POST.get("go") == "skip":
        if S.optional(key):
            request.session["setup_skipped"] = sorted(set(skipped) | {key})
            nk = S.after(key, me, request.session["setup_skipped"])
            return redirect("m_setup_step", nk) if nk else redirect("m_setup_done")
        messages.error(request, _("This step is needed to use Sakinah, so it cannot be skipped."))
    elif request.method == "POST":
        if photo_form is not None and request.FILES:
            if photo_form.is_valid():
                hidden = photo_form.cleaned_data["hide_face"]
                if not me.photo: me.photo = photo_form.cleaned_data["image"]
                elif (1 if me.photo else 0) + me.photos.count() < 6:
                    MemberPhoto.objects.create(member=me, image=photo_form.cleaned_data["image"], order=me.photos.count() + 2)
                me.hide_face = hidden; me.save(update_fields=["photo", "hide_face"])
                me.__dict__.pop("_photo_count", None)   # count the photo just added
                if not S.done(key, me):   # more photos to add on this step
                    return redirect("m_setup_step", key)
                return setup_next(request, me, key, before)
        elif photo_form is not None:
            if S.done(key, me): return setup_next(request, me, key, before)
            messages.error(request, _("Add your photo to continue.") if key == "photo"
                           else _("Add at least %(n)s more photos to continue.") % {"n": S.EXTRA_PHOTOS})
        elif form.is_valid():
            form.save(); held_note(request, form)
            return setup_next(request, me, key, before)
    n = S.KEYS.index(key)
    steps = [{"key": k, "title": t, "icon": i, "done": S.done(k, me), "on": k == key, "n": j + 1, "open": S.reachable(k, me),
              "optional": S.optional(k)}
             for j, (k, t, _tip, i, *_r) in enumerate(S.STEPS)]
    comp = data.completion(me)
    left = [k for k in S.KEYS if not S.done(k, me)]
    return page(request, "members/setup.html", {"me": me, "form": form, "photo_form": photo_form, "key": key, "title": title, "tip": tip,
        "icon": icon, "steps": steps, "n": n + 1, "total": len(S.STEPS), "comp": comp, "prev": S.KEYS[n - 1] if n else None,
        "photos": me.photos.all(), "n_photos": (1 if me.photo else 0) + data.photo_count(me), "extra": data.photo_count(me),
        "extra_need": S.EXTRA_PHOTOS, "steps_left": len(left), "minutes_left": sum(S.MINUTES[k] for k in left),
        "live": S.live(key, me, comp["pct"]), "is_done": S.done(key, me), "last": n + 1 == len(S.STEPS),
        "optional": S.optional(key), "required_left": sum(1 for k in S.REQUIRED if not S.done(k, me)),
        "essential_pct": data.ESSENTIAL_PCT, "packages_pct": data.PACKAGES_PCT, "pending_changes": pending_list(me),
        "party": request.session.pop("setup_party", None)}, "profile")

def setup_next(request, me, key, before):
    """After a step: celebrate the 90% and 92% marks when they are passed, then go on to the next step to do."""
    from . import setup as S
    me.refresh_from_db()
    if data.check_complete(me):
        request.session["profile_ok"] = True
        messages.success(request, _("Well done! Your free trial has started: you can now search, send messages and call."))
        request.session["setup_party"] = data.ESSENTIAL_PCT
    after = data.completion(me)["pct"]
    if before < data.PACKAGES_PCT <= after:
        messages.success(request, _("Your profile is at %(pct)s%%: the packages are now open to you.") % {"pct": after})
        request.session["setup_party"] = data.PACKAGES_PCT
    nk = S.after(key, me, request.session.get("setup_skipped", []))
    return redirect("m_setup_step", nk) if nk else redirect("m_setup_done")

@login_required
def setup_done(request):
    from . import setup as S
    me = me_or_create(request)
    now = next((k for k in S.REQUIRED if not S.done(k, me)), None)
    if now: return redirect("m_setup_step", now)   # the end page comes only after the required steps
    return page(request, "members/setup_done.html", {"me": me, "comp": data.completion(me), "packages_open": data.packages_open(me)}, "profile")
