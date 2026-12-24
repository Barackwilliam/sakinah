"""Sign-in alerts: after a successful sign-in the account's owner gets an email with the time, IP address and device,
so they notice at once if someone else got into their account (client's request, Dec 2026).

Members, advertisers and staff all get it (the three login views use LoginAlertMixin). To keep it from becoming
spam (the site signs people out after 7 quiet minutes, so regulars sign in often), a browser that already signed in
to the same account in the last QUIET_HOURS gets no new email. That is remembered in a signed cookie, so a stranger's
browser never has it and always triggers the email. The email goes out on a background thread, so a slow mail
server never slows the sign-in down, and a mail error never stops anyone signing in.
"""
import logging
import re
import threading
import time
from django.conf import settings
from django.core import signing
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.translation import gettext as _

log = logging.getLogger(__name__)
COOKIE = "sk_known"
SALT = "sakinah.login-alert"
QUIET_HOURS = 12
KEEP_ACCOUNTS = 5           # one browser can be shared, e.g. a family computer
COOKIE_DAYS = 365


def client_ip(request):
    """nginx appends the real address to X-Forwarded-For, so the last entry is the one a visitor can't fake."""
    xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return (xff.split(",")[-1].strip() if xff else "") or request.META.get("REMOTE_ADDR", "") or "?"


BROWSERS = (("Edg", "Microsoft Edge"), ("OPR", "Opera"), ("Opera", "Opera"), ("SamsungBrowser", "Samsung Internet"),
            ("UCBrowser", "UC Browser"), ("FxiOS", "Firefox"), ("Firefox", "Firefox"), ("CriOS", "Chrome"),
            ("Chrome", "Chrome"), ("Safari", "Safari"))
SYSTEMS = (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Windows", "Windows"), ("CrOS", "ChromeOS"),
           ("Macintosh", "macOS"), ("Mac OS X", "macOS"), ("Linux", "Linux"))


def device(user_agent):
    """'Chrome on Android' from a browser's user agent; no extra package, the common browsers are enough here."""
    ua = user_agent or ""
    browser = next((name for key, name in BROWSERS if re.search(rf"\b{key}\b", ua)), "")
    system = next((name for key, name in SYSTEMS if key in ua), "")
    if browser and system: return _("%(browser)s on %(system)s") % {"browser": browser, "system": system}
    return browser or system or _("Unknown device")


def _known(request):
    try: return signing.loads(request.COOKIES.get(COOKIE, ""), salt=SALT, max_age=COOKIE_DAYS * 86400) or {}
    except (signing.BadSignature, ValueError, TypeError): return {}


def seen_recently(request, user):
    last = _known(request).get(str(user.pk))
    return isinstance(last, (int, float)) and time.time() - last < QUIET_HOURS * 3600


def remember(request, response, user):
    known = {k: v for k, v in _known(request).items() if isinstance(v, (int, float))}
    known[str(user.pk)] = int(time.time())
    known = dict(sorted(known.items(), key=lambda kv: kv[1])[-KEEP_ACCOUNTS:])
    response.set_cookie(COOKIE, signing.dumps(known, salt=SALT), max_age=COOKIE_DAYS * 86400, httponly=True,
                        samesite="Lax", secure=getattr(settings, "SESSION_COOKIE_SECURE", False))


def language_for(user):
    member = getattr(user, "member", None)
    return ((member.ui_language if member else "") or translation.get_language() or
            getattr(settings, "SITE_LANGUAGE", "") or settings.LANGUAGE_CODE)


def build(request, user):
    """The email, written in the account owner's language."""
    from .models import SiteSetting
    who = getattr(user, "member", None) or getattr(user, "advertiser", None)
    name = (who.first_name if who else "") or user.first_name or user.get_username()
    now = timezone.localtime()
    offset = int(now.utcoffset().total_seconds() // 3600)
    site_url = settings.SITE_URL.rstrip("/")
    with translation.override(language_for(user)):
        site = SiteSetting.load()
        ctx = {"name": name, "site": site, "ip": client_ip(request),
               "time": f"{now:%d/%m/%Y %H:%M} {now.tzname()} (GMT{offset:+d})",
               "device": device(request.META.get("HTTP_USER_AGENT", "")),
               "reset_link": site_url + reverse("password_reset", urlconf=settings.ROOT_URLCONF),
               "help_link": site_url + reverse("support", urlconf=settings.ROOT_URLCONF)}
        msg = EmailMultiAlternatives(_("New sign-in to your %(brand)s account") % {"brand": site.brand},
                                     render_to_string("registration/login_alert.txt", ctx), settings.DEFAULT_FROM_EMAIL, [user.email])
        msg.attach_alternative(render_to_string("registration/login_alert.html", ctx), "text/html")
    return msg


def _send(msg, user_pk):
    try:
        msg.send()
    except Exception as e:   # a mail outage must never stop anyone signing in
        from .verify import remember_failure
        log.error("Sign-in alert to user %s failed: %s", user_pk, e)
        remember_failure(e)


def alert(request, user):
    if not user.email: return
    msg = build(request, user)
    if "locmem" in settings.EMAIL_BACKEND: _send(msg, user.pk)          # tests read the outbox straight away
    else: threading.Thread(target=_send, args=(msg, user.pk), daemon=True).start()


class LoginAlertMixin:
    """Put first in a LoginView's bases: emails the owner after the sign-in succeeds (unless this browser is known)."""
    def form_valid(self, form):
        response = super().form_valid(form)
        user = form.get_user()
        try:
            if not seen_recently(self.request, user): alert(self.request, user)
            remember(self.request, response, user)
        except Exception as e:
            log.error("Sign-in alert for user %s not prepared: %s", user.pk, e)
        return response
