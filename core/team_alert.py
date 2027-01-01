"""Tell the team inbox (settings.TEAM_ALERT_EMAIL, info@sakinah.co.tz) at once about every new sign-up and every support
ticket (client's request, 31 Dec 2026), so nobody waits for a staff member to open the dashboard.

Sign-ups: member and advertiser accounts (core/views.py signup, core/views_ads.py register). Tickets: every new ticket,
from any page (help centre, member help, verification, password-reset help) and every reply the person sends on one,
through post_save below. Staff answers come through staff_answer (called by core/support.answered) as a
copy of what the person was sent, and post_save skips them so each answer is one mail. The mail goes after the database commit on a
background thread, so a slow mail server never slows the person down, and a mail error never stops a sign-up or ticket.
The mail is in Kiswahili (it is for the team, not the member): a branded HTML mail (templates/emails/team_alert.html)
with a plain-text copy, and links always carry the full site address.
"""
import logging
import threading
from urllib.parse import urlencode
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.db import transaction
from django.db.models.signals import post_save
from django.urls import reverse
from django.utils import timezone, translation

log = logging.getLogger(__name__)


def _to():
    return (getattr(settings, "TEAM_ALERT_EMAIL", "") or "").strip()


def _base():
    url = (settings.SITE_URL or "").rstrip("/")
    return url if url.startswith("http") else "https://www.sakinah.co.tz"     # links in a mail must carry the address


def _url(name, *args, query=""):
    return _base() + reverse(name, args=args, urlconf=settings.ROOT_URLCONF) + query


def _logo():
    from django.templatetags.static import static
    try: return _base() + static("img/logo-outline.png")
    except Exception: return ""


BADGES = {"member": ("Mwanachama mpya", "#e6f4ea", "#00831e"), "advertiser": ("Mtangazaji mpya", "#fbf3dc", "#8a6a12"),
          "ticket": ("Ticket mpya", "#fdeaf3", "#b0115a"), "reply": ("Jibu jipya", "#fdeaf3", "#b0115a"),
          "answer": ("Jibu la timu", "#e6f4ea", "#00831e")}


def _send(kind, subject, heading, intro, rows, link, button, message="", message_label="Ujumbe", note=""):
    """One alert, as a branded HTML mail with a plain-text copy for mail apps that show text only."""
    to = _to()
    if not to: return
    rows = [(k, str(v)) for k, v in rows if v not in ("", None)]
    badge, bg, fg = BADGES[kind]
    ctx = {"subject": subject, "preheader": intro, "brand": "Sakinah", "logo": _logo(), "badge": badge, "badge_bg": bg, "badge_fg": fg,
           "heading": heading, "intro": intro, "rows": rows, "message": message, "message_label": message_label, "note": note,
           "link": link, "button": button, "when": _now()}
    text = "\n".join([heading, "", intro, ""] + [f"{k}: {v}" for k, v in rows] + ([f"", f"{message_label}:", message] if message else []) +
                      ([f"", note] if note else []) + ["", f"{button}: {link}"])
    msg = EmailMultiAlternatives(subject[:150], text, settings.DEFAULT_FROM_EMAIL, [to])
    msg.attach_alternative(render_to_string("emails/team_alert.html", ctx), "text/html")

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
            with translation.override("sw"): gender = str(m.get_gender_display() if hasattr(m, "get_gender_display") else m.gender)
            rows += [("Jinsia", gender),
                     ("Umri", m.age), ("Mahali", getattr(m, "place", "") or m.city)]
            what, link = "Mwanachama mpya", _url("dash_members", query=("?" + urlencode({"q": user.email})) if user.email else "")
            intro, button = "Mtu mpya amejisajili kama mwanachama wa Sakinah.", "Mwone kwenye dashibodi"
        else:
            what, link = "Mtangazaji mpya", _url("dashboard")
            intro, button = "Mtangazaji mpya amefungua akaunti ya matangazo.", "Fungua dashibodi"
        rows.append(("Muda", _now()))
        _send(kind, f"{what}: {name}", name, intro, rows, link, button)
    except Exception as e:   # never let the alert break a sign-up
        log.error("Team sign-up alert failed: %s", e)


def ticket(t):
    with translation.override("sw"): kind = str(t.get_kind_display())
    rows = [("Namba", t.number), ("Aina", kind), ("Kutoka", t.who or "Mgeni"), ("Barua pepe", t.contact_email),
            ("Simu", t.contact_phone), ("Muda", _now())]
    _send("ticket", f"{t.number} ({kind}): {t.subject}", t.subject, "Ticket mpya imetumwa kwenye Kituo cha Msaada.", rows,
          _url("dash_manage_edit", "tickets", t.pk), "Jibu kwenye dashibodi", message=t.message or "",
          note="Kuna faili lililoambatishwa kwenye ticket hii." if t.attachment else "")


def ticket_reply(r):
    t = r.ticket
    rows = [("Namba", t.number), ("Kutoka", t.who or "Mgeni"), ("Mada", t.subject), ("Muda", _now())]
    _send("reply", f"Jibu jipya {t.number}: {t.subject}", t.subject, f"{t.who or 'Mgeni'} amejibu kwenye ticket {t.number}.", rows,
          _url("dash_manage_edit", "tickets", t.pk), "Jibu kwenye dashibodi", message=r.body or "", message_label="Jibu lake")


def staff_answer(r, staff=None):
    """A copy of the team's answer on a ticket (client's request, 1 Jan 2027), sent from core/support.answered, so info@
    sees every answer that went out and who wrote it. Only staff answers come here; _reply_saved skips them, so one
    answer is never two mails."""
    try:
        t = r.ticket
        by = (staff.get_full_name() or staff.get_username()) if staff is not None else ""
        rows = [("Namba", t.number), ("Kwa", t.who or "Mgeni"), ("Barua pepe", t.contact_email or "Hana barua pepe"),
                ("Amejibu", by), ("Muda", _now())]
        _send("answer", f"Nakala ya jibu {t.number}: {t.subject}", t.subject, f"Timu imejibu ticket {t.number}. Hili ndilo jibu alilotumiwa.",
              rows, _url("dash_manage_edit", "tickets", t.pk), "Fungua ticket kwenye dashibodi", message=r.body or "",
              message_label="Jibu la timu")
    except Exception as e: log.error("Team staff-answer copy failed: %s", e)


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
