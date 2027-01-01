"""Meta Conversions API: tells Meta (Facebook/Instagram ads) when someone signs up or pays, from our server
(client's request, Dec 2026). There is no Meta Pixel script on the pages; everything goes server to server.

Events:
- CompleteRegistration: a new member or advertiser account (core/views.py signup, core/views_ads.py register).
- Purchase: a payment Pesapal has confirmed (core/pesapal.py complete), with its amount in TZS.

What goes to Meta about the person (only for matching them to a Meta account, as Meta asks):
email, phone, first and last name, city, country and our account id, each normalised and SHA-256 hashed;
IP address, browser user agent and the _fbc click id unhashed (Meta's rule). Gender and date of birth are NOT sent
unless META_CAPI_EXTRA_FIELDS=True: on a marriage site they are sensitive, so the client decides.

The browser details (IP, user agent, click id) are kept for the payer when the checkout starts, because Pesapal's
IPN call comes from Pesapal's servers, not from the payer.

Settings (/etc/sakinah/env): META_PIXEL_ID, META_CAPI_TOKEN, optional META_TEST_EVENT_CODE (shows events in
Events Manager > Test events) and META_CAPI_EXTRA_FIELDS. With no pixel id or token nothing is sent. Sending happens
on a background thread after the database commit, with a short timeout: a slow or failing Meta never slows down or
stops a signup or a payment; problems are only logged.
"""
import hashlib
import json
import logging
import re
import threading
import time
import urllib.error
import urllib.request
from django.conf import settings
from django.core.cache import cache
from django.db import transaction

log = logging.getLogger(__name__)
TIMEOUT = 5
FBC_COOKIE = "_fbc"
FBC_DAYS = 90
CTX_HOURS = 48


def configured():
    return bool(getattr(settings, "META_PIXEL_ID", "") and getattr(settings, "META_CAPI_TOKEN", ""))


def _ip(request):
    """nginx appends the real address to X-Forwarded-For, so the last entry is the one a visitor can't fake."""
    xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return (xff.split(",")[-1].strip() if xff else "") or request.META.get("REMOTE_ADDR", "")


def fbc_from(fbclid, ms=None):
    return f"fb.1.{ms or int(time.time() * 1000)}.{fbclid}"


def client_context(request):
    """The browser details Meta uses to match an event to an ad click. Safe with any request."""
    try:
        fbc = request.COOKIES.get(FBC_COOKIE, "")
        fbclid = request.GET.get("fbclid", "")
        if fbclid and not fbc: fbc = fbc_from(fbclid)
        return {"ip": _ip(request), "ua": request.META.get("HTTP_USER_AGENT", "")[:500],
                "fbp": request.COOKIES.get("_fbp", ""), "fbc": fbc[:500], "url": request.build_absolute_uri()[:500]}
    except Exception:
        return {}


def remember_payer(payment, request):
    """Called when a checkout starts (the payer's own browser): keep their details for the Purchase event."""
    if configured() and payment.invoice_no:
        cache.set(f"capi:{payment.invoice_no}", client_context(request), CTX_HOURS * 3600)


# --- normalising and hashing (Meta's customer information parameters) -------------------------------------------
def _sha(value):
    return hashlib.sha256(value.encode()).hexdigest() if value else ""


def norm_email(v): return (v or "").strip().lower()
def norm_text(v): return re.sub(r"[^\w]", "", (v or "").strip().lower())   # names and cities: lowercase, no spaces or punctuation
def norm_country(v): return (v or "").strip().lower()[:2]


def norm_phone(v, country="TZ"):
    """Digits only with the country code: 0712 345 678 -> 255712345678 (Tanzania), +255... stays."""
    d = re.sub(r"\D", "", v or "")
    if not d: return ""
    if d.startswith("00"): d = d[2:]
    if d.startswith("0") and (country or "TZ").upper() == "TZ": d = "255" + d[1:]
    return d


def user_data(user=None, email="", phone="", name="", city="", country="", gender="", birth_date=None, ctx=None):
    """Meta's user_data block. Hashes everything Meta wants hashed; leaves out what is empty."""
    ctx = ctx or {}
    country = country or "TZ"
    first, _, last = (name or "").strip().partition(" ")
    out = {"em": _sha(norm_email(email or getattr(user, "email", ""))), "ph": _sha(norm_phone(phone, country)),
           "fn": _sha(norm_text(first)), "ln": _sha(norm_text(last)), "ct": _sha(norm_text(city)),
           "country": _sha(norm_country(country)), "external_id": _sha(str(user.pk)) if getattr(user, "pk", None) else "",
           "client_ip_address": ctx.get("ip", ""), "client_user_agent": ctx.get("ua", ""),
           "fbp": ctx.get("fbp", ""), "fbc": ctx.get("fbc", "")}
    if getattr(settings, "META_CAPI_EXTRA_FIELDS", False):
        out["ge"] = _sha({"M": "m", "F": "f"}.get((gender or "").upper(), ""))
        out["db"] = _sha(birth_date.strftime("%Y%m%d") if birth_date else "")
    return {k: v for k, v in out.items() if v}


def event(name, event_id, ud, ctx=None, custom=None):
    ctx = ctx or {}
    website = bool(ud.get("client_user_agent"))   # Meta needs the browser for a website event
    e = {"event_name": name, "event_time": int(time.time()), "event_id": event_id,
         "action_source": "website" if website else "system_generated", "user_data": ud}
    if website and ctx.get("url"): e["event_source_url"] = ctx["url"]
    if custom: e["custom_data"] = custom
    return e


def send(name, event_id, ud, ctx=None, custom=None):
    """Queue one event for Meta once the current database transaction has committed. Never raises."""
    if not configured(): return False
    try:
        payload = {"data": [event(name, event_id, ud, ctx, custom)]}
        if getattr(settings, "META_TEST_EVENT_CODE", ""): payload["test_event_code"] = settings.META_TEST_EVENT_CODE
        transaction.on_commit(lambda: _start(payload))
        return True
    except Exception as e:
        log.warning("Meta event %s %s not queued: %s", name, event_id, e)
        return False


def _start(payload):
    threading.Thread(target=_post, args=(payload,), daemon=True).start()


def _post(payload):
    """One POST to Meta's Graph API. The token goes in the body, never in a URL or a log line."""
    url = f"https://graph.facebook.com/{settings.META_GRAPH_VERSION}/{settings.META_PIXEL_ID}/events"
    body = json.dumps({**payload, "access_token": settings.META_CAPI_TOKEN}).encode()
    names = ",".join(f"{e['event_name']}:{e['event_id']}" for e in payload.get("data", []))
    try:
        req = urllib.request.Request(url, data=body, method="POST", headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            answer = json.loads(r.read().decode() or "{}")
        log.info("Meta accepted %s: %s", names, answer.get("events_received"))
        return answer
    except urllib.error.HTTPError as e:
        try: detail = json.loads(e.read().decode()).get("error", {}).get("message", "")
        except Exception: detail = ""
        log.warning("Meta refused %s: HTTP %s %s", names, e.code, detail)
    except Exception as e:
        log.warning("Meta could not be reached for %s: %s", names, e)
    return None


# --- the two events ------------------------------------------------------------------------------------------------
def registration(request, user, kind="member"):
    """A new account. kind is "member" or "advertiser"."""
    if not configured(): return False
    try:
        ctx = client_context(request)
        if kind == "advertiser":
            a = getattr(user, "advertiser", None)
            ud = user_data(user, phone=getattr(a, "phone", ""), name=getattr(a, "name", ""), ctx=ctx)
        else:
            m = getattr(user, "member", None)
            ud = user_data(user, phone=getattr(m, "phone", ""), name=getattr(m, "name", ""), city=getattr(m, "city", ""),
                           country=getattr(m, "country", ""), gender=getattr(m, "gender", ""),
                           birth_date=getattr(m, "birth_date", None), ctx=ctx)
        return send("CompleteRegistration", f"reg-{user.pk}", ud, ctx,
                    {"content_name": "Advertiser account" if kind == "advertiser" else "Member account", "status": "registered"})
    except Exception as e:
        log.warning("Meta registration event for user %s skipped: %s", getattr(user, "pk", "?"), e)
        return False


def purchase(payment, request=None):
    """A payment Pesapal confirmed. Uses the payer's browser details from the checkout, or this request if it is theirs."""
    if not configured(): return False
    try:
        ctx = cache.get(f"capi:{payment.invoice_no}") or {}
        u = getattr(request, "user", None)
        if not ctx and request is not None and u is not None and u.is_authenticated and u.pk == payment.user_id:
            ctx = client_context(request)
        user = payment.user
        m = getattr(user, "member", None) if user else None
        a = getattr(user, "advertiser", None) if user else None
        ud = user_data(user, email=getattr(user, "email", ""), phone=payment.payer_phone or getattr(m or a, "phone", ""),
                       name=getattr(m or a, "name", "") or payment.payer_name, city=getattr(m, "city", ""),
                       country=getattr(m, "country", ""), gender=getattr(m, "gender", ""),
                       birth_date=getattr(m, "birth_date", None), ctx=ctx)
        what = (payment.plan.name if payment.kind == "premium" and payment.plan_id
                else payment.ad_order.package.name if payment.kind == "advert" and payment.ad_order_id
                else payment.banner_order.slot.name if payment.kind == "banner" and payment.banner_order_id
                else payment.description or payment.kind)
        custom = {"value": payment.amount, "currency": "TZS", "content_name": what, "content_category": payment.kind,
                  "order_id": payment.invoice_no}
        return send("Purchase", f"pay-{payment.invoice_no}", ud, ctx, custom)
    except Exception as e:
        log.warning("Meta purchase event for %s skipped: %s", getattr(payment, "invoice_no", "?"), e)
        return False


class ClickIdMiddleware:
    """A visitor who arrives from a Meta ad has ?fbclid=... in the address. Keep it in the _fbc cookie (Meta's format)
    so a signup or payment days later can still be matched to that ad click. Only when Meta is set up."""
    def __init__(self, get_response): self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        fbclid = request.GET.get("fbclid", "")
        if fbclid and configured() and len(fbclid) < 400 and request.COOKIES.get(FBC_COOKIE, "").split(".")[-1] != fbclid:
            response.set_cookie(FBC_COOKIE, fbc_from(fbclid), max_age=FBC_DAYS * 86400, samesite="Lax",
                                secure=request.is_secure(), httponly=True)
        return response
