import os
from datetime import timedelta
from unittest import mock
from django.conf import settings
from django.contrib.auth.models import User
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from core.models import Broadcast, Member, Message, Notification, Payment, Plan

@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class DashboardTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("boss", "boss@example.com", "S3cure-pass-123", is_staff=True)
        self.user = User.objects.create_user("juma", "juma@example.com", "S3cure-pass-123")
        self.juma = Member.objects.create(user=self.user, name="Juma", age=30, gender="M", city="Arusha", occupation="Teacher")
        u2 = User.objects.create_user("asha", "asha@example.com", "S3cure-pass-123")
        self.asha = Member.objects.create(user=u2, name="Asha", age=25, gender="F", city="Dodoma", occupation="Nurse", verified=True)
        self.gold = Plan.objects.create(name="Gold", price=50000)

    def test_admin_can_send_a_test_email_and_sees_why_it_fails(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("dash_email_test"), {"to": "boss@example.com"})
        self.assertEqual(mail.outbox[-1].to, ["boss@example.com"])
        with mock.patch("django.core.mail.EmailMessage.send", side_effect=RuntimeError('Email could not be sent: {"code":"unauthorized","message":"unrecognised IP address 1.2.3.4"}')):
            r = self.client.post(reverse("dash_email_test"), {"to": "boss@example.com"}, follow=True)
        self.assertContains(r, "unrecognised IP address")
        self.assertContains(r, "Authorised IPs")
        # a sign-up code that couldn't be sent shows up in the Communication Center
        from django.core.cache import cache
        from core.verify import remember_failure
        remember_failure(RuntimeError("Sender not valid"))
        self.assertContains(self.client.get(reverse("dash_comms")), "Sender not valid")
        cache.delete("email-last-error")

    def test_only_staff_can_open_dashboard(self):
        url = reverse("dashboard")
        self.assertRedirects(self.client.get(url), f"{reverse('dash_login')}?next={url}")
        self.client.force_login(self.user)
        self.assertRedirects(self.client.get(url), reverse("home"))
        self.client.force_login(self.admin)
        for name in ["dashboard", "dash_members", "dash_comms", "dash_payments", "dash_report", "dash_payments_csv"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        self.assertContains(self.client.get(reverse("dash_search"), {"q": "Asha"}), "Asha")

    def test_admin_login_tab_lands_on_dashboard(self):
        r = self.client.post(reverse("login"), {"username": "boss@example.com", "password": "S3cure-pass-123", "next": reverse("dashboard")})
        self.assertRedirects(r, reverse("dashboard"))

    def test_verify_member_sends_notification(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("dash_member_action", args=[self.juma.pk]), {"act": "verify"})
        self.juma.refresh_from_db(); self.assertTrue(self.juma.verified)
        self.assertTrue(Notification.objects.filter(user=self.user).exists())

    def test_broadcast_channels_and_filters(self):
        self.client.force_login(self.admin)
        url = reverse("dash_comms")
        self.client.post(url, {"channel": "notification", "subject": "Hello", "body": "Hi {name}", "gender": "F"})
        n = Notification.objects.get(); self.assertEqual((n.user, n.body), (self.asha.user, "Hi Asha"))
        self.client.post(url, {"channel": "inapp", "subject": "Seminar", "body": "Come {name}", "verified": "yes"})
        self.assertEqual(Message.objects.get().to, self.asha)
        self.client.post(url, {"channel": "email", "subject": "News", "body": "Dear {name}"})
        self.assertEqual(len([m for m in mail.outbox if m.to != ["info@sakinah.co.tz"]]), 2)
        self.client.post(url, {"channel": "email", "subject": "Later", "body": "x", "draft": "1"})
        self.assertEqual(Broadcast.objects.filter(status="draft").count(), 1)
        self.client.post(url, {"channel": "email", "subject": "", "body": "", "city": "Dodoma", "preview": "1"})
        self.assertEqual(Broadcast.objects.count(), 4)
        self.assertEqual(self.client.get(url, {"city": "Dodoma"}).context["estimate"], 1)

    def test_broadcast_photo_and_language_filters(self):
        self.client.force_login(self.admin)
        Member.objects.filter(pk=self.asha.pk).update(photo="members/asha.jpg", ui_language="sw")
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("dash_comms"), {"channel": "email", "subject": "{name}, add a photo", "body": "Dear {name}", "photo": "no"})
        self.assertEqual([m.to for m in mail.outbox], [[self.juma.user.email], ["info@sakinah.co.tz"]])
        self.assertEqual(mail.outbox[0].subject, "Juma, add a photo")
        member_html = mail.outbox[0].alternatives[0][0]
        self.assertIn("Dear Juma", member_html); self.assertIn("Message from the team", member_html); self.assertIn("Dear Juma", mail.outbox[0].body)
        report = mail.outbox[1]
        self.assertIn("Hawana picha ya profile", report.body); self.assertIn("Juma <juma@example.com>", report.body); self.assertIn("Dear [jina]", report.body)
        self.assertNotIn("Asha", report.body)
        self.assertEqual(report.subject, "Nakala: Add a photo (imetumwa kwa 1 mwanachama)")
        html = report.alternatives[0][0]
        self.assertIn("Ujumbe umetumwa", html); self.assertIn("[jina]", html); self.assertNotIn("{name}", html)
        self.assertIn("juma@example.com", html); self.assertIn(reverse("dash_comms"), html)
        self.assertEqual(self.client.get(reverse("dash_comms"), {"photo": "yes", "language": "sw"}).context["estimate"], 1)
        self.assertEqual(self.client.get(reverse("dash_comms"), {"photo": "yes", "language": "en"}).context["estimate"], 0)

    def test_member_notification_page(self):
        Notification.objects.create(user=self.user, title="Welcome")
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("notifications")), "Welcome")
        self.assertFalse(Notification.objects.filter(read=False).exists())

    def test_manual_payment_activates_and_extends_plan(self):
        self.client.force_login(self.admin)
        data = {"member": self.juma.pk, "kind": "premium", "plan": self.gold.pk, "months": 3, "amount": 150000, "gateway": "mpesa", "status": "completed"}
        self.client.post(reverse("dash_payments"), data)
        p = Payment.objects.get(); self.juma.refresh_from_db()
        self.assertEqual((p.payer_name, p.user), ("Juma", self.user))
        self.assertTrue(p.invoice_no.startswith(f"INV-{timezone.now().year}-"))
        self.assertTrue(self.juma.is_premium)
        first_end = self.juma.premium_until
        self.assertGreater(first_end, timezone.localdate() + timedelta(days=85))
        self.client.post(reverse("dash_payments"), {**data, "months": 1, "amount": 50000})
        self.juma.refresh_from_db(); self.assertGreater(self.juma.premium_until, first_end)
        self.assertEqual(Payment.objects.count(), 2)
        self.assertNotEqual(*Payment.objects.values_list("invoice_no", flat=True))

    def test_pending_payment_confirm_and_refund(self):
        self.client.force_login(self.admin)
        p = Payment.objects.create(user=self.user, payer_name="Juma", kind="premium", plan=self.gold, amount=50000, status="pending")
        self.client.post(reverse("dash_payment_action", args=[p.pk]), {"act": "complete"})
        p.refresh_from_db(); self.juma.refresh_from_db()
        self.assertEqual(p.status, "completed"); self.assertTrue(self.juma.is_premium)
        self.client.post(reverse("dash_payment_action", args=[p.pk]), {"act": "refund"})
        p.refresh_from_db(); self.assertEqual(p.status, "refunded")
        self.assertContains(self.client.get(reverse("dash_receipt", args=[p.pk])), p.invoice_no)

    def test_payment_needs_payer_and_plan(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse("dash_payments"), {"kind": "premium", "months": 1, "amount": 1000, "gateway": "cash", "status": "completed"})
        self.assertEqual(r.status_code, 200); self.assertFalse(Payment.objects.exists())

    def test_ensure_admin_command(self):
        with mock.patch.dict(os.environ, {"ADMIN_EMAIL": "owner@example.com", "ADMIN_PASSWORD": "S3cure-pass-123", "ADMIN_USERNAME": "owner"}):
            call_command("ensure_admin"); call_command("ensure_admin")
        u = User.objects.get(username="owner")
        # the client's Super Admin runs the dashboard but is not a Django superuser, so the developer admin stays private
        self.assertTrue(u.is_staff); self.assertFalse(u.is_superuser); self.assertTrue(u.groups.filter(name="Super Admins").exists())


class AdminAreaTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("boss", "boss@example.com", "S3cure-pass-123", is_staff=True)
        self.root = User.objects.create_superuser("root", "root@example.com", "S3cure-pass-123")
        self.u1 = User.objects.create_user("juma", "juma@example.com", "S3cure-pass-123")
        self.juma = Member.objects.create(user=self.u1, name="Juma Ali", age=30, gender="M", city="Arusha", occupation="Teacher")
        self.u2 = User.objects.create_user("asha", "asha@example.com", "S3cure-pass-123")
        self.asha = Member.objects.create(user=self.u2, name="Asha Said", age=25, gender="F", city="Dodoma", occupation="Nurse", verified=True)
        self.client.force_login(self.admin)

    def test_login_sends_staff_and_members_to_their_dashboards(self):
        self.client.logout()
        self.assertRedirects(self.client.post(reverse("login"), {"username": "boss", "password": "S3cure-pass-123"}), reverse("dashboard"))
        self.client.logout()
        self.assertRedirects(self.client.post(reverse("login"), {"username": "juma", "password": "S3cure-pass-123"}), reverse("m_dashboard"))

    def test_pages_and_variants(self):
        from core.models import Like
        Like.objects.create(user=self.u1, member=self.asha); Like.objects.create(user=self.u2, member=self.juma)
        Message.objects.create(sender=self.u1, to=self.asha, body="Assalamu Alaikum")
        r = self.client.get(reverse("dashboard"))
        self.assertContains(r, "Admin Dashboard"); self.assertContains(r, "Latest Matches"); self.assertContains(r, "Contacted")
        for url in [reverse("dash_members"), reverse("dash_matches"), reverse("dash_matches") + "?tab=all", reverse("dash_matches") + "?tab=messages",
                    reverse("dash_matches") + f"?tab=messages&a={self.juma.pk}&b={self.asha.pk}", reverse("dashboard") + "?range=6",
                    reverse("dash_members") + "?f=pending&gender=M&age=26-35&plan=free&status=pending&per=25"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertContains(self.client.get(reverse("dash_matches")), "Juma Ali")
        self.client.force_login(self.root)
        r = self.client.get(reverse("dashboard"))
        self.assertContains(r, "Welcome, Super Admin"); self.assertContains(r, "Latest Registrations")

    def test_member_filters_and_tabs(self):
        self.juma.status = "suspended"; self.juma.save()
        r = self.client.get(reverse("dash_members"), {"f": "suspended"})
        self.assertContains(r, "Juma Ali"); self.assertNotContains(r, "Asha Said")
        r = self.client.get(reverse("dash_members"), {"q": "asha"})
        self.assertContains(r, "Asha Said"); self.assertNotContains(r, "Juma Ali")

    def test_single_and_bulk_actions(self):
        url = reverse("dash_member_action", args=[self.juma.pk])
        self.client.post(url, {"act": "suspend"})
        self.juma.refresh_from_db(); self.assertEqual(self.juma.status, "suspended")
        self.assertTrue(Notification.objects.filter(user=self.u1, title__contains="suspended").exists())
        bulk = reverse("dash_members_bulk")
        self.client.post(bulk, {"act": "activate", "ids": [self.juma.pk, self.asha.pk]})
        self.juma.refresh_from_db(); self.assertEqual(self.juma.status, "active")
        self.client.post(bulk, {"act": "message", "ids": [self.juma.pk], "subject": "Hello", "body": "Hi {name}"})
        self.assertTrue(Notification.objects.filter(user=self.u1, title="Hello", body="Hi Juma").exists())
        r = self.client.post(bulk, {"act": "export", "ids": [self.asha.pk]})
        self.assertEqual(r["Content-Type"], "text/csv"); self.assertIn(b"Asha Said", r.content); self.assertNotIn(b"Juma Ali", r.content)
        staff_member = Member.objects.create(user=self.admin, name="Boss", age=40, gender="M", city="Arusha", occupation="Admin")
        self.client.post(bulk, {"act": "delete", "ids": [staff_member.pk, self.asha.pk]})
        self.assertTrue(Member.objects.filter(pk=staff_member.pk).exists())
        self.assertFalse(User.objects.filter(username="asha").exists())

    def test_suspended_member_is_hidden_and_locked_out(self):
        self.juma.status = "suspended"; self.juma.save()
        from core.testing import ready_all; ready_all(self)   # browsing members needs a complete profile
        self.client.force_login(self.u2)
        self.assertEqual(self.client.get(reverse("member", args=[self.juma.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("matches"), {"seek": "M"}), "Juma Ali")
        self.client.force_login(self.u1)
        self.assertContains(self.client.get(reverse("m_dashboard")), "Your account is suspended")
        self.assertEqual(self.client.get(reverse("m_help")).status_code, 200)

    def test_import_and_export_csv(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        data = "name,age,gender,city,occupation\nHalima Juma,27,F,Tanga,Teacher\nBad Row,12,F,Tanga,\n".encode()
        self.client.post(reverse("dash_members_import"), {"file": SimpleUploadedFile("m.csv", data, content_type="text/csv")})
        self.assertTrue(Member.objects.filter(name="Halima Juma", age=27, gender="F").exists())
        self.assertFalse(Member.objects.filter(name="Bad Row").exists())
        r = self.client.get(reverse("dash_members_csv"), {"gender": "F"})
        self.assertIn(b"Halima Juma", r.content); self.assertNotIn(b"Juma Ali", r.content)



class ManagePagesTests(TestCase):
    """Every client-managed section works from the dashboard: list, add, edit, delete and row actions, all written to the audit log."""
    def setUp(self):
        from datetime import date
        from django.contrib.auth.models import Group
        from core.models import (Advert, Article, ArticleCategory, Event, EventCategory, FeatureStrip, Inquiry, MessageTemplate, PremiumPerk,
                                 Report, ServiceCategory, SupportTicket, Vendor)
        self.owner = User.objects.create_user("owner", "owner@example.com", "S3cure-pass-123", is_staff=True)
        self.owner.groups.add(Group.objects.get_or_create(name="Super Admins")[0])
        self.staff = User.objects.create_user("helper", "helper@example.com", "S3cure-pass-123", is_staff=True)
        self.mu = User.objects.create_user("asha", "asha@example.com", "S3cure-pass-123")
        self.asha = Member.objects.create(user=self.mu, name="Asha Said", age=25, gender="F", city="Dodoma", occupation="Nurse")
        ec = EventCategory.objects.create(name="Seminars", slug="seminars")
        Event.objects.create(title="Marriage Seminar", category=ec, date=date(2030, 1, 5), city="Arusha")
        Plan.objects.create(name="Gold", price=50000, features="Unlimited messages")
        PremiumPerk.objects.create(text="See who liked you")
        ac = ArticleCategory.objects.create(name="Marriage", slug="marriage")
        Article.objects.create(title="Good Marriage", slug="good-marriage", category=ac, excerpt="Short", body="Long text", published=date(2026, 1, 1))
        FeatureStrip.objects.create(title="Verified", text="Real people")
        MessageTemplate.objects.create(name="Welcome", subject="Karibu", body="Hello {name}")
        sc = ServiceCategory.objects.create(name="Halls", slug="halls", blurb="Wedding halls")
        v = Vendor.objects.create(name="Al Noor", slug="al-noor", city="Dar es Salaam")
        self.ad = Advert.objects.create(category=sc, vendor=v, title="Al Noor Hall", slug="al-noor-hall", city="Dar es Salaam")
        self.report = Report.objects.create(reporter=self.mu, member=self.asha, reason="fake")
        self.inq = Inquiry.objects.create(advert=self.ad, name="Juma", phone="0712000000")
        self.ticket = SupportTicket.objects.create(user=self.mu, subject="Help", message="How do I upgrade?")
        self.client.force_login(self.owner)

    def form_data(self, form):
        data = {}
        for name, field in form.fields.items():
            v = form[name].value()
            if field.widget.input_type == "file" if hasattr(field.widget, "input_type") else False: continue
            if v is None or v is False: continue
            if v is True: data[name] = "on"; continue
            if hasattr(v, "strftime"): v = v.strftime("%H:%M" if hasattr(v, "hour") and not hasattr(v, "year") else "%Y-%m-%d")
            data[name] = v
        return data

    def test_every_section_add_edit_delete(self):
        from django.contrib.admin.models import LogEntry
        from dashboard.resources import REGISTRY
        for key, r in REGISTRY.items():
            self.assertEqual(self.client.get(reverse("dash_manage", args=[key])).status_code, 302 if key == "members" else 200, key)
            obj = r.queryset().order_by("pk").last() if key != "members" else self.asha
            if obj is None: continue
            if r.can_edit and r.form:
                url = reverse("dash_manage_edit", args=[key, obj.pk])
                self.assertEqual(self.client.get(url).status_code, 200, key)
                data = self.form_data(r.form(instance=obj))
                resp = self.client.post(url, data)
                self.assertEqual(resp.status_code, 302, f"{key}: {resp.context['form'].errors if resp.context else ''}")
            if r.can_add and r.form:
                before = r.model.objects.count()
                data = self.form_data(r.form(instance=obj))
                for f in ("name", "title", "text", "subject"):
                    if f in data: data[f] = data[f] + " copy"
                data.pop("slug", None)
                resp = self.client.post(reverse("dash_manage_add", args=[key]), data)
                self.assertEqual(resp.status_code, 302, f"{key} add: {resp.context['form'].errors if resp.context else ''}")
                self.assertEqual(r.model.objects.count(), before + 1, key)
            if r.can_delete:
                victim = r.model.objects.order_by("pk").last()
                before = r.model.objects.count()
                self.client.post(reverse("dash_manage_delete", args=[key, victim.pk]))
                self.assertEqual(r.model.objects.count(), before - 1, key)
        self.assertTrue(LogEntry.objects.filter(user=self.owner).count() > 20)
        self.assertEqual(self.client.get(reverse("dash_manage", args=["audit"])).status_code, 200)

    def test_row_actions(self):
        from core.models import Inquiry, Report
        act = lambda key, pk, a: self.client.post(reverse("dash_manage_action", args=[key, pk]), {"act": a})
        act("reports", self.report.pk, "resolve"); self.assertTrue(Report.objects.get(pk=self.report.pk).resolved)
        act("inquiries", self.inq.pk, "handled"); self.assertTrue(Inquiry.objects.get(pk=self.inq.pk).handled)
        act("adverts", self.ad.pk, "active"); self.ad.refresh_from_db(); self.assertFalse(self.ad.active)
        act("reports", self.report.pk, "suspend"); self.asha.refresh_from_db(); self.assertEqual(self.asha.status, "suspended")
        p = Payment.objects.create(payer_name="Asha", amount=50000, kind="premium", plan=Plan.objects.get(name="Gold"), months=1, user=self.mu, status="pending")
        act("payments", p.pk, "complete"); p.refresh_from_db(); self.assertEqual(p.status, "completed")
        self.asha.refresh_from_db(); self.assertTrue(self.asha.is_premium)
        act("payments", p.pk, "refund"); p.refresh_from_db(); self.assertEqual(p.status, "refunded")
        self.assertEqual(self.client.post(reverse("dash_manage_action", args=["reports", self.report.pk]), {"act": "nope"}).status_code, 404)

    def test_ticket_reply_notifies_member(self):
        url = reverse("dash_manage_edit", args=["tickets", self.ticket.pk])
        self.assertContains(self.client.get(url), "How do I upgrade?")
        mail.outbox = []
        with self.captureOnCommitCallbacks(execute=True), override_settings(SITE_LANGUAGE="sw"):
            self.client.post(url, {"answer": "Open Membership and choose a plan.", "status": "open"})
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, "answered"); self.assertIsNotNone(self.ticket.replied_at)
        self.assertTrue(self.ticket.replies.filter(staff=True, body="Open Membership and choose a plan.").exists())
        n = Notification.objects.get(user=self.mu, body="Open Membership and choose a plan.")
        self.assertEqual(n.link, self.ticket.get_absolute_url())
        self.assertContains(self.client.get(url), "Open Membership and choose a plan.")   # the conversation shows on the admin page
        mine = [m for m in mail.outbox if self.mu.email in m.to]
        self.assertEqual(len(mine), 1)                                   # the member: a branded HTML mail with a text copy
        html = mine[0].alternatives[0][0]
        self.assertIn("Open Membership and choose a plan.", html); self.assertIn("Tumejibu ticket yako", html)   # site language (sw)
        self.assertIn(settings.SITE_URL + self.ticket.get_absolute_url(), html)
        self.assertIn("Open Membership and choose a plan.", mine[0].body)
        copies = [m for m in mail.outbox if m.to == ["info@sakinah.co.tz"]]
        self.assertEqual(len(copies), 1)                                 # info@ gets one copy, not a second "reply" alert
        self.assertIn("Nakala ya jibu", copies[0].subject); self.assertIn("Open Membership and choose a plan.", copies[0].body)
        self.client.post(url, {"answer": "", "status": "closed"})
        self.ticket.refresh_from_db(); self.assertEqual(self.ticket.status, "closed")
        self.assertEqual(self.ticket.replies.count(), 1)   # changing only the status sends nothing

    def test_staff_accounts_settings_and_roles(self):
        r = self.client.post(reverse("dash_staff_add"), {"username": "newadmin", "email": "new@example.com", "role": "admin", "is_active": "on", "password": "An0ther-Strong-pass"})
        self.assertRedirects(r, reverse("dash_staff"))
        new = User.objects.get(username="newadmin"); self.assertTrue(new.is_staff); self.assertFalse(new.is_superuser)
        self.assertTrue(self.client.login(username="newadmin", password="An0ther-Strong-pass")); self.client.force_login(self.owner)
        self.client.post(reverse("dash_staff_edit", args=[new.pk]), {"username": "newadmin", "email": "new@example.com", "role": "owner", "is_active": "on"})
        self.assertTrue(new.groups.filter(name="Super Admins").exists())
        r = self.client.post(reverse("dash_staff_edit", args=[self.owner.pk]), {"username": "owner", "email": "owner@example.com", "role": "admin", "is_active": "on"})
        self.assertContains(r, "remove your own Super Admin role")
        self.client.post(reverse("dash_staff_delete", args=[new.pk])); self.assertFalse(User.objects.filter(username="newadmin").exists())
        r = self.client.post(reverse("dash_settings"), {"brand": "Sakinah", "tagline": "Imani", "currency": "TSh", "payment_instructions": "Lipa namba 123456",
                                                        "hero_title_1": "A", "hero_title_2": "B", "hero_text": "C", "hero_quote": "D", "offer_text": "E", "days_per_month": 3})
        self.assertRedirects(r, reverse("dash_settings"))
        from core.models import SiteSetting
        self.assertEqual(SiteSetting.load().payment_instructions, "Lipa namba 123456")
        # an Administrator can work on content but not on staff, settings or the audit log
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse("dash_manage", args=["events"])).status_code, 200)
        for url in [reverse("dash_staff"), reverse("dash_settings")]: self.assertRedirects(self.client.get(url), reverse("dashboard"))
        self.assertEqual(self.client.get(reverse("dash_manage", args=["audit"])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("dashboard")), "User Management")

    def test_django_admin_is_developer_only(self):
        from django.conf import settings
        admin_url = "/" + settings.ADMIN_URL
        for u in (None, self.mu, self.staff, self.owner):
            self.client.logout()
            if u: self.client.force_login(u)
            self.assertEqual(self.client.get(admin_url).status_code, 404)
            self.assertEqual(self.client.get(admin_url + "core/member/").status_code, 404)
        dev = User.objects.create_superuser("dev", "dev@example.com", "S3cure-pass-123")
        self.client.force_login(dev)
        self.assertEqual(self.client.get(admin_url).status_code, 200)
        self.client.force_login(self.owner)
        for url in [reverse("dashboard"), reverse("dash_members"), reverse("dash_matches"), reverse("dash_payments"), reverse("dash_comms")]:
            self.assertNotContains(self.client.get(url), admin_url)

    def test_member_add_and_password_change(self):
        r = self.client.post(reverse("dash_manage_add", args=["members"]), {"name": "Halima Juma", "age": 27, "gender": "F", "city": "Tanga", "occupation": "Teacher",
            "marital_status": "single", "religion": "Islam", "practice": "practising", "status": "active", "compatibility": 80})
        self.assertRedirects(r, reverse("dash_members"))
        self.assertTrue(Member.objects.filter(name="Halima Juma").exists())
        r = self.client.post(reverse("dash_password"), {"old_password": "S3cure-pass-123", "new_password1": "Br4nd-new-pass!", "new_password2": "Br4nd-new-pass!"})
        self.assertRedirects(r, reverse("dashboard"))
        self.owner.refresh_from_db(); self.assertTrue(self.owner.check_password("Br4nd-new-pass!"))


class PaymentApprovalTests(TestCase):
    """Approving a membership payment has to put the member on the plan, or say plainly why it did not."""
    def setUp(self):
        self.admin = User.objects.create_user("boss2", "boss2@example.com", "S3cure-pass-123", is_staff=True)
        self.user = User.objects.create_user("amina4", "amina4@example.com", "S3cure-pass-123")
        self.me = Member.objects.create(user=self.user, name="Amina", age=27, gender="F", city="Arusha")
        self.plan = Plan.objects.create(name="Tanzanite", price=100000, daily_messages=-1, call_minutes=30)
        self.client.force_login(self.admin)

    def pending(self, **kw):
        return Payment.objects.create(payer_name="Amina", payer_phone="0712000111", kind="premium", plan=self.plan, months=1,
                                      amount=self.plan.price, gateway="mpesa", reference="X1", status="pending", **kw)

    def flash(self, r):
        return " ".join(str(m) for m in r.wsgi_request._messages)

    def test_approving_from_the_overview_puts_the_member_on_the_plan(self):
        p = self.pending(user=self.user)
        r = self.client.post(reverse("dash_payment_action", args=[p.pk]), {"act": "complete"}, follow=True)
        self.me.refresh_from_db()
        self.assertEqual(self.me.plan, self.plan)
        self.assertTrue(self.me.is_premium)
        self.assertIn("Tanzanite", self.flash(r))
        self.assertTrue(Notification.objects.filter(user=self.user, title__icontains="activated").exists())

    def test_approving_from_the_transactions_list_does_the_same(self):
        p = self.pending(user=self.user)
        self.client.post(reverse("dash_manage_action", args=["payments", p.pk]), {"act": "complete"}, follow=True)
        self.me.refresh_from_db()
        self.assertTrue(self.me.is_premium)

    def test_a_payment_with_no_member_says_why_no_plan_started(self):
        p = self.pending()                                        # recorded by hand, nobody linked
        r = self.client.post(reverse("dash_payment_action", args=[p.pk]), {"act": "complete"}, follow=True)
        p.refresh_from_db()
        self.assertEqual(p.status, "completed")                   # the money is still recorded
        self.assertIn("not linked to a member", self.flash(r))
        self.me.refresh_from_db(); self.assertFalse(self.me.is_premium)

    def test_the_pending_row_offers_the_button_and_a_way_to_link_a_member(self):
        self.pending()
        r = self.client.get(reverse("dash_manage", args=["payments"]), {"status": "pending"})
        self.assertContains(r, "Approve payment")
        self.assertContains(r, 'value="complete"')
        # and an unlinked payment can be fixed by editing it
        p = Payment.objects.get()
        r = self.client.post(reverse("dash_manage_edit", args=["payments", p.pk]),
                             {"member": self.me.pk, "payer_name": "Amina", "payer_phone": "0712000111", "kind": "premium",
                              "plan": self.plan.pk, "months": 1, "amount": self.plan.price, "gateway": "mpesa",
                              "reference": "X1", "status": "pending", "description": ""})
        p.refresh_from_db()
        self.assertEqual(p.user, self.user)
        self.client.post(reverse("dash_payment_action", args=[p.pk]), {"act": "complete"})
        self.me.refresh_from_db(); self.assertTrue(self.me.is_premium)


class OrphanAccountTests(TestCase):
    """A sign-in with no profile holds on to its email; staff find it in the member search and free the email."""
    def test_find_and_delete_an_account_without_a_profile(self):
        from django.contrib.auth.models import User
        from core.models import Member
        boss = User.objects.create_user("boss", is_staff=True); self.client.force_login(boss)
        lost = User.objects.create_user("lost", email="lost@example.com")
        kept = User.objects.create_user("kept", email="kept@example.com"); Member.objects.create(user=kept, name="Kept", age=30)
        r = self.client.get(reverse("dash_members"), {"q": "example.com"})
        self.assertEqual([u.pk for u in r.context["orphans"]], [lost.pk])
        self.assertEqual(self.client.get(reverse("dash_members")).context["orphans"], [])   # only when searching
        self.client.post(reverse("dash_orphan_delete", args=[kept.pk]), {"q": "example.com"})
        self.assertTrue(User.objects.filter(pk=kept.pk).exists())                          # members are never deleted here
        self.client.post(reverse("dash_orphan_delete", args=[boss.pk]), {"q": "boss"})
        self.assertTrue(User.objects.filter(pk=boss.pk).exists())                          # nor staff
        self.client.post(reverse("dash_orphan_delete", args=[lost.pk]), {"q": "example.com"})
        self.assertFalse(User.objects.filter(pk=lost.pk).exists())
