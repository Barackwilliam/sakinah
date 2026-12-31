"""Tell the team inbox (settings.TEAM_ALERT_EMAIL, info@sakinah.co.tz) at once about every new sign-up and every support
ticket (client's request, 31 Dec 2026), so nobody waits for a staff member to open the dashboard.

Sign-ups: member and advertiser accounts (core/views.py signup, core/views_ads.py register). Tickets: every new ticket,
from any page (help centre, member help, verification, password-reset help) and every reply the person sends on one,
through post_save below. Staff replies are not sent (the team wrote them). The mail goes after the database commit on a
background thread, so a slow mail server never slows the person down, and a mail error never stops a sign-up or ticket.
The mail is in Kiswahili: it is for the team, not the member.
"""
import logging
import threading
from urllib.parse import urlencode
from django.conf import settings
from django.core.mail import EmailMessage
from django.db import transaction
from django.db.models.signals import post_save
from django.urls import reverse
from django.utils import timezone

log = logging.getLogger(__name__)


def _to():
    return (getattr(settings, "TEAM_ALERT_EMAIL", "") or "").strip()


def _url(name, *args, query=""):
    return settings.SITE_URL.rstrip("/") + reverse(name, args=args, urlconf=settings.ROOT_URLCONF) + query


def _send(subject, body):
    to = _to()
    if not to: return
    msg = EmailMessage(subject[:150], body, settings.DEFAULT_FROM_EMAIL, [to])

    def go():
        try:
            msg.send()
        except Exception as e:   # a mail outage must never stop a sign-up or a ticket
            from .verify import remember_failure
            log.error("Team alert to %s failed: %s", to, e)
            remember_failure(e)

    def later():
        if "locmem" in settings.EMAIL_BACKEND: go()                  # tests read the outbox straight away
        else: threading.Thread(target=go, daemon=True).start()
    transaction.on_commit(later)


def _now(): return f"{timezone.localtime():%d/%m/%Y %H:%M} EAT"


def signup(user, kind="member"):
    """A new member (kind "member") or advertiser ("advertiser") account was created."""
    try:
        m = getattr(user, "member", None) if kind == "member" else getattr(user, "advertiser", None)
        name = (getattr(m, "name", "") or getattr(m, "full_name", "") or user.get_full_name() or user.get_username())
        rows = [("Jina", name), ("Barua pepe", user.email), ("Simu", getattr(m, "phone", ""))]
        if kind == "member" and m is not None:
            rows += [("Jinsia", m.get_gender_display() if hasattr(m, "get_gender_display") else m.gender),
                     ("Umri", m.age), ("Mahali", getattr(m, "place", "") or m.city)]
            what, link = "Mwanachama mpya", _url("dash_members", query=("?" + urlencode({"q": user.email})) if user.email else "")
        else:
            what, link = "Mtangazaji mpya", _url("dashboard")
        body = "\n".join([f"{what} amejisajili Sakinah.", ""] + [f"{k}: {v}" for k, v in rows if v not in ("", None)] +
                         [f"Muda: {_now()}", "", f"Mwone kwenye dashibodi: {link}"])
        _send(f"{what}: {name}", body)
    except Exception as e:   # never let the alert break a sign-up
        log.error("Team sign-up alert failed: %s", e)


def ticket(t):
    rows = [("Namba", t.number), ("Aina", t.get_kind_display()), ("Kutoka", t.who or "Mgeni"), ("Barua pepe", t.contact_email),
            ("Simu", t.contact_phone), ("Mada", t.subject)]
    body = "\n".join(["Ticket mpya imetumwa Sakinah.", ""] + [f"{k}: {v}" for k, v in rows if v] +
                     [f"Muda: {_now()}", "", "Ujumbe:", t.message or "", ""] + (["Kuna faili lililoambatishwa.", ""] if t.attachment else []) +
                     [f"Jibu kwenye dashibodi: {_url('dash_manage_edit', 'tickets', t.pk)}"])
    _send(f"{t.number} ({t.get_kind_display()}): {t.subject}", body)


def ticket_reply(r):
    t = r.ticket
    body = "\n".join([f"{t.who or 'Mgeni'} amejibu kwenye {t.number}: \"{t.subject}\".", "", r.body or "", "",
                      f"Muda: {_now()}", f"Jibu kwenye dashibodi: {_url('dash_manage_edit', 'tickets', t.pk)}"])
    _send(f"Jibu jipya {t.number}: {t.subject}", body)


def _ticket_saved(sender, instance, created, raw=False, **kw):
    if created and not raw:
        try: ticket(instance)
        except Exception as e: log.error("Team ticket alert failed: %s", e)


def _reply_saved(sender, instance, created, raw=False, **kw):
    if created and not raw and not instance.staff:
        try: ticket_reply(instance)
        except Exception as e: log.error("Team ticket-reply alert failed: %s", e)


def connect():
    from .models import SupportTicket, TicketReply
    post_save.connect(_ticket_saved, sender=SupportTicket, dispatch_uid="team_alert_ticket")
    post_save.connect(_reply_saved, sender=TicketReply, dispatch_uid="team_alert_reply")
