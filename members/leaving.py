"""Deleting an account in two steps: "Delete my account" hides it at once and it is removed for good 30 days later.

Until then the member may sign in and keep it (members/views.py keep_account). The daily job
`manage.py purge_deleted_accounts` (a systemd timer on the Droplet, deploy/droplet/timers.sh) does the removing.
"""
import logging
from django.conf import settings
from django.contrib.sessions.models import Session
from django.core.mail import send_mail
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.translation import gettext as _
from core.models import Member, SiteSetting

log = logging.getLogger(__name__)


def when(member):
    """The deletion day as people write it here, e.g. 22/01/2027."""
    return timezone.localtime(member.delete_after).strftime("%d/%m/%Y") if member.delete_after else ""


def end_sessions(user):
    """Sign the account out on every device, so nobody keeps using it while it waits to be deleted."""
    for s in Session.objects.filter(expire_date__gte=timezone.now()):
        if s.get_decoded().get("_auth_user_id") == str(user.pk): s.delete()


def tell(member):
    """Email the member the day their account will be deleted and how to keep it, in their own language."""
    user = member.user
    if not (user and user.email): return
    lang = member.ui_language or getattr(settings, "SITE_LANGUAGE", "") or settings.LANGUAGE_CODE
    with translation.override(lang):
        brand = SiteSetting.load().brand
        args = {"name": member.first_name, "date": when(member), "days": Member.DELETE_AFTER_DAYS, "brand": brand,
                "link": settings.SITE_URL.rstrip("/") + reverse("login")}
        subject = _("Your %(brand)s account will be deleted on %(date)s") % args
        body = _("Hello %(name)s,\n\nWe received your request to delete your %(brand)s account. Your profile is now hidden from all members, "
                 "and your account will be deleted for good on %(date)s (in %(days)d days), together with your profile, photos, messages and likes.\n\n"
                 "Changed your mind? Sign in before that day and choose \"Keep my account\":\n%(link)s\n\n"
                 "If you did not ask for this, sign in now, keep your account and change your password.\n\n%(brand)s") % args
    try: send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False)
    except Exception as e: log.error("Account deletion email to %s failed: %s", user.email, e)


def purge(now=None):
    """Remove for good every account whose 30 days are over. Returns how many were removed."""
    n = 0
    for m in Member.objects.filter(status="deleting", delete_after__lte=now or timezone.now()).select_related("user"):
        if m.user_id and m.user.is_staff: continue          # never remove staff this way
        if m.user_id: m.user.delete()                       # the profile goes with it (and everything that hangs on either)
        else: m.delete()
        n += 1
    return n
