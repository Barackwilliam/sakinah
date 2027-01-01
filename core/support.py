"""Telling people about their tickets: an email when a ticket is opened or answered, and a notification for accounts."""
import logging
from django.conf import settings
from django.core.mail import EmailMultiAlternatives, send_mail
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext as _
from .models import Notification, SiteSetting

log = logging.getLogger(__name__)


def _link(request, t): return request.build_absolute_uri(t.get_absolute_url())


def _mail(to, subject, body):
    if not to: return
    try: send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [to], fail_silently=False)
    except Exception as e: log.error("Ticket email to %s failed: %s", to, e)


def opened(request, t):
    brand = SiteSetting.load().brand
    _mail(t.contact_email, _("%(number)s received - %(brand)s") % {"number": t.number, "brand": brand},
          _("Hello %(name)s,\n\nWe received your ticket %(number)s: \"%(subject)s\".\nOur team will answer as soon as possible. "
            "Follow it and reply here:\n%(link)s\n\nKeep this link private: anyone with it can read the ticket.\n\n%(brand)s") %
          {"name": t.who or "", "number": t.number, "subject": t.subject, "link": _link(request, t), "brand": brand})


def _language(t):
    """The ticket owner's language: a member's chosen language, else the site's (Kiswahili). Never the staff member's."""
    member = getattr(t.user, "member", None) if t.user_id else None
    return (getattr(member, "ui_language", "") or getattr(settings, "SITE_LANGUAGE", "") or settings.LANGUAGE_CODE)


def _site_link(t):
    """The ticket on the public address; answers are written on admin.sakinah.co.tz, whose links would only redirect."""
    return settings.SITE_URL.rstrip("/") + reverse("ticket", args=[t.token], urlconf=settings.ROOT_URLCONF)


def answered(request, t, reply):
    """The person gets the team's answer as a branded HTML mail (templates/emails/ticket_answer.html, same look as the
    info@ alerts) with a plain-text copy, in their own language; info@ gets a copy (team_alert.staff_answer)."""
    from . import team_alert
    with translation.override(_language(t)):
        site = SiteSetting.load()
        link = _site_link(t)
        subject = _("%(number)s: we answered - %(brand)s") % {"number": t.number, "brand": site.brand}
        text = (_("Hello %(name)s,\n\nOur team answered your ticket %(number)s:\n\n%(body)s\n\nReply or see the whole conversation here:\n%(link)s\n\n%(brand)s") %
                {"name": t.who or "", "number": t.number, "body": reply.body, "link": link, "brand": site.brand})
        if t.contact_email:
            try:
                ctx = {"subject": subject, "site": site, "logo": team_alert._logo(), "name": t.who or "", "number": t.number,
                       "ticket_subject": t.subject, "body": reply.body, "link": link, "when": team_alert._now()}
                msg = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [t.contact_email])
                msg.attach_alternative(render_to_string("emails/ticket_answer.html", ctx), "text/html")
                msg.send()
            except Exception as e: log.error("Ticket email to %s failed: %s", t.contact_email, e)
        if t.user_id:
            Notification.objects.create(user=t.user, title=(_("Support answered %(number)s") % {"number": t.number})[:120], body=reply.body[:500],
                                        link=t.get_absolute_url())
    team_alert.staff_answer(reply, request.user)
