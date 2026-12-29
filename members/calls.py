"""Voice and video calls: start, ring, answer, exchange connection details and hang up. See core/models_calls.py."""
from django.utils.translation import gettext_lazy as _l
from django.utils.translation import gettext as _, ngettext
import json
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from core.ice import ice_servers
from core.models import Block, Call, CallSignal, Member, Message, Notification

def call_permission(me, other):
    """(allowed, reason) for `me` calling `other`: a plan with call time left, and no block either way."""
    if other is None or not other.user_id or other.pk == me.pk: return False, _l("This member can't receive calls.")
    if me.same_gender(other): return False, _l("You can't call this member.")
    if not me.is_active_member or not other.is_active_member: return False, _l("Calls are not available for this account.")
    if Block.objects.filter(Q(user=me.user, member=other) | Q(user=other.user, member=me)).exists():
        return False, _l("You can't call this member.")
    if not me.profile_complete: return False, _l("Complete your profile before calling.")
    if me.call_allowance == 0: return False, "premium"
    if me.on_trial or me.free_calls:
        if me.call_seconds_left == 0:
            if me.free_calls: return False, "free_spent"
            return False, _l("You have used today's free hour of calls. It starts again at midnight, or choose a package.")
        if Message.thread_counts(me.user, other) == (0, 0):
            return False, _l("On the free trial, send a message first - you can call the people you are talking with.")
        return True, ""
    if me.call_seconds_left == 0: return False, "spent"
    return True, ""

def call_cap(call):
    """Seconds this call may still run on the caller's plan minutes, or None when the plan is unlimited."""
    me = getattr(call.caller, "member", None)
    if me is None: return 0
    since, allowed = me.call_period()
    if allowed < 0: return None
    return max(0, allowed - (me.call_seconds_used(since) - call.seconds))

def finish(call, status):
    """Close a call and leave a line in the chat ("Missed video call", "Voice call · 2:31")."""
    if not call.live: return call
    call.status, call.ended_at = status, timezone.now()
    call.billed_seconds = call.seconds                       # what this call took off the caller's plan minutes
    call.save(update_fields=["status", "ended_at", "billed_seconds"])
    if call.billed_seconds: minutes_used_up(getattr(call.caller, "member", None))
    kind = call.get_kind_display().lower()
    text = {"ended": f"{kind.capitalize()} · {call.duration_text}", "declined": f"{kind.capitalize()} declined",
            "missed": f"Missed {kind}", "cancelled": f"Missed {kind}"}[status]
    callee = getattr(call.callee, "member", None)
    if callee:
        Message.objects.create(sender=call.caller, to=callee, body=text, kind="call", read=status == "ended")
        if status in ("missed", "cancelled"):
            caller = getattr(call.caller, "member", None)
            Notification.objects.create(user=call.callee, title=f"Missed {kind} from {caller.name if caller else call.caller}",
                                        link=reverse("m_messages_with", args=[caller.pk]) if caller else reverse("m_messages"))
    return call

def minutes_used_up(me):
    """Tell the member once a week, when the weekly call minutes of their paid plan are all used."""
    if me is None or me.on_trial or not me.is_premium or me.call_allowance <= 0 or me.call_seconds_left != 0: return
    since, back = me.call_period()[0], me.calls_back_at
    link = reverse("m_membership") + "?calls=used"
    if since is None or back is None or Notification.objects.filter(user=me.user, link=link, created__gte=since).exists(): return
    me.calls_out_noticed = True; me.save(update_fields=["calls_out_noticed"])
    from django.utils.formats import date_format
    Notification.objects.create(user=me.user, link=link, title=_("You have used this week's call minutes"),
        body=_("This week's voice and video call minutes on your %(plan)s plan are used. They come back on %(when)s. "
               "Messages and everything else on your plan keep working.") % {"plan": me.plan.name, "when": date_format(timezone.localtime(back), "j M, H:i")})

def tidy(qs):
    """Turn calls nobody answered into missed calls."""
    for c in qs.filter(status="ringing"):
        if c.expired(): finish(c, "missed")

def my_call(request, pk):
    call = get_object_or_404(Call.objects.select_related("caller__member", "callee__member"), pk=pk)
    if request.user.pk not in (call.caller_id, call.callee_id): raise Http404
    return call

@login_required
@require_POST
def start(request, pk):
    me, other = getattr(request.user, "member", None), Member.objects.filter(pk=pk).select_related("user").first()
    kind = "video" if request.POST.get("kind") == "video" else "voice"
    if me is None: return JsonResponse({"ok": False, "error": _("Complete your profile first.")}, status=400)
    ok, reason = call_permission(me, other)
    if not ok:
        if reason == "premium":
            return JsonResponse({"ok": False, "premium": True, "url": reverse("m_membership"),
                                 "error": _("Your 7-day free trial has ended. Choose a package to keep calling.") if me.trial_over
                                          else _("Your plan does not include calls. Upgrade to call other members.")}, status=403)
        if reason == "spent":
            from members.views import spent_text
            return JsonResponse({"ok": False, "premium": True, "url": reverse("m_membership"), "error": spent_text(me)}, status=403)
        if reason == "free_spent":
            return JsonResponse({"ok": False, "premium": True, "url": reverse("m_membership"),
                                 "error": _("You have used your free call minutes. Choose a package to keep calling.")}, status=403)
        return JsonResponse({"ok": False, "error": reason}, status=403)
    tidy(Call.objects.filter(Q(caller=other.user) | Q(callee=other.user) | Q(caller=request.user) | Q(callee=request.user)))
    if Call.objects.filter(Q(caller=other.user) | Q(callee=other.user), status__in=["ringing", "accepted"]).exists():
        return JsonResponse({"ok": False, "error": _("%(first_name)s is on another call. Try again in a few minutes.") % {"first_name": other.first_name}}, status=409)
    Call.objects.filter(Q(caller=request.user) | Q(callee=request.user), status__in=["ringing", "accepted"]).update(status="ended", ended_at=timezone.now())
    call = Call.objects.create(caller=request.user, callee=other.user, kind=kind)
    return JsonResponse({"ok": True, "id": call.pk, "url": reverse("m_call", args=[call.pk]),
                         "end": reverse("m_call_end", args=[call.pk])})

@login_required
def incoming(request):
    """Polled every few seconds by every member page: is someone calling me right now?"""
    qs = Call.objects.filter(callee=request.user, status="ringing").select_related("caller__member")
    tidy(qs)
    call = qs.filter(status="ringing").first()
    if not call: return JsonResponse({"call": None})
    m = getattr(call.caller, "member", None)
    return JsonResponse({"call": {"id": call.pk, "kind": call.kind, "name": m.name if m else call.caller.get_username(),
                                  "photo": m.photo.url if m and m.photo else "", "url": reverse("m_call", args=[call.pk]) + "?answer=1",
                                  "decline": reverse("m_call_end", args=[call.pk])}})

@login_required
def screen(request, pk):
    call = my_call(request, pk)
    tidy(Call.objects.filter(pk=call.pk)); call.refresh_from_db()
    me_caller = call.caller_id == request.user.pk
    other = getattr(call.callee if me_caller else call.caller, "member", None)
    if not call.live:
        return redirect(reverse("m_messages_with", args=[other.pk]) if other else reverse("m_messages"))
    return render(request, "members/call.html", {"call": call, "other": other, "is_caller": me_caller, "answer": request.GET.get("answer") == "1",
        "ice": ice_servers(), "cap": call_cap(call) or 0,
        "back": reverse("m_messages_with", args=[other.pk]) if other else reverse("m_messages")})

@login_required
@require_POST
def answer(request, pk):
    call = my_call(request, pk)
    if call.callee_id != request.user.pk or call.status != "ringing" or call.expired():
        return JsonResponse({"ok": False, "status": call.status}, status=409)
    call.status, call.answered_at = "accepted", timezone.now()
    call.save(update_fields=["status", "answered_at"])
    return JsonResponse({"ok": True})

@login_required
@require_POST
def end(request, pk):
    """Hang up, decline or cancel, depending on who presses it and when."""
    call = my_call(request, pk)
    if call.status == "ringing":
        finish(call, "declined" if call.callee_id == request.user.pk else ("missed" if call.expired() else "cancelled"))
    elif call.status == "accepted":
        finish(call, "ended")
    return JsonResponse({"ok": True, "status": call.status})

@login_required
def state(request, pk):
    """Call status plus the other browser's connection messages newer than ?after=."""
    call = my_call(request, pk)
    if call.expired(): finish(call, "missed")
    cap = call_cap(call)
    if call.status == "accepted" and cap is not None and call.seconds >= cap: finish(call, "ended")
    after = int(request.GET.get("after") or 0) if (request.GET.get("after") or "0").isdigit() else 0
    sig = call.signals.filter(pk__gt=after).exclude(sender=request.user).values("pk", "kind", "data")[:100]
    return JsonResponse({"status": call.status, "seconds": call.seconds, "cap": cap or 0, "signals": [{"id": s["pk"], "kind": s["kind"], "data": s["data"]} for s in sig]})

@login_required
@require_POST
def signal(request, pk):
    call = my_call(request, pk)
    if not call.live: return JsonResponse({"ok": False, "status": call.status}, status=409)
    try: items = json.loads(request.body or b"[]")
    except ValueError: return JsonResponse({"ok": False}, status=400)
    if isinstance(items, dict): items = [items]
    rows = [CallSignal(call=call, sender=request.user, kind=i.get("kind"), data=json.dumps(i.get("data"))[:20000])
            for i in items[:50] if isinstance(i, dict) and i.get("kind") in ("offer", "answer", "ice")]
    CallSignal.objects.bulk_create(rows)
    if rows:   # bulk_create sends no post_save, so nudge the other browser here: it fetches the new steps at once
        from core.live import push
        push(call.callee_id if request.user.pk == call.caller_id else call.caller_id, t="sig", id=call.pk)
    return JsonResponse({"ok": True})
