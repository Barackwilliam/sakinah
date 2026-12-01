"""The support centre: anyone, with or without an account, can open a ticket and follow it through its private link."""
from django.contrib import messages
from django.core.cache import cache
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from . import support
from .forms_support import ReplyForm, TicketForm
from .models import SupportTicket, TicketReply

PER_HOUR = 5   # new tickets one visitor can open in an hour


def _ip(request):
    return (request.META.get("HTTP_X_FORWARDED_FOR") or request.META.get("REMOTE_ADDR") or "").split(",")[0].strip()


def support_page(request):
    user = request.user if request.user.is_authenticated else None
    form = TicketForm(request.POST or None, request.FILES or None, user=user, initial={"kind": request.GET.get("kind") or "question"})
    if request.method == "POST" and form.is_valid():
        if form.cleaned_data.get("website"):   # a bot filled the hidden field: pretend all is well
            return redirect("support")
        key = f"tickets:{_ip(request)}"
        if cache.get(key, 0) >= PER_HOUR and not (user and user.is_staff):
            messages.error(request, _("You have sent several tickets in the last hour. Please wait a little, or reply in a ticket you already opened."))
        else:
            cache.set(key, cache.get(key, 0) + 1, 3600)
            t = form.save(commit=False)
            if user:
                t.user = user
                t.name = t.who
            t.save()
            support.opened(request, t)
            messages.success(request, _("Thank you! Your ticket number is %(number)s. Keep this page's link to follow it.") % {"number": t.number})
            return redirect(t)
    mine = SupportTicket.objects.filter(user=user).exclude(kind="verification")[:20] if user else []
    return render(request, "support/support.html", {"form": form, "mine": mine})


def ticket(request, token):
    t = get_object_or_404(SupportTicket, token=token)
    form = ReplyForm(request.POST or None, request.FILES or None)
    if request.method == "POST":
        if request.POST.get("action") == "close":
            t.status = "closed"; t.save(update_fields=["status", "updated"])
            messages.success(request, _("Ticket closed. Thank you! You can still reply to open it again."))
            return redirect(t)
        if form.is_valid():
            r = form.save(commit=False)
            r.ticket, r.staff = t, False
            r.user = request.user if request.user.is_authenticated else None
            r.save()
            t.status = "open"; t.save(update_fields=["status", "updated"])   # back in the team's queue
            messages.success(request, _("Reply sent. Our team will get back to you."))
            return redirect(t)
    replies = list(t.replies.select_related("user"))
    step = [k for k, _l in SupportTicket.STATUS].index(t.status)
    return render(request, "support/ticket.html", {"t": t, "form": form, "replies": replies, "step": step})
