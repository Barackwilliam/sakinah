"""Telling people about their tickets: an email when a ticket is opened or answered, and a notification for accounts."""
import logging
from django.conf import settings
from django.core.mail import send_mail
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


def answered(request, t, reply):
    brand = SiteSetting.load().brand
    _mail(t.contact_email, _("%(number)s: we answered - %(brand)s") % {"number": t.number, "brand": brand},
          _("Hello %(name)s,\n\nOur team answered your ticket %(number)s:\n\n%(body)s\n\nReply or see the whole conversation here:\n%(link)s\n\n%(brand)s") %
          {"name": t.who or "", "number": t.number, "body": reply.body, "link": _link(request, t), "brand": brand})
    if t.user_id:
        Notification.objects.create(user=t.user, title=(_("Support answered %(number)s") % {"number": t.number})[:120], body=reply.body[:500],
                                    link=t.get_absolute_url())
