import secrets
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.db.models import Q
from django.urls import reverse
import calendar
from pathlib import Path
from datetime import timedelta
from django.utils import timezone
from .places import COUNTRIES

class SiteSetting(models.Model):
    """Everything editable in header/footer/hero lives here (no hardcoded text)."""
    brand = models.CharField(max_length=50, default="Sakinah")
    tagline = models.CharField(max_length=100, default="Pata Mwenza, Pata Utulivu")
    hero_title_1 = models.CharField(max_length=100, default="Find Someone Special.")
    hero_title_2 = models.CharField(max_length=100, default="Build a Marriage.")
    hero_text = models.CharField(max_length=250, default="Connect with verified people who are looking for meaningful relationships and marriage.")
    hero_quote = models.CharField(max_length=200, default="Zaidi ya uchumba, ni safari ya maisha na mwenye kheri.")
    hero_image = models.ImageField(upload_to="site/", blank=True)
    logo = models.ImageField(upload_to="site/logo/", blank=True)   # its own folder: logos are not watermarked
    premium_image = models.ImageField(upload_to="site/", blank=True, help_text=_("Couple photo on the Go Premium card"))
    advert_image = models.ImageField(upload_to="site/", blank=True, help_text=_("Photo on the Advertise Your Marriage Service card"))
    currency = models.CharField(max_length=10, default="TSh")
    offer_text = models.CharField(max_length=160, blank=True, help_text=_("Premium page special offer. Leave blank to hide the offer."))
    payment_instructions = models.TextField(blank=True, default="Lipa kwa M-Pesa, Mixx by Yas au Airtel Money, kisha weka namba ya muamala (transaction reference) hapa chini. Tutathibitisha malipo na kuwasha mpango wako.",
        help_text=_("Shown to members on the Membership page when they upgrade, e.g. your Lipa Namba / till number."))
    ad_payment_instructions = models.TextField(blank=True, default="Lipa kwa M-Pesa, Mixx by Yas au Airtel Money kwa namba yetu ya malipo (Lipa Namba), kisha weka namba ya simu uliyotumia na namba ya muamala hapa chini. Tutathibitisha malipo na tangazo lako litaanza kuonekana mara moja.",
        help_text=_("Shown to vendors when they pay for an advert, e.g. your Lipa Namba / till number."))
    days_per_month = models.PositiveSmallIntegerField(default=30, verbose_name=_("Days in one month"),
        help_text=_("How many days count as one month of membership or advertising. Use a small number like 3 while testing payments, then 30."))
    pesapal_ipn_id = models.CharField(max_length=64, blank=True, editable=False)   # filled in by core/pesapal.py
    pesapal_ipn_url = models.CharField(max_length=300, blank=True, editable=False)
    contact_email = models.EmailField(blank=True)
    contact_whatsapp = models.CharField(max_length=20, blank=True, help_text=_("WhatsApp number with country code, e.g. 255712345678"))
    @property
    def contact_url(self):
        digits = "".join(c for c in self.contact_whatsapp if c.isdigit())
        return f"https://wa.me/{digits}" if digits else (f"mailto:{self.contact_email}" if self.contact_email else "")
    class Meta: verbose_name = "Site setting"
    CACHE_KEY = "site-setting"
    @classmethod
    def load(cls):
        """Read on every page, so it is kept in the cache for a minute and refreshed as soon as it is saved."""
        from django.core.cache import cache
        obj = cache.get(cls.CACHE_KEY)
        if obj is None:
            obj = cls.objects.first() or cls()
            cache.set(cls.CACHE_KEY, obj, 60)
        return obj
    def save(self, *args, **kwargs):
        from django.core.cache import cache
        super().save(*args, **kwargs); cache.delete(self.CACHE_KEY)
    def delete(self, *args, **kwargs):
        from django.core.cache import cache
        cache.delete(self.CACHE_KEY); return super().delete(*args, **kwargs)
    def __str__(self): return self.brand

class Plan(models.Model):
    name = models.CharField(max_length=50)
    price = models.PositiveIntegerField(default=0)
    order = models.PositiveSmallIntegerField(default=0)
    tagline = models.CharField(max_length=100, blank=True)
    period = models.CharField(max_length=30, default="per month")
    features = models.TextField(blank=True, help_text=_("One feature per line. Start a line with - for a feature the plan does not include."))
    popular = models.BooleanField(default=False, verbose_name=_("Most popular"))
    icon = models.ImageField(upload_to="plans/", blank=True)
    daily_messages = models.IntegerField(default=0, verbose_name=_("Messages per day"),
                                         help_text=_("How many messages this plan may send in 24 hours. 0 = none, -1 = unlimited."))
    call_minutes = models.IntegerField(default=0, verbose_name=_("Call minutes per week"),
                                       help_text=_("Voice and video call minutes for each week of the plan. 0 = none, -1 = unlimited. "
                                                   "When they are used up the member cannot call until the next week starts; everything else keeps working."))
    @property
    def allowance_lines(self):
        """The daily messaging and call allowance, written out for the plan cards."""
        from django.utils.translation import gettext, ngettext
        n, mins = self.daily_messages, self.call_minutes
        msgs = (gettext("Start as many chats as you like") if n < 0 else
                ngettext("Start %(n)d new chat a day", "Start %(n)d new chats a day", n) % {"n": n} if n else gettext("Cannot start a chat"))
        if not n and not self.price:   # the free plan: a one-time taste once the 3-day trial is over (client's request)
            n = Member.FREE_MESSAGES
            msgs = ngettext("Free trial: %(n)d message", "Free trial: %(n)d messages", n) % {"n": n}
        free = 0
        if mins < 0: calls = gettext("Unlimited voice and video calls")
        elif mins: calls = ngettext("%(n)d minute of voice and video calls a week", "%(n)d minutes of voice and video calls a week", mins) % {"n": mins}
        elif not self.price:   # the free plan: a one-time taste of calls once the 3-day trial is over (client's request)
            free = Member.FREE_CALL_MINUTES
            calls = ngettext("Free trial: %(n)d minute of voice and video calls", "Free trial: %(n)d minutes of voice and video calls", free) % {"n": free}
        else: calls = gettext("No voice or video calls")
        return [(n != 0, msgs), (mins != 0 or free != 0, calls)]
    @property
    def feature_list(self):
        """Features as written by the admin. The starter wording is translated (core/content_strings.py); new wording shows as typed."""
        from django.utils.translation import gettext
        return self.allowance_lines + [(not l.startswith("-"), gettext(l.lstrip("-+ ").strip())) for l in self.features.splitlines() if l.strip()]
    class Meta: ordering = ["price", "order"]   # smallest to biggest: Free, Bronze, Silver, Gold, Tanzanite
    def __str__(self): return self.name

class PremiumPerk(models.Model):
    text = models.CharField(max_length=100)
    order = models.PositiveSmallIntegerField(default=0)
    class Meta: ordering = ["order"]
    def __str__(self): return self.text

class Member(models.Model):
    GENDER = [("F", _("Woman")), ("M", _("Man"))]
    RELIGION = [("Islam", _("Muislamu")), ("Christian", _("Mkristo"))]
    MARITAL = [("single", _("Single")), ("divorced", _("Divorced")), ("widowed", _("Widowed"))]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="member")
    name = models.CharField(max_length=80)
    age = models.PositiveSmallIntegerField()
    gender = models.CharField(max_length=1, choices=GENDER)
    # where they live: a country from core/places.py and its region (a Tanzanian region, or typed in for other countries)
    country = models.CharField(_("Country"), max_length=2, choices=COUNTRIES, default="TZ", db_index=True)
    city = models.CharField(max_length=60)
    occupation = models.CharField(max_length=80)
    education = models.CharField(max_length=80, blank=True)
    marital_status = models.CharField(max_length=10, choices=MARITAL, default="single")
    origin = models.CharField(max_length=40, default="Mtanzania")
    intention = models.CharField(max_length=60, default="Marriage-oriented")
    religion = models.CharField(max_length=30, choices=RELIGION, default="Islam")
    goal = models.CharField(max_length=160, blank=True, help_text=_("Lengo. Leave blank for the default text."))
    bio = models.TextField(max_length=600, blank=True)
    photo = models.ImageField(upload_to="members/", blank=True)
    phone = models.CharField(max_length=20, blank=True, help_text=_("WhatsApp number with country code, e.g. 255712345678"))
    whatsapp_ok = models.BooleanField(default=False, verbose_name=_("Allow WhatsApp messages"))
    verified = models.BooleanField(default=False)
    featured = models.BooleanField(default=False)
    compatibility = models.PositiveSmallIntegerField(default=80)
    joined = models.DateTimeField(default=timezone.now)
    profile_completed_at = models.DateTimeField(null=True, blank=True, editable=False,
        help_text=_("When the member first filled in every required part of the profile. Until then they cannot message, call or search."))
    last_seen = models.DateTimeField(null=True, blank=True)
    plan = models.ForeignKey("Plan", on_delete=models.SET_NULL, null=True, blank=True, related_name="members")
    PRACTICE = [("practising", _("Practising")), ("moderate", _("Moderately practising")), ("learning", _("Learning / revert")),
                ("baptised", _("Recently baptised"))]   # Christians only (client's request, Dec 2026)
    practice = models.CharField(max_length=12, choices=PRACTICE, default="practising", verbose_name=_("Religiosity"))
    headline = models.CharField(max_length=120, blank=True)
    birth_date = models.DateField(null=True, blank=True)
    interests = models.CharField(max_length=250, blank=True, help_text=_("Comma separated, e.g. Qur'an, Travel, Reading"))
    lifestyle = models.CharField(max_length=250, blank=True, help_text=_("Comma separated, e.g. Healthy lifestyle, Open-minded"))
    # privacy (Safety & Privacy page)
    VISIBILITY = [("all", _("All Members")), ("verified", _("Verified Members Only")), ("premium", _("Premium Members Only")), ("hidden", _("Hidden"))]
    MESSAGES_FROM = [("all", _("All Members")), ("verified", _("Verified Members Only")), ("matched", _("Matched Members Only"))]
    LOCATION_SHOW = [("city", _("City/Region Only")), ("country", _("Country Only"))]
    profile_visibility = models.CharField(max_length=10, choices=VISIBILITY, default="all")
    photo_visibility = models.CharField(max_length=10, choices=VISIBILITY[:3], default="all")
    show_online = models.BooleanField(default=True)
    thumb = models.ImageField(upload_to="members/thumbs/", blank=True,
                              help_text=_("A small copy of the photo, made automatically, for cards and avatars."))
    hide_face = models.BooleanField(_("Hide my face on new photos"), default=False,
                                    help_text=_("The member's choice when uploading: faces are covered with a soft blur before the photo is saved."))
    show_age = models.BooleanField(default=True)
    location_display = models.CharField(max_length=10, choices=LOCATION_SHOW, default="city")
    allow_messages_from = models.CharField(max_length=10, choices=MESSAGES_FROM, default="all")
    show_in_search = models.BooleanField(default=True)
    # notification preferences (Settings page)
    notify_messages = models.BooleanField(default=True)
    notify_likes = models.BooleanField(default=True)
    notify_matches = models.BooleanField(default=True)
    notify_events = models.BooleanField(default=True)
    notify_system = models.BooleanField(default=True)
    # each language in its own name, so a member can always find theirs; blank = not chosen, the site's language (English)
    LANGUAGES = [("", _("Default (English)"))] + list(settings.LANGUAGES)
    THEMES = [("light", _("Light Mode")), ("dark", _("Dark Mode"))]
    ui_language = models.CharField(max_length=2, choices=LANGUAGES, default="", blank=True, verbose_name=_("Language"))
    ui_theme = models.CharField(max_length=5, choices=THEMES, default="light", verbose_name=_("Theme"))
    likes_seen_at = models.DateTimeField(null=True, blank=True)
    # True unless we asked: signing up or changing the email sets it to False until the code or link is used
    email_verified = models.BooleanField(default=True, verbose_name=_("Email verified"))
    premium_until = models.DateField(null=True, blank=True)
    # call minutes: what the paid plan(s) gave since `calls_from` (seconds, -1 unlimited); calls placed since then use them up
    calls_from = models.DateTimeField(null=True, blank=True, editable=False)
    call_credit = models.IntegerField(default=0, editable=False)
    calls_out_noticed = models.BooleanField(default=False, editable=False)
    free_messages_used = models.PositiveSmallIntegerField(default=0, editable=False)   # of Member.FREE_MESSAGES
    plan_end_noticed = models.DateField(null=True, blank=True, editable=False)
    STATUS = [("active", _("Active")), ("rejected", _("Rejected")), ("suspended", _("Suspended")), ("deleting", _("Pending deletion"))]
    status = models.CharField(max_length=10, choices=STATUS, default="active", db_index=True,
                              help_text=_("Rejected and suspended members are hidden from everyone and cannot use the member area."))
    # "Delete my account": the account waits DELETE_AFTER_DAYS hidden from everyone, then purge_deleted_accounts removes it
    DELETE_AFTER_DAYS = 30
    delete_after = models.DateTimeField(null=True, blank=True, editable=False,
        help_text=_("When an account waiting for deletion is removed for good."))
    status_before_delete = models.CharField(max_length=10, blank=True, editable=False)
    # quick info and lifestyle
    height_cm = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name=_("Height (cm)"))
    body_type = models.CharField(max_length=40, blank=True)
    languages = models.CharField(max_length=120, default="Swahili, English", blank=True)
    workplace = models.CharField(max_length=120, blank=True)
    income_range = models.CharField(max_length=60, blank=True)
    smokes = models.BooleanField(default=False)
    drinks = models.BooleanField(default=False)
    willing_to_relocate = models.CharField(max_length=40, blank=True)
    food_preference = models.CharField(max_length=60, default="Halal", blank=True)
    hobbies = models.CharField(max_length=200, blank=True)
    exercise = models.CharField(max_length=60, blank=True)
    # religion and values
    prayer = models.CharField(max_length=80, blank=True)
    hijab = models.CharField(max_length=40, blank=True, verbose_name=_("Hijab / dress"))
    quran_reading = models.CharField(max_length=60, blank=True, verbose_name=_("Qur'an / scripture reading"))
    values = models.CharField(max_length=200, blank=True)
    # family
    father_status = models.CharField(max_length=40, blank=True)
    mother_status = models.CharField(max_length=40, blank=True)
    siblings = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name=_("Number of siblings"))
    family_type = models.CharField(max_length=40, blank=True)
    family_location = models.CharField(max_length=80, blank=True)
    about_family = models.CharField(max_length=200, blank=True)
    # partner preferences
    pref_age_min = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name=_("Preferred age from"))
    pref_age_max = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name=_("Preferred age to"))
    pref_marital = models.CharField(max_length=60, blank=True, verbose_name=_("Preferred marital status"))
    pref_location = models.CharField(max_length=80, blank=True, verbose_name=_("Preferred location"))
    pref_education = models.CharField(max_length=80, blank=True, verbose_name=_("Preferred education"))
    pref_occupation = models.CharField(max_length=80, blank=True, verbose_name=_("Preferred occupation"))
    pref_prayer = models.CharField(max_length=80, blank=True, verbose_name=_("Preferred prayer habit"))
    pref_values = models.CharField(max_length=200, blank=True, verbose_name=_("Preferred values"))
    pref_relocate = models.CharField(max_length=40, blank=True, verbose_name=_("Partner willing to relocate"))
    pref_more = models.CharField(max_length=200, blank=True, verbose_name=_("Additional preferences"))
    class Meta: ordering = ["-featured", "-verified", "-joined"]
    def __str__(self): return f"{self.name}, {self.age}"

    @property
    def seeking(self):
        from django.utils.translation import gettext
        return gettext("Mke wa Ndoa") if self.gender == "M" else gettext("Mume wa Ndoa")
    @property
    def marital(self):
        from django.utils.translation import gettext
        man = self.gender == "M"
        if self.marital_status == "divorced": return gettext("Ameachika")
        if self.marital_status == "widowed": return gettext("Mgane") if man else gettext("Mjane")
        return gettext("Hajaoa") if man else gettext("Hajaolewa")
    @property
    def goal_text(self):
        from django.utils.translation import gettext
        return self.goal or (gettext("Ndoa yenye utulivu, upendo, heshima na misingi ya Kiislamu.") if self.religion == "Islam"
                             else gettext("Ndoa yenye utulivu, upendo, heshima na misingi ya Kikristo."))
    @property
    def is_online(self): return bool(self.show_online and self.last_seen and timezone.now() - self.last_seen < timedelta(minutes=5))
    @property
    def photo_total(self):
        extra = getattr(self, "extra_photos", None)
        return int(bool(self.photo)) + (self.photos.count() if extra is None else extra)
    @property
    def whatsapp_url(self):
        digits = "".join(c for c in self.phone if c.isdigit())
        return f"https://wa.me/{digits}" if self.whatsapp_ok and digits else ""

    @property
    def pronoun(self): return "Her" if self.gender == "F" else "His"
    def same_gender(self, other):
        """Members only ever see the other gender (client's request, 29 Dec 2026): a man sees no man's account, a woman no woman's."""
        return other is not None and other.pk != self.pk and other.gender == self.gender
    @property
    def first_name(self): return (self.name.split() or [""])[0]
    @property
    def practice_label(self):
        from django.utils.translation import gettext
        if self.practice == "baptised": return gettext("Recently baptised Christian")
        if self.religion == "Islam":
            return {"practising": gettext("Practising Muslim"), "moderate": gettext("Moderately practising Muslim"),
                    "learning": gettext("Learning Muslim")}[self.practice]
        return {"practising": gettext("Practising Christian"), "moderate": gettext("Moderately practising Christian"),
                "learning": gettext("Learning Christian")}[self.practice]
    @property
    def interest_list(self): return [t.strip() for t in self.interests.split(",") if t.strip()]
    @property
    def lifestyle_list(self): return [t.strip() for t in self.lifestyle.split(",") if t.strip()]
    @property
    def location_text(self): return self.place if self.location_display == "city" else self.country_name
    @property
    def country_name(self):
        from .places import country_name
        return country_name(self.country)
    @property
    def place(self):
        """Region and country, e.g. "Nairobi, Kenya" (the region alone would leave people guessing the country)."""
        return f"{self.city}, {self.country_name}" if self.city else self.country_name
    @property
    def place_short(self):
        """For small cards: the region for Tanzanians, as before; region and country for everyone else."""
        return self.city if self.country == "TZ" else self.place
    def visible_to(self, viewer_member):
        """Profile visibility setting, as seen by another member (or None for staff / anonymous checks)."""
        v = self.profile_visibility
        if v == "all": return True
        if viewer_member is None: return False
        if v == "verified": return viewer_member.verified
        if v == "premium": return viewer_member.is_premium
        return False
    @property
    def code(self): return f"SKN-{self.joined:%Y}-{self.pk:04d}"
    @property
    def short_name(self):
        parts = self.name.split()
        return f"{parts[0]} {parts[1][0]}." if len(parts) > 1 else self.name
    @property
    def is_active_member(self): return self.status == "active"
    @property
    def is_leaving(self): return self.status == "deleting"
    def schedule_deletion(self):
        """Hide the account at once; it is removed for good DELETE_AFTER_DAYS later unless the member keeps it."""
        if not self.is_leaving: self.status_before_delete = self.status
        self.status = "deleting"
        self.delete_after = timezone.now() + timedelta(days=self.DELETE_AFTER_DAYS)
        self.save(update_fields=["status", "status_before_delete", "delete_after"])
    def cancel_deletion(self):
        """Keep the account: back to how it was (a suspended account stays suspended)."""
        if not self.is_leaving: return
        self.status = self.status_before_delete or "active"
        self.status_before_delete, self.delete_after = "", None
        self.save(update_fields=["status", "status_before_delete", "delete_after"])
    def can_message(self, sender_member):
        if self.status != "active": return False
        rule = self.allow_messages_from
        if rule == "all": return True
        if sender_member is None: return False
        if rule == "verified": return sender_member.verified
        return Like.objects.filter(user=self.user, member=sender_member).exists() if self.user_id else False
    def save(self, *args, **kwargs):
        if self.birth_date:
            t = timezone.localdate(); b = self.birth_date
            self.age = t.year - b.year - ((t.month, t.day) < (b.month, b.day))
        super().save(*args, **kwargs)
        self.make_thumb()

    def make_thumb(self):
        """Keep a small copy beside the photo: a card or an avatar should not fetch a full-size picture."""
        from django.core.files.base import ContentFile
        from .images import thumbnail
        if not self.photo:
            if self.thumb: Member.objects.filter(pk=self.pk).update(thumb=""); self.thumb = ""
            return
        want = f"{Path(self.photo.name).stem}.jpg"
        if self.thumb and Path(self.thumb.name).name == want: return      # already made for this photo
        try: data = self.photo.read()
        except Exception: return                                          # the file is gone; the card falls back to the photo
        finally:
            try: self.photo.close()
            except Exception: pass
        small = thumbnail(data)
        if small is None: return                                          # the photo is already small enough
        self.thumb.save(want, ContentFile(small), save=False)
        Member.objects.filter(pk=self.pk).update(thumb=self.thumb.name)

    @property
    def card_photo(self):
        """The picture to show where it appears small: the thumbnail when there is one."""
        return self.thumb or self.photo
    @property
    def is_premium(self): return bool(self.plan_id and self.premium_until and self.premium_until >= timezone.localdate())

    # every new account gets a free trial (from the day its profile is complete): unlimited messages with up to TRIAL_PARTNERS people it writes to first,
    # and TRIAL_CALL_MINUTES of voice and video calls each day; when it ends the member is asked to choose a package
    TRIAL_DAYS, TRIAL_PARTNERS, TRIAL_CALL_MINUTES = 3, 5, 60   # 3 days (client's request, 29 Dec 2026; it was 7)
    # after the trial, a member without a paid plan still gets FREE_CALL_MINUTES of calls and FREE_MESSAGES messages once,
    # ever: they do not come back (client's request, 29 Dec 2026)
    FREE_CALL_MINUTES, FREE_MESSAGES = 10, 10
    @property
    def profile_complete(self): return self.profile_completed_at is not None
    @property
    def trial_ends(self):
        """The trial starts once the profile is complete, so the days aren't spent filling it in."""
        return self.profile_completed_at + timedelta(days=self.TRIAL_DAYS) if self.profile_completed_at else None
    @property
    def on_trial(self): return bool(self.trial_ends) and not self.is_premium and timezone.now() < self.trial_ends
    @property
    def trial_over(self): return bool(self.trial_ends) and not self.is_premium and timezone.now() >= self.trial_ends
    @property
    def trial_days_left(self): return max(0, -(-(self.trial_ends - timezone.now()) // timedelta(days=1))) if self.on_trial else 0
    def partners_started(self):
        """Ids of the members this member wrote to first (each costs one of the trial's partners)."""
        if not self.user_id: return set()
        return set(Message.objects.filter(sender_id=self.user_id, opens=True).values_list("to_id", flat=True))
    @property
    def trial_partners_left(self): return max(0, self.TRIAL_PARTNERS - len(self.partners_started()))

    @property
    def quota_plan(self):
        """The plan whose daily allowance applies right now - a lapsed plan counts as none."""
        return self.plan if self.is_premium else None

    def allowance(self, field):
        """How much of `field` this member's plan allows in 24 hours (-1 means unlimited)."""
        if self.on_trial: return -1 if field == "daily_messages" else 0
        plan = self.quota_plan
        return getattr(plan, field) if plan else 0

    def used_today(self, field="daily_messages"):
        """How many new chats were started since midnight (the daily message allowance)."""
        if not self.user_id: return 0
        since = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
        return Message.objects.filter(sender_id=self.user_id, kind="text", opens=True, created__gte=since).count()

    def left_today(self, field="daily_messages"):
        """What is left of the daily allowance: -1 for unlimited, never below 0."""
        if self.on_trial and field == "daily_messages": return self.trial_partners_left
        allowed = self.allowance(field)
        return -1 if allowed < 0 else max(0, allowed - self.used_today(field))

    @property
    def free_calls(self):
        """The one-time free call minutes: the trial is over and there is no paid plan."""
        return self.trial_over

    @property
    def free_messages_left(self):
        """The one-time free messages still unused (0 while on the trial or a paid plan)."""
        return max(0, self.FREE_MESSAGES - self.free_messages_used) if self.trial_over else 0

    def needs_free_message(self, other):
        """True when writing to `other` now spends one of the free messages: no plan, and not an answer the reply rule allows."""
        if not self.trial_over or self.allowance("daily_messages") != 0: return False
        sent, got = Message.thread_counts(self.user, other)
        return not ((sent or got) and sent < got)

    def spend_free_message(self):
        type(self).objects.filter(pk=self.pk).update(free_messages_used=models.F("free_messages_used") + 1)
        self.free_messages_used += 1

    CALL_WEEK = timedelta(days=7)

    def call_period(self):
        """(since, seconds allowed) for calls right now: (None, 0) for none, (None, -1) for unlimited.
        Paid plans give their minutes each week (client's request, Dec 2026); unused minutes do not carry over."""
        if self.on_trial:   # an hour a day, starting again each midnight
            midnight = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
            return max(midnight, self.joined), self.TRIAL_CALL_MINUTES * 60
        plan = self.quota_plan
        if plan is None:
            return (self.trial_ends, self.FREE_CALL_MINUTES * 60) if self.free_calls else (None, 0)
        if not plan.call_minutes: return None, 0
        if plan.call_minutes < 0: return None, -1
        now, week = timezone.now(), self.CALL_WEEK
        if self.calls_from and self.calls_from <= now:   # weeks counted from the day the plan was bought
            return self.calls_from + week * ((now - self.calls_from) // week), plan.call_minutes * 60
        # the plan was given by hand in the dashboard: weeks counted back from the day it ends
        from datetime import datetime, time
        end = timezone.make_aware(datetime.combine(self.premium_until + timedelta(days=1), time.min))
        return end - week * -(-(end - now) // week), plan.call_minutes * 60

    @property
    def calls_back_at(self):
        """When a paid plan's weekly call minutes start again (None when they don't)."""
        since, allowed = self.call_period()
        if allowed <= 0 or since is None or self.on_trial or not self.is_premium: return None
        return since + self.CALL_WEEK

    @property
    def call_allowance(self): return self.call_period()[1]

    def call_seconds_used(self, since=None):
        if not self.user_id: return 0
        since = since or self.call_period()[0]
        if since is None: return 0
        mine = Call.objects.filter(caller_id=self.user_id, created__gte=since)       # only calls you place cost you time
        spent = mine.aggregate(n=models.Sum("billed_seconds"))["n"] or 0
        live = mine.filter(status="accepted").first()
        return spent + (live.seconds if live else 0)

    @property
    def messages_left(self): return self.left_today("daily_messages")
    @property
    def call_seconds_left(self):
        """Call time left on the plan: -1 for unlimited, never below 0."""
        since, allowed = self.call_period()
        return allowed if allowed <= 0 else max(0, allowed - self.call_seconds_used(since))
    @property
    def call_minutes_left(self):
        left = self.call_seconds_left
        return left if left <= 0 else (left + 59) // 60
    @property
    def can_send_messages(self): return self.messages_left != 0
    @property
    def can_call(self): return self.call_seconds_left != 0

class MemberPhoto(models.Model):
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="members/")
    order = models.PositiveSmallIntegerField(default=0)
    class Meta: ordering = ["order", "pk"]

class Like(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="likes")
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="likes")
    created = models.DateTimeField(auto_now_add=True)
    class Meta: constraints = [models.UniqueConstraint(fields=["user", "member"], name="unique_like")]
    def __str__(self): return f"{self.user} -> {self.member}"

class ServiceCategory(models.Model):
    name = models.CharField(max_length=60)
    slug = models.SlugField(unique=True)
    blurb = models.CharField(max_length=80)
    image = models.ImageField(upload_to="services/", blank=True)
    button_label = models.CharField(max_length=30, default="View Advert")
    order = models.PositiveSmallIntegerField(default=0)
    class Meta: ordering = ["order"]; verbose_name_plural = "Service categories"
    def __str__(self): return self.name

class EventCategory(models.Model):
    name = models.CharField(max_length=60)
    slug = models.SlugField(unique=True)
    order = models.PositiveSmallIntegerField(default=0)
    class Meta: ordering = ["order"]; verbose_name_plural = "Event categories"
    def __str__(self): return self.name

class Event(models.Model):
    title = models.CharField(max_length=120)
    category = models.ForeignKey(EventCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name="events")
    date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    city = models.CharField(max_length=60)
    description = models.CharField(max_length=200, blank=True)
    image = models.ImageField(upload_to="events/", blank=True)
    attendees = models.PositiveIntegerField(default=0, help_text=_("People already going before online registration (e.g. walk-ins)."))
    capacity = models.PositiveIntegerField(null=True, blank=True, help_text=_("Number of seats. Leave blank for no limit."))
    tags = models.CharField(max_length=120, blank=True, help_text=_("Comma separated, e.g. Seminar, Education"))
    @property
    def tag_list(self): return [t.strip() for t in self.tags.split(",") if t.strip()]
    @property
    def seats_left(self): return None if self.capacity is None else max(self.capacity - self.going, 0)
    class Meta: ordering = ["date"]
    def __str__(self): return self.title
    @property
    def going(self):
        n = getattr(self, "reg_count", None)
        return self.attendees + (self.registrations.count() if n is None else n)

class FeatureStrip(models.Model):
    """Bottom icon strip on home."""
    title = models.CharField(max_length=50)
    text = models.CharField(max_length=80)
    icon = models.CharField(max_length=30, default="heart")
    order = models.PositiveSmallIntegerField(default=0)
    class Meta: ordering = ["order"]

class Message(models.Model):
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_messages")
    to = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="inbox")
    body = models.TextField(max_length=1000, blank=True)
    image = models.ImageField(upload_to="messages/", blank=True)
    audio = models.FileField(upload_to="voice/", blank=True, help_text=_("Voice note"))
    duration = models.PositiveSmallIntegerField(default=0, help_text=_("Voice note length in seconds"))
    kind = models.CharField(max_length=5, default="text", choices=[("text", _("Message")), ("call", _("Call log"))])
    opens = models.BooleanField(default=False, help_text=_("This message started the conversation, so it counts against the sender's daily allowance."))
    created = models.DateTimeField(auto_now_add=True)
    read = models.BooleanField(default=False)
    class Meta: ordering = ["created"]
    @classmethod
    def thread_counts(cls, sender_user, other):
        """(sent, received) real messages between these two - call logs don't count as talking."""
        mine = getattr(sender_user, "member", None)
        sent = cls.objects.filter(sender=sender_user, to=other, kind="text").count()
        got = cls.objects.filter(sender=other.user, to=mine, kind="text").count() if other.user_id and mine else 0
        return sent, got

    @classmethod
    def starts_conversation(cls, sender_user, other):
        """True when nobody has written yet: only the first message costs the sender an allowance."""
        return cls.thread_counts(sender_user, other) == (0, 0)

    @property
    def preview(self):
        """Short text for conversation lists."""
        if self.body: return self.body
        if self.audio: return f"🎤 Voice message ({self.duration // 60}:{self.duration % 60:02d})"
        return "📷 Photo" if self.image else ""
    def __str__(self): return f"{self.sender} -> {self.to}: {self.body[:30]}"


class EventRegistration(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="registrations")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="event_registrations")
    created = models.DateTimeField(auto_now_add=True)
    class Meta: constraints = [models.UniqueConstraint(fields=["event", "user"], name="unique_event_registration")]

class Shortlist(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="shortlist")
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="shortlisted_by")
    created = models.DateTimeField(auto_now_add=True)
    class Meta: constraints = [models.UniqueConstraint(fields=["user", "member"], name="unique_shortlist")]

class Report(models.Model):
    REASONS = [("fake", _("Fake profile")), ("rude", _("Rude or offensive")), ("scam", _("Scam or asking for money")), ("other", _("Other"))]
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reports")
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="reports")
    reason = models.CharField(max_length=10, choices=REASONS)
    details = models.TextField(max_length=1000, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    resolved = models.BooleanField(default=False)
    def __str__(self): return f"{self.member} ({self.get_reason_display()})"

# ----- marriage services marketplace -----
class Vendor(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    logo = models.ImageField(upload_to="vendors/", blank=True)
    city = models.CharField(max_length=60)
    verified = models.BooleanField(default=False)
    member_since = models.DateField(default=timezone.now)
    phone = models.CharField(max_length=20, blank=True)
    why_choose = models.TextField(blank=True, help_text=_("One reason per line."))
    def __str__(self): return self.name
    @property
    def reasons(self):
        from .models_honeymoon import tline
        return [tline(l.strip()) for l in self.why_choose.splitlines() if l.strip()]

class AdvertQuerySet(models.QuerySet):
    def live(self):
        """Shown on the site: switched on, and its paid period (if it has one) not over."""
        return self.filter(active=True).filter(models.Q(expires__isnull=True) | models.Q(expires__gte=timezone.localdate()))

class Advert(models.Model):
    objects = AdvertQuerySet.as_manager()
    category = models.ForeignKey(ServiceCategory, on_delete=models.CASCADE, related_name="adverts")
    vendor = models.ForeignKey(Vendor, on_delete=models.CASCADE, related_name="adverts")
    title = models.CharField(max_length=120)
    slug = models.SlugField(unique=True)
    city = models.CharField(max_length=60)
    image = models.ImageField(upload_to="adverts/", blank=True)
    price = models.PositiveIntegerField(default=0)
    price_unit = models.CharField(max_length=40, default="Per Event / Day")
    negotiable = models.BooleanField(default=False)
    featured = models.BooleanField(default=False)
    description = models.TextField(blank=True)
    highlights = models.TextField(blank=True, help_text=_("One per line as icon|text, e.g. people|Up to 300 Guests. Icons: people, parking, snow, food, camera, star."))
    includes = models.TextField(blank=True, help_text=_("Package includes, one per line."))
    extras = models.TextField(blank=True, help_text=_("Optional additional services, one per line."))
    availability = models.CharField(max_length=200, blank=True)
    details = models.TextField(blank=True, help_text=_("Extra details, one per line as Label|Value."))
    map_query = models.CharField(max_length=160, blank=True, help_text=_("Address used for the map, e.g. Kariakoo, Dar es Salaam"))
    video_url = models.URLField(_("Video link"), blank=True, help_text=_("A YouTube, TikTok, Instagram or Facebook video."))
    link = models.CharField(_("Website or WhatsApp"), max_length=300, blank=True, help_text=_("A website address, or a WhatsApp number."))
    views = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)
    expires = models.DateField(null=True, blank=True, help_text=_("Last day on the site. Leave empty for no end date."))
    package = models.ForeignKey("core.AdPackage", on_delete=models.SET_NULL, null=True, blank=True, related_name="adverts")
    created = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-featured", "-created"]
    def __str__(self): return self.title
    @property
    def is_live(self): return self.active and (self.expires is None or self.expires >= timezone.localdate())
    def _lines(self, text):
        from .models_honeymoon import tline
        return [tline(l.strip()) for l in text.splitlines() if l.strip()]
    @property
    def highlight_list(self): return [(l.split("|", 1) + [""])[:2] if "|" in l else ["star", l] for l in self._lines(self.highlights)]
    @property
    def include_list(self): return self._lines(self.includes)
    @property
    def extra_list(self): return self._lines(self.extras)
    @property
    def detail_list(self): return [l.split("|", 1) for l in self._lines(self.details) if "|" in l]
    @property
    def link_target(self):
        """The link as a real address: a phone number becomes a WhatsApp chat."""
        from .links import as_url
        return as_url(self.link)
    @property
    def is_whatsapp(self): return "wa.me/" in self.link_target
    @property
    def whatsapp_url(self):
        """A WhatsApp chat with the vendor's phone number (packages with a website / WhatsApp link)."""
        from .links import as_url
        url = as_url(self.vendor.phone) if self.vendor_id and self.vendor.phone else ""
        return url if "wa.me/" in url else ""
    @property
    def youtube_id(self):
        """The YouTube video id, so the video can play on the advert page; other sites get a link."""
        import re
        m = re.search(r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/|live/)|youtu\.be/)([\w-]{11})", self.video_url or "")
        return m.group(1) if m else ""

class AdvertPhoto(models.Model):
    advert = models.ForeignKey(Advert, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="adverts/")
    order = models.PositiveSmallIntegerField(default=0)
    class Meta: ordering = ["order", "pk"]

class AdvertReview(models.Model):
    advert = models.ForeignKey(Advert, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="advert_reviews")
    rating = models.PositiveSmallIntegerField(choices=[(i, i) for i in range(1, 6)])
    comment = models.TextField(max_length=1000, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created"]
        constraints = [models.UniqueConstraint(fields=["advert", "user"], name="unique_advert_review")]

class Wishlist(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wishlist")
    advert = models.ForeignKey(Advert, on_delete=models.CASCADE, related_name="wishlisted_by")
    created = models.DateTimeField(auto_now_add=True)
    class Meta: constraints = [models.UniqueConstraint(fields=["user", "advert"], name="unique_wishlist")]

class Inquiry(models.Model):
    KINDS = [("availability", _("Check availability")), ("inquiry", _("Inquiry"))]
    advert = models.ForeignKey(Advert, on_delete=models.CASCADE, related_name="inquiries")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    kind = models.CharField(max_length=12, choices=KINDS, default="inquiry")
    name = models.CharField(max_length=80)
    phone = models.CharField(max_length=20)
    event_date = models.DateField(null=True, blank=True)
    guests = models.PositiveIntegerField(null=True, blank=True)
    message = models.TextField(max_length=1000, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    handled = models.BooleanField(default=False)
    class Meta: ordering = ["-created"]; verbose_name_plural = "Inquiries"
    def __str__(self): return f"{self.name} - {self.advert}"

# ----- articles -----
class ArticleCategory(models.Model):
    name = models.CharField(max_length=60)
    slug = models.SlugField(unique=True)
    icon = models.CharField(max_length=30, default="book")
    order = models.PositiveSmallIntegerField(default=0)
    class Meta: ordering = ["order"]; verbose_name_plural = "Article categories"
    def __str__(self): return self.name

class Article(models.Model):
    title = models.CharField(max_length=160)
    slug = models.SlugField(unique=True, max_length=180)
    category = models.ForeignKey(ArticleCategory, on_delete=models.SET_NULL, null=True, related_name="articles")
    author = models.CharField(max_length=80, default="Sakinah Team")
    image = models.ImageField(upload_to="articles/", blank=True)
    excerpt = models.CharField(max_length=240)
    body = models.TextField()
    tags = models.CharField(max_length=200, blank=True, help_text=_("Comma separated, e.g. Nikah, Communication"))
    published = models.DateField(default=timezone.now)
    featured = models.BooleanField(default=False)
    views = models.PositiveIntegerField(default=0)
    class Meta: ordering = ["-published", "-pk"]
    def __str__(self): return self.title
    def get_absolute_url(self): return reverse("article", args=[self.slug])
    @property
    def tag_list(self): return [t.strip() for t in self.tags.split(",") if t.strip()]

class ArticleComment(models.Model):
    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="comments")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    body = models.TextField(max_length=1000)
    created = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["created"]


# ----- payments, notifications and admin communications -----
class Payment(models.Model):
    KINDS = [("premium", _("Premium plan")), ("advert", _("Advert listing")), ("banner", _("Banner advert")), ("event", _("Event registration")), ("membership", _("Membership fee")), ("other", _("Other"))]
    GATEWAYS = [("pesapal", _("Pesapal")), ("mpesa", _("M-Pesa")), ("mixx", _("Mixx by Yas")), ("airtel", _("Airtel Money")), ("selcom", _("Selcom")), ("pesapal", _("Pesapal")),
                ("dpo", _("DPO")), ("card", _("Visa / Mastercard")), ("paypal", _("PayPal")), ("bank", _("Bank transfer")), ("cash", _("Cash"))]
    STATUS = [("pending", _("Pending")), ("completed", _("Completed")), ("failed", _("Failed")), ("refunded", _("Refunded"))]
    invoice_no = models.CharField(max_length=20, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="payments")
    payer_name = models.CharField(max_length=100)
    payer_phone = models.CharField(max_length=20, blank=True)
    kind = models.CharField(max_length=12, choices=KINDS, default="premium")
    plan = models.ForeignKey(Plan, on_delete=models.SET_NULL, null=True, blank=True)
    months = models.PositiveSmallIntegerField(default=1)
    description = models.CharField(max_length=160, blank=True)
    amount = models.PositiveIntegerField()
    gateway = models.CharField(max_length=10, choices=GATEWAYS, default="mpesa")
    reference = models.CharField(max_length=60, blank=True, help_text=_("Transaction / receipt number from the gateway"))
    status = models.CharField(max_length=10, choices=STATUS, default="completed")
    created = models.DateTimeField(default=timezone.now)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    ad_order = models.ForeignKey("core.AdOrder", on_delete=models.SET_NULL, null=True, blank=True, related_name="payments")
    banner_order = models.ForeignKey("core.BannerOrder", on_delete=models.SET_NULL, null=True, blank=True, related_name="payments")
    tracking_id = models.CharField(max_length=64, blank=True, db_index=True, help_text=_("Pesapal's order tracking id."))
    checkout_url = models.URLField(max_length=500, blank=True, editable=False, help_text=_("Pesapal's payment page, shown inside our own checkout page."))
    pay_method = models.CharField(max_length=40, blank=True, help_text=_("How the payer paid inside Pesapal, e.g. M-Pesa or Visa."))
    class Meta: ordering = ["-created", "-pk"]
    def __str__(self): return f"{self.invoice_no} {self.payer_name} {self.amount}"

    def save(self, *args, **kwargs):
        if not self.invoice_no:
            year = self.created.year
            last = Payment.objects.filter(invoice_no__startswith=f"INV-{year}-").order_by("-invoice_no").values_list("invoice_no", flat=True).first()
            self.invoice_no = f"INV-{year}-{int(last.rsplit('-', 1)[1]) + 1 if last else 1:03d}"
        super().save(*args, **kwargs)

    def activate(self):
        """Give the payer's member profile the paid plan, extending any time they still have."""
        member = getattr(self.user, "member", None) if self.user_id else None
        if self.status != "completed" or self.kind != "premium" or not self.plan_id or member is None: return False
        start = max(member.premium_until or timezone.localdate(), timezone.localdate())
        per = SiteSetting.load().days_per_month
        if per == 30:   # real months: same day next month
            y, m = divmod(start.month - 1 + self.months, 12)
            y, m = start.year + y, m + 1
            end = start.replace(year=y, month=m, day=min(start.day, calendar.monthrange(y, m)[1]))
        else:           # testing: a "month" is a few days, so an ending plan is quick to see
            end = start + timedelta(days=per * self.months)
        mins = self.plan.call_minutes
        if not (member.is_premium and member.calls_from):   # a new plan: its call weeks start now; renewing keeps the same weeks
            member.calls_from = timezone.now()
        member.call_credit = -1 if mins < 0 else mins * 60   # the weekly minutes (kept for reports; call_period reads the plan)
        member.plan, member.premium_until = self.plan, end
        member.calls_out_noticed, member.plan_end_noticed = False, None
        member.save(update_fields=["plan", "premium_until", "calls_from", "call_credit", "calls_out_noticed", "plan_end_noticed"])
        return True

class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=120)
    body = models.TextField(max_length=2000, blank=True)
    link = models.CharField(max_length=200, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    read = models.BooleanField(default=False)
    class Meta: ordering = ["-created"]
    def __str__(self): return self.title

class MessageTemplate(models.Model):
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=140, blank=True)
    subject = models.CharField(max_length=150)
    body = models.TextField(help_text=_("You can use {name} for the member's name."))
    icon = models.CharField(max_length=30, default="mail")
    color = models.CharField(max_length=10, default="#2546a8")
    order = models.PositiveSmallIntegerField(default=0)
    class Meta: ordering = ["order", "pk"]
    def __str__(self): return self.name

class Broadcast(models.Model):
    CHANNELS = [("email", _("Email")), ("inapp", _("In-App Message")), ("notification", _("Notification"))]
    STATUS = [("draft", _("Draft")), ("sent", _("Sent"))]
    channel = models.CharField(max_length=12, choices=CHANNELS)
    subject = models.CharField(max_length=150)
    body = models.TextField()
    filters = models.JSONField(default=dict, blank=True)
    recipients = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=6, choices=STATUS, default="draft")
    created = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    class Meta: ordering = ["-created"]
    def __str__(self): return self.subject


# ----- member area -----
class ProfileView(models.Model):
    viewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile_views_made")
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="profile_views")
    created = models.DateTimeField(default=timezone.now)
    class Meta: ordering = ["-created"]

class DailyPick(models.Model):
    """The people one member may discover on one day (client's request, Dec 2026; members/daily.py): DAILY random people
    a day, the same ones all day, never the same person twice until everyone has been shown once."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="daily_picks")
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="+")
    day = models.DateField(db_index=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "member"], name="unique_daily_pick")]
        indexes = [models.Index(fields=["user", "day"], name="core_dailyp_user_id_day_idx")]

class Block(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocks")
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="blocked_by")
    created = models.DateTimeField(auto_now_add=True)
    class Meta: constraints = [models.UniqueConstraint(fields=["user", "member"], name="unique_block")]

class ConversationState(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversation_states")
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="+")
    favorite = models.BooleanField(default=False)
    archived = models.BooleanField(default=False)
    class Meta: constraints = [models.UniqueConstraint(fields=["user", "member"], name="unique_conversation_state")]

class EventSave(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_events")
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="saves")
    class Meta: constraints = [models.UniqueConstraint(fields=["user", "event"], name="unique_event_save")]

class SearchLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="searches")
    summary = models.CharField(max_length=200)
    results = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-created"]

def _ticket_token(): return secrets.token_urlsafe(18)

class SupportTicket(models.Model):
    """A problem, question or suggestion for the team. Anyone can open one, with or without an account (core/views_support.py);
    the private link (token) lets a visitor follow it and reply without signing in."""
    PUBLIC_KINDS = [("problem", _("Problem")), ("question", _("Question")), ("suggestion", _("Suggestion")), ("complaint", _("Complaint")),
                    ("payment", _("Payment"))]
    KINDS = PUBLIC_KINDS + [("contact", _("Message to support")), ("ticket", _("Technical ticket")), ("report", _("Report an issue")),
             ("verification", _("Verification request")), ("feedback", _("Feedback")), ("discount", _("Discount code")), ("chat", _("Live chat request"))]
    STATUS = [("open", _("New")), ("progress", _("In progress")), ("answered", _("Answered")), ("closed", _("Closed"))]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="tickets")
    kind = models.CharField(max_length=12, choices=KINDS, default="question")
    name = models.CharField(_("Full name"), max_length=100, blank=True)
    email = models.EmailField(_("Email"), blank=True)
    phone = models.CharField(_("Phone number"), max_length=20, blank=True)
    subject = models.CharField(_("Subject"), max_length=150)
    message = models.TextField(_("Message"), max_length=3000)
    attachment = models.FileField(_("Attachment"), upload_to="support/", blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="open", db_index=True)
    token = models.CharField(max_length=32, unique=True, default=_ticket_token, editable=False)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    reply = models.TextField(blank=True, help_text=_("Answer from the support team; the member sees it as a notification."))   # older single answers
    replied_at = models.DateTimeField(null=True, blank=True)
    class Meta: ordering = ["-created"]
    def __str__(self): return f"{self.number}: {self.subject}"
    @property
    def number(self): return f"TKT-{self.pk or 0:05d}"
    def get_absolute_url(self): return reverse("ticket", args=[self.token])
    @property
    def who(self):
        """The name to show for the person who opened it."""
        if self.name: return self.name
        u = self.user
        if u is None: return ""
        m = getattr(u, "member", None) or getattr(u, "advertiser", None)
        return getattr(m, "name", "") or getattr(m, "full_name", "") or u.get_full_name() or u.get_username()
    @property
    def contact_email(self): return self.email or (self.user.email if self.user_id else "")
    @property
    def contact_phone(self):
        if self.phone or not self.user_id: return self.phone
        m = getattr(self.user, "member", None) or getattr(self.user, "advertiser", None)
        return getattr(m, "phone", "") or ""

class TicketReply(models.Model):
    """One message in a ticket's conversation, from the team (staff=True) or from the person who opened it."""
    ticket = models.ForeignKey(SupportTicket, on_delete=models.CASCADE, related_name="replies")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    staff = models.BooleanField(default=False)
    body = models.TextField(_("Message"), max_length=3000)
    attachment = models.FileField(_("Attachment"), upload_to="support/", blank=True)
    created = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["created"]


# ---- keep the cached admin badge counts honest: a new or answered ticket, report or inquiry refreshes them at once ----
from django.db.models.signals import post_delete, post_save  # noqa: E402
from django.dispatch import receiver  # noqa: E402

from .models_calls import Call, CallSignal  # noqa: E402,F401
from .models_honeymoon import Booking, Destination, HoneymoonSave, Package, PackagePhoto, PackageReview  # noqa: E402,F401
from .models_ads import AdOrder, AdPackage, Advertiser  # noqa: E402,F401
from .models_banners import BannerOrder, BannerSlot  # noqa: E402,F401

@receiver([post_save, post_delete], sender=Booking)
@receiver([post_save, post_delete], sender=SupportTicket)
@receiver([post_save, post_delete], sender=Report)
@receiver([post_save, post_delete], sender=Inquiry)
@receiver([post_save, post_delete], sender=AdOrder)
def _refresh_admin_badges(**kwargs):
    from django.core.cache import cache
    cache.delete("admin-badges")


class EmailVerification(models.Model):
    """A 6-digit code and a one-click link, sent to an email address to prove it belongs to the member (core/verify.py)."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="email_verifications")
    email = models.EmailField()
    code_hash = models.CharField(max_length=128)
    token = models.CharField(max_length=48, unique=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    used = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-created"]
    def __str__(self): return f"{self.email} ({'used' if self.used else 'open'})"
    @property
    def expired(self): return self.created < timezone.now() - timedelta(hours=24)


class ProfileChange(models.Model):
    """A change a member made to a locked part of the profile (name, age, photo...). It waits here and the profile keeps
    showing the old value until an admin approves it (core/profile_changes.py). This stops people quietly rewriting who
    they are after talking to others."""
    STATUS = [("pending", _("Pending")), ("approved", _("Approved")), ("rejected", _("Rejected"))]
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="changes")
    field = models.CharField(max_length=40)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)
    new_photo = models.ImageField(upload_to="members/pending/", blank=True)
    reason = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="pending", db_index=True)
    created = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=300, blank=True)
    class Meta: ordering = ["-created"]
    def __str__(self): return f"{self.member} {self.field} ({self.status})"
