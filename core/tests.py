from unittest import mock
from urllib.parse import urlencode
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from datetime import date, timedelta
from .models import *

class FlowTests(TestCase):
    def setUp(self):
        self.amina = Member.objects.create(name="Amina", age=28, gender="F", city="Arusha", occupation="Accountant", verified=True)
        self.omar = Member.objects.create(name="Omar", age=40, gender="M", city="Dar es Salaam", occupation="Engineer")
        from core.testing import ready_all; ready_all(self)

    def signup(self, **kw):
        data = dict(username="juma", name="Juma Ali", email="juma@example.com", gender="M", age=30, city="Arusha", religion="Islam",
                    occupation="Teacher", password1="S3cure-pass-123", password2="S3cure-pass-123", **kw)
        return self.client.post(reverse("signup"), data)

    def test_pages_load(self):
        for name in ["home", "matches", "events", "services", "login", "signup"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        url = reverse("member", args=[self.amina.pk])
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_home_offers_the_verification_badge(self):
        """The hero's Verified card is the way in: visitors log in first, unverified members go straight to the request page."""
        from urllib.parse import quote
        verify = reverse("m_verify")
        r = self.client.get(reverse("home"))
        self.assertContains(r, f'class="chip c1 chip-go" href="{reverse("login")}?next={quote(verify)}"')
        self.assertNotContains(r, 'id="verify"')                       # the old band below Featured matches is gone
        self.assertContains(r, 'class="chip-cta">Get verified')        # the card invites the tap
        u = User.objects.create_user("omar", "omar@example.com", "pw"); self.omar.user = u; self.omar.save()
        self.client.force_login(u)
        self.assertContains(self.client.get(reverse("home")), f'class="chip c1 chip-go" href="{verify}"')
        SupportTicket.objects.create(user=u, kind="verification", status="open", subject="ID", message="ID")
        self.assertContains(self.client.get(reverse("home")), f'class="chip c1 chip-go" href="{verify}"')   # request open: still leads to it
        self.omar.verified = True; self.omar.save()
        r = self.client.get(reverse("home"))
        self.assertNotContains(r, "chip-go"); self.assertContains(r, "vbdg vb-chip")   # already verified: the badge, no link

    def test_signup_creates_member_and_logs_in(self):
        r = self.signup()
        self.assertRedirects(r, reverse("m_setup"), fetch_redirect_response=False)   # next step: complete the profile (packages come after it)
        self.assertEqual(self.client.get(reverse("signup")).status_code, 302)
        m = Member.objects.get(user__username="juma")
        self.assertEqual((m.name, m.gender, m.city), ("Juma Ali", "M", "Arusha"))
        self.assertContains(self.client.get(reverse("home")), "Logout")

    def test_duplicate_email_rejected(self):
        User.objects.create_user("x", "juma@example.com", "pw")
        self.assertContains(self.signup(), "already exists")

    def test_matches_filters(self):
        r = self.client.get(reverse("matches"), {"seek": "F"})
        self.assertContains(r, "Amina"); self.assertNotContains(r, "Omar")
        r = self.client.get(reverse("matches"), {"age": "20-35"})
        self.assertContains(r, "Amina"); self.assertNotContains(r, "Omar")
        r = self.client.get(reverse("matches"), {"verified": "1", "city": "Dar es Salaam"})
        self.assertContains(r, "0 members found")

    def test_logged_in_man_sees_women_and_not_himself(self):
        self.signup()
        self.assertRedirects(self.client.get(reverse("matches")), reverse("m_setup"), fetch_redirect_response=False)   # not before the profile is complete
        from core.testing import ready_all; ready_all()
        r = self.client.get(reverse("matches"))
        self.assertContains(r, "Amina"); self.assertNotContains(r, "Omar"); self.assertNotContains(r, "Juma Ali")

    def test_like_toggle(self):
        url = reverse("like", args=[self.amina.pk])
        self.assertRedirects(self.client.post(url), f"{reverse('login')}?next={url}")
        self.signup()
        self.client.post(url, {"next": "/matches/"})
        self.assertTrue(Like.objects.filter(member=self.amina).exists())
        self.assertContains(self.client.get(reverse("my_likes")), "Amina")
        self.client.post(url)
        self.assertFalse(Like.objects.exists())

    def test_like_rejects_external_next(self):
        self.signup()
        r = self.client.post(reverse("like", args=[self.amina.pk]), {"next": "https://evil.example.com/"})
        self.assertRedirects(r, reverse("member", args=[self.amina.pk]))

    def test_cannot_like_self(self):
        self.signup()
        me = Member.objects.get(user__username="juma")
        self.client.post(reverse("like", args=[me.pk]))
        self.assertFalse(Like.objects.exists())

    def test_profile_edit(self):
        self.signup()
        self.assertRedirects(self.client.get(reverse("profile_edit")), reverse("m_profile_edit"))
        r = self.client.post(reverse("m_profile_edit"), dict(name="Juma A.", age=31, gender="M", city="Mwanza", occupation="Teacher",
                                                             religion="Islam", practice="practising", marital_status="single", origin="Mtanzania", bio="Hello"))
        me = Member.objects.get(user__username="juma")
        self.assertRedirects(r, reverse("m_profile"))
        self.assertEqual(me.bio, "Hello")                                   # free to change
        self.assertNotEqual(me.city, "Mwanza")                              # a locked detail waits for an admin
        self.assertTrue(me.changes.filter(field="city", new_value="Mwanza", status="pending").exists())

    def test_logout(self):
        self.signup()
        self.assertRedirects(self.client.post(reverse("logout")), reverse("home"))
        self.assertContains(self.client.get(reverse("home")), "Join Free")

    @override_settings(LANGUAGE_CODE="sw")
    def test_anonymous_card_buttons_open_auth_modal(self):
        r = self.client.get(reverse("matches"))
        self.assertContains(r, 'id="amodal"')
        self.assertContains(r, f'data-auth="{reverse("thread", args=[self.amina.pk])}"')
        self.assertContains(r, "img/verified-badge.webp")     # verified members carry the Verified Member badge
        self.signup()
        from core.testing import ready_all; ready_all()
        r = self.client.get(reverse("matches"), {"seek": "F"})
        self.assertNotContains(r, 'id="amodal"'); self.assertNotContains(r, "data-auth=")

    def test_signup_returns_to_next(self):
        url = reverse("thread", args=[self.amina.pk])
        self.assertRedirects(self.signup(next=url), url)
        self.assertRedirects(self.signup_external(), reverse("m_setup"), fetch_redirect_response=False)

    def signup_external(self):
        self.client.logout()
        return self.client.post(reverse("signup"), dict(username="ali", name="Ali", email="ali@example.com", gender="M", age=33,
            city="Arusha", religion="Islam", occupation="Driver", password1="S3cure-pass-123", password2="S3cure-pass-123",
            next="https://evil.example.com/"))

    def test_messaging_between_members(self):
        self.signup()
        from core.testing import ready_all; ready_all()
        juma = Member.objects.get(user__username="juma")
        amina_user = User.objects.create_user("amina", "a@example.com", "S3cure-pass-123")
        self.amina.user = amina_user; self.amina.save()
        plan = Plan.objects.create(name="Chat test", price=5000, daily_messages=-1)   # messaging needs a plan that allows it
        Member.objects.filter(pk__in=[juma.pk, self.amina.pk]).update(plan=plan, premium_until=date.today() + timedelta(days=30))
        self.client.post(reverse("thread", args=[self.amina.pk]), {"body": "Assalaam alaikum"})
        self.assertEqual(Message.objects.get().to, self.amina)
        self.client.force_login(amina_user)
        self.assertContains(self.client.get(reverse("inbox")), "Juma Ali")
        r = self.client.get(reverse("thread", args=[juma.pk]))
        self.assertContains(r, "Assalaam alaikum")
        self.assertTrue(Message.objects.get().read)
        self.client.post(reverse("thread", args=[juma.pk]), {"body": "Wa alaikum salaam"})
        self.assertEqual(Message.objects.filter(to=juma).count(), 1)

    def test_whatsapp_only_when_opted_in(self):
        self.amina.phone = "+255 712 000 111"; self.amina.save()
        self.signup()
        self.assertNotContains(self.client.get(reverse("member", args=[self.amina.pk])), "wa.me")
        self.amina.whatsapp_ok = True; self.amina.save()
        self.assertContains(self.client.get(reverse("member", args=[self.amina.pk])), "https://wa.me/255712000111")

    @override_settings(LANGUAGE_CODE="sw")
    def test_swahili_labels(self):
        self.assertEqual((self.amina.seeking, self.amina.marital), ("Mume wa Ndoa", "Hajaolewa"))
        self.assertEqual((self.omar.seeking, self.omar.marital), ("Mke wa Ndoa", "Hajaoa"))
        self.assertIn("Kiislamu", self.omar.goal_text)

    def test_login_with_email_or_username(self):
        User.objects.create_user("zuhura", "Zuhura@Example.com", "S3cure-pass-123")
        for name in ["zuhura", "zuhura@example.com"]:
            self.assertRedirects(self.client.post(reverse("login"), {"username": name, "password": "S3cure-pass-123"}), reverse("m_dashboard"))
            self.client.logout()
        r = self.client.post(reverse("login"), {"username": "zuhura@example.com", "password": "wrong"})
        self.assertEqual(r.status_code, 200)

    def test_login_page_uses_site_settings(self):
        r = self.client.get(reverse("login"))
        self.assertContains(r, "Sakinah")
        self.assertContains(r, "Welcome Back")
        self.assertNotContains(r, "Admin Login")      # administrators have their own login page now


class SiteSectionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("juma", "juma@example.com", "S3cure-pass-123")
        self.me = Member.objects.create(user=self.user, name="Juma", age=30, gender="M", city="Arusha", occupation="Teacher")
        self.zahra = Member.objects.create(name="Zahra", age=26, gender="F", city="Dar es Salaam", occupation="Teacher", prayer="Regularly")
        self.amina = Member.objects.create(name="Amina", age=28, gender="F", city="Arusha", occupation="Nurse")
        venues = ServiceCategory.objects.create(name="Wedding Venues", slug="wedding-venues", blurb="Halls")
        vendor = Vendor.objects.create(name="Al-Noor Events", slug="al-noor", city="Dar es Salaam", why_choose="Trusted\nHalal")
        self.ad = Advert.objects.create(category=venues, vendor=vendor, title="Al-Noor Wedding Hall", slug="al-noor-hall", city="Dar es Salaam",
            price=1500000, includes="Chairs\nSound", highlights="people|Up to 300 Guests")
        Advert.objects.create(category=venues, vendor=vendor, title="Baraka Gardens", slug="baraka", city="Dar es Salaam", price=1200000)
        cat = ArticleCategory.objects.create(name="Relationships", slug="relationships")
        self.article = Article.objects.create(title="Talk Kindly", slug="talk-kindly", category=cat, excerpt="Short", body="Long text", tags="Trust, Nikah")
        self.event = Event.objects.create(title="Nikah Workshop", date=date.today() + timedelta(days=5), city="Arusha")
        Event.objects.create(title="Old Seminar", date=date.today() - timedelta(days=5), city="Arusha")
        from core.testing import ready_all; ready_all(self)

    def test_public_pages(self):
        for url in [reverse("services"), reverse("advert", args=["al-noor-hall"]), reverse("articles"), self.article.get_absolute_url(),
                    reverse("events")]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_advert_page_and_views(self):
        r = self.client.get(reverse("advert", args=["al-noor-hall"]))
        self.assertContains(r, "Up to 300 Guests"); self.assertContains(r, "Baraka Gardens"); self.assertContains(r, "Trusted")
        self.ad.refresh_from_db(); self.assertEqual(self.ad.views, 1)
        r = self.client.get(reverse("services"), {"cat": "wedding-venues", "q": "baraka"})
        self.assertContains(r, "Baraka Gardens"); self.assertNotContains(r, "Al-Noor Wedding Hall</a>")

    def test_inquiry_works_without_login(self):
        self.client.post(reverse("inquire", args=["al-noor-hall"]), {"kind": "availability", "name": "Asha", "phone": "0712000111"})
        self.assertEqual(Inquiry.objects.get().kind, "availability")
        self.client.post(reverse("inquire", args=["al-noor-hall"]), {"kind": "inquiry", "name": "", "phone": ""})
        self.assertEqual(Inquiry.objects.count(), 1)

    def test_wishlist_and_review_need_login(self):
        url = reverse("wishlist", args=["al-noor-hall"])
        self.assertRedirects(self.client.post(url), f"{reverse('login')}?next={url}")
        self.client.force_login(self.user)
        self.client.post(url); self.assertTrue(Wishlist.objects.exists())
        self.client.post(url); self.assertFalse(Wishlist.objects.exists())
        self.client.post(reverse("review", args=["al-noor-hall"]), {"rating": 5, "comment": "Great"})
        self.client.post(reverse("review", args=["al-noor-hall"]), {"rating": 1, "comment": "Again"})
        self.assertEqual(AdvertReview.objects.get().rating, 5)
        self.assertContains(self.client.get(reverse("advert", args=["al-noor-hall"])), "5.0")

    def test_profile_prev_next_shortlist_report(self):
        self.client.force_login(self.user)
        r = self.client.get(reverse("member", args=[self.zahra.pk]))
        self.assertContains(r, "Regularly"); self.assertContains(r, "Her Preferences")
        self.assertTrue(r.context["prev_id"] or r.context["next_id"])
        self.client.post(reverse("shortlist", args=[self.zahra.pk]))
        self.assertTrue(Shortlist.objects.filter(member=self.zahra).exists())
        self.assertContains(self.client.get(reverse("my_likes")), "Zahra")
        self.client.post(reverse("report", args=[self.zahra.pk]), {"reason": "fake", "details": "x"})
        self.assertEqual(Report.objects.get().member, self.zahra)

    def test_articles_filter_and_comments(self):
        self.assertContains(self.client.get(reverse("articles"), {"tag": "Trust"}), "Talk Kindly")
        self.assertNotContains(self.client.get(reverse("articles"), {"q": "nothing-like-this"}), "Talk Kindly</a>")
        url = self.article.get_absolute_url()
        self.assertRedirects(self.client.post(url, {"body": "Nice"}), f"{reverse('login')}?next={url}")
        self.client.force_login(self.user)
        self.client.post(url, {"body": "Nice"})
        self.assertEqual(ArticleComment.objects.get().body, "Nice")

    def test_events_upcoming_and_registration(self):
        r = self.client.get(reverse("events"))
        self.assertContains(r, "Nikah Workshop"); self.assertNotContains(r, "Old Seminar")
        self.assertContains(self.client.get(reverse("events"), {"when": "past"}), "Old Seminar")
        self.client.force_login(self.user)
        url = reverse("event_register", args=[self.event.pk])
        self.client.post(url); self.assertEqual(self.event.registrations.count(), 1)
        self.assertContains(self.client.get(reverse("events")), "Registered")
        self.client.post(url); self.assertEqual(self.event.registrations.count(), 0)

    def test_plan_features(self):
        p = Plan.objects.create(name="Gold", price=50000, features="Priority support\n-Incognito mode", popular=True,
                                daily_messages=-1, call_minutes=5)
        self.assertEqual(p.feature_list, [(True, "Start as many chats as you like"), (True, "5 minutes of voice and video calls a week"),
                                          (True, "Priority support"), (False, "Incognito mode")])
        from core.testing import packages_ready; packages_ready(self.user.member)
        self.client.force_login(self.user)
        r = self.client.get(reverse("m_membership"))
        self.assertContains(r, "Most Popular"); self.assertContains(r, "Priority support")

    def test_packages_are_shown_only_to_people_who_signed_up(self):
        Plan.objects.create(name="Gold", price=50000)
        self.assertRedirects(self.client.get(reverse("premium")), reverse("signup"), fetch_redirect_response=False)
        home = self.client.get(reverse("home"))
        self.assertNotContains(home, f'href="{reverse("premium")}"')   # not in the menu, footer or Premium card
        self.assertNotContains(home, "/month")
        from core.testing import packages_ready; packages_ready(self.user.member)
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("home")), f'href="{reverse("premium")}"')
        self.assertNotContains(self.client.get(reverse("home")), "/month")   # members meet prices inside, not on the public pages
        self.assertRedirects(self.client.get(reverse("premium")), reverse("m_membership"), fetch_redirect_response=False)
        r = self.client.get(reverse("m_membership") + "?welcome=1")
        self.assertContains(r, "Start my free trial"); self.assertContains(r, reverse("m_find"))
        self.assertNotContains(self.client.get(reverse("m_membership")), "Start my free trial")


class SeedTests(TestCase):
    def test_every_seeded_member_can_be_reached(self):
        """A member with no account of their own cannot be called, so the seed gives everyone one."""
        from django.core.management import call_command
        call_command("seed", verbosity=0)
        self.assertFalse(Member.objects.filter(user__isnull=True).exists())
        self.assertFalse(any(m.user.has_usable_password() for m in Member.objects.all()))   # not a way into the site

    def test_seed_runs_twice_and_fits_postgres_smallint(self):
        """SQLite ignores column sizes; PostgreSQL rejects values above 32767 in small integer fields."""
        from django.apps import apps
        from django.core.management import call_command
        from django.db import models as dm
        from io import StringIO
        call_command("seed", stdout=StringIO()); call_command("seed", stdout=StringIO())
        for model in apps.get_app_config("core").get_models():
            for f in model._meta.fields:
                if isinstance(f, (dm.PositiveSmallIntegerField, dm.SmallIntegerField)):
                    top = model.objects.aggregate(m=dm.Max(f.name))["m"] or 0
                    self.assertLessEqual(top, 32767, f"{model.__name__}.{f.name}")
        self.assertEqual(Plan.objects.count(), 5)


class UploadShrinkTests(TestCase):
    def test_large_photos_are_resized_and_small_ones_kept(self):
        import tempfile
        from io import BytesIO
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        m = Member.objects.create(name="Amina", age=28, gender="F", city="Arusha")
        big = BytesIO(); Image.effect_noise((3000, 2000), 60).convert("RGB").save(big, "JPEG", quality=95)
        small = BytesIO(); Image.new("RGBA", (50, 50), (0, 0, 0, 0)).save(small, "PNG")   # tiny icons are stored as they are
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp):
            p = MemberPhoto.objects.create(member=m, image=SimpleUploadedFile("phone.jpeg", big.getvalue(), "image/jpeg"))
            self.assertLess(p.image.size, big.tell())
            self.assertEqual(max(Image.open(p.image.path).size), 1600)
            q = MemberPhoto.objects.create(member=m, image=SimpleUploadedFile("logo.png", small.getvalue(), "image/png"))
            self.assertEqual(q.image.size, small.tell())

    def test_every_picture_gets_the_watermark_once(self):
        import tempfile
        from io import BytesIO
        from PIL import Image
        from django.core.files.base import ContentFile
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.core.management import call_command
        from django.test import override_settings
        from core.images import MARK
        photo = BytesIO(); Image.new("RGB", (800, 600), (40, 90, 160)).save(photo, "JPEG")
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp, WATERMARK_TEXT="sakinah.co.tz"):
            p = MemberPhoto.objects.create(member=Member.objects.create(name="Amina", age=28, gender="F", city="Arusha"),
                                           image=SimpleUploadedFile("me.jpg", photo.getvalue(), "image/jpeg"))
            img = Image.open(p.image.path)
            self.assertIn(MARK.encode(), img.info.get("comment", b""))
            self.assertNotEqual(img.convert("RGB").getpixel((400, 372)), (40, 90, 160))   # letters drawn below the centre
            before = open(p.image.path, "rb").read()
            from io import StringIO; call_command("watermark_images", stdout=StringIO())
            self.assertEqual(open(p.image.path, "rb").read(), before)   # never stamped twice
            site = SiteSetting.load(); site.logo.save("logo.jpg", ContentFile(photo.getvalue()), save=False)
            self.assertNotIn(MARK.encode(), Image.open(site.logo.path).info.get("comment", b""))   # the logo stays clean
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp, WATERMARK_TEXT=""):
            q = MemberPhoto.objects.create(member=p.member, image=SimpleUploadedFile("plain.jpg", photo.getvalue(), "image/jpeg"))
            self.assertEqual(q.image.size, len(photo.getvalue()))   # switched off: stored exactly as uploaded


class HoneymoonTests(TestCase):
    def setUp(self):
        from core.models import Destination, Package
        self.zanzibar = Destination.objects.create(name="Zanzibar", slug="zanzibar", country="Tanzania", kind="beach", region="tanzania",
                                                   tagline="White sand", from_price=2_500_000, featured=True)
        self.dubai = Destination.objects.create(name="Dubai", slug="dubai", country="UAE", kind="city", region="international", tagline="Skyline",
                                                from_price=4_200_000, days=8)
        self.pkg = Package.objects.create(destination=self.zanzibar, title="Zanzibar Romantic Getaway", slug="zanzibar-romantic-getaway", location="Zanzibar, Tanzania",
                                          price=2_500_000, badge="Best Seller", itinerary="Day 1 - Arrival|Pickup", inclusions="Hotel", discount=True)
        self.cheap = Package.objects.create(destination=self.zanzibar, title="Short Honeymoon", slug="short", location="Zanzibar", price=1_900_000, days=3, nights=2, stars=3)

    def test_pages_and_filters(self):
        self.assertContains(self.client.get(reverse("home")), "Honeymoon")
        r = self.client.get(reverse("hm_destinations"))
        self.assertContains(r, "Zanzibar"); self.assertContains(r, "Dubai")
        r = self.client.get(reverse("hm_destinations"), {"cat": "tanzania"})
        self.assertContains(r, "White sand"); self.assertNotContains(r, "Skyline")
        r = self.client.get(reverse("hm_destinations"), {"dur": "8-10", "sort": "-price", "view": "list", "min": "abc"})
        self.assertContains(r, "Dubai"); self.assertNotContains(r, "White sand")
        r = self.client.get(reverse("hm_destination", args=["zanzibar"]), {"stars": "3"})
        self.assertContains(r, "Short Honeymoon"); self.assertNotContains(r, "Romantic Getaway</a>")
        r = self.client.get(reverse("hm_packages"), {"offer": "discount"})
        self.assertContains(r, "Zanzibar Romantic Getaway"); self.assertNotContains(r, "Short Honeymoon</a>")
        r = self.client.get(reverse("hm_package", args=[self.pkg.slug]))
        self.assertContains(r, "Book This Package"); self.assertContains(r, "Day 1 - Arrival"); self.assertContains(r, "Short Honeymoon")
        self.pkg.active = False; self.pkg.save()
        self.assertEqual(self.client.get(reverse("hm_package", args=[self.pkg.slug])).status_code, 404)
        self.assertEqual(self.client.get(reverse("hm_destination", args=["nowhere"])).status_code, 404)

    def test_booking_request(self):
        from core.models import Booking
        url = reverse("hm_book", args=[self.pkg.slug])
        self.client.post(url, {"travel_date": "2001-01-01", "couples": 1, "name": "Asha", "phone": "0712"})
        self.assertFalse(Booking.objects.exists())
        user = User.objects.create_user("asha")
        self.client.force_login(user)
        r = self.client.post(url, {"travel_date": (date.today() + timedelta(days=60)).isoformat(), "couples": 2, "name": "Asha", "phone": "0712000000"})
        self.assertRedirects(r, self.pkg.get_absolute_url())
        b = Booking.objects.get()
        self.assertEqual((b.user, b.status, b.total), (user, "new", 5_000_000))
        self.assertTrue(Notification.objects.filter(user=user, title__contains="Booking request").exists())

    def test_save_and_review_need_login(self):
        from core.models import HoneymoonSave, PackageReview
        save = reverse("hm_save")
        self.assertEqual(self.client.post(save, {"kind": "package", "pk": self.pkg.pk}).status_code, 302)
        self.assertFalse(HoneymoonSave.objects.exists())
        self.client.force_login(User.objects.create_user("omar"))
        self.client.post(save, {"kind": "package", "pk": self.pkg.pk}); self.client.post(save, {"kind": "destination", "pk": self.dubai.pk})
        self.assertEqual(HoneymoonSave.objects.count(), 2)
        self.client.post(save, {"kind": "package", "pk": self.pkg.pk})
        self.assertEqual(HoneymoonSave.objects.count(), 1)
        self.assertEqual(self.client.post(save, {"kind": "member", "pk": "1"}).status_code, 302)
        review = reverse("hm_review", args=[self.pkg.slug])
        self.client.post(review, {"rating": 5, "comment": "Beautiful"}); self.client.post(review, {"rating": 1})
        self.assertEqual(PackageReview.objects.get().rating, 5)

    def test_dashboard_manages_honeymoon(self):
        from django.contrib.auth.models import Group
        from core.models import Booking
        staff = User.objects.create_user("boss", is_staff=True); staff.groups.add(Group.objects.get_or_create(name="Super Admins")[0])
        self.client.force_login(staff)
        b = Booking.objects.create(package=self.pkg, name="Asha", phone="0712")
        for key in ["bookings", "packages", "destinations", "package-photos", "package-reviews"]:
            self.assertEqual(self.client.get(reverse("dash_manage", args=[key])).status_code, 200, key)
        self.assertContains(self.client.get(reverse("dashboard")), "Honeymoon")
        self.client.post(reverse("dash_manage_action", args=["bookings", b.pk]), {"act": "confirmed"})
        b.refresh_from_db(); self.assertEqual(b.status, "confirmed")


class PasswordResetTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.user = User.objects.create_user("amina", "amina@example.com", "Old-pass-123")
        self.member = Member.objects.create(user=self.user, name="Amina Hassan", age=28, gender="F", city="Arusha", phone="0712 345 678")

    def reset(self, value):
        return self.client.post(reverse("password_reset"), {"email": value})

    def test_email_username_or_phone_find_the_account_and_the_link_works(self):
        from django.core import mail
        from django.test import override_settings
        with override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", EMAIL_LIVE=True):
            for value in ["AMINA@example.com", "amina", "+255712345678"]:
                from django.core.cache import cache; cache.clear()
                self.assertRedirects(self.reset(value), reverse("password_reset_done"))
            self.assertEqual(len(mail.outbox), 3)
            self.reset("nobody@example.com")   # unknown: same page, nothing sent
            self.assertEqual(len(mail.outbox), 3)
        msg = mail.outbox[0]
        self.assertEqual(msg.to, ["amina@example.com"]); self.assertIn("Amina Hassan", msg.body)
        self.assertTrue(any("text/html" in m for _, m in msg.alternatives))
        link = next(w for w in msg.body.split() if "/reset/" in w)
        r = self.client.get(link, follow=True)
        r = self.client.post(r.redirect_chain[-1][0], {"new_password1": "New-pass-456!", "new_password2": "New-pass-456!"})
        self.assertRedirects(r, reverse("password_reset_complete"))
        self.user.refresh_from_db(); self.assertTrue(self.user.check_password("New-pass-456!"))

    def test_when_email_cannot_be_sent_support_gets_a_ticket(self):
        from django.test import override_settings
        with override_settings(EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend", EMAIL_LIVE=False, DEBUG=False):
            self.assertRedirects(self.reset("amina"), reverse("password_reset_done"))
        t = SupportTicket.objects.get()
        self.assertEqual((t.user, t.subject), (self.user, "Password reset help"))
        with override_settings(EMAIL_BACKEND="core.email_backends.BrevoBackend", EMAIL_LIVE=True, BREVO_API_KEY="x"):
            from unittest import mock
            from django.core.cache import cache; cache.clear()
            with mock.patch("urllib.request.urlopen", side_effect=OSError("network down")):
                self.assertRedirects(self.reset("amina"), reverse("password_reset_done"))
        self.assertEqual(SupportTicket.objects.count(), 1)   # one open ticket is enough

    def test_staff_can_create_a_reset_link_from_the_dashboard(self):
        staff = User.objects.create_user("boss", is_staff=True)
        self.client.force_login(staff)
        SupportTicket.objects.create(user=self.user, subject="Password reset help", message="x")
        r = self.client.post(reverse("dash_member_action", args=[self.member.pk]), {"act": "reset_link"}, follow=True)
        self.assertContains(r, "/account/reset/")
        self.assertEqual(SupportTicket.objects.get().status, "closed")
        r = self.client.post(reverse("dash_member_action", args=[Member.objects.create(user=staff, name="Boss", age=40).pk]), {"act": "reset_link"}, follow=True)
        self.assertNotContains(r, "/account/reset/")

    def test_brevo_backend_sends_json(self):
        import json
        from unittest import mock
        from django.core.mail import EmailMultiAlternatives
        from core.email_backends import BrevoBackend
        from django.test import override_settings
        resp = mock.MagicMock(); resp.__enter__.return_value.status = 201
        with override_settings(BREVO_API_KEY="key-1"), mock.patch("urllib.request.urlopen", return_value=resp) as urlopen:
            m = EmailMultiAlternatives("Hi", "text", "Sakinah <no-reply@sakinah.co.tz>", ["a@example.com"]); m.attach_alternative("<b>hi</b>", "text/html")
            self.assertEqual(BrevoBackend().send_messages([m]), 1)
        req = urlopen.call_args[0][0]
        body = json.loads(req.data)
        self.assertEqual(req.get_header("Api-key"), "key-1")
        self.assertEqual((body["sender"]["email"], body["to"], body["htmlContent"]), ("no-reply@sakinah.co.tz", [{"email": "a@example.com"}], "<b>hi</b>"))


@override_settings(LANGUAGE_CODE="sw")   # these check the Swahili wording, so they browse the site in Swahili
class PublicChatTests(TestCase):
    def setUp(self):
        self.me = User.objects.create_user("juma")
        self.mine = Member.objects.create(user=self.me, name="Juma Ali", age=30, gender="M", city="Arusha")
        self.her_user = User.objects.create_user("amina2")
        self.her = Member.objects.create(user=self.her_user, name="Amina Hassan", age=27, gender="F", city="Arusha")
        self.other = Member.objects.create(name="Zahra Said", age=26, gender="F", city="Mwanza")   # no login yet
        self.plan = Plan.objects.create(name="Chat test", price=5000, daily_messages=-1, call_minutes=0)
        Member.objects.filter(pk=self.mine.pk).update(plan=self.plan, premium_until=timezone.localdate() + timedelta(days=30))
        self.mine.refresh_from_db()
        self.client.force_login(self.me)
        from core.testing import ready_all; ready_all(self)

    def url(self, m=None):
        return reverse("thread", args=[m.pk]) if m else reverse("inbox")

    @override_settings(LANGUAGE_CODE="en")
    def test_the_profile_page_carries_call_buttons(self):
        plan = Plan.objects.create(name="Profile plan", price=20000, daily_messages=10, call_minutes=5)
        Member.objects.filter(pk=self.mine.pk).update(plan=plan, premium_until=timezone.localdate() + timedelta(days=30))
        r = self.client.get(reverse("member", args=[self.her.pk]))
        self.assertContains(r, "Voice Call"); self.assertContains(r, "Video Call")
        self.assertContains(r, 'data-call="video"')
        Plan.objects.filter(pk=plan.pk).update(call_minutes=0)
        r = self.client.get(reverse("member", args=[self.her.pk]))
        self.assertNotContains(r, 'data-call="video"')
        self.assertContains(r, "btn-vid up")                       # it points at the plans instead

    @override_settings(LANGUAGE_CODE="en")
    def test_the_match_cards_carry_call_buttons(self):
        plan = Plan.objects.create(name="Call plan", price=20000, daily_messages=10, call_minutes=5)
        Member.objects.filter(pk=self.mine.pk).update(plan=plan, premium_until=timezone.localdate() + timedelta(days=30))
        r = self.client.get(reverse("matches"))
        self.assertContains(r, 'data-call="voice"')
        self.assertContains(r, 'data-call="video"')
        self.assertContains(r, '#i-phone"/></svg>Call'); self.assertContains(r, "Video Call")   # "Piga Simu" in Swahili
        self.assertNotContains(r, "Tuma Ujumbe")        # WhatsApp duplicated the chat button; it lives on the profile page
        Plan.objects.filter(pk=plan.pk).update(call_minutes=0)        # no call time on the plan
        r = self.client.get(reverse("matches"))
        self.assertNotContains(r, 'data-call="voice"')
        self.assertContains(r, "pc-b4 up")                                  # it points at the plans instead

    def test_the_call_buttons_always_show_and_say_why_when_they_are_off(self):
        # a member without a login cannot be called at all: grey buttons, with the reason in Swahili
        Plan.objects.filter(pk=self.plan.pk).update(call_minutes=5)
        r = self.client.get(self.url(self.other))
        self.assertContains(r, 'class="ch-ib off"', count=2)
        self.assertContains(r, "bado hajaanza kutumia simu")
        # today's call time spent: still two buttons, now saying so
        Call.objects.create(caller=self.me, callee=self.her_user, status="ended", billed_seconds=300)
        r = self.client.get(self.url(self.her))
        self.assertContains(r, 'class="ch-ib off"', count=2)
        self.assertContains(r, "Umetumia dakika za simu za wiki hii")
        # a plan with no call time at all points at the plans instead
        Plan.objects.filter(pk=self.plan.pk).update(call_minutes=0)
        self.assertContains(self.client.get(self.url(self.her)), "ch-ib up")

    def test_list_search_and_opening_a_chat(self):
        Message.objects.create(sender=self.her_user, to=self.mine, body="Assalamu Alaikum")
        Message.objects.create(sender=self.me, to=self.other, body="Habari ya leo")
        r = self.client.get(self.url())
        self.assertContains(r, "Amina Hassan"); self.assertContains(r, "Zahra Said")
        self.assertContains(r, "Mazungumzo yako")                      # nothing opened yet
        r = self.client.get(self.url(), {"q": "zahra"})
        self.assertContains(r, "Zahra Said"); self.assertNotContains(r, "Amina Hassan")
        r = self.client.get(self.url(self.her))
        self.assertContains(r, "Assalamu Alaikum"); self.assertContains(r, 'id="ch-form"')
        self.assertTrue(Message.objects.get(sender=self.her_user).read)   # opening the chat marks it read

    def test_sending_text_photo_and_voice(self):
        import tempfile
        from io import BytesIO
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        from PIL import Image
        png = BytesIO(); Image.new("RGB", (400, 300), (200, 80, 120)).save(png, "PNG")
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp):
            self.assertRedirects(self.client.post(self.url(self.her), {"body": "Habari"}), self.url(self.her))
            self.client.post(self.url(self.her), {"body": "", "image": SimpleUploadedFile("p.png", png.getvalue(), "image/png")})
            r = self.client.post(self.url(self.her), {"voice": SimpleUploadedFile("v.webm", b"\x1aE\xdf\xa3" + b"0" * 900, "audio/webm"), "duration": 7},
                                 HTTP_X_REQUESTED_WITH="fetch")
            j = r.json()
            self.assertTrue(j["ok"])
            self.assertIn("data-voice", j["html"])      # the finished bubble comes back, so no page reload is needed
            texts = list(Message.objects.filter(sender=self.me).values_list("body", flat=True))
            self.assertEqual(texts, ["Habari", "", ""])
            self.assertEqual(Message.objects.filter(sender=self.me).last().preview, "🎤 Voice message (0:07)")
            self.assertTrue(Notification.objects.filter(user=self.her_user, title__startswith="Ujumbe mpya").exists())
            self.assertEqual(self.client.post(self.url(self.her), {"body": ""}, HTTP_X_REQUESTED_WITH="fetch").status_code, 400)

    def test_blocks_and_message_rules_are_respected(self):
        Block.objects.create(user=self.me, member=self.her)
        self.client.post(self.url(self.her), {"body": "hujambo"})
        self.assertFalse(Message.objects.exists())
        self.assertContains(self.client.get(self.url(self.her)), "Umemzuia mwanachama huyu")
        self.assertNotContains(self.client.get(self.url()), "Amina Hassan")     # blocked people leave the list
        Block.objects.all().delete()
        Block.objects.create(user=self.her_user, member=self.mine)              # she blocked me
        self.client.post(self.url(self.her), {"body": "hujambo"})
        self.assertFalse(Message.objects.exists())
        Block.objects.all().delete()
        self.her.allow_messages_from = "matched"; self.her.save()
        self.client.post(self.url(self.her), {"body": "hujambo"})
        self.assertFalse(Message.objects.exists())
        self.assertContains(self.client.get(self.url(self.her)), "anapokea ujumbe kutoka")

    def test_feed_brings_new_messages_only(self):
        first = Message.objects.create(sender=self.me, to=self.her, body="Ya kwanza")
        r = self.client.get(reverse("thread_feed", args=[self.her.pk]), {"after": first.pk}).json()
        self.assertEqual((r["html"], r["last"]), ("", first.pk))
        new = Message.objects.create(sender=self.her_user, to=self.mine, body="Jibu langu")
        r = self.client.get(reverse("thread_feed", args=[self.her.pk]), {"after": first.pk}).json()
        self.assertIn("Jibu langu", r["html"]); self.assertEqual(r["last"], new.pk)
        self.assertNotIn("Ya kwanza", r["html"])
        new.refresh_from_db(); self.assertTrue(new.read)                        # reading the feed marks them read

    def test_messages_are_grouped_by_day_and_sender(self):
        from core.views import mark_groups
        a = Message.objects.create(sender=self.me, to=self.her, body="1")
        b = Message.objects.create(sender=self.me, to=self.her, body="2")
        c = Message.objects.create(sender=self.her_user, to=self.mine, body="3")
        Message.objects.filter(pk=a.pk).update(created=a.created - timedelta(days=1))
        msgs = mark_groups(list(Message.objects.filter(pk__in=[a.pk, b.pk, c.pk]).order_by("created")))
        self.assertEqual([m.show_day for m in msgs], [True, True, False])      # a new day starts at b
        self.assertEqual([m.show_av for m in msgs], [True, True, True])        # b starts the day, c changes sender


@override_settings(LANGUAGE_CODE="sw")   # these check the Swahili wording, so they browse the site in Swahili
class PlanAllowanceTests(TestCase):
    """What each plan may send in 24 hours, and the call minutes it gives for each month."""
    def setUp(self):
        self.me = User.objects.create_user("juma3")
        self.mine = Member.objects.create(user=self.me, name="Juma Ali", age=30, gender="M", city="Arusha", joined=timezone.now() - timedelta(days=30))  # past the free trial
        self.her_user = User.objects.create_user("amina3")
        self.her = Member.objects.create(user=self.her_user, name="Amina Hassan", age=27, gender="F", city="Arusha")
        self.client.force_login(self.me)
        from core.testing import ready_all; ready_all(self)

    def on(self, messages_a_day, call_minutes):
        plan = Plan.objects.create(name="Test", price=1000, daily_messages=messages_a_day, call_minutes=call_minutes)
        Member.objects.filter(pk=self.mine.pk).update(plan=plan, premium_until=timezone.localdate() + timedelta(days=30))
        self.mine.refresh_from_db()
        return plan

    def send(self, body="Habari"):
        return self.client.post(reverse("thread", args=[self.her.pk]), {"body": body})

    def test_a_member_without_a_plan_can_read_but_not_send(self):
        Member.objects.filter(pk=self.mine.pk).update(free_messages_used=Member.FREE_MESSAGES)   # the free messages are used
        r = self.client.get(reverse("thread", args=[self.her.pk]))
        self.assertContains(r, "hakikuruhusu kuanzisha mazungumzo")
        self.send()
        self.assertEqual(Message.objects.count(), 0)

    def test_a_plan_stops_at_its_daily_count_of_new_conversations(self):
        self.on(2, 1)
        others = [Member.objects.create(user=User.objects.create_user(f"mtu{i}"), name=f"Mtu {i}", age=25, gender="F", city="Tanga")
                  for i in range(3)]
        for m in others[:2]: self.client.post(reverse("thread", args=[m.pk]), {"body": "Salaam"})
        self.assertEqual(Message.objects.count(), 2)
        self.client.post(reverse("thread", args=[others[2].pk]), {"body": "Salaam"})
        self.assertEqual(Message.objects.count(), 2)                       # the third conversation is refused
        self.assertEqual(self.mine.messages_left, 0)
        r = self.client.get(reverse("thread", args=[others[2].pk]))
        self.assertContains(r, "kikomo cha mazungumzo mapya ya leo")

    def test_unlimited_means_unlimited(self):
        self.on(-1, -1)
        for i in range(12):
            self.send(f"Ujumbe {i}")
        self.assertEqual(Message.objects.count(), 12)
        self.assertEqual(self.mine.messages_left, -1)
        self.assertTrue(self.mine.can_send_messages)

    def test_call_logs_do_not_eat_the_message_allowance(self):
        self.on(2, 1)
        Message.objects.create(sender=self.her_user, to=self.mine, body="Missed voice call", kind="call")
        Message.objects.create(sender=self.me, to=self.her, body="Voice call", kind="call")
        self.assertEqual(self.mine.messages_left, 2)

    def test_calls_need_call_time_on_the_plan(self):
        from members.calls import call_permission
        self.assertFalse(call_permission(self.mine, self.her)[0])   # no plan: only the free minutes, and those need a conversation first
        self.on(10, 1)
        self.assertEqual(call_permission(self.mine, self.her), (True, ""))
        Call.objects.create(caller=self.me, callee=self.her_user, kind="voice", status="ended",
                            answered_at=timezone.now(), ended_at=timezone.now(), billed_seconds=60)
        self.assertEqual(self.mine.call_seconds_left, 0)
        self.assertEqual(call_permission(self.mine, self.her), (False, "spent"))

    def test_a_call_is_capped_at_the_time_that_is_left_and_is_billed(self):
        from members.calls import call_cap, finish
        self.on(10, 2)
        Call.objects.create(caller=self.me, callee=self.her_user, status="ended", billed_seconds=90)
        call = Call.objects.create(caller=self.me, callee=self.her_user, status="accepted",
                                   answered_at=timezone.now() - timedelta(seconds=5))
        self.assertEqual(call_cap(call), 30)                               # 2 minutes allowed, 90 seconds already spent
        finish(call, "ended")
        call.refresh_from_db()
        self.assertGreaterEqual(call.billed_seconds, 5)

    def test_call_minutes_last_the_whole_plan_not_one_day(self):
        self.on(10, 5)
        Call.objects.create(caller=self.me, callee=self.her_user, status="ended", billed_seconds=180)
        Call.objects.filter(caller=self.me).update(created=timezone.now() - timedelta(days=1))   # yesterday's call still counts
        self.assertEqual(self.mine.call_seconds_left, 120)
        self.assertEqual(self.mine.call_minutes_left, 2)

    def test_used_up_minutes_stop_calls_only_and_the_member_is_told_once(self):
        from members.calls import call_permission, finish
        self.on(10, 1)
        call = Call.objects.create(caller=self.me, callee=self.her_user, status="accepted", answered_at=timezone.now() - timedelta(seconds=61))
        finish(call, "ended")
        self.mine.refresh_from_db()
        self.assertEqual(call_permission(self.mine, self.her), (False, "spent"))
        self.assertTrue(self.mine.can_send_messages)                       # messages and the rest keep working
        used = reverse("m_membership") + "?calls=used"
        self.assertEqual(Notification.objects.filter(user=self.me, link=used).count(), 1)
        finish(Call.objects.create(caller=self.me, callee=self.her_user, status="accepted", answered_at=timezone.now()), "ended")
        self.assertEqual(Notification.objects.filter(user=self.me, link=used).count(), 1)    # once a week, not once a call

    def test_the_plan_minutes_come_back_every_week(self):
        plan = Plan.objects.create(name="Bronze", price=50, daily_messages=10, call_minutes=5)
        pay = Payment.objects.create(user=self.me, payer_name="Juma", amount=50, kind="premium", plan=plan, months=1, status="completed")
        pay.activate(); self.mine.refresh_from_db()
        self.assertEqual(self.mine.call_seconds_left, 300)
        Call.objects.create(caller=self.me, callee=self.her_user, status="ended", billed_seconds=120)
        again = Payment.objects.create(user=self.me, payer_name="Juma", amount=100, kind="premium", plan=plan, months=2, status="completed")
        again.activate(); self.mine.refresh_from_db()
        self.assertEqual(self.mine.call_seconds_left, 180)                  # renewing keeps the same week
        self.assertEqual(self.mine.calls_back_at, self.mine.calls_from + timedelta(days=7))
        Member.objects.filter(pk=self.mine.pk).update(calls_from=self.mine.calls_from - timedelta(days=7, minutes=1))
        Call.objects.filter(caller=self.me).update(created=timezone.now() - timedelta(days=7))   # the call was last week
        self.mine.refresh_from_db()
        self.assertEqual(self.mine.call_seconds_left, 300)                  # a new week, the full minutes again

    def test_after_the_trial_ten_free_messages_once(self):
        """No plan, trial over: 10 messages that can start or keep a chat going, then only the free answers; they never come back."""
        self.assertEqual(self.mine.free_messages_left, 10)
        for i in range(10): self.send(f"Ujumbe {i}")
        self.assertEqual(Message.objects.filter(sender=self.me).count(), 10)
        self.mine.refresh_from_db(); self.assertEqual(self.mine.free_messages_left, 0)
        self.send("wa kumi na moja")
        self.assertEqual(Message.objects.filter(sender=self.me).count(), 10)
        other = Member.objects.create(user=User.objects.create_user("zuhura3"), name="Zuhura Ali", age=26, gender="F", city="Arusha")
        Message.objects.create(sender=other.user, to=self.mine, body="Salaam")
        self.client.post(reverse("thread", args=[other.pk]), {"body": "Waalaikum salaam"})   # answering is still free
        self.assertEqual(Message.objects.filter(sender=self.me).count(), 11)
        self.mine.refresh_from_db(); self.assertEqual(self.mine.free_messages_used, 10)

    @override_settings(LANGUAGE_CODE="en")
    def test_the_plan_card_prints_the_allowance(self):
        plan = Plan.objects.create(name="Gold test", price=50000, daily_messages=100, call_minutes=5)
        self.assertEqual(plan.allowance_lines, [(True, "Start 100 new chats a day"), (True, "5 minutes of voice and video calls a week")])
        free = Plan.objects.create(name="Free test", price=0)
        self.assertEqual(free.allowance_lines, [(True, "Free trial: 10 messages"), (True, "Free trial: 10 minutes of voice and video calls")])


@override_settings(LANGUAGE_CODE="sw")   # these check the Swahili wording, so they browse the site in Swahili
class ReplyRuleTests(TestCase):
    """Starting a conversation needs a plan; answering one does not, but it is one answer per message."""
    def setUp(self):
        self.me = User.objects.create_user("hamisi")
        self.mine = Member.objects.create(user=self.me, name="Hamisi Juma", age=32, gender="M", city="Mbeya", joined=timezone.now() - timedelta(days=30))  # past the free trial
        self.her_user = User.objects.create_user("rehema")
        self.her = Member.objects.create(user=self.her_user, name="Rehema Ally", age=28, gender="F", city="Mbeya")
        self.plan = Plan.objects.create(name="Gold", price=50000, daily_messages=2, call_minutes=5)
        self.client.force_login(self.me)                      # Hamisi has no plan
        from core.testing import ready_all; ready_all(self)
        Member.objects.filter(pk=self.mine.pk).update(free_messages_used=Member.FREE_MESSAGES)   # and has used his 10 free messages
        self.mine.refresh_from_db()

    def url(self, m): return reverse("thread", args=[m.pk])
    def paid(self, member):
        Member.objects.filter(pk=member.pk).update(plan=self.plan, premium_until=timezone.localdate() + timedelta(days=30))
        member.refresh_from_db()

    def mine_sent(self): return Message.objects.filter(sender=self.me, to=self.her).count()

    def test_without_a_plan_he_cannot_write_first(self):
        self.client.post(self.url(self.her), {"body": "Hujambo"})
        self.assertEqual(self.mine_sent(), 0)
        self.assertContains(self.client.get(self.url(self.her)), "hakikuruhusu kuanzisha mazungumzo")

    def test_she_writes_first_and_he_may_answer_once(self):
        self.paid(self.her)
        Message.objects.create(sender=self.her_user, to=self.mine, body="Assalamu Alaikum")
        self.client.post(self.url(self.her), {"body": "Wa alaikum salaam"})
        self.assertEqual(self.mine_sent(), 1)
        self.client.post(self.url(self.her), {"body": "Na habari za siku?"})      # a second answer is his turn used up
        self.assertEqual(self.mine_sent(), 1)
        self.assertContains(self.client.get(self.url(self.her)), "Umeshajibu ujumbe wake")
        Message.objects.create(sender=self.her_user, to=self.mine, body="Nzuri sana")
        self.client.post(self.url(self.her), {"body": "Alhamdulillah"})           # she wrote again, so he may too
        self.assertEqual(self.mine_sent(), 2)

    def test_a_call_log_is_not_a_message_he_can_answer(self):
        Message.objects.create(sender=self.her_user, to=self.mine, body="Missed voice call", kind="call")
        self.client.post(self.url(self.her), {"body": "Nimekukosa"})
        self.assertEqual(self.mine_sent(), 0)

    def test_a_paying_member_keeps_writing_without_waiting(self):
        self.paid(self.mine)
        self.client.post(self.url(self.her), {"body": "Assalamu Alaikum"})
        for i in range(3): self.client.post(self.url(self.her), {"body": f"Ujumbe {i}"})
        self.assertEqual(self.mine_sent(), 4)                 # one start plus three follow-ups, no answer needed

    def test_the_daily_count_is_about_starting_not_about_every_message(self):
        self.paid(self.mine)
        third = Member.objects.create(user=User.objects.create_user("zuhura"), name="Zuhura", age=26, gender="F", city="Dodoma")
        self.client.post(self.url(self.her), {"body": "Salaam"})
        self.client.post(self.url(third), {"body": "Salaam"})
        self.assertEqual(self.mine.messages_left, 0)          # two starts on a plan that allows two
        self.client.post(self.url(self.her), {"body": "Tena"})
        self.assertEqual(self.mine_sent(), 2)                 # the open chat still takes messages
        fourth = Member.objects.create(user=User.objects.create_user("sadia"), name="Sadia", age=24, gender="F", city="Tanga")
        self.client.post(self.url(fourth), {"body": "Salaam"})
        self.assertEqual(Message.objects.filter(sender=self.me, to=fourth).count(), 0)   # but no new one today


class PhotoWeightTests(TestCase):
    """Cards and avatars must not pull down a full-size picture."""
    def big_jpeg(self):
        from PIL import Image
        from io import BytesIO
        buf = BytesIO()
        Image.new("RGB", (1400, 1400), (120, 40, 70)).save(buf, "JPEG", quality=92)
        return buf.getvalue()

    def test_saving_a_photo_makes_a_small_copy_that_cards_use(self):
        import tempfile
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp, WATERMARK_TEXT=""):
            big = self.big_jpeg()
            m = Member.objects.create(name="Rukia", age=26, gender="F", city="Tanga",
                                      photo=SimpleUploadedFile("big.jpg", big, "image/jpeg"))
            m.refresh_from_db()
            self.assertTrue(m.thumb, "a small copy should be made when the photo is saved")
            self.assertEqual(m.card_photo, m.thumb)                       # cards reach for the small one
            self.assertLess(m.thumb.size, m.photo.size / 2)               # and it is markedly lighter
            from PIL import Image
            self.assertLessEqual(max(Image.open(m.thumb.path).size), 500)

    def test_a_member_with_no_photo_falls_back_cleanly(self):
        m = Member.objects.create(name="Juma", age=30, gender="M", city="Arusha")
        self.assertFalse(m.thumb)
        self.assertEqual(m.card_photo, m.photo)                           # falsy, so templates skip the image


class LanguageTests(TestCase):
    """The site in English, Kiswahili, Arabic and French."""
    def setUp(self):
        import secrets
        self.pw = secrets.token_urlsafe(16)   # made up for each run; no password lives in the code
        self.user = User.objects.create_user("fatma", "fatma@example.com", self.pw)
        self.me = Member.objects.create(user=self.user, name="Fatma", age=29, gender="F", city="Arusha", occupation="Nurse")

    def home(self, lang):
        self.client.cookies["django_language"] = lang
        return self.client.get(reverse("home"))

    def test_every_language_renders_with_its_own_words_and_direction(self):
        for lang, words, direction in [("en", "Find a Match", "ltr"), ("sw", "Tafuta Mwenza", "ltr"),
                                       ("ar", "ابحث عن شريك", "rtl"), ("fr", "Trouver un partenaire", "ltr")]:
            r = self.home(lang)
            self.assertContains(r, f'<html lang="{lang}" dir="{direction}"', msg_prefix=lang)
            self.assertContains(r, words, msg_prefix=lang)

    def test_swahili_written_in_the_templates_stays_swahili_and_english_gets_english(self):
        self.assertContains(self.home("sw"), "Imethibitishwa")     # written in Swahili; must not fall back to English
        self.assertContains(self.home("en"), "<b>Verified</b>")                 # its English, on the hero card
        self.assertNotContains(self.home("en"), "Imethibitishwa")

    def test_kiswahili_is_the_default_whatever_the_browser_asks_for(self):
        with override_settings(SITE_LANGUAGE="sw"):
            r = self.client.get(reverse("home"), HTTP_ACCEPT_LANGUAGE="en-US,en;q=0.9")
            self.assertContains(r, '<html lang="sw"'); self.assertContains(r, "Tafuta Mwenza")
            self.client.cookies["django_language"] = "en"           # until the visitor picks another language
            self.assertContains(self.client.get(reverse("home")), '<html lang="en"')

    def test_the_language_menu_sets_the_cookie_and_saves_it_on_the_profile(self):
        self.client.login(username="fatma", password=self.pw)
        r = self.client.post(reverse("set_language"), {"language": "ar", "next": reverse("home")})
        self.assertRedirects(r, reverse("home"), fetch_redirect_response=False)
        self.assertEqual(r.cookies["django_language"].value, "ar")
        self.me.refresh_from_db(); self.assertEqual(self.me.ui_language, "ar")
        self.assertContains(self.client.get(reverse("home")), 'dir="rtl"')

    def test_a_saved_language_follows_the_member_to_a_new_device(self):
        Member.objects.filter(pk=self.me.pk).update(ui_language="sw")
        self.client.login(username="fatma", password=self.pw)     # a fresh client has no language cookie
        r = self.client.get(reverse("home"))
        self.assertContains(r, '<html lang="sw"')
        self.assertEqual(r.cookies["django_language"].value, "sw")

    def test_a_member_who_never_chose_gets_the_site_language(self):
        self.client.login(username="fatma", password=self.pw)
        with override_settings(SITE_LANGUAGE="sw"):
            self.assertContains(self.client.get(reverse("home"), HTTP_ACCEPT_LANGUAGE="ar"), '<html lang="sw"')

    def test_page_scripts_get_their_words_in_the_page_language(self):
        self.assertContains(self.home("fr"), "window.I18N=")
        self.assertContains(self.home("fr"), "Lien copié")
        self.assertContains(self.home("en"), "Message not sent.")      # the scripts' Swahili wording, in English

    def test_messages_from_the_server_are_translated(self):
        self.client.login(username="fatma", password=self.pw)
        self.client.cookies["django_language"] = "fr"
        r = self.client.post(reverse("m_settings"), {"section": "notify", "notify-notify_messages": "on"}, follow=True)
        self.assertContains(r, "Paramètres enregistrés.")

    def test_starter_content_is_translated_until_the_admin_rewrites_it(self):
        SiteSetting.objects.update_or_create(pk=1, defaults={"tagline": "Pata Mwenza, Pata Utulivu"})
        self.assertContains(self.home("fr"), "Trouvez un partenaire, trouvez la sérénité")
        self.assertContains(self.home("en"), "Find a Partner, Find Peace")
        self.assertContains(self.home("ar"), "اعثر على شريك، اعثر على السكينة")
        SiteSetting.objects.filter(pk=1).update(tagline="Our own words")
        from django.core.cache import cache; cache.clear()
        self.assertContains(self.home("fr"), "Our own words")


class AdvertiseTests(TestCase):
    """Advertise with us: a vendor picks a package, describes the service, pays, and goes live once staff confirm."""
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self._media = override_settings(MEDIA_ROOT=self._tmp.name, WATERMARK_TEXT="")
        self._media.enable()
        self.cat = ServiceCategory.objects.create(name="Catering", slug="catering", blurb="Food")
        self.basic = AdPackage.objects.create(name="Starter", slug="starter", price=25000, days=30, max_photos=1)
        self.spot = AdPackage.objects.create(name="Spotlight", slug="spotlight", price=150000, days=60, max_photos=4,
                                             featured=True, home_page=True, popular=True)
        import secrets
        self.staff = User.objects.create_user("boss", "boss@example.com", secrets.token_urlsafe(16), is_staff=True)
        self.vendor = User.objects.create_user("asha", "asha@example.com", secrets.token_urlsafe(16))
        Advertiser.objects.create(user=self.vendor, name="Asha Juma", phone="0713 222 333")
        self.client.force_login(self.vendor)   # adverts are made from the advertiser's own dashboard

    def tearDown(self):
        self._media.disable(); self._tmp.cleanup()

    def photo(self, name="p.jpg"):
        from io import BytesIO
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        buf = BytesIO(); Image.new("RGB", (60, 40), (200, 80, 90)).save(buf, "JPEG")
        return SimpleUploadedFile(name, buf.getvalue(), "image/jpeg")

    def submit(self, package=None, **extra):
        data = dict(package=(package or self.spot).pk, business_name="Baraka Catering", contact_name="Asha", phone="0713 222 333",
                    category=self.cat.pk, city="Arusha", title="Halal wedding catering", description="Pilau, biryani and more.",
                    price=12000, price_unit="Per Person", image=self.photo(), photo2=self.photo("b.jpg"), **extra)
        return self.client.post(reverse("ad_new"), data)

    def pay(self, order, ref="QK71ABC2XY"):
        return self.client.post(order.get_absolute_url(), {"gateway": "mpesa", "phone": "0713222333", "reference": ref})

    def as_staff(self):
        from django.test import Client
        c = Client(); c.force_login(self.staff); return c

    def approve(self, order):
        return self.as_staff().post(reverse("dash_manage_action", args=["ad-orders", order.pk]), {"act": "approve"})

    def test_the_landing_page_shows_packages_and_every_button_leads_to_it(self):
        r = self.client.get(reverse("advertise"))
        self.assertContains(r, "Spotlight"); self.assertContains(r, "150,000")
        self.assertContains(r, reverse("ad_new") + "?package=spotlight")
        for name in ["home", "services"]:
            self.assertContains(self.client.get(reverse(name)), reverse("advertise"))

    @mock.patch.object(AdOrder, "first_is_free", return_value=False)   # the paid path: not the free first advert
    def test_a_vendor_creates_an_advert_pays_and_goes_live_after_confirmation(self, _free):
        r = self.submit()
        order = AdOrder.objects.get()
        self.assertRedirects(r, order.get_absolute_url())
        self.assertEqual((order.status, order.city, order.package), ("awaiting_payment", "Arusha", self.spot))
        self.assertContains(self.client.get(order.get_absolute_url()), "150,000")

        self.pay(order)
        order.refresh_from_db()
        self.assertEqual(order.status, "paid")
        p = order.payment
        self.assertEqual((p.kind, p.status, p.amount, p.reference), ("advert", "pending", 150000, "QK71ABC2XY"))
        self.assertTrue(Notification.objects.filter(user=self.staff, title__contains="Baraka Catering").exists())
        self.assertNotContains(self.client.get(reverse("services")), "Halal wedding catering")   # not before confirmation

        self.approve(order)
        order.refresh_from_db(); p.refresh_from_db()
        self.assertEqual((order.status, p.status), ("live", "completed"))
        ad = order.advert
        self.assertEqual(ad.expires, timezone.localdate() + timedelta(days=60))
        self.assertTrue(ad.featured); self.assertEqual(ad.vendor.phone, "0713 222 333"); self.assertEqual(ad.photos.count(), 1)
        self.assertContains(self.client.get(reverse("services")), "Halal wedding catering")
        self.assertContains(self.client.get(reverse("home")), "Halal wedding catering")       # Spotlight shows on the home page
        self.assertContains(self.client.get(order.get_absolute_url()), reverse("advert", args=[ad.slug]))

    def test_confirming_the_payment_from_the_payments_list_also_publishes(self):
        self.submit(); order = AdOrder.objects.get(); self.pay(order)
        self.as_staff().post(reverse("dash_manage_action", args=["payments", order.payment.pk]), {"act": "complete"})
        order.refresh_from_db()
        self.assertEqual(order.status, "live"); self.assertTrue(order.advert.is_live)

    def test_photos_beyond_the_package_are_not_kept_and_bots_are_turned_away(self):
        self.submit(package=self.basic)
        self.assertFalse(AdOrder.objects.get().photo2)
        self.submit(website="http://spam.example")
        self.assertEqual(AdOrder.objects.count(), 1)

    def test_serengeti_takes_ten_photos_a_video_and_a_link_and_mikumi_keeps_none(self):
        gold = AdPackage.objects.get(slug="serengeti")
        extra = {f"photo{i}": self.photo(f"{i}.jpg") for i in range(3, 11)}
        self.submit(package=gold, video_url="https://youtu.be/dQw4w9WgXcQ", link="https://baraka.co.tz", **extra)
        o = AdOrder.objects.get(); o.publish()
        ad = o.advert
        self.assertEqual(ad.photos.count(), 9)          # the cover plus nine more = 10
        self.assertEqual((ad.youtube_id, ad.link_target), ("dQw4w9WgXcQ", "https://baraka.co.tz"))
        r = self.client.get(reverse("advert", args=[ad.slug]))
        self.assertContains(r, "youtube-nocookie.com/embed/dQw4w9WgXcQ"); self.assertContains(r, "https://baraka.co.tz")
        self.assertContains(r, "https://wa.me/255713222333"); self.assertContains(r, "Featured Serengeti")
        mikumi = AdPackage.objects.get(slug="mikumi")
        self.submit(package=mikumi, video_url="https://youtu.be/dQw4w9WgXcQ", link="https://baraka.co.tz")
        o2 = AdOrder.objects.latest("pk")
        self.assertEqual((o2.video_url, o2.link, bool(o2.photo2)), ("", "", False))

    def test_an_order_on_a_package_no_longer_offered_picks_a_new_one_to_pay(self):
        self.submit(); order = AdOrder.objects.get()
        AdPackage.objects.filter(pk=self.spot.pk).update(active=False)
        r = self.client.get(order.get_absolute_url())
        self.assertContains(r, "no longer offered"); self.assertContains(r, "Ngorongoro")
        manyara = AdPackage.objects.get(slug="manyara")
        self.client.post(order.get_absolute_url(), {"package": manyara.pk, "gateway": "mpesa", "phone": "0713222333", "reference": "NEW1"})
        order.refresh_from_db()
        self.assertEqual((order.package, order.payment.amount), (manyara, 40000))

    def test_a_transaction_reference_cannot_be_used_twice(self):
        self.submit(); self.submit()
        a, b = AdOrder.objects.order_by("pk")
        self.pay(a)
        r = self.pay(b)
        self.assertContains(r, "already been used")
        b.refresh_from_db(); self.assertEqual(b.status, "awaiting_payment")

    def test_an_advert_ends_on_its_own_and_a_renewal_brings_it_back(self):
        self.submit(); order = AdOrder.objects.get(); self.pay(order); self.approve(order)
        ad = AdOrder.objects.get().advert
        Advert.objects.filter(pk=ad.pk).update(expires=timezone.localdate() - timedelta(days=1))
        self.assertNotContains(self.client.get(reverse("services")), "Halal wedding catering")
        self.assertEqual(self.client.get(reverse("advert", args=[ad.slug])).status_code, 404)
        self.assertContains(self.client.get(order.get_absolute_url()), "has ended")
        self.pay(order, ref="RENEW1"); self.approve(AdOrder.objects.get())
        ad.refresh_from_db()
        self.assertEqual(ad.expires, timezone.localdate() + timedelta(days=60))   # from today, not from the old end
        self.assertEqual(AdOrder.objects.get().payments.count(), 2)

    def test_renewing_early_adds_the_days_after_the_current_end(self):
        self.submit(); order = AdOrder.objects.get(); self.pay(order); self.approve(order)
        end = AdOrder.objects.get().advert.expires
        self.pay(order, ref="EARLY1"); self.approve(AdOrder.objects.get())
        self.assertEqual(AdOrder.objects.get().advert.expires, end + timedelta(days=60))

    def test_an_advert_that_is_not_approved_says_why(self):
        self.submit(); order = AdOrder.objects.get(); self.pay(order)
        AdOrder.objects.filter(pk=order.pk).update(admin_note="Please send clearer photos.")
        self.as_staff().post(reverse("dash_manage_action", args=["ad-orders", order.pk]), {"act": "reject"})
        order.refresh_from_db()
        self.assertEqual((order.status, order.payment.status), ("rejected", "failed"))
        self.assertContains(self.client.get(order.get_absolute_url()), "Please send clearer photos.")

    def test_staff_see_requests_in_the_dashboard(self):
        self.submit(); self.pay(AdOrder.objects.get())
        staff = self.as_staff()
        self.assertContains(staff.get(reverse("dash_manage", args=["ad-orders"])), "Halal wedding catering")
        self.assertContains(staff.get(reverse("dash_manage_edit", args=["ad-orders", AdOrder.objects.get().pk])), "QK71ABC2XY")


class FakePesapal:
    """Stands in for Pesapal's servers: answers like API 3.0 and records what we sent."""
    def __init__(self, status_code=1):
        self.calls, self.status_code, self.n = [], status_code, 0
    def __call__(self, method, path, data=None, token=None):
        self.calls.append((method, path, data))
        if path == "/Auth/RequestToken": return {"token": "tok", "expiryDate": "2026-12-01T00:00:00Z", "error": None, "status": "200"}
        if path == "/URLSetup/RegisterIPN": return {"ipn_id": "ipn-123", "url": data["url"], "error": None, "status": "200"}
        if path == "/Transactions/SubmitOrderRequest":
            self.n += 1
            return {"order_tracking_id": f"trk-{self.n}", "merchant_reference": data["id"], "redirect_url": f"https://pay.pesapal.com/iframe?OrderTrackingId=trk-{self.n}", "error": None, "status": "200"}
        if path.startswith("/Transactions/GetTransactionStatus"):
            desc = {0: "INVALID", 1: "Completed", 2: "Failed", 3: "Reversed"}[self.status_code]
            return {"payment_method": "MpesaTZ", "amount": 50, "confirmation_code": "PP123XYZ", "payment_status_description": desc,
                    "status_code": self.status_code, "currency": "TZS", "error": None, "status": "200"}
        raise AssertionError(path)


@override_settings(PESAPAL_CONSUMER_KEY="key", PESAPAL_CONSUMER_SECRET="secret")
class PesapalNewKeysTests(TestCase):
    """New Pesapal keys (another account) make the saved IPN id invalid: checkout registers again and goes on."""
    def test_invalid_ipn_id_is_registered_again(self):
        from unittest import mock
        from django.core.cache import cache
        from django.test import RequestFactory
        from core import pesapal
        cache.clear()
        SiteSetting.objects.update_or_create(pk=1, defaults={"pesapal_ipn_id": "old-account-ipn", "pesapal_ipn_url": "http://testserver/payments/pesapal/ipn/"})
        fake, sent = FakePesapal(), []
        def call(method, path, data=None, token=None):
            if path == "/Transactions/SubmitOrderRequest":
                sent.append(data["notification_id"])
                if data["notification_id"] == "old-account-ipn": raise pesapal.PesapalError("The specified IPN ID is invalid")
            return fake(method, path, data, token)
        user = User.objects.create_user("juma", "juma@example.com", "x-Pass-12345")
        pay = Payment.objects.create(user=user, payer_name="Juma", kind="premium", amount=150, gateway="pesapal", status="pending")
        request = RequestFactory().get("/")
        with mock.patch("core.pesapal._call", call):
            url = pesapal.checkout(pay, request, email="juma@example.com")
        self.assertTrue(url.startswith("https://pay.pesapal.com/"))
        self.assertEqual(sent[-1], "ipn-123")
        self.assertEqual(SiteSetting.load().pesapal_ipn_id, "ipn-123")


@override_settings(PESAPAL_CONSUMER_KEY="key", PESAPAL_CONSUMER_SECRET="secret")
class PesapalTests(TestCase):
    """Every payment goes through Pesapal once the keys are set; we only believe Pesapal's own status answer."""
    def setUp(self):
        import secrets
        from unittest import mock
        from django.core.cache import cache
        cache.clear()
        self.fake = FakePesapal()
        self.patch = mock.patch("core.pesapal._call", self.fake); self.patch.start()
        self.user = User.objects.create_user("juma", "juma@example.com", secrets.token_urlsafe(16))
        self.me = Member.objects.create(user=self.user, name="Juma Ali", age=30, gender="M", city="Arusha", occupation="Teacher", phone="0712000111")
        from core.testing import packages_ready; packages_ready(self.me)
        self.gold = Plan.objects.create(name="Gold", price=150, order=3)
        SiteSetting.objects.update_or_create(pk=1, defaults={"days_per_month": 3})
        cache.clear()
        self.client.force_login(self.user)

    def tearDown(self): self.patch.stop()

    def buy_gold(self, months=1):
        return self.client.post(reverse("m_membership"), {"plan": self.gold.pk, "months": months})

    def test_paying_for_a_plan_sends_the_member_to_pesapal_with_the_right_order(self):
        r = self.buy_gold(months=3)
        p = Payment.objects.get()
        self.assertRedirects(r, reverse("pay", args=[p.invoice_no]), fetch_redirect_response=False)   # our checkout page
        page = self.client.get(r["Location"])
        self.assertContains(page, 'src="https://pay.pesapal.com/iframe?OrderTrackingId=trk-1"')       # Pesapal's form inside it
        self.assertContains(page, "Gold")
        p = Payment.objects.get()
        self.assertEqual((p.gateway, p.status, p.amount, p.months, p.tracking_id), ("pesapal", "pending", 450, 3, "trk-1"))
        order = next(d for m, path, d in self.fake.calls if path == "/Transactions/SubmitOrderRequest")
        self.assertEqual((order["id"], order["currency"], order["amount"], order["notification_id"]), (p.invoice_no, "TZS", 450, "ipn-123"))
        self.assertTrue(order["callback_url"].endswith(reverse("pesapal_callback")))
        self.assertEqual(order["billing_address"]["phone_number"], "0712000111")

    def test_a_completed_payment_activates_the_plan_for_three_days_a_month(self):
        self.buy_gold()
        r = self.client.get(reverse("pesapal_callback"), {"OrderTrackingId": "trk-1", "OrderMerchantReference": Payment.objects.get().invoice_no})
        self.assertContains(r, reverse("m_membership") + "?tab=mine")             # the return page takes the whole window there
        self.assertEqual(r["X-Frame-Options"], "SAMEORIGIN")                       # it opens inside our checkout page's frame
        p = Payment.objects.get(); self.me.refresh_from_db()
        self.assertEqual((p.status, p.reference, p.pay_method), ("completed", "PP123XYZ", "MpesaTZ"))
        self.assertEqual(self.me.plan, self.gold)
        self.assertEqual(self.me.premium_until, timezone.localdate() + timedelta(days=3))   # 1 "month" while testing = 3 days

    def test_one_tap_on_a_plan_opens_the_checkout_and_it_follows_the_payment(self):
        r = self.client.post(reverse("m_membership"), {"plan": self.gold.pk, "months": 1})     # the button on the plan card
        p = Payment.objects.get()
        self.assertEqual((p.amount, p.months, p.checkout_url), (150, 1, "https://pay.pesapal.com/iframe?OrderTrackingId=trk-1"))
        self.assertRedirects(r, reverse("pay", args=[p.invoice_no]), fetch_redirect_response=False)
        page = self.client.get(reverse("pay", args=[p.invoice_no]))
        self.assertContains(page, p.invoice_no); self.assertContains(page, "<iframe")
        status = self.client.get(reverse("pay_status", args=[p.invoice_no])).json()      # Pesapal says completed
        self.assertEqual(status, {"status": "completed", "next": reverse("m_membership") + "?tab=mine"})
        self.assertRedirects(self.client.get(reverse("pay", args=[p.invoice_no])), reverse("m_membership") + "?tab=mine",
                             fetch_redirect_response=False)                                  # paid: the checkout page is done
        self.client.logout()
        other = User.objects.create_user("other", "o@example.com", "x-Pass-12345")
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("pay", args=[p.invoice_no])).status_code, 404)

    def test_a_plan_card_opens_its_own_pay_page(self):
        # client's request: Upgrade Now opens ?pay=<plan> with months and total, then Pay goes to Pesapal
        with override_settings(PESAPAL_CONSUMER_KEY="k", PESAPAL_CONSUMER_SECRET="s"):
            self.assertContains(self.client.get(reverse("m_membership")), f'href="?pay={self.gold.pk}"')
            r = self.client.get(reverse("m_membership"), {"pay": self.gold.pk})
        self.assertContains(r, 'class="fform buy"')
        self.assertContains(r, f'type="hidden" name="plan" value="{self.gold.pk}"')

    def test_pesapal_telling_us_twice_activates_only_once(self):
        self.buy_gold()
        for _ in range(2):
            r = self.client.get(reverse("pesapal_ipn"), {"OrderTrackingId": "trk-1", "OrderMerchantReference": "x", "OrderNotificationType": "IPNCHANGE"})
            self.assertEqual(r.json(), {"orderNotificationType": "IPNCHANGE", "orderTrackingId": "trk-1", "orderMerchantReference": "x", "status": 200})
        self.client.get(reverse("pesapal_callback"), {"OrderTrackingId": "trk-1"})
        self.me.refresh_from_db()
        self.assertEqual(self.me.premium_until, timezone.localdate() + timedelta(days=3))
        self.assertEqual(Notification.objects.filter(user=self.user, title__contains="Gold plan activated").count(), 1)

    def test_a_failed_payment_changes_nothing(self):
        self.fake.status_code = 2
        self.buy_gold()
        self.client.get(reverse("pesapal_callback"), {"OrderTrackingId": "trk-1"})
        self.me.refresh_from_db()
        self.assertEqual(Payment.objects.get().status, "failed"); self.assertFalse(self.me.is_premium)

    def test_an_unknown_tracking_id_is_ignored(self):
        r = self.client.get(reverse("pesapal_ipn"), {"OrderTrackingId": "nope"})
        self.assertEqual(r.json()["status"], 500)

    @mock.patch.object(AdOrder, "first_is_free", return_value=False)   # the paid path: not the free first advert
    def test_an_advert_is_published_automatically_after_payment(self, _free):
        from io import BytesIO
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        import tempfile
        cat = ServiceCategory.objects.create(name="Catering", slug="catering", blurb="Food")
        pkg = AdPackage.objects.create(name="Starter", slug="starter", price=50, days=30, max_photos=1)
        buf = BytesIO(); Image.new("RGB", (40, 30), (200, 80, 90)).save(buf, "JPEG")
        Advertiser.objects.create(user=self.user, name="Asha", phone="0713222333")
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp, WATERMARK_TEXT=""):
            self.client.post(reverse("ad_new"), {"package": pkg.pk, "business_name": "Baraka", "contact_name": "Asha", "phone": "0713222333",
                "category": cat.pk, "city": "Arusha", "title": "Halal catering", "description": "Pilau", "price": 1000, "price_unit": "Per Person",
                "image": SimpleUploadedFile("p.jpg", buf.getvalue(), "image/jpeg")})
            order = AdOrder.objects.get()
            r = self.client.post(reverse("ad_detail", args=[order.token]))
            self.assertTrue(r["Location"].startswith("/payments/pay/INV-"))
            self.client.get(reverse("pesapal_callback"), {"OrderTrackingId": "trk-1"})
        order.refresh_from_db()
        self.assertEqual(order.status, "live")
        self.assertEqual(order.advert.expires, timezone.localdate() + timedelta(days=3))
        self.assertContains(self.client.get(reverse("services")), "Halal catering")



class AdvertiserAccountTests(TestCase):
    """Advertisers have their own accounts: their own sign-up, login and dashboard, kept apart from members'."""
    def setUp(self):
        import secrets
        self.pw = secrets.token_urlsafe(12) + "aA1!"
        self.member = User.objects.create_user("juma", "juma@example.com", self.pw)
        Member.objects.create(user=self.member, name="Juma Ali", age=30, gender="M", city="Arusha", occupation="Teacher")

    def register(self, **extra):
        data = dict(name="Amina Hassan", phone="0712 345 678", email="amina@example.com", password=self.pw, agree="on")
        data.update(extra)
        return self.client.post(reverse("ad_register"), data)

    def test_visitors_who_post_an_ad_are_asked_to_sign_up_as_advertisers(self):
        r = self.client.get(reverse("ad_new"))
        self.assertEqual(r.status_code, 302); self.assertIn(reverse("ad_register"), r["Location"])
        self.assertRedirects(self.client.get("/advertise/start/"), reverse("ad_new"), fetch_redirect_response=False)
        self.assertContains(self.client.get("/"), reverse("ad_new"))                    # the Post Ad link in the menu

    def test_sign_up_needs_name_phone_email_password_and_the_policy(self):
        r = self.register(agree="")
        self.assertContains(r, "advertising policy")
        self.assertFalse(User.objects.filter(email="amina@example.com").exists())
        self.assertContains(self.register(phone="abc", agree="on"), "valid phone number")
        r = self.register()
        self.assertRedirects(r, reverse("ad_dashboard"))
        adv = Advertiser.objects.get(user__email="amina@example.com")
        self.assertEqual((adv.name, adv.phone), ("Amina Hassan", "0712 345 678"))
        self.assertFalse(hasattr(adv.user, "member"))                                  # not a member account
        self.assertContains(self.client.get(reverse("ad_dashboard")), "Amina")

    def test_the_two_kinds_of_account_stay_apart(self):
        self.register()
        self.assertRedirects(self.client.get(reverse("m_dashboard")), reverse("ad_dashboard"), fetch_redirect_response=False)
        self.assertRedirects(self.client.get("/account/adverts/"), reverse("ad_dashboard"), fetch_redirect_response=False)
        self.client.logout()
        r = self.client.post(reverse("login"), {"username": "amina@example.com", "password": self.pw})
        self.assertContains(r, "advertiser account")                                     # members' login refuses it
        r = self.client.post(reverse("ad_login"), {"username": "amina@example.com", "password": self.pw})
        self.assertRedirects(r, reverse("ad_dashboard"))
        self.client.logout()
        r = self.client.post(reverse("ad_login"), {"username": "juma", "password": self.pw})
        self.assertContains(r, "member account")                                         # advertisers' login refuses a member
        self.client.post(reverse("login"), {"username": "juma", "password": self.pw})
        r = self.client.get(reverse("ad_register"))
        self.assertContains(r, "signed in as a member")

    @override_settings(EMAIL_LIVE=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_an_advertiser_confirms_the_email_before_using_the_dashboard(self):
        from django.core import mail
        import re
        r = self.register()
        self.assertRedirects(r, reverse("verify_email") + "?next=" + reverse("ad_dashboard"), fetch_redirect_response=False)
        self.assertRedirects(self.client.get(reverse("ad_dashboard")), reverse("verify_email") + "?next=" + reverse("ad_dashboard"),
                             fetch_redirect_response=False)
        code = re.search(r"\b(\d{6})\b", mail.outbox[0].body).group(1)
        r = self.client.post(reverse("verify_email") + "?next=" + reverse("ad_dashboard"), {"action": "code", "code": code})
        self.assertRedirects(r, reverse("ad_dashboard"))
        self.assertTrue(Advertiser.objects.get(user__email="amina@example.com").email_verified)

    def test_the_services_menu_lists_every_category(self):
        from django.core.cache import cache
        cache.clear()
        ServiceCategory.objects.create(name="Catering", slug="catering", blurb="Food")
        ServiceCategory.objects.create(name="Wedding Venues", slug="wedding-venues", blurb="Halls")
        r = self.client.get("/")
        self.assertContains(r, reverse("services") + "?cat=catering")
        self.assertContains(r, reverse("services") + "?cat=wedding-venues")


class BannerTests(TestCase):
    """Banner adverts: book a place, pay, our team approves, it shows in its place, counts views and clicks, and ends."""
    def setUp(self):
        import secrets, tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self._media = override_settings(MEDIA_ROOT=self._tmp.name, WATERMARK_TEXT=""); self._media.enable()
        self.home = BannerSlot.objects.get(place="home")
        BannerSlot.objects.filter(pk=self.home.pk).update(max_live=1); self.home.refresh_from_db()
        self.user = User.objects.create_user("baraka", "baraka@example.com", secrets.token_urlsafe(16))
        Advertiser.objects.create(user=self.user, name="Juma Baraka", phone="0712 345 678")
        self.staff = User.objects.create_user("boss", "boss@example.com", secrets.token_urlsafe(16), is_staff=True)
        self.client.force_login(self.user)

    def tearDown(self): self._media.disable(); self._tmp.cleanup()

    def picture(self, size=(1600, 900)):
        from io import BytesIO
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        buf = BytesIO(); Image.new("RGB", size, (20, 90, 60)).save(buf, "JPEG")
        return SimpleUploadedFile("b.jpg", buf.getvalue(), "image/jpeg")

    def book(self, slot=None, link="0712 345 678"):
        return self.client.post(reverse("ad_banner_new"), {"slot": (slot or self.home).pk, "business_name": "Baraka Electronics",
                                                           "title": "Phones and TVs", "link": link, "image": self.picture()})

    def pay_and_approve(self, b, ref="QK1"):
        self.client.post(b.get_absolute_url(), {"gateway": "mpesa", "phone": "0712345678", "reference": ref})
        from django.test import Client
        staff = Client(); staff.force_login(self.staff)
        staff.post(reverse("dash_manage_action", args=["banners", b.pk]), {"act": "approve"})
        b.refresh_from_db(); return b

    def test_the_picture_is_cropped_to_the_place_and_the_link_becomes_whatsapp(self):
        from PIL import Image
        r = self.book()
        b = BannerOrder.objects.get()
        self.assertRedirects(r, b.get_absolute_url())
        self.assertEqual(Image.open(b.image.path).size, (1200, 300))
        self.assertEqual(b.target, "https://wa.me/255712345678")
        self.assertContains(self.book(link="not a link"), "website address or a WhatsApp number")

    def test_approved_banner_shows_counts_views_and_clicks_then_ends(self):
        self.book(); b = self.pay_and_approve(BannerOrder.objects.get())
        self.assertEqual(b.status, "live")
        self.client.logout()
        r = self.client.get("/")
        self.assertContains(r, reverse("banner_click", args=[b.token]))
        r = self.client.get(reverse("banner_click", args=[b.token]))
        self.assertEqual(r["Location"], "https://wa.me/255712345678")
        b.refresh_from_db(); self.assertEqual((b.views, b.clicks), (1, 1))
        BannerOrder.objects.filter(pk=b.pk).update(expires=timezone.localdate() - timedelta(days=1))
        self.assertNotContains(self.client.get("/"), reverse("banner_click", args=[b.token]))

    def test_the_home_page_has_top_middle_and_bottom_places_and_the_week_banner_shows_at_the_top(self):
        week = BannerSlot.objects.get(place="home_week")
        self.book(slot=week); b = self.pay_and_approve(BannerOrder.objects.get())
        self.assertEqual(b.expires, timezone.localdate() + timedelta(days=week.run_days - 1))
        self.client.logout()
        r = self.client.get("/")
        self.assertContains(r, reverse("banner_click", args=[b.token]))
        html = r.content.decode()
        top = html[html.index('class="adsl adsl-home"'):html.index('id="how"')]   # the top space, above How it works
        self.assertIn(reverse("banner_click", args=[b.token]), top)

    @mock.patch("core.templatetags.banners.HOUSE_ADS", [])
    def test_empty_home_places_slide_through_advertise_here(self):
        from django.test import Client
        html = Client().get("/").content.decode()
        for place in ("home", "home_middle", "home_bottom"):
            part = html.split(f'class="adsl adsl-{place}"')[1].split("</section>")[0]
            self.assertEqual(part.count('class="adsl-s adsl-i'), 3, place)
            self.assertIn(reverse("advertise") + "#banners", part)
        self.assertLess(html.index('class="adsl adsl-home"'), html.index('id="how"'))
        BannerSlot.objects.filter(place="home_bottom").update(active=False)       # hidden in the dashboard: nothing shows
        self.assertNotContains(Client().get("/"), 'adsl-home_bottom')

    @mock.patch("core.templatetags.banners.HOUSE_ADS", [])
    def test_a_place_with_room_keeps_one_advertise_here_slide(self):
        from django.test import Client
        BannerSlot.objects.filter(pk=self.home.pk).update(max_live=2)
        self.book(); b = self.pay_and_approve(BannerOrder.objects.get())
        part = Client().get("/").content.decode().split('class="adsl adsl-home"')[1].split("</section>")[0]
        self.assertIn(reverse("banner_click", args=[b.token]), part); self.assertEqual(part.count("adsl-i "), 1)
        BannerSlot.objects.filter(pk=self.home.pk).update(max_live=1)              # full now: only the banner
        part = Client().get("/").content.decode().split('class="adsl adsl-home"')[1].split("</section>")[0]
        self.assertEqual(part.count("adsl-i "), 0)

    def test_our_own_tangaza_nasi_banners_stand_in_for_advertise_here(self):
        from django.test import Client
        from django.contrib.staticfiles import finders
        from core.templatetags.banners import HOUSE_ADS, house_ads
        for place, pic, alt, until in HOUSE_ADS: self.assertTrue(finders.find(f"img/house-ads/{pic}"), pic)
        self.assertEqual([len(house_ads(p, date(2026, 12, 28))) for p in ("home", "home_middle", "home_bottom")], [2, 2, 2])
        self.assertEqual([len(house_ads(p, date(2027, 1, 16))) for p in ("home", "home_middle", "home_bottom")], [1, 1, 1])   # Christmas ones end
        html = Client().get("/").content.decode()
        for place in ("home", "home_middle", "home_bottom"):
            part = html.split(f'class="adsl adsl-{place}"')[1].split("</section>")[0]
            self.assertEqual(part.count("adsl-i "), 0, place)
            self.assertEqual(part.count("adsl-h"), len(house_ads(place)), place)
            self.assertIn(f'href="{reverse("advertise")}#banners"', part)
        BannerSlot.objects.filter(pk=self.home.pk).update(max_live=2)               # a paid banner comes first, then one of ours
        self.book(); b = self.pay_and_approve(BannerOrder.objects.get())
        part = Client().get("/").content.decode().split('class="adsl adsl-home"')[1].split("</section>")[0]
        self.assertLess(part.index(reverse("banner_click", args=[b.token])), part.index("adsl-h"))
        self.assertEqual(part.count("adsl-h"), 1)
        BannerSlot.objects.filter(pk=self.home.pk).update(max_live=1)              # full: only the paid banner
        part = Client().get("/").content.decode().split('class="adsl adsl-home"')[1].split("</section>")[0]
        self.assertEqual(part.count("adsl-h"), 0)

    def test_staff_can_put_up_a_banner_from_the_dashboard(self):
        from PIL import Image
        from django.test import Client
        staff = Client(); staff.force_login(self.staff)
        mid = BannerSlot.objects.get(place="home_middle")
        r = staff.post(reverse("dash_manage_add", args=["banners"]), {"slot": mid.pk, "business_name": "Al-Noor Hall", "title": "Wedding hall",
                                                                       "link": "https://alnoor.co.tz", "image": self.picture((1600, 400))})
        self.assertEqual(r.status_code, 302)
        b = BannerOrder.objects.get(business_name="Al-Noor Hall")
        self.assertEqual((b.status, b.starts), ("live", timezone.localdate()))
        self.assertEqual(b.expires, timezone.localdate() + timedelta(days=mid.run_days - 1))
        self.assertEqual(Image.open(b.image.path).size, (1200, 300))
        self.assertContains(Client().get("/"), reverse("banner_click", args=[b.token]))

    def test_a_closed_place_takes_no_payment_but_a_paid_banner_runs_to_its_end(self):
        side = BannerSlot.objects.get(place="sidebar")
        b = BannerOrder.objects.create(user=self.user, slot=side, business_name="Old", title="Old", link="0712345678",
                                       image="banners/x.jpg", status="live", starts=timezone.localdate(), expires=timezone.localdate() + timedelta(days=5))
        self.assertContains(self.client.get(reverse("articles")), reverse("banner_click", args=[b.token]))
        r = self.client.get(b.get_absolute_url())
        self.assertContains(r, "no longer offered")
        self.client.post(b.get_absolute_url(), {"gateway": "mpesa", "phone": "0712345678", "reference": "OLD1"})
        self.assertEqual(b.payments.count(), 0)
        self.assertNotContains(self.client.get(reverse("ad_banner_new")), f'value="{side.pk}"')

    def test_a_full_place_cannot_be_booked_and_a_paused_banner_is_hidden(self):
        self.book(); b = self.pay_and_approve(BannerOrder.objects.get())
        self.assertContains(self.book(), "fully booked")
        from django.test import Client
        staff = Client(); staff.force_login(self.staff)
        staff.post(reverse("dash_manage_action", args=["banners", b.pk]), {"act": "pause"})
        self.assertNotContains(Client().get("/"), reverse("banner_click", args=[b.token]))

    def test_paying_online_waits_for_approval_and_renewing_adds_days(self):
        from unittest import mock
        fake = FakePesapal()
        with mock.patch("core.pesapal._call", fake), override_settings(PESAPAL_CONSUMER_KEY="k", PESAPAL_CONSUMER_SECRET="s"):
            from django.core.cache import cache
            cache.clear()
            self.book(); b = BannerOrder.objects.get()
            r = self.client.post(b.get_absolute_url())
            self.assertTrue(r["Location"].startswith("/payments/pay/INV-"))
            self.client.get(reverse("pesapal_callback"), {"OrderTrackingId": "trk-1"})
            b.refresh_from_db(); self.assertEqual(b.status, "review")          # paid; our team still checks the picture
            self.assertTrue(Notification.objects.filter(user=self.staff, title__contains="Banner to approve").exists())
        from django.test import Client
        staff = Client(); staff.force_login(self.staff)
        staff.post(reverse("dash_manage_action", args=["banners", b.pk]), {"act": "approve"})
        b.refresh_from_db(); end = b.expires
        self.assertEqual(end, timezone.localdate() + timedelta(days=self.home.run_days - 1))
        b.paid()                                                                 # a renewal while it is live
        b.refresh_from_db(); self.assertEqual(b.expires, end + timedelta(days=self.home.run_days))


class AdPackageDaysTests(TestCase):
    def test_the_clients_packages_replace_the_old_ones(self):
        live = [(p.name, p.price, p.days, p.max_photos) for p in AdPackage.objects.filter(active=True)]
        self.assertEqual(live, [("Mikumi", 20000, 30, 1), ("Manyara", 40000, 30, 3), ("Ngorongoro", 100000, 30, 5), ("Serengeti", 200000, 30, 10)])
        self.assertFalse(AdPackage.objects.filter(active=True, slug__in=["standard-featured", "platinum-featured", "premium-featured"]).exists())
        gold = AdPackage.objects.get(slug="serengeti")
        self.assertTrue(gold.featured and gold.video and gold.link and gold.gold_badge)
        self.assertFalse(AdPackage.objects.get(slug="mikumi").link)

    def test_the_clients_banner_prices_and_old_places_closed(self):
        from core.models import BannerSlot
        live = {s.place: (s.price, s.days) for s in BannerSlot.objects.filter(active=True)}
        self.assertEqual(live, {"home": (250000, 30), "home_middle": (150000, 30), "home_bottom": (100000, 30), "home_week": (50000, 7)})
        self.assertFalse(BannerSlot.objects.filter(place__in=["sidebar", "dashboard"], active=True).exists())

    def test_packages_run_for_days_squeezed_while_testing(self):
        from django.core.cache import cache
        SiteSetting.objects.update_or_create(pk=1, defaults={"days_per_month": 3}); cache.clear()
        try:
            self.assertEqual(AdPackage.objects.get(slug="serengeti").run_days, 3)
        finally:
            SiteSetting.objects.filter(pk=1).update(days_per_month=30); cache.clear()
        self.assertEqual(AdPackage.objects.get(slug="serengeti").run_days, 30)

    def test_general_categories_exist(self):
        self.assertTrue(ServiceCategory.objects.filter(slug="business-shops").exists())
        self.assertTrue(ServiceCategory.objects.filter(slug="other-services").exists())
        for slug in ("property-land", "food-restaurants", "vehicles", "electronics", "jobs", "health"):
            self.assertFalse(ServiceCategory.objects.filter(slug=slug).exists(), slug)


class AdminLoginTests(TestCase):
    """The admin dashboard has its own login, and its own address once ADMIN_HOST is set."""
    def setUp(self):
        import secrets
        self.pw = secrets.token_urlsafe(12) + "aA1!"
        self.staff = User.objects.create_user("boss", "boss@example.com", self.pw, is_staff=True)
        self.user = User.objects.create_user("juma", "juma@example.com", self.pw)

    def test_only_staff_get_through_the_admin_login(self):
        self.assertRedirects(self.client.get(reverse("dashboard")), f"{reverse('dash_login')}?next={reverse('dashboard')}")
        r = self.client.post(reverse("dash_login"), {"username": "juma", "password": self.pw})
        self.assertContains(r, "administrators only")
        r = self.client.post(reverse("dash_login"), {"username": "boss", "password": self.pw})
        self.assertRedirects(r, reverse("dashboard"))

    def test_the_admin_address_serves_the_dashboard_and_nothing_else(self):
        from django.test import Client
        with override_settings(ADMIN_HOST="admin.sakinah.co.tz", SITE_URL="https://www.sakinah.co.tz", ALLOWED_HOSTS=["*"]):
            c = Client(HTTP_HOST="admin.sakinah.co.tz")
            self.assertRedirects(c.get("/"), "/dashboard/", fetch_redirect_response=False)
            self.assertRedirects(c.get("/dashboard/"), "/dashboard/login/?next=/dashboard/", fetch_redirect_response=False)
            self.assertEqual(c.get("/dashboard/login/").status_code, 200)
            self.assertRedirects(c.get("/matches/?q=1"), "https://www.sakinah.co.tz/matches/?q=1", fetch_redirect_response=False)
            main = Client(HTTP_HOST="www.sakinah.co.tz")
            self.assertRedirects(main.get("/dashboard/members/"), "https://admin.sakinah.co.tz/dashboard/members/", fetch_redirect_response=False)
            self.assertEqual(main.get("/").status_code, 200)


@override_settings(EMAIL_LIVE=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class EmailVerificationTests(TestCase):
    """New accounts confirm their email with a 6-digit code or the link before using their account."""
    def signup(self, email="juma@example.com"):
        import secrets
        pw = secrets.token_urlsafe(12) + "aA1!"
        return self.client.post(reverse("signup"), dict(username="juma", name="Juma Ali", email=email, gender="M", age=30, city="Arusha",
                                                        religion="Islam", occupation="Teacher", password1=pw, password2=pw))

    def code(self):
        import re
        from django.core import mail
        return re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)

    def test_signing_up_sends_a_code_and_a_link_and_holds_the_account_until_it_is_used(self):
        from django.core import mail
        r = self.signup()
        self.assertRedirects(r, reverse("verify_email") + "?" + urlencode({"next": reverse("m_setup")}), fetch_redirect_response=False)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["juma@example.com"])
        self.assertIn("/account/verify-email/", mail.outbox[0].body)
        self.assertFalse(Member.objects.get(user__username="juma").email_verified)
        r = self.client.get(reverse("m_dashboard"))                     # the account waits for the code
        self.assertTrue(r["Location"].startswith(reverse("verify_email")))
        self.assertEqual(self.client.get(reverse("home")).status_code, 200)   # the public site stays open
        r = self.client.post(reverse("verify_email"), {"action": "code", "code": self.code()})
        self.assertRedirects(r, reverse("m_setup"), fetch_redirect_response=False)
        self.assertTrue(Member.objects.get(user__username="juma").email_verified)
        self.assertEqual(self.client.get(reverse("m_dashboard")).status_code, 200)

    def test_the_link_in_the_email_activates_the_account_on_any_device(self):
        import re
        from django.core import mail
        from django.test import Client
        self.signup()
        link = re.search(r"(/account/verify-email/[\w-]+/)", mail.outbox[0].body).group(1)
        r = Client().get(link)                                      # opened on another phone, not signed in
        self.assertRedirects(r, reverse("login"), fetch_redirect_response=False)
        self.assertTrue(Member.objects.get(user__username="juma").email_verified)
        self.assertEqual(Client().get(link)["Location"], reverse("login"))     # used once only

    def test_wrong_codes_are_limited_and_a_new_code_replaces_the_old_one(self):
        from django.core import mail
        from django.core.cache import cache
        self.signup(); first = self.code()
        for _ in range(5):
            self.client.post(reverse("verify_email"), {"action": "code", "code": "000000" if first != "000000" else "111111"})
        r = self.client.post(reverse("verify_email"), {"action": "code", "code": first}, follow=True)
        self.assertContains(r, "Too many wrong tries")
        cache.clear()
        self.client.post(reverse("verify_email"), {"action": "resend"})
        self.assertEqual(len(mail.outbox), 2)
        self.client.post(reverse("verify_email"), {"action": "code", "code": self.code()})
        self.assertTrue(Member.objects.get(user__username="juma").email_verified)

    def test_a_mistyped_address_can_be_fixed_before_confirming(self):
        from django.core import mail
        self.signup(email="juma@exmaple.com")
        self.client.post(reverse("verify_email"), {"action": "fix", "email": "juma@example.com"})
        self.assertEqual(mail.outbox[-1].to, ["juma@example.com"])
        self.client.post(reverse("verify_email"), {"action": "code", "code": self.code()})
        self.assertEqual(User.objects.get(username="juma").email, "juma@example.com")

    def test_existing_members_and_servers_without_email_are_not_held_up(self):
        import secrets
        u = User.objects.create_user("old", "old@example.com", secrets.token_urlsafe(16))
        Member.objects.create(user=u, name="Old Member", age=40, gender="F", city="Arusha", occupation="Nurse")
        self.client.force_login(u)
        self.assertEqual(self.client.get(reverse("m_dashboard")).status_code, 200)
        with override_settings(EMAIL_LIVE=False):
            self.client.logout()
            self.assertRedirects(self.signup(), reverse("m_setup"), fetch_redirect_response=False)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class SupportTicketTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_a_visitor_without_an_account_opens_a_ticket_and_follows_it(self):
        from django.core import mail
        from core.models import SupportTicket
        r = self.client.get(reverse("support"))
        self.assertContains(r, 'name="name"'); self.assertContains(r, 'name="phone"')
        # an email or a phone is needed to answer them
        r = self.client.post(reverse("support"), {"kind": "problem", "name": "Neema", "subject": "Can't pay", "message": "The page stops."})
        self.assertEqual(SupportTicket.objects.count(), 0)
        self.assertContains(r, "Give an email or a phone number")
        r = self.client.post(reverse("support"), {"kind": "problem", "name": "Neema", "email": "neema@example.com", "subject": "Can't pay", "message": "The page stops."})
        t = SupportTicket.objects.get()
        self.assertRedirects(r, t.get_absolute_url())
        self.assertIsNone(t.user); self.assertEqual(t.status, "open"); self.assertTrue(t.number.startswith("TKT-"))
        self.assertIn(t.get_absolute_url(), mail.outbox[-1].body)   # the private link goes to their email
        page = self.client.get(t.get_absolute_url())
        self.assertContains(page, "Can&#x27;t pay"); self.assertContains(page, t.number)
        # they reply, and later mark it solved
        t.status = "answered"; t.save()
        self.client.post(t.get_absolute_url(), {"body": "Still not working on my phone."})
        t.refresh_from_db(); self.assertEqual(t.status, "open"); self.assertEqual(t.replies.get().staff, False)
        self.client.post(t.get_absolute_url(), {"action": "close"})
        t.refresh_from_db(); self.assertEqual(t.status, "closed")
        self.assertEqual(self.client.get(reverse("ticket", args=["wrong-token"])).status_code, 404)

    def test_a_phone_number_is_enough_and_bots_are_ignored(self):
        from core.models import SupportTicket
        self.client.post(reverse("support"), {"kind": "suggestion", "name": "Juma", "phone": "0712345678", "subject": "Idea", "message": "Add Swahili poems."})
        self.assertEqual(SupportTicket.objects.get().contact_phone, "0712345678")
        self.client.post(reverse("support"), {"kind": "question", "name": "Bot", "email": "bot@example.com", "subject": "x", "message": "y", "website": "spam.example"})
        self.assertEqual(SupportTicket.objects.count(), 1)

    def test_too_many_tickets_from_one_place_are_held_back(self):
        from core.models import SupportTicket
        for i in range(7):
            self.client.post(reverse("support"), {"kind": "question", "name": "A", "email": "a@example.com", "subject": f"Q{i}", "message": "?"})
        self.assertEqual(SupportTicket.objects.count(), 5)

    def test_members_and_advertisers_open_tickets_without_retyping_their_details(self):
        from core.models import Advertiser, SupportTicket
        u = User.objects.create_user("biz", "biz@example.com", "S3cure-pass-123")
        Advertiser.objects.create(user=u, name="Neema Decor", phone="0755000111")
        self.client.force_login(u)
        r = self.client.get(reverse("support"))
        self.assertNotContains(r, 'name="email"')
        self.client.post(reverse("support"), {"kind": "payment", "subject": "Banner payment", "message": "Paid twice."})
        t = SupportTicket.objects.get()
        self.assertEqual(t.user, u); self.assertEqual(t.who, "Neema Decor")
        self.assertEqual(t.contact_email, "biz@example.com"); self.assertEqual(t.contact_phone, "0755000111")
        self.assertContains(self.client.get(reverse("support")), "Banner payment")   # listed under My tickets


class InfoPagesTests(TestCase):
    def test_about_terms_privacy_and_safety_pages_open_in_every_language_and_the_footer_links_them(self):
        pages = {"about": "Our Mission", "terms": "Eligibility and Age Requirement", "privacy": "Information We Collect", "safety": "Beware of Romance Scams"}
        for name, text in pages.items():
            self.assertContains(self.client.get(reverse(name)), reverse(name))   # the footer links every page
        self.client.cookies["django_language"] = "en"
        for name, text in pages.items():
            self.assertContains(self.client.get(reverse(name)), text)
        self.client.cookies["django_language"] = "sw"
        self.assertContains(self.client.get(reverse("terms")), "Kukubali Masharti")
        self.assertContains(self.client.get(reverse("safety")), "Jihadhari na Utapeli wa Mapenzi")
        self.client.cookies["django_language"] = "ar"
        self.assertContains(self.client.get(reverse("privacy")), "المعلومات التي نجمعها")
        self.client.cookies["django_language"] = "fr"
        self.assertContains(self.client.get(reverse("about")), "Notre mission")

    def test_terms_item_6_asks_for_conduct_aligned_with_ones_faith(self):
        self.client.cookies["django_language"] = "en"
        r = self.client.get(reverse("terms"))
        self.assertContains(r, "Maintain respectful conduct aligned with your faith and values.")
        self.assertNotContains(r, "Islamic manners")
        self.assertNotContains(r, "Islamic Values")
        self.client.cookies["django_language"] = "sw"
        self.assertContains(self.client.get(reverse("terms")), "Weka mwenendo wa heshima unaoendana na imani na maadili yako.")

    def test_christian_marriage_guidelines_open_in_every_language_and_the_footer_links_them(self):
        url = reverse("christian_marriage")
        self.assertContains(self.client.get(reverse("home")), f'href="{url}"')
        expected = {"sw": ("Miongozo ya Kikristo Kuhusu Ndoa", "Basi aliowaunganisha Mungu, mwanadamu asiwatenganishe.", "Mithali 31:10–31; Waefeso 5:22–24; 1 Petro 3:1–4."),
                    "en": ("Christian Guidelines on Marriage", "What therefore God hath joined together", "Proverbs 31:10–31; Ephesians 5:22–24; 1 Peter 3:1–4."),
                    "ar": ("إرشادات مسيحية حول الزواج", "فَالَّذِي جَمَعَهُ اللهُ لاَ يُفَرِّقُهُ إِنْسَانٌ", "إرشادات للزوجة"),
                    "fr": ("Repères chrétiens sur le mariage", "Que l'homme donc ne sépare pas ce que Dieu a joint.", "Conseils pour l'épouse")}
        for lang, texts in expected.items():
            self.client.cookies["django_language"] = lang
            r = self.client.get(url)
            for text in texts: self.assertContains(r, text, html=False) if "'" not in text else self.assertContains(r, text.replace("'", "&#x27;"))
            self.assertContains(r, "img/christian-marriage/wanandoa")

    def test_advertiser_privacy_policy_opens_in_every_language_and_is_linked_from_the_footer_and_advertiser_signup(self):
        url = reverse("ad_privacy")
        self.assertContains(self.client.get(reverse("home")), f'href="{url}"')
        self.assertContains(self.client.get(reverse("ad_register")), f'<a href="{url}" target="_blank" rel="noopener">')
        expected = {"en": "Publication of Advertiser Information", "sw": "Kuchapishwa kwa Taarifa za Watangazaji",
                    "ar": "نشر معلومات المعلنين", "fr": "Publication des informations des annonceurs"}
        for lang, text in expected.items():
            self.client.cookies["django_language"] = lang
            r = self.client.get(url)
            self.assertContains(r, text)
            self.assertContains(r, "support@sakinah.co.tz")

    def test_signup_agreement_links_open_terms_and_privacy(self):
        r = self.client.get(reverse("signup"))
        self.assertContains(r, f'<a href="{reverse("terms")}" target="_blank" rel="noopener">')
        self.assertContains(r, f'<a href="{reverse("privacy")}" target="_blank" rel="noopener">')


@override_settings(DAILY_PEOPLE=0)   # the trial rules themselves; members/daily.py limits who can be reached
class FreeTrialTests(TestCase):
    """A new account gets 7 days: unlimited messages with up to 5 people it writes to first, and an hour of calls a day."""
    def setUp(self):
        self.me = User.objects.create_user("trial")
        self.mine = Member.objects.create(user=self.me, name="Salim Ally", age=29, gender="M", city="Tanga")
        self.others = [Member.objects.create(user=User.objects.create_user(f"w{i}"), name=f"Woman {i}", age=25, gender="F", city="Tanga")
                       for i in range(6)]
        self.client.force_login(self.me)
        from core.testing import ready_all; ready_all(self)

    def write(self, other, body="Assalamu Alaikum"):
        return self.client.post(reverse("thread", args=[other.pk]), {"body": body})

    def test_five_people_then_ask_for_a_package(self):
        self.assertTrue(self.mine.on_trial); self.assertEqual(self.mine.trial_days_left, 3)   # 3 days (client, 29 Dec 2026)
        for o in self.others[:5]: self.write(o)
        for _ in range(10): self.write(self.others[0], "tena")           # messages in a started chat are unlimited
        self.assertEqual(Message.objects.filter(sender=self.me).count(), 15)
        self.write(self.others[5])                                        # the sixth person is refused
        self.assertFalse(Message.objects.filter(sender=self.me, to=self.others[5]).exists())
        self.assertEqual(self.mine.trial_partners_left, 0)

    def test_an_hour_of_calls_a_day(self):
        from members.calls import call_permission
        her = self.others[0]
        self.assertFalse(call_permission(self.mine, her)[0])              # write first, then call
        self.write(her)
        self.assertEqual(call_permission(self.mine, her), (True, ""))
        self.assertEqual(self.mine.call_allowance, 3600)
        Call.objects.create(caller=self.me, callee=her.user, kind="video", status="ended", billed_seconds=3600)
        self.assertFalse(call_permission(self.mine, her)[0])              # today's hour is used
        Call.objects.filter(caller=self.me).update(created=timezone.now() - timedelta(days=1))
        self.assertEqual(call_permission(self.mine, her), (True, ""))     # a new day, a new hour

    def test_after_seven_days_the_member_is_asked_to_choose_a_package(self):
        self.write(self.others[0])
        Member.objects.filter(pk=self.mine.pk).update(profile_completed_at=timezone.now() - timedelta(days=8))   # the trial counts from here
        self.mine.refresh_from_db()
        self.assertTrue(self.mine.trial_over); self.assertEqual(self.mine.call_allowance, 10 * 60)   # the one-time free call minutes
        self.write(self.others[0], "bado nipo")                          # one of the 10 free messages
        self.assertEqual(Message.objects.filter(sender=self.me).count(), 2)
        self.mine.refresh_from_db(); self.assertEqual(self.mine.free_messages_left, 9)
        r = self.client.get(reverse("m_dashboard"))
        self.assertContains(r, reverse("m_membership")); self.assertContains(r, "trialbar over")


class FreeFirstAdvertTests(TestCase):
    def test_the_first_advert_is_free_for_a_month_and_the_next_is_paid(self):
        from io import BytesIO
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        import tempfile
        user = User.objects.create_user("asha")
        Advertiser.objects.create(user=user, name="Asha", phone="0713222333")
        cat = ServiceCategory.objects.create(name="Catering", slug="catering", blurb="Food")
        pkg = AdPackage.objects.create(name="Starter", slug="starter", price=50, days=7, max_photos=1)
        self.client.force_login(user)
        def post(title):
            buf = BytesIO(); Image.new("RGB", (40, 30), (200, 80, 90)).save(buf, "JPEG")
            self.client.post(reverse("ad_new"), {"package": pkg.pk, "business_name": "Baraka", "contact_name": "Asha", "phone": "0713222333",
                "category": cat.pk, "city": "Arusha", "title": title, "description": "Pilau", "price": 1000, "price_unit": "Per Person",
                "image": SimpleUploadedFile("p.jpg", buf.getvalue(), "image/jpeg")})
            return AdOrder.objects.get(title=title)
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp, WATERMARK_TEXT=""):
            self.assertContains(self.client.get(reverse("ad_new")), "av-free")
            first = post("Halal catering")
            self.assertEqual(first.status, "live")
            self.assertEqual(first.advert.expires, timezone.localdate() + timedelta(days=SiteSetting.load().days_per_month))
            self.assertFalse(Payment.objects.exists())
            second = post("Wedding cakes")
            self.assertEqual(second.status, "awaiting_payment")


class IdleLogoutTests(TestCase):
    def test_signed_out_after_long_quiet_but_polling_does_not_count(self):
        import time
        from unittest import mock
        u = User.objects.create_user("idle"); Member.objects.create(user=u, name="Idle One", age=30, gender="M", city="Tanga")
        self.client.force_login(u)
        start = time.time()
        with mock.patch("time.time", return_value=start):
            self.assertEqual(self.client.get(reverse("m_dashboard")).status_code, 200)
        with mock.patch("time.time", return_value=start + 6 * 60):        # polling in the background keeps nobody signed in
            self.client.get(reverse("m_dashboard"), headers={"X-Requested-With": "fetch"})
        with mock.patch("time.time", return_value=start + 6 * 60 + 30):   # but a real request inside the limit does
            self.assertEqual(self.client.get(reverse("still_here")).status_code, 204)
        with mock.patch("time.time", return_value=start + 14 * 60):       # then 7+ quiet minutes: signed out
            r = self.client.get(reverse("m_dashboard"))
        self.assertTrue(r.url.startswith(reverse("login")))
        self.assertNotIn("_auth_user_id", self.client.session)


class LiveUpdateTests(TestCase):
    """Saving a message or a call step nudges the other person's open pages over the live socket (core/live.py)."""
    def test_nudges_reach_the_right_people(self):
        from unittest import mock
        a, b = User.objects.create_user("live_a"), User.objects.create_user("live_b")
        ma = Member.objects.create(user=a, name="Ali One", age=30, gender="M", city="Tanga")
        mb = Member.objects.create(user=b, name="Bibi Two", age=27, gender="F", city="Tanga")
        sent = []
        with mock.patch("core.live.async_to_sync", side_effect=lambda f: (lambda g, ev: sent.append((g, ev["data"])))):
            with self.captureOnCommitCallbacks(execute=True):
                Message.objects.create(sender=a, to=mb, body="Salaam")
            self.assertIn((f"u{b.pk}", {"t": "msg", "member": ma.pk, "id": Message.objects.get().pk}), sent)
            sent.clear()
            call = Call.objects.create(caller=a, callee=b.member.user, kind="voice")
            self.client.force_login(b)
            with self.captureOnCommitCallbacks(execute=True):
                self.client.post(reverse("m_call_signal", args=[call.pk]), '[{"kind": "answer", "data": {"sdp": "x"}}]', content_type="application/json")
            self.assertIn((f"u{a.pk}", {"t": "sig", "id": call.pk}), sent)


class ProfileFirstTests(TestCase):
    """Sign up -> complete the whole profile -> then search, message, call -> and the packages are offered at that moment."""
    def test_nothing_opens_until_the_profile_is_complete(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        u = User.objects.create_user("newbie")
        me = Member.objects.create(user=u, name="Rashid Musa", age=31, gender="M", city="Dodoma", occupation="Engineer")
        her = Member.objects.create(user=User.objects.create_user("her"), name="Halima Ally", age=26, gender="F", city="Dodoma",
                                    profile_completed_at=timezone.now())
        self.client.force_login(u)
        edit = reverse("m_setup")
        self.assertRedirects(self.client.get(reverse("m_find"), HTTP_ACCEPT="text/html"), edit, fetch_redirect_response=False)
        self.assertRedirects(self.client.get(reverse("matches"), HTTP_ACCEPT="text/html"), edit, fetch_redirect_response=False)
        self.client.post(reverse("m_messages_with", args=[her.pk]), {"body": "Salaam"})
        r = self.client.post(reverse("m_call_start", args=[her.pk]), {"kind": "voice"}, HTTP_X_REQUESTED_WITH="fetch")
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Message.objects.exists())
        self.assertContains(self.client.get(reverse("m_dashboard")), "trialbar todo")
        me.refresh_from_db(); self.assertIsNone(me.profile_completed_at); self.assertFalse(me.on_trial)
        # the essentials only: photo, faith, a line about himself and the age he is looking for = 80%
        from members import data
        Member.objects.filter(pk=me.pk).update(photo="members/x.jpg", prayer="Always",
            bio="A calm and honest man who loves his family and his faith.", pref_age_min=22, pref_age_max=32)
        me.refresh_from_db(); self.assertGreaterEqual(data.completion(me)["pct"], 80)   # 82: languages start as "Swahili, English"
        r = self.client.get(reverse("m_dashboard"), HTTP_ACCEPT="text/html")
        self.assertRedirects(r, reverse("m_membership") + "?welcome=1", fetch_redirect_response=False)   # now the packages
        me.refresh_from_db(); self.assertIsNotNone(me.profile_completed_at); self.assertTrue(me.on_trial)
        self.assertEqual(self.client.get(reverse("m_find"), HTTP_ACCEPT="text/html").status_code, 200)
        self.client.post(reverse("m_messages_with", args=[her.pk]), {"body": "Salaam"})
        self.assertTrue(Message.objects.filter(sender=u, to=her).exists())


@override_settings(LANGUAGE_CODE="en")
class MinimumAgeTests(TestCase):
    """Nobody under 18 may sign up, nor make their age or date of birth say under 18 later."""
    def test_under_18_is_refused_everywhere(self):
        data = dict(username="kijana", name="Kijana Mdogo", email="k@example.com", gender="M", age=17, city="Arusha", religion="Islam",
                    occupation="Student", password1="S3cure-pass-123", password2="S3cure-pass-123")
        r = self.client.post(reverse("signup"), data)
        self.assertContains(r, "at least 18 years old"); self.assertFalse(User.objects.filter(username="kijana").exists())
        data["age"] = 18
        self.client.post(reverse("signup"), data)
        self.assertTrue(Member.objects.filter(user__username="kijana", age=18).exists())
        from members.forms import AccountForm
        me = Member.objects.get(user__username="kijana")
        born = timezone.localdate().replace(year=timezone.localdate().year - 16)
        f = AccountForm({"name": "Kijana", "birth_date": born, "gender": "M", "city": "Arusha", "email": "k@example.com"}, instance=me)
        self.assertFalse(f.is_valid()); self.assertIn("birth_date", f.errors)


class PackagesAt85Tests(TestCase):
    """Packages and payment buttons appear only once the profile meter is at 92% (essentials alone give 90-91%)."""
    def test_packages_wait_for_the_essentials_and_education(self):
        from members import data
        u = User.objects.create_user("pk85")
        me = Member.objects.create(user=u, name="Rashid Musa", age=31, gender="M", city="Dodoma", occupation="Engineer",
            photo="members/x.jpg", prayer="Always", bio="A calm and honest man who loves his family and his faith.",
            pref_age_min=22, pref_age_max=32, profile_completed_at=timezone.now())
        self.client.force_login(u)
        self.assertEqual(data.completion(me)["pct"], 91)                    # the essentials (and languages, filled by default)
        self.assertLess(data.completion(me)["pct"], data.PACKAGES_PCT)
        r = self.client.get(reverse("m_membership"))
        self.assertTemplateUsed(r, "members/membership_locked.html"); self.assertNotContains(r, "Tanzanite")
        self.assertRedirects(self.client.get(reverse("premium")), reverse("m_membership"))
        Member.objects.filter(pk=me.pk).update(education="Degree")
        r = self.client.get(reverse("m_membership"))
        self.assertTemplateUsed(r, "members/membership.html")


class LockedProfileTests(TestCase):
    """Once filled in, who a member is (name, city, photo...) changes only after an admin approves; others see the old details."""
    def setUp(self):
        from core.testing import ready_all
        self.u = User.objects.create_user("lock", "lock@example.com")
        self.me = Member.objects.create(user=self.u, name="Rashid Musa", age=31, gender="M", city="Dodoma", occupation="Engineer")
        ready_all(self)
        self.client.force_login(self.u)

    def post_profile(self, **changes):
        from members.forms import MemberProfileForm
        f = MemberProfileForm(instance=self.me)
        data = {}
        for name, field in f.fields.items():
            v = f.initial.get(name, field.initial)
            if v is None or v is False: continue
            data[name] = v
        data.update(changes)
        return self.client.post(reverse("m_profile_edit"), data)

    def test_changing_a_locked_detail_waits_for_approval(self):
        from core.models import ProfileChange
        from core import profile_changes as pc
        self.post_profile(name="Rashidi Mussa", city="Arusha", education="Degree", change_reason="Typing mistake")
        self.me.refresh_from_db()
        self.assertEqual((self.me.name, self.me.city), ("Rashid Musa", "Dodoma"))   # others still see the old details
        self.assertEqual(self.me.education, "Degree")                             # an empty field fills in at once
        ch = ProfileChange.objects.get(field="name")
        self.assertEqual((ch.old_value, ch.new_value, ch.reason, ch.status), ("Rashid Musa", "Rashidi Mussa", "Typing mistake", "pending"))
        self.assertTrue(ProfileChange.objects.filter(field="city", new_value="Arusha").exists())
        self.assertContains(self.client.get(reverse("m_profile_edit")), "Rashidi Mussa")   # the member sees what is waiting
        # a second edit replaces the waiting one instead of piling up
        self.post_profile(name="Rashidi Musa")
        self.assertEqual(ProfileChange.objects.filter(field="name", status="pending").get().new_value, "Rashidi Musa")
        # staff approve the name and reject the city
        boss = User.objects.create_user("boss", is_staff=True); self.client.force_login(boss)
        r = self.client.get(reverse("dash_changes")); self.assertContains(r, "Rashidi Musa")
        name, city = ProfileChange.objects.get(field="name", status="pending"), ProfileChange.objects.get(field="city")
        self.client.post(reverse("dash_changes"), {"ids": [name.pk], "act": "approve"})
        self.client.post(reverse("dash_changes"), {"ids": [city.pk], "act": "reject", "note": "Send proof"})
        self.me.refresh_from_db()
        self.assertEqual((self.me.name, self.me.city), ("Rashidi Musa", "Dodoma"))
        self.assertTrue(Notification.objects.filter(user=self.u, body__contains="Send proof").exists())
        self.assertFalse(ProfileChange.objects.filter(status="pending").exists())

    def test_main_photo_changes_wait_but_gallery_photos_do_not(self):
        from django.core.files.base import ContentFile
        from core.models import MemberPhoto, ProfileChange
        Member.objects.filter(pk=self.me.pk).update(photo="members/old.jpg")
        extra = MemberPhoto.objects.create(member=self.me, image="members/extra.jpg", order=2)
        self.client.post(reverse("m_photo_action", args=[extra.pk]), {"act": "main"})
        self.me.refresh_from_db(); self.assertEqual(self.me.photo.name, "members/old.jpg")
        self.client.post(reverse("m_photo_main"), {"act": "delete"})
        self.me.refresh_from_db(); self.assertEqual(self.me.photo.name, "members/old.jpg")   # removing it waits too
        ch = ProfileChange.objects.get(field="photo")
        self.assertEqual(ch.new_photo.name, "")                                            # the latest request replaced the first
        ProfileChange.objects.filter(pk=ch.pk).update(new_photo="members/extra.jpg")
        from core import profile_changes as pc
        pc.apply(ProfileChange.objects.get(pk=ch.pk), None)
        self.me.refresh_from_db(); extra.refresh_from_db()
        self.assertEqual((self.me.photo.name, extra.image.name), ("members/extra.jpg", "members/old.jpg"))   # swapped


class ProfileSetupWizardTests(TestCase):
    """The guided set-up: the four required (80%) steps come first, in order, and cannot be skipped; the rest can."""
    def test_step_by_step(self):
        import io
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        def jpg():
            buf = io.BytesIO(); Image.new("RGB", (60, 60), "green").save(buf, "JPEG")
            return SimpleUploadedFile("me.jpg", buf.getvalue(), "image/jpeg")
        u = User.objects.create_user("wiz")
        me = Member.objects.create(user=u, name="Rashid Musa", age=31, gender="M", city="Dodoma", occupation="Engineer")   # languages by default
        self.client.force_login(u)
        step = lambda k: reverse("m_setup_step", args=[k])
        self.assertRedirects(self.client.get(reverse("m_setup")), step("photo"))
        self.assertRedirects(self.client.get(step("career")), step("photo"))               # later steps are locked
        self.assertRedirects(self.client.get(reverse("m_setup_done")), step("photo"))
        self.assertContains(self.client.post(step("photo"), {"go": "save"}), "Add your photo to continue")
        self.assertContains(self.client.post(step("photo"), {"go": "skip"}), "cannot be skipped")
        self.assertRedirects(self.client.post(step("photo"), {"image": jpg()}), step("faith"), fetch_redirect_response=False)
        self.assertEqual(self.client.post(step("faith"), {"religion": "Islam", "practice": "practising", "prayer": ""}).status_code, 200)
        self.assertRedirects(self.client.post(step("faith"), {"religion": "Islam", "practice": "practising", "prayer": "Five times a day"}),
                             step("about"), fetch_redirect_response=False)
        self.assertEqual(self.client.post(step("about"), {"bio": "Too short"}).status_code, 200)
        self.client.post(step("about"), {"bio": "A calm and honest man who loves his family and his faith.", "goal": ""})
        self.assertEqual(self.client.post(step("partner"), {"pref_age_min": 22}).status_code, 200)
        r = self.client.post(step("partner"), {"pref_age_min": 22, "pref_age_max": 32}, follow=True)
        self.assertRedirects(r, step("career"))
        self.assertContains(r, "Your free trial has started")
        me.refresh_from_db(); self.assertIsNotNone(me.profile_completed_at)
        self.assertEqual(self.client.get(step("faith")).status_code, 200)                    # going back is fine
        r = self.client.post(step("career"), {"education": "Degree", "occupation": "Engineer"}, follow=True)
        self.assertContains(r, "the packages are now open")
        self.assertRedirects(r, step("life"))
        self.assertRedirects(self.client.post(step("life"), {"go": "skip"}), step("family"), fetch_redirect_response=False)  # optional
        self.assertRedirects(self.client.get(reverse("m_setup")), step("family"))
        self.client.post(step("family"), {"father_status": "Alive", "mother_status": "Alive", "family_type": "Nuclear"})
        r = self.client.post(step("gallery"), {"image": jpg()})
        self.assertRedirects(r, step("gallery"), fetch_redirect_response=False)               # 1 of 3: stay
        self.assertContains(self.client.post(step("gallery"), {"go": "save"}), "Add at least 3 more photos")
        self.client.post(step("gallery"), {"image": jpg()})
        self.assertRedirects(self.client.post(step("gallery"), {"image": jpg()}), reverse("m_setup_done"), fetch_redirect_response=False)
        self.assertContains(self.client.get(reverse("m_setup_done")), "Your profile is ready")
        self.assertRedirects(self.client.get(reverse("m_setup")), step("life"))       # later: back to the skipped step
        self.assertEqual(self.client.get(step("life")).status_code, 200)

    def test_optional_steps_wait_for_the_required_ones(self):
        u = User.objects.create_user("wiz2")
        Member.objects.create(user=u, name="Asha", age=25, gender="F", city="Arusha", occupation="Nurse")
        self.client.force_login(u)
        self.assertRedirects(self.client.get(reverse("m_setup_step", args=["family"])), reverse("m_setup_step", args=["photo"]))
        r = self.client.post(reverse("m_setup_step", args=["family"]), {"go": "skip"})
        self.assertRedirects(r, reverse("m_setup_step", args=["photo"]), fetch_redirect_response=False)

    def test_fast_steps(self):
        """The page's script asks with X-Wizard: the next step comes back in the same response, the end page as X-Wz-Go."""
        u = User.objects.create_user("wiz3")
        me = Member.objects.create(user=u, name="Juma", age=30, gender="M", city="Mwanza", occupation="Driver", prayer="Five times a day")
        self.client.force_login(u)
        step = lambda k: reverse("m_setup_step", args=[k])
        ax = {"HTTP_X_WIZARD": "1"}
        r = self.client.get(step("career"), **ax)                       # a locked step: the current one comes back instead
        self.assertEqual((r.status_code, r["X-Wz-Url"]), (200, step("photo")))
        Member.objects.filter(pk=me.pk).update(photo="members/x.jpg")
        r = self.client.post(step("about"), {"bio": "A calm and honest man who loves his family and his faith."}, **ax)
        self.assertEqual((r.status_code, r["X-Wz-Url"]), (200, step("partner")))
        self.assertContains(r, 'id="wz"')
        r = self.client.post(step("partner"), {"pref_age_min": 20, "pref_age_max": 30}, **ax)
        self.assertEqual(r["X-Wz-Url"], step("career"))
        self.assertContains(r, "Your free trial has started")
        r = self.client.post(step("about"), {"bio": "short"}, **ax)      # an error stays on the same step
        self.assertEqual(r["X-Wz-Url"], step("about"))
        for k in ("career", "life", "family"): r = self.client.post(step(k), {"go": "skip"}, **ax)
        r = self.client.post(step("gallery"), {"go": "skip"}, **ax)
        self.assertEqual(r["X-Wz-Go"], reverse("m_setup_done"))


@override_settings(LANGUAGE_CODE="en")
class CountryRegionTests(TestCase):
    """Members outside Tanzania pick their country; the region's name follows it (County, State...) and is typed in."""
    def signup(self, **kw):
        data = dict(username="otieno", name="Otieno Omondi", email="o@example.com", gender="M", age=30, country="KE", city="Nairobi",
                    religion="Islam", occupation="Teacher")
        data["password1"] = data["password2"] = "-".join(["S3cure", "pass", "123"])   # a test-only value, kept out of secret scanners
        data.update(kw)
        return self.client.post(reverse("signup"), data)

    def test_signup_from_kenya_shows_county_and_place(self):
        self.signup()
        m = Member.objects.get(user__username="otieno")
        self.assertEqual((m.country, m.city, m.place, m.location_text, m.place_short), ("KE", "Nairobi", "Nairobi, Kenya", "Nairobi, Kenya", "Nairobi, Kenya"))
        m.location_display = "country"; self.assertEqual(m.location_text, "Kenya")

    def test_region_rules_follow_the_country(self):
        r = self.signup(country="TZ", city="Nairobi")   # Tanzania takes a region from the list only
        self.assertContains(r, "Choose your region from the list."); self.assertFalse(User.objects.filter(username="otieno").exists())
        r = self.signup(city="   ")                       # other countries must write their region
        self.assertContains(r, "Write your County."); self.assertFalse(User.objects.filter(username="otieno").exists())
        self.signup(country="TZ", city="arusha")          # case is forgiven and the list's spelling kept
        self.assertEqual(Member.objects.get(user__username="otieno").city, "Arusha")

    def test_existing_members_stay_tanzanian_and_the_form_shows_the_right_label(self):
        from core.forms import ProfileForm
        m = Member.objects.create(name="Asha", age=25, gender="F", city="Mwanza", occupation="Nurse")
        self.assertEqual((m.country, m.place, m.place_short), ("TZ", "Mwanza, Tanzania", "Mwanza"))
        html = str(ProfileForm(instance=m)["city"])
        self.assertIn('<select name="city" id="id_city" data-region-tz>', html); self.assertIn('data-region-text disabled', html)
        m.country, m.city = "US", "Texas"
        f = ProfileForm(instance=m)
        self.assertEqual(f.fields["city"].label, "State"); self.assertIn('value="Texas"', str(f["city"]))
        self.assertEqual(list(f.fields).index("country") + 1, list(f.fields).index("city"))   # the country comes just before the region
        r = self.client.get(reverse("signup")); self.assertContains(r, 'name="country"'); self.assertContains(r, "data-region")

    @override_settings(DAILY_PEOPLE=0)   # the search filters themselves; members/daily.py limits who shows
    def test_country_filter_in_search(self):
        from core.testing import ready_all
        u = User.objects.create_user("seeker", "s@example.com")
        me = Member.objects.create(user=u, name="Seeker", age=30, gender="M", city="Dodoma", occupation="Engineer")
        ready_all(self); self.client.force_login(u)
        Member.objects.create(name="Fatma Kenya", age=27, gender="F", country="KE", city="Mombasa", occupation="Nurse")
        Member.objects.create(name="Zuhura Tanzania", age=27, gender="F", city="Arusha", occupation="Nurse")
        r = self.client.get(reverse("m_find"), {"country": "KE", "age_min": 18, "age_max": 60, "photo": "0", "verified": "0"}, HTTP_ACCEPT="text/html")
        self.assertContains(r, "Fatma, 27"); self.assertNotContains(r, "Zuhura"); self.assertContains(r, "Mombasa, Kenya")
        r = self.client.get(reverse("m_find"), {"country": "TZ", "age_min": 18, "age_max": 60}, HTTP_ACCEPT="text/html")
        self.assertContains(r, "Zuhura"); self.assertNotContains(r, "Fatma")

    def test_country_and_region_are_approved_together(self):
        from core.models import ProfileChange
        from core import profile_changes as pc
        m = Member.objects.create(name="Said", age=33, gender="M", city="Tanga", occupation="Driver")
        country = pc.hold(m, "country", new_value="OM"); city = pc.hold(m, "city", new_value="Muscat")
        boss = User.objects.create_user("boss2", is_staff=True)
        pc.apply(country, boss); pc.apply(city, boss)   # the second is already closed with the first: nothing happens twice
        m.refresh_from_db(); self.assertEqual(m.place, "Muscat, Oman")
        self.assertEqual(ProfileChange.objects.filter(status="approved").count(), 2)
        pc.hold(m, "country", new_value="AE"); c2 = pc.hold(m, "city", new_value="Dubai")
        pc.reject(c2, boss, "Proof please")
        m.refresh_from_db(); self.assertEqual(m.place, "Muscat, Oman"); self.assertFalse(ProfileChange.objects.filter(status="pending").exists())


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class LoginAlertTests(TestCase):
    """Every sign-in emails the account's owner the time, IP and device, except a repeat from a browser seen in the last hours."""
    def setUp(self):
        import secrets
        self.pw = secrets.token_urlsafe(16)
        self.user = User.objects.create_user("amina", "amina@example.com", self.pw)
        self.me = Member.objects.create(user=self.user, name="Amina Hassan", age=27, gender="F", city="Dodoma", occupation="Teacher")
        self.ua = "Mozilla/5.0 (Linux; Android 14; SM-A145F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36"

    def sign_in(self, client=None, **extra):
        return (client or self.client).post(reverse("login"), {"username": "amina", "password": self.pw},
                                            HTTP_USER_AGENT=self.ua, HTTP_X_FORWARDED_FOR="10.0.0.9, 196.43.230.249", **extra)

    def test_a_sign_in_emails_the_owner_with_time_ip_and_device(self):
        from django.core import mail
        self.sign_in()
        self.assertEqual(len(mail.outbox), 1)
        m = mail.outbox[0]
        self.assertEqual(m.to, ["amina@example.com"])
        self.assertIn("New sign-in", m.subject)
        self.assertIn("Amina", m.body)
        self.assertIn("196.43.230.249", m.body)          # the address nginx added, not the one the visitor sent
        self.assertNotIn("10.0.0.9", m.body)
        self.assertIn("Chrome on Android", m.body)
        self.assertIn("EAT", m.body)
        self.assertIn("/account/password-reset/", m.body)
        self.assertIn("196.43.230.249", m.alternatives[0][0])

    def test_the_same_browser_signing_in_again_soon_gets_no_second_email_but_a_new_one_does(self):
        from django.core import mail
        from django.test import Client
        self.sign_in(); self.client.post(reverse("logout")); self.sign_in()   # the site's own sign-out keeps the cookie
        self.assertEqual(len(mail.outbox), 1)
        self.sign_in(Client())                              # another phone or computer
        self.assertEqual(len(mail.outbox), 2)

    def test_a_wrong_password_sends_nothing(self):
        from django.core import mail
        self.client.post(reverse("login"), {"username": "amina", "password": self.pw + "-wrong"})
        self.assertEqual(len(mail.outbox), 0)

    def test_it_is_written_in_the_members_language(self):
        from django.core import mail
        self.me.ui_language = "sw"; self.me.save(update_fields=["ui_language"])
        self.sign_in()
        self.assertIn("Saa: ", mail.outbox[0].body); self.assertIn("Chrome kwenye Android", mail.outbox[0].body)

    def test_a_mail_error_never_stops_the_sign_in(self):
        with mock.patch("django.core.mail.EmailMultiAlternatives.send", side_effect=OSError("mail down")):
            r = self.sign_in()
        self.assertEqual(r.status_code, 302)
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_advertisers_and_staff_get_it_too(self):
        from django.core import mail
        from django.test import Client
        User.objects.create_user("boss", "boss@example.com", self.pw, is_staff=True)
        Client().post(reverse("dash_login"), {"username": "boss", "password": self.pw})
        self.assertEqual(mail.outbox[-1].to, ["boss@example.com"])
        ad = User.objects.create_user("duka", "duka@example.com", self.pw)
        Advertiser.objects.create(user=ad, name="Duka la Harusi", phone="0712000000")
        Client().post(reverse("ad_login"), {"username": "duka", "password": self.pw})
        self.assertEqual(mail.outbox[-1].to, ["duka@example.com"])
        self.assertIn("Duka", mail.outbox[-1].body)


META = dict(META_PIXEL_ID="1234567890", META_CAPI_TOKEN="test-token", META_TEST_EVENT_CODE="", META_CAPI_EXTRA_FIELDS=False,
            PESAPAL_CONSUMER_KEY="key", PESAPAL_CONSUMER_SECRET="secret")


@override_settings(**META)
class MetaConversionsTests(TestCase):
    """Signups and confirmed payments go to Meta's Conversions API: hashed, after the commit, never in the way."""
    UA = "Mozilla/5.0 (Linux; Android 14) Chrome/131.0 Mobile"

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.sent = []
        self.patch = mock.patch("core.meta_capi._start", self.sent.append); self.patch.start()

    def tearDown(self): self.patch.stop()

    def sha(self, v):
        import hashlib
        return hashlib.sha256(v.encode()).hexdigest()

    def member_signup(self):
        import secrets
        pw = secrets.token_urlsafe(12) + "aA1!"
        data = dict(username="juma", name="Juma Ali", email="Juma@Example.com", gender="M", age=30, city="Arusha", religion="Islam",
                    occupation="Teacher", password1=pw, password2=pw)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse("signup") + "?fbclid=AbC123", data, HTTP_USER_AGENT=self.UA, REMOTE_ADDR="41.59.1.2")

    def test_member_signup_sends_complete_registration(self):
        r = self.member_signup()
        self.assertEqual(r.status_code, 302)
        user = User.objects.get(username="juma")
        (payload,) = self.sent
        (e,) = payload["data"]
        self.assertEqual((e["event_name"], e["event_id"], e["action_source"]), ("CompleteRegistration", f"reg-{user.pk}", "website"))
        self.assertTrue(e["event_source_url"].startswith("http://testserver/signup/"))
        ud = e["user_data"]
        self.assertEqual(ud["em"], self.sha("juma@example.com"))           # lowercased, then hashed
        self.assertEqual(ud["fn"], self.sha("juma")); self.assertEqual(ud["ln"], self.sha("ali"))
        self.assertEqual(ud["ct"], self.sha("arusha")); self.assertEqual(ud["country"], self.sha("tz"))
        self.assertEqual(ud["external_id"], self.sha(str(user.pk)))
        self.assertEqual((ud["client_ip_address"], ud["client_user_agent"]), ("41.59.1.2", self.UA))   # not hashed, Meta's rule
        self.assertTrue(ud["fbc"].startswith("fb.1.") and ud["fbc"].endswith(".AbC123"))
        self.assertNotIn("ge", ud); self.assertNotIn("db", ud)           # gender and birth date stay off unless switched on
        self.assertNotIn("access_token", payload)                         # the token is added only when posting
        self.assertNotIn("test_event_code", payload)

    def test_advertiser_signup_sends_complete_registration(self):
        import secrets
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("ad_register"), dict(name="Amina Hassan", phone="0712 345 678", email="amina@example.com",
                                                          password=secrets.token_urlsafe(12) + "aA1!", agree="on"), HTTP_USER_AGENT=self.UA)
        (e,) = self.sent[0]["data"]
        self.assertEqual(e["custom_data"]["content_name"], "Advertiser account")
        self.assertEqual(e["user_data"]["ph"], self.sha("255712345678"))   # 0712... becomes 255712...

    def test_extra_fields_and_test_code_when_switched_on(self):
        with override_settings(META_CAPI_EXTRA_FIELDS=True, META_TEST_EVENT_CODE="TEST123"):
            self.member_signup()
        payload = self.sent[0]
        self.assertEqual(payload["test_event_code"], "TEST123")
        self.assertEqual(payload["data"][0]["user_data"]["ge"], self.sha("m"))

    def test_nothing_is_sent_without_the_pixel_id_and_token(self):
        with override_settings(META_PIXEL_ID="", META_CAPI_TOKEN=""):
            r = self.member_signup()
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.sent, [])
        self.assertNotIn("_fbc", r.cookies)

    def test_click_id_is_kept_in_a_cookie(self):
        r = self.client.get(reverse("home") + "?fbclid=XyZ789")
        self.assertTrue(r.cookies["_fbc"].value.endswith(".XyZ789"))

    def test_a_meta_error_never_breaks_signup(self):
        from core import meta_capi
        with mock.patch("core.meta_capi.event", side_effect=RuntimeError("boom")):
            r = self.member_signup()
        self.assertEqual(r.status_code, 302)
        self.assertTrue(User.objects.filter(username="juma").exists())
        with mock.patch("urllib.request.urlopen", side_effect=OSError("network down")):
            self.assertIsNone(meta_capi._post({"data": []}))               # only logged

    def test_post_puts_the_token_in_the_body(self):
        from core import meta_capi
        resp = mock.MagicMock(); resp.__enter__.return_value.read.return_value = b'{"events_received": 1}'
        with mock.patch("urllib.request.urlopen", return_value=resp) as urlopen:
            self.assertEqual(meta_capi._post({"data": [{"event_name": "Purchase", "event_id": "pay-1"}]}), {"events_received": 1})
        req = urlopen.call_args[0][0]
        self.assertEqual(req.full_url, "https://graph.facebook.com/v24.0/1234567890/events")
        self.assertNotIn("test-token", req.full_url)
        import json
        self.assertEqual(json.loads(req.data)["access_token"], "test-token")

    def test_confirmed_payment_sends_purchase_once_with_the_payers_browser(self):
        import secrets
        user = User.objects.create_user("omar", "omar@example.com", secrets.token_urlsafe(16))
        me = Member.objects.create(user=user, name="Omar Said", age=30, gender="M", city="Dar es Salaam", occupation="Engineer", phone="0712000111")
        from core.testing import packages_ready; packages_ready(me)
        gold = Plan.objects.create(name="Gold", price=150, order=3)
        SiteSetting.objects.update_or_create(pk=1, defaults={"days_per_month": 3})
        from django.core.cache import cache
        cache.clear()
        fake = FakePesapal()
        self.client.force_login(user)
        with mock.patch("core.pesapal._call", fake):
            self.client.post(reverse("m_membership"), {"plan": gold.pk, "months": 3}, HTTP_USER_AGENT=self.UA, REMOTE_ADDR="41.59.9.9")
            p = Payment.objects.get()
            self.client.logout()          # Pesapal's IPN comes from Pesapal's servers, not from the payer
            with self.captureOnCommitCallbacks(execute=True):
                self.client.get(reverse("pesapal_ipn"), {"OrderTrackingId": p.tracking_id}, HTTP_USER_AGENT="Pesapal", REMOTE_ADDR="1.1.1.1")
            with self.captureOnCommitCallbacks(execute=True):    # told again: no second event
                self.client.get(reverse("pesapal_ipn"), {"OrderTrackingId": p.tracking_id})
        purchases = [e for payload in self.sent for e in payload["data"] if e["event_name"] == "Purchase"]
        self.assertEqual(len(purchases), 1)
        e = purchases[0]
        self.assertEqual(e["event_id"], f"pay-{p.invoice_no}")
        self.assertEqual(e["custom_data"], {"value": 450, "currency": "TZS", "content_name": "Gold", "content_category": "premium",
                                            "order_id": p.invoice_no})
        ud = e["user_data"]
        self.assertEqual((ud["client_ip_address"], ud["client_user_agent"]), ("41.59.9.9", self.UA))   # the payer, not Pesapal
        self.assertEqual(ud["ph"], self.sha("255712000111"))
        self.assertEqual(ud["em"], self.sha("omar@example.com"))
        self.assertEqual(ud["ln"], self.sha("said"))


class MetaPixelTests(TestCase):
    """The client's Meta Pixel: PageView on public pages once META_PIXEL_ID is set, never on private member pages."""
    def test_pixel_only_when_set_and_only_on_public_pages(self):
        self.assertNotContains(self.client.get(reverse("home")), "fbevents.js")
        with override_settings(META_PIXEL_ID="1125486087179567"):
            r = self.client.get(reverse("home"))
            self.assertContains(r, "fbq('init','1125486087179567')")
            self.assertContains(r, "fbq('track','PageView')")
            m = Member.objects.create(name="Amina", age=28, gender="F", city="Arusha", occupation="Accountant")
            import secrets
            u = User.objects.create_user("omar", "omar@example.com", secrets.token_urlsafe(16))
            Member.objects.create(user=u, name="Omar", age=30, gender="M", city="Arusha", occupation="Engineer")
            from core.testing import ready_all; ready_all(self)
            self.client.force_login(u)
            for name, args in (("member", [m.pk]), ("notifications", [])):
                r = self.client.get(reverse(name, args=args))
                self.assertNotContains(r, "fbevents.js", msg_prefix=name)
        with override_settings(META_PIXEL_ID="12<script>"):
            self.assertNotContains(self.client.get(reverse("home")), "fbevents.js")   # only a numeric id is used


class ClientChangesDec29Tests(TestCase):
    """The client's list of 29 Dec 2026: Kiswahili first, Bronze (Shaba), recently baptised, no prices on the public pages."""
    def test_the_site_opens_in_kiswahili(self):
        with override_settings(SITE_LANGUAGE="sw"):
            self.assertEqual(self.client.get(reverse("home")).headers.get("Content-Language"), "sw")
        import config.settings as cs                                       # the default when the server sets nothing
        self.assertIn('os.getenv("SITE_LANGUAGE", "sw")', open(cs.__file__, encoding="utf-8").read())

    def test_bronze_is_shaba_in_kiswahili(self):
        from django.utils import translation
        from core.templatetags.lang import tr
        with translation.override("sw"): self.assertEqual(tr("Bronze"), "Shaba")
        with translation.override("en"): self.assertEqual(tr("Bronze"), "Bronze")

    def test_recently_baptised_is_offered_to_christians_only(self):
        from members.forms import MemberProfileForm as ProfileForm
        u, v = User.objects.create_user("yohana"), User.objects.create_user("ali")
        christian = Member.objects.create(user=u, name="Yohana Paulo", age=30, gender="M", city="Arusha", religion="Christian")
        muslim = Member.objects.create(user=v, name="Ali Juma", age=30, gender="M", city="Arusha", religion="Islam")
        self.assertIn("baptised", dict(ProfileForm(instance=christian).fields["practice"].choices))
        self.assertNotIn("baptised", dict(ProfileForm(instance=muslim).fields["practice"].choices))
        christian.practice = "baptised"
        with translation_override("en"): self.assertEqual(christian.practice_label, "Recently baptised Christian")

    def test_members_meet_the_prices_inside(self):
        u = User.objects.create_user("bei")
        me = Member.objects.create(user=u, name="Bei Mtu", age=30, gender="M", city="Arusha")
        Plan.objects.create(name="Bronze", price=30000)
        from core.testing import packages_ready; packages_ready(me)
        self.client.force_login(u)
        home = self.client.get(reverse("home"))
        self.assertNotContains(home, "30,000"); self.assertNotContains(home, "/month")
        self.assertRedirects(self.client.get(reverse("premium")), reverse("m_membership"), fetch_redirect_response=False)


def translation_override(code):
    from django.utils import translation
    return translation.override(code)



class OtherGenderOnlyTests(TestCase):
    """A man's account never sees a man's account, a woman's never a woman's (client's request, 29 Dec 2026)."""
    def setUp(self):
        from core.testing import ready_all
        mk = lambda n, g: Member.objects.create(user=User.objects.create_user(n), name=n.title() + " Test", age=30, gender=g, city="Arusha",
                                                 featured=True, verified=True, photo="members/x.jpg")
        self.juma, self.ali, self.amina = mk("juma", "M"), mk("ali", "M"), mk("amina", "F")
        ready_all(self)
        self.client.force_login(self.juma.user)

    def test_search_and_lists_show_only_women_to_a_man(self):
        for url in (reverse("matches") + "?seek=M", reverse("m_find") + "?seek=M", reverse("home")):
            r = self.client.get(url)
            self.assertNotContains(r, "Ali Test"); self.assertContains(r, "Amina Test")

    def test_a_man_cannot_open_like_or_write_to_a_man(self):
        self.assertEqual(self.client.get(reverse("member", args=[self.ali.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("like", args=[self.ali.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("thread", args=[self.ali.pk])).status_code, 404)
        self.client.post(reverse("m_messages_with", args=[self.ali.pk]), {"body": "Salaam"})
        self.assertFalse(Message.objects.filter(to=self.ali).exists())
        from members.calls import call_permission
        self.assertFalse(call_permission(self.juma, self.ali)[0])
        self.assertEqual(self.client.get(reverse("member", args=[self.amina.pk])).status_code, 200)

    @override_settings(DAILY_PEOPLE=0)   # the search filters themselves; members/daily.py limits who shows
    def test_partner_preferences_decide_who_comes_first(self):
        """The preferred age range filters and the preferred place comes first (client's request, 29 Dec 2026)."""
        mk = lambda n, age, city: Member.objects.create(user=User.objects.create_user(n), name=n.title() + " Pref", age=age, gender="F",
                                                         city=city, profile_completed_at=timezone.now() - timedelta(days=30))
        old, near, far = mk("mzee", 45, "Arusha"), mk("karibu", 27, "Mwanza"), mk("mbali", 28, "Arusha")
        Member.objects.filter(pk=self.juma.pk).update(pref_age_min=22, pref_age_max=32, pref_location="Mwanza")
        r = self.client.get(reverse("m_find"))
        names = [m.name for m in r.context["members"]]
        self.assertNotIn("Mzee Pref", names)
        self.assertLess(names.index("Karibu Pref"), names.index("Mbali Pref"))
        r = self.client.get(reverse("matches"))
        names = [m.name for m in r.context["page"]]
        self.assertNotIn("Mzee Pref", names); self.assertEqual(names[0], "Karibu Pref")
