from django.middleware.gzip import GZipMiddleware
from datetime import timedelta
from django.utils import timezone
from .models import Member

class LastSeenMiddleware:
    """Marks the signed-in member as seen, at most once a minute, for the "Online sasa" badge."""
    def __init__(self, get_response): self.get_response = get_response
    def __call__(self, request):
        if request.user.is_authenticated:
            from django.core.cache import cache
            # at most one database write per user per minute; other requests in that minute skip the query entirely
            if cache.add(f"seen:{request.user.pk}", 1, 60):
                now = timezone.now()
                Member.objects.filter(user=request.user).exclude(last_seen__gt=now - timedelta(minutes=1)).update(last_seen=now)
        return self.get_response(request)


class HideDjangoAdminMiddleware:
    """The built-in Django admin is the developer's back office. Anyone who is not a superuser gets a plain 404,
    so the client and members never see it exists. Sign in through /login/ first, then open the admin path."""
    def __init__(self, get_response):
        from django.conf import settings
        self.get_response, self.prefix = get_response, "/" + settings.ADMIN_URL
    def __call__(self, request):
        if request.path.startswith(self.prefix) and not (request.user.is_authenticated and request.user.is_superuser):
            from django.http import Http404
            raise Http404
        return self.get_response(request)


class AccountTypeMiddleware:
    """Advertisers and members have separate accounts. An advertiser who opens a member page (find a match, chats,
    the member dashboard) is taken to the advertiser dashboard instead."""
    MEMBER_ONLY = ("/account/", "/messages/", "/members/", "/likes/", "/notifications/", "/profile/", "/matches/")
    OPEN = ("/account/verify-email/", "/account/password-reset/", "/account/reset/")

    def __init__(self, get_response): self.get_response = get_response

    def __call__(self, request):
        p = request.path
        if p.startswith(self.MEMBER_ONLY) and not p.startswith(self.OPEN):
            from .models_ads import is_advertiser
            if is_advertiser(request.user):
                from django.shortcuts import redirect
                return redirect("ad_dashboard")
        return self.get_response(request)


class AdminHostMiddleware:
    """With ADMIN_HOST set, the admin dashboard and its login answer only on that address (admin.sakinah.co.tz):
    its home page is the admin login, and the public site's pages send visitors back to the main address. The main
    address sends /dashboard/ links over to the admin address."""
    ADMIN_PATHS = ("/dashboard/", "/static/", "/media/", "/i18n/", "/logout/", "/still-here/", "/favicon", "/robots.txt")

    def __init__(self, get_response):
        from django.conf import settings
        self.get_response, self.host, self.site = get_response, settings.ADMIN_HOST, settings.SITE_URL
        self.admin_paths = self.ADMIN_PATHS + ("/" + settings.ADMIN_URL,)

    def __call__(self, request):
        if not self.host: return self.get_response(request)
        from django.shortcuts import redirect
        path, on_admin = request.get_full_path(), request.get_host().split(":")[0].lower() == self.host
        if on_admin:
            if request.path == "/": return redirect("/dashboard/")
            if not request.path.startswith(self.admin_paths): return redirect(self.site + path)
        elif request.path.startswith("/dashboard/"):
            return redirect(f"https://{self.host}{path}")
        return self.get_response(request)


class GZipPagesMiddleware(GZipMiddleware):
    """Compress pages, but not photos and other files that are already compressed."""
    def process_response(self, request, response):
        if response.get("Content-Type", "").startswith(("image/", "video/", "audio/", "application/pdf", "application/zip")):
            return response
        return super().process_response(request, response)


class TimingMiddleware:
    """Put how long the server took on the response, so a slow page can be told apart from a slow network.

    Read it in the browser's network tab under Timing, or in the response headers as `Server-Timing`.
    It carries no private data: a duration and a query count.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        import time
        from django.db import connection
        count = _Counter()
        start = time.perf_counter()
        with connection.execute_wrapper(count):      # counts in production too, unlike connection.queries
            response = self.get_response(request)
        ms = (time.perf_counter() - start) * 1000
        try:
            response["Server-Timing"] = f'app;dur={ms:.0f}, db;dur={count.ms:.0f};desc="{count.n} queries"'
        except Exception:
            pass
        return response


class _Counter:
    """Counts the queries a request makes, and how long they take in total."""
    def __init__(self):
        self.n = self.ms = 0

    def __call__(self, execute, sql, params, many, context):
        import time
        self.n += 1
        t = time.perf_counter()
        try:
            return execute(sql, params, many, context)
        finally:
            self.ms += (time.perf_counter() - t) * 1000


IDLE_SECONDS = 5 * 60            # the page asks "Are you still there?" after this long without a tap or a key
IDLE_GRACE = 2 * 60              # ...and the server signs out anyone who has been quiet longer than both together

class IdleLogoutMiddleware:
    """Sign out a session that has done nothing for IDLE_SECONDS + IDLE_GRACE.

    The page (partials/idle.html) asks first and signs out by itself; this is the backstop for a closed tab or a sleeping
    phone. Background polling (GET with X-Requested-With: fetch - new messages, incoming calls) is not activity; a live
    call's own requests are, so nobody is signed out in the middle of a call."""
    def __init__(self, get_response): self.get_response = get_response
    def __call__(self, request):
        if request.user.is_authenticated:
            import time
            from django.contrib import messages
            from django.contrib.auth import logout
            from django.shortcuts import redirect
            from django.utils.translation import gettext as _
            now, seen = int(time.time()), request.session.get("seen")
            polling = request.method == "GET" and request.headers.get("x-requested-with") == "fetch"
            if seen and now - seen > IDLE_SECONDS + IDLE_GRACE:
                logout(request)
                if polling or request.headers.get("x-requested-with"):
                    from django.http import JsonResponse
                    return JsonResponse({"ok": False, "signed_out": True}, status=401)
                messages.info(request, _("You were signed out after 5 minutes without activity. Please sign in again."))
                return redirect(f"{reverse_login(request)}?next={request.get_full_path()}")
            if not polling and (not seen or now - seen >= 20):   # at most one session write every 20 seconds
                request.session["seen"] = now
        return self.get_response(request)

def reverse_login(request):
    """The admin dashboard has its own login page; everyone else signs in on the public one."""
    from django.conf import settings
    from django.shortcuts import resolve_url
    return resolve_url("dash_login" if request.path.startswith("/dashboard/") else settings.LOGIN_URL)


class ProfileGateMiddleware:
    """Members fill in the essentials of their profile (80% of the meter) before they may search, message or call (members/data.py missing_required).

    The first page they open after the last required part is filled in thanks them and shows the packages: that is
    where choosing a package comes in, after signing up and completing the profile."""
    SEARCH = {"m_find", "m_matches", "matches"}                       # browsing for a partner (GET)
    CONTACT = {"m_messages_with", "thread", "m_call_start", "m_messages", "inbox"}   # writing or calling (POST)

    def __init__(self, get_response): self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if user.is_authenticated and not user.is_staff and not request.session.get("profile_ok"):
            member = Member.objects.filter(user=user).only(*self.FIELDS).first()
            if member is not None and not member.profile_completed_at:
                blocked = self.check(request, member)
                if blocked is not None: return blocked
            elif member is not None:
                request.session["profile_ok"] = True   # complete once, complete for good: no query on later requests
        return self.get_response(request)

    FIELDS = ("pk", "user", "profile_completed_at", "name", "age", "city", "occupation", "education", "height_cm", "languages", "photo",
              "bio", "interests", "prayer", "values", "father_status", "family_type", "pref_age_min", "pref_age_max", "pref_location")

    def check(self, request, member):
        from django.contrib import messages
        from django.http import JsonResponse
        from django.shortcuts import redirect
        from django.urls import Resolver404, resolve, reverse
        from django.utils.translation import gettext as _
        from members.data import check_complete
        page = request.method == "GET" and "text/html" in request.headers.get("accept", "")
        if check_complete(member):
            if page:
                messages.success(request, _("Your profile is complete - welcome to Sakinah! Choose a package now, or start with your 7-day free trial."))
                return redirect(reverse("m_membership") + "?welcome=1")
            return None
        try: name = resolve(request.path_info).url_name
        except Resolver404: return None
        if not ((request.method == "GET" and name in self.SEARCH) or (request.method == "POST" and name in self.CONTACT)): return None
        why = _("Complete your profile first: then you can search, send messages and call.")
        if request.headers.get("x-requested-with"):   # sent by a script (chat, voice notes, calls): answer in JSON
            return JsonResponse({"ok": False, "error": why, "url": reverse("m_setup")}, status=403)
        messages.info(request, why)
        return redirect("m_setup")


class LeavingAccountMiddleware:
    """An account waiting to be deleted (members/leaving.py) may still sign in, but the member pages, chats, likes and
    payments all lead to one page: the day it will be deleted and a "Keep my account" button. Nothing they do can
    reach other members in the meantime."""
    CLOSED = AccountTypeMiddleware.MEMBER_ONLY + ("/payments/pay/",)
    OPEN = AccountTypeMiddleware.OPEN + ("/account/deleting/",)

    def __init__(self, get_response): self.get_response = get_response

    def __call__(self, request):
        p = request.path
        if (p.startswith(self.CLOSED) and not p.startswith(self.OPEN) and request.user.is_authenticated and not request.user.is_staff
                and Member.objects.filter(user=request.user, status="deleting").exists()):
            from django.urls import reverse
            if request.method != "GET" or request.headers.get("x-requested-with"):   # a form or a script (chat, calls, likes)
                from django.http import JsonResponse
                from django.utils.translation import gettext as _
                return JsonResponse({"ok": False, "error": _("This account is waiting to be deleted."), "url": reverse("m_leaving")}, status=403)
            from django.shortcuts import redirect
            return redirect("m_leaving")
        return self.get_response(request)
