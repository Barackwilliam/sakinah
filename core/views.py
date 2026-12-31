from django.utils.translation import gettext_lazy as _l
from django.utils.translation import gettext as _, ngettext
from datetime import date, timedelta
from urllib.parse import urlencode
from django.contrib import messages
from django.contrib.auth import login, views as auth_views
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Avg, Case, Count, IntegerField, Q, Value, When
from django.http import Http404, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.template.loader import render_to_string
from django.utils import timezone
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from .places import country_choices, filter_place
from .forms import LOCATIONS, LoginForm, MemberLoginForm, SignupForm, ProfileForm, ConversationForm, ReportForm
from .models import *
from .models_ads import is_advertiser
from .login_alert import LoginAlertMixin
from members import daily

AGES = {"20-35": (20, 35), "25-40": (25, 40), "35+": (35, 99)}

def liked_ids(request):
    return set(request.user.likes.values_list("member_id", flat=True)) if request.user.is_authenticated else set()

def safe_next(request):
    nxt = request.POST.get("next") or request.GET.get("next")
    # only site paths ("/account/..."): a bare "?tab=x" would be read by redirect() as a view name and crash
    ok = nxt and nxt.startswith("/") and url_has_allowed_host_and_scheme(nxt, {request.get_host()}, request.is_secure())
    return nxt if ok else None

def me(request):
    return getattr(request.user, "member", None) if request.user.is_authenticated else None

def faces(mine=None, request=None):
    if mine is not None and request is not None and daily.limited(request.user):   # a member's hero shows today's people
        return [m for m in daily.today(request.user, mine) if m.photo][:5]
    qs = Member.objects.exclude(photo="").filter(verified=True, status="active")
    if mine: qs = qs.exclude(gender=mine.gender)            # members see only the other gender
    return qs.order_by("joined", "pk")[:5]

HOME_PEOPLE = 20   # people on the home page at a time (client's request, 31 Dec 2026)

def home_people(request):
    """Who the home page shows: a signed-in member sees today's 5 (members/daily.py); anyone else HOME_PEOPLE random
    people, a new draw on every visit, people with a photo first."""
    mine = me(request)
    if mine is not None and daily.limited(request.user): return daily.today(request.user, mine)
    qs = Member.objects.filter(status="active", show_in_search=True, profile_visibility="all")
    if mine: qs = qs.exclude(gender=mine.gender)
    qs = qs.annotate(no_photo=Case(When(photo="", then=Value(1)), default=Value(0), output_field=IntegerField()))
    return list(qs.order_by("no_photo", "?")[:HOME_PEOPLE])

def home_verify(user):
    """Where the home hero's Verified card leads: "guest" (log in first), "member" or "pending" (the verification page), or None (verified members, staff, advertisers: badge only, no link)."""
    if not user.is_authenticated: return "guest"
    if user.is_staff or is_advertiser(user): return None
    m = getattr(user, "member", None)
    if m is not None and m.verified: return None
    return "pending" if SupportTicket.objects.filter(user=user, kind="verification", status="open").exists() else "member"

def home(request):
    return render(request, "home.html", {
        "categories": ServiceCategory.objects.all()[:8],
        "destinations": Destination.objects.filter(active=True, featured=True)[:5],
        "matches": home_people(request),
        "daily": me(request) is not None and daily.limited(request.user),
        "faces": faces(me(request), request),
        "events": Event.objects.filter(date__gte=date.today())[:3],
        "perks": PremiumPerk.objects.all(),
        "strip": FeatureStrip.objects.all(),
        "spotlight": Advert.objects.live().filter(package__home_page=True).select_related("vendor", "category", "package")
                     .annotate(rating=Avg("reviews__rating"), n_reviews=Count("reviews")).order_by("?")[:4],   # the Spotlight package
        "locations": LOCATIONS,
        "liked": liked_ids(request),
        "verify": home_verify(request.user),
    })

def matches(request):
    q, mine = request.GET, me(request)
    seek = {"F": "M", "M": "F"}[mine.gender] if mine else q.get("seek", "")   # a member sees only the other gender
    qs = Member.objects.filter(status="active")
    if mine: qs = qs.exclude(pk=mine.pk)
    if seek in ("F", "M"): qs = qs.filter(gender=seek)
    if q.get("age") in AGES:
        lo, hi = AGES[q["age"]]; qs = qs.filter(age__gte=lo, age__lte=hi)
    elif mine and mine.pref_age_min and mine.pref_age_max:   # a member's partner preferences decide by default (client's request)
        qs = qs.filter(age__gte=mine.pref_age_min, age__lte=mine.pref_age_max)
    qs = filter_place(qs, q)
    if q.get("religion"): qs = qs.filter(religion=q["religion"])
    if q.get("verified"): qs = qs.filter(verified=True)
    from members.data import by_preference
    qs, pref = by_preference(qs, mine) if mine and not (q.get("city") or q.get("country")) else (qs, False)
    qs = qs.annotate(extra_photos=Count("photos")).order_by(*(["pref_place"] if pref else []), *Member._meta.ordering, "pk")
    limit = mine is not None and daily.limited(request.user)
    if limit:   # a member sees only today's 5 people (members/daily.py), whatever the filters
        ids = daily.today_ids(request.user, mine)
        found = Member.objects.annotate(extra_photos=Count("photos")).in_bulk(ids)
        qs = [found[pk] for pk in ids if pk in found]
    page = Paginator(qs, 12).get_page(q.get("page"))
    params = q.copy(); params.pop("page", None)
    return render(request, "matches.html", {"page": page, "locations": LOCATIONS, "countries": country_choices(), "ages": AGES, "f": q, "seek": seek, "religions": Member.RELIGION,
                                            "qs": params.urlencode(), "liked": liked_ids(request), "call_why": call_block(mine), "daily": limit, "daily_n": daily.per_day(),
                                            "n_filters": sum(bool(q.get(k)) for k in ("age", "country", "city", "religion", "verified"))})

@login_required
def member_detail(request, pk):
    m, mine = get_object_or_404(Member, pk=pk), me(request)
    if mine and m.user_id and Block.objects.filter(user=m.user, member=mine).exists(): raise Http404
    if mine and mine.same_gender(m) and not request.user.is_staff: raise Http404   # only the other gender
    if m.status != "active" and m != mine and not request.user.is_staff: raise Http404
    if not daily.may_see(request.user, mine, m):   # only today's 5 people, and people already in touch
        return render(request, "daily_limit.html", {"n": daily.per_day(), "today": daily.today(request.user, mine), "liked": liked_ids(request),
                                                    "call_why": call_block(mine)})
    if request.user.is_authenticated and m != mine and not ProfileView.objects.filter(
            viewer=request.user, member=m, created__gte=timezone.now() - timedelta(minutes=30)).exists():
        ProfileView.objects.create(viewer=request.user, member=m)
    # previous / next follow the Find a Match order for the same gender
    ids = list(Member.objects.filter(gender=m.gender).exclude(status="deleting").exclude(pk=getattr(mine, "pk", None)).values_list("pk", flat=True))
    if mine is not None and daily.limited(request.user): ids = daily.today_ids(request.user, mine)   # next/previous stay in today's 5
    i = ids.index(m.pk) if m.pk in ids else -1
    return render(request, "member.html", {"m": m, "liked": liked_ids(request), "is_me": m == mine, "gallery": m.photos.all(),
        "prev_id": ids[i - 1] if i > 0 else None, "next_id": ids[i + 1] if 0 <= i < len(ids) - 1 else None,
        "shortlisted": Shortlist.objects.filter(user=request.user, member=m).exists(), "report_form": ReportForm(),
        "call_why": call_block_en(mine)})

@login_required
@require_POST
def shortlist(request, pk):
    m = get_object_or_404(Member, pk=pk)
    if not daily.may_see(request.user, me(request), m): raise Http404
    if me(request) and me(request).same_gender(m): raise Http404
    obj, created = Shortlist.objects.get_or_create(user=request.user, member=m)
    if not created: obj.delete()
    messages.success(request, (_("%(name)s added to your shortlist.") if created else _("%(name)s removed from your shortlist.")) % {"name": m.name})
    return redirect(safe_next(request) or reverse("member", args=[pk]))

@login_required
@require_POST
def report(request, pk):
    m = get_object_or_404(Member, pk=pk)
    form = ReportForm(request.POST)
    if form.is_valid():
        form.instance.member, form.instance.reporter = m, request.user; form.save()
        messages.success(request, _("Thank you. Our team will review this profile."))
    return redirect(reverse("member", args=[pk]))

def notify_like(user, liker, m):
    """Tell the liked member (and both people when the like makes a mutual match), respecting their notification settings."""
    if liker is None: return
    mutual = Like.objects.filter(user=m.user, member=liker).exists()
    if mutual:
        for to, other in ((m, liker), (liker, m)):
            if to.user_id and to.notify_matches:
                Notification.objects.create(user=to.user, title=f"It's a match! You and {other.name} like each other", link=reverse("m_messages_with", args=[other.pk]))
    elif m.notify_likes:
        Notification.objects.create(user=m.user, title=f"{liker.name} liked your profile", link=reverse("m_liked"))

@login_required
@require_POST
def like(request, pk):
    m = get_object_or_404(Member, pk=pk)
    if me(request) and me(request).same_gender(m): raise Http404
    if not daily.may_see(request.user, me(request), m): raise Http404
    if m == me(request):
        messages.error(request, _("You cannot like your own profile."))
    else:
        obj, created = Like.objects.get_or_create(user=request.user, member=m)
        if not created: obj.delete()
        elif m.user_id:
            notify_like(request.user, me(request), m)
        messages.success(request, (_("You liked %(name)s.") if created else _("Like removed for %(name)s.")) % {"name": m.name})
    return redirect(safe_next(request) or reverse("member", args=[pk]))

@login_required
def my_likes(request):
    g = getattr(me(request), "gender", "")
    members = Member.objects.filter(likes__user=request.user).exclude(status="deleting").exclude(gender=g).order_by("-likes__created")
    shortlisted = Member.objects.filter(shortlisted_by__user=request.user).exclude(status="deleting").exclude(gender=g).order_by("-shortlisted_by__created")
    return render(request, "likes.html", {"members": members, "shortlisted": shortlisted, "liked": liked_ids(request)})

class LoginView(LoginAlertMixin, auth_views.LoginView):
    """Django's LoginView puts the current Site object in the context as "site"; restore our SiteSetting."""
    redirect_authenticated_user = True
    authentication_form = MemberLoginForm
    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), "site": SiteSetting.load(), "faces": faces()}
    def form_valid(self, form):
        response = super().form_valid(form)
        if not self.request.POST.get("remember"): self.request.session.set_expiry(0)  # end session when the browser closes
        return response
    def get_default_redirect_url(self):
        # members land on their own dashboard, staff on the admin dashboard
        return reverse("dashboard" if self.request.user.is_staff else "ad_dashboard" if is_advertiser(self.request.user) else "m_dashboard")

def plan_step_url():
    """The step where a member picks a package (or carries on for free): shown once the profile is complete."""
    return reverse("m_membership") + "?welcome=1"

def signup(request):
    if request.user.is_authenticated:
        return redirect("dashboard" if request.user.is_staff else "ad_dashboard" if is_advertiser(request.user) else "m_dashboard")
    form = SignupForm(request.POST or None)
    if form.is_valid():
        user = form.save(); login(request, user)
        from . import meta_capi
        meta_capi.registration(request, user, "member")
        from . import team_alert
        team_alert.signup(user, "member")
        from .verify import start
        # signup -> verify email -> complete the whole profile -> choose a package (ProfileGateMiddleware shows it)
        nxt = safe_next(request) or reverse("m_setup")
        if start(request, user):   # a code and a link are on their way; the account continues once one is used
            return redirect(reverse("verify_email") + "?" + urlencode({"next": nxt}))
        messages.success(request, _("Karibu Sakinah! Complete your profile so others can get to know you."))
        return redirect(nxt)
    return render(request, "registration/signup.html", {"form": form, "next": safe_next(request) or "", "faces": faces()})

@login_required
def profile_edit(request):
    if me(request) and not request.user.is_staff: return redirect("m_profile_edit")   # members edit inside their dashboard
    # user_id (not user=) so request.user.member stays unset until the profile is saved
    m = me(request) or Member(user_id=request.user.pk, name=request.user.get_full_name() or request.user.username, age=18)
    form = ProfileForm(request.POST or None, request.FILES or None, instance=m)
    if form.is_valid():
        form.save(); messages.success(request, _("Profile saved."))
        return redirect("member", pk=form.instance.pk)
    return render(request, "profile_edit.html", {"form": form})

EMOJI = "😊 🙂 😄 🤲 🙏 ❤️ 🌸 🌙 ⭐ 👍 👋 🤝 💐 😇 🕌 📿".split()

def thread_qs(user, mine, other):
    q = Q(sender=user, to=other)
    if other.user_id and mine: q |= Q(sender=other.user, to=mine)
    return Message.objects.filter(q).select_related("sender").order_by("created")

def mark_groups(msgs, prev=None):
    """Flag which messages start a new day or a new run from the same person, so the chat is grouped like a messenger."""
    for m in msgs:
        m.show_day = prev is None or timezone.localtime(m.created).date() != timezone.localtime(prev.created).date()
        m.show_av = prev is None or prev.sender_id != m.sender_id or m.show_day
        prev = m
    return msgs

def conversation_rows(user, mine):
    """One row per person: the other member, the last message, and how many of their messages are still unread."""
    rows = {}
    q = Q(sender=user) | (Q(to=mine) if mine else Q(pk__in=[]))
    for msg in Message.objects.filter(q).select_related("to", "sender__member").order_by("-created"):
        other = msg.to if msg.sender_id == user.id else getattr(msg.sender, "member", None)
        if other is None or (mine and other.pk == mine.pk) or other.is_leaving: continue   # waiting to be deleted: hidden
        if mine and mine.same_gender(other): continue                                       # only the other gender
        row = rows.setdefault(other.pk, {"member": other, "last": msg, "unread": 0})
        if mine and msg.to_id == mine.pk and not msg.read: row["unread"] += 1
    return list(rows.values())

def call_why(mine, other, ok, reason):
    """Why the call buttons are off, in Swahili, so the chat can say it instead of hiding them."""
    if ok or reason == "premium": return ""
    if mine is None: return _l("Kamilisha wasifu wako ili uweze kupiga simu.")
    if reason == "spent": return _l("Umetumia dakika za simu za wiki hii. Zitarudi wiki ijayo, au ongeza kifurushi.")
    if reason == "free_spent": return _l("Umetumia dakika zako za bure za simu. Chagua kifurushi ili uendelee kupiga simu.")
    if not other.user_id: return f"{other.first_name} bado hajaanza kutumia simu za Sakinah."
    if reason.startswith("You can't call"): return _l("Huwezi kumpigia simu mwanachama huyu.")
    return _l("Simu haipatikani kwa akaunti hii kwa sasa.")


def call_block_en(mine):
    """The same, in English, for the pages that are written in English."""
    from members.views import call_block_en as en
    return "premium" if mine and mine.call_allowance == 0 else en(mine)

def call_block(mine):
    """Why this member may not place a call right now, in Swahili, or "" when they may."""
    if mine is None: return _l("Kamilisha wasifu wako ili uweze kupiga simu.")
    if mine.call_allowance == 0: return "premium"
    if mine.call_seconds_left == 0:
        if mine.free_calls: return _l("Umetumia dakika zako za bure za simu. Chagua kifurushi ili uendelee kupiga simu.")
        return _l("Umetumia dakika za simu za wiki hii. Zitarudi wiki ijayo, au ongeza kifurushi.")
    return ""

def message_block(mine, other=None):
    """Why this member may not write right now, in Swahili, or "" when they may.

    A plan buys the right to start a conversation and to keep writing in it. Without one you may
    still answer whoever wrote to you, one answer for each message they send.
    """
    if mine is None or not mine.profile_complete: return _l("Kamilisha wasifu wako ili uweze kutuma ujumbe.")
    if mine.same_gender(other): return _l("Huwezi kumtumia ujumbe mwanachama huyu.")
    has_plan = mine.allowance("daily_messages") != 0
    if not has_plan and mine.free_messages_left: return ""        # the one-time free messages after the trial
    sent, got = Message.thread_counts(mine.user, other) if other is not None else (0, 0)
    if other is not None and (sent or got):                       # the conversation is already going
        if has_plan or sent < got: return ""
        return f"Umeshajibu ujumbe wake. Subiri {other.first_name} akuandikie tena, au jiunge na kifurushi ili uandike wakati wowote."
    if not has_plan:
        return _l("Kifurushi chako hakikuruhusu kuanzisha mazungumzo. Jiunge na kifurushi ili uanze; kujibu aliyekuandikia ni bure.")
    if mine.messages_left == 0:
        return _l("Umefikia kikomo cha mazungumzo mapya ya leo. Utaweza kuanzisha mengine baada ya masaa 24, au ongeza kifurushi.")
    return ""

def bubble_html(request, msg, other, mine, prev=None):
    """One chat bubble, rendered the same way the page renders it."""
    mark_groups([msg], prev)
    today = timezone.localdate()
    return render_to_string("partials/chat_msg.html",
                            {"msg": msg, "other": other, "me_member": mine, "today": today, "yesterday": today - timedelta(days=1)},
                            request=request)

def chat_page(request, other=None, form=None):
    """The messages screen: the conversation list on the left and, when one is picked, the chat on the right."""
    from members.calls import call_permission
    mine = me(request)
    blocked = liked_blocked(request.user)
    rows = [c for c in conversation_rows(request.user, mine) if c["member"].pk not in blocked]
    q = (request.GET.get("q") or "").strip()
    shown = [c for c in rows if q.lower() in c["member"].name.lower() or q.lower() in c["last"].preview.lower()] if q else rows
    today = timezone.localdate()
    ctx = {"convos": shown, "other": other, "f": request.GET, "n_unread": sum(c["unread"] for c in rows), "emoji": EMOJI,
           "today": today, "yesterday": today - timedelta(days=1), "blocked_ids": blocked, "me_member": mine}
    if other:
        they_blocked_me = bool(other.user_id and mine and Block.objects.filter(user=other.user, member=mine).exists())
        no_send = message_block(mine, other)
        can_send = other.pk not in blocked and not they_blocked_me and other.can_message(mine) and not no_send
        call_ok, call_reason = call_permission(mine, other) if mine else (False, "")
        msgs = mark_groups(list(thread_qs(request.user, mine, other)))
        ctx.update({"msgs": msgs, "form": form or ConversationForm(), "can_send": can_send, "call_ok": call_ok, "call_reason": call_reason, "call_why": call_why(mine, other, call_ok, call_reason),
                    "they_blocked_me": they_blocked_me, "last_id": msgs[-1].pk if msgs else 0, "no_send": no_send,
                    "msgs_left": mine.messages_left if mine else 0, "on_trial": bool(mine and mine.on_trial)})
    return render(request, "messages.html", ctx)

def liked_blocked(user):
    return set(Block.objects.filter(user=user).values_list("member_id", flat=True))

@login_required
def thread(request, pk):
    other, mine = get_object_or_404(Member, pk=pk), me(request)
    if other.is_leaving and not request.user.is_staff: raise Http404        # waiting to be deleted: hidden from everyone
    if mine and mine.same_gender(other) and not request.user.is_staff: raise Http404   # only the other gender
    if mine and other.pk == mine.pk: return redirect("inbox")
    if not daily.may_see(request.user, mine, other): return redirect("member", pk=other.pk)   # shows the daily-limit page
    form = None
    if request.method == "POST":
        form = ConversationForm(request.POST, request.FILES)
        blocked = liked_blocked(request.user)
        they_blocked_me = bool(other.user_id and mine and Block.objects.filter(user=other.user, member=mine).exists())
        if other.pk in blocked or they_blocked_me:
            messages.error(request, _("Huwezi kumtumia ujumbe mwanachama huyu."))
        elif not other.can_message(mine):
            messages.error(request, _("%(first_name)s anapokea ujumbe kutoka kwa %(lower)s pekee.") % {"first_name": other.first_name, "lower": other.get_allow_messages_from_display().lower()})
        elif message_block(mine, other):
            messages.error(request, message_block(mine, other))
        elif form.is_valid():
            d = form.cleaned_data
            free = bool(mine and mine.needs_free_message(other))
            msg = Message.objects.create(sender=request.user, to=other, body=d["body"], image=d.get("image"), audio=d.get("voice"),
                                         duration=min(d.get("duration") or 0, 120) if d.get("voice") else 0,
                                         opens=Message.starts_conversation(request.user, other))
            if free: mine.spend_free_message()
            if other.user_id and other.notify_messages and mine:
                Notification.objects.create(user=other.user, title=f"Ujumbe mpya kutoka {mine.name}", link=reverse("thread", args=[mine.pk]))
            if request.headers.get("x-requested-with") == "fetch":
                # hand back the finished bubble so the chat can swap it in without fetching the page again
                return JsonResponse({"ok": True, "id": msg.pk, "html": bubble_html(request, msg, other, mine)})
            return redirect("thread", pk=pk)
        if request.headers.get("x-requested-with") == "fetch":
            errs = [str(m) for m in messages.get_messages(request)] + [e for v in form.errors.values() for e in v]
            return JsonResponse({"ok": False, "error": errs[0] if errs else _("Ujumbe haukutumwa.")}, status=400)
    if mine and other.user_id and Message.objects.filter(sender=other.user, to=mine, read=False).update(read=True):
        from .live_signals import seen; seen(mine, other.user_id)
    return chat_page(request, other, form)

@login_required
def thread_feed(request, pk):
    """New messages since ?after=, so an open chat updates itself without reloading the page."""
    other, mine = get_object_or_404(Member, pk=pk), me(request)
    if other.is_leaving and not request.user.is_staff: raise Http404
    after = int(request.GET.get("after") or 0) if (request.GET.get("after") or "0").isdigit() else 0
    before = thread_qs(request.user, mine, other).filter(pk__lte=after).last() if after else None
    msgs = mark_groups(list(thread_qs(request.user, mine, other).filter(pk__gt=after)[:50]), before)
    if mine and other.user_id and Message.objects.filter(sender=other.user, to=mine, read=False).update(read=True):
        from .live_signals import seen; seen(mine, other.user_id)
    today = timezone.localdate()
    html = "".join(render_to_string("partials/chat_msg.html", {"msg": m, "other": other, "user": request.user,
                                                               "today": today, "yesterday": today - timedelta(days=1)}, request) for m in msgs)
    seen = bool(mine) and Message.objects.filter(sender=request.user, to=other, read=False).count() == 0
    return JsonResponse({"html": html, "last": msgs[-1].pk if msgs else after, "online": other.is_online, "seen": seen})

@login_required
def inbox(request):
    return chat_page(request)

@login_required
def notifications(request):
    notes = list(request.user.notifications.all()[:50])
    request.user.notifications.filter(read=False).update(read=True)
    return render(request, "notifications.html", {"notes": notes})


def still_here(request):
    """The "Are you still there?" answer: the request itself is the activity (IdleLogoutMiddleware), nothing else to do."""
    from django.http import HttpResponse
    return HttpResponse(status=204 if request.user.is_authenticated else 401)
