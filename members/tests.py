from datetime import date, timedelta
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from core.models import (Block, Event, EventRegistration, Like, Member, Message, Notification, Payment, Plan, ProfileView,
                         SupportTicket)

PAGES = ["m_dashboard", "m_find", "m_matches", "m_messages", "m_profile", "m_profile_edit", "m_photos", "m_prefs", "m_verify",
         "m_views", "m_liked", "m_activity", "m_events", "m_membership", "m_safety", "m_settings", "m_password", "m_help",
         "m_notifications"]

class MemberAreaTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("juma", "juma@example.com", "S3cure-pass-123")
        self.me = Member.objects.create(user=self.user, name="Juma Ali", age=30, gender="M", city="Arusha", occupation="Teacher")
        self.amina_user = User.objects.create_user("amina", "amina@example.com", "S3cure-pass-123")
        self.amina = Member.objects.create(user=self.amina_user, name="Amina Hassan", age=27, gender="F", city="Arusha",
                                           occupation="Nurse", verified=True)
        self.client.login(username="juma", password="S3cure-pass-123")
        from core.testing import ready_all; ready_all(self)

    def test_every_page_loads(self):
        for name in PAGES:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        for tab in ["compare", "mine", "history", "benefits", "faq"]:
            self.assertEqual(self.client.get(reverse("m_membership"), {"tab": tab}).status_code, 200, tab)
        for tab in ["privacy", "features", "verification", "blocked", "report"]:
            self.assertEqual(self.client.get(reverse("m_safety"), {"tab": tab}).status_code, 200, tab)
        for tab in ["views", "likes", "matches", "messages", "saved", "search"]:
            self.assertEqual(self.client.get(reverse("m_activity"), {"tab": tab}).status_code, 200, tab)

    def test_login_required_and_member_redirect(self):
        self.client.logout()
        url = reverse("m_dashboard")
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")
        r = self.client.post(reverse("login"), {"username": "juma", "password": "S3cure-pass-123"})
        self.assertRedirects(r, url)

    def test_find_shows_opposite_gender_and_bad_age_is_ignored(self):
        r = self.client.get(reverse("m_find"))
        self.assertContains(r, "Amina"); self.assertNotContains(r, "Juma Ali,")
        self.assertEqual(self.client.get(reverse("m_views"), {"age": "abc"}).status_code, 200)

    @override_settings(DAILY_PEOPLE=0)   # the search filters themselves; members/daily.py limits who shows
    def test_find_with_marital_or_religiosity_filter_works(self):
        # their labels are lazy translations: the search log used to crash joining them (500)
        r = self.client.get(reverse("m_find"), {"marital": "single", "practice": Member.PRACTICE[0][0], "city": "Arusha"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'class="fp-n">3<')    # the folded filter header shows how many filters are on

    def test_no_field_grabs_focus_on_load(self):
        # autofocus pops the keyboard up on phones by itself
        for name in ("m_password", "m_settings", "m_find"):
            self.assertNotContains(self.client.get(reverse(name)), "autofocus", msg_prefix=name)
        self.client.logout()
        for name in ("login", "signup", "home", "matches"):
            self.assertNotContains(self.client.get(reverse(name)), "autofocus", msg_prefix=name)

    def test_upgrade_opens_the_pay_page_for_that_plan_only(self):
        Plan.objects.create(name="Free", price=0); plan = Plan.objects.create(name="Silver", price=50000)
        from core.testing import packages_ready; packages_ready(self.user.member)
        r = self.client.get(reverse("m_membership"))
        self.assertContains(r, f'href="?pay={plan.pk}"')            # Upgrade Now is a link to the pay page, not a jump to Pesapal
        r = self.client.get(reverse("m_membership"), {"pay": plan.pk})
        self.assertContains(r, f'type="hidden" name="plan" value="{plan.pk}"')
        self.assertContains(r, 'class="pchosen')
        self.assertNotContains(r, 'class="plans"')                    # the other packages are not shown there

    def may_message(self):
        """Messaging needs a plan that allows it; give this member one."""
        plan = Plan.objects.create(name="Member test", price=5000, daily_messages=-1)
        Member.objects.filter(pk=self.me.pk).update(plan=plan, premium_until=date.today() + timedelta(days=30))
        self.me.refresh_from_db()

    def test_send_message_and_unread_count(self):
        self.may_message()
        url = reverse("m_messages_with", args=[self.amina.pk])
        self.assertRedirects(self.client.post(url, {"body": "Assalamu Alaikum"}), url)
        msg = Message.objects.get(sender=self.user, to=self.amina)
        self.assertEqual(msg.body, "Assalamu Alaikum")
        self.assertTrue(Notification.objects.filter(user=self.amina_user, title__contains="Juma").exists())
        self.client.login(username="amina", password="S3cure-pass-123")
        self.assertContains(self.client.get(reverse("m_messages")), "Assalamu Alaikum")
        self.client.get(reverse("m_messages_with", args=[self.me.pk]))
        msg.refresh_from_db(); self.assertTrue(msg.read)

    def test_message_rules(self):
        self.amina.allow_messages_from = "verified"; self.amina.save()
        self.client.post(reverse("m_messages_with", args=[self.amina.pk]), {"body": "Hi"})
        self.assertFalse(Message.objects.exists())
        self.amina.allow_messages_from = "all"; self.amina.save()
        Block.objects.create(user=self.amina_user, member=self.me)
        self.client.post(reverse("m_messages_with", args=[self.amina.pk]), {"body": "Hi"})
        self.assertFalse(Message.objects.exists())
        self.assertEqual(self.client.get(reverse("member", args=[self.amina.pk])).status_code, 404)

    def test_block_hides_member(self):
        self.client.post(reverse("m_block", args=[self.amina.pk]))
        self.assertTrue(Block.objects.filter(user=self.user, member=self.amina).exists())
        self.assertNotContains(self.client.get(reverse("m_find"), {"q": "Amina"}), "Amina, 27")
        self.client.post(reverse("m_block", args=[self.amina.pk]))
        self.assertFalse(Block.objects.exists())

    def test_like_notifies_and_mutual_match(self):
        self.client.post(reverse("like", args=[self.amina.pk]))
        self.assertTrue(Notification.objects.filter(user=self.amina_user, title="Juma Ali liked your profile").exists())
        self.client.login(username="amina", password="S3cure-pass-123")
        self.client.post(reverse("like", args=[self.me.pk]))
        self.assertTrue(Notification.objects.filter(user=self.user, title__startswith="It's a match").exists())
        self.assertContains(self.client.get(reverse("m_matches"), {"tab": "mutual"}), "Juma")

    def test_who_liked_me_is_locked_for_free_members(self):
        Like.objects.create(user=self.amina_user, member=self.me)
        r = self.client.get(reverse("m_liked"))
        self.assertContains(r, "Upgrade to see")
        self.me.plan = Plan.objects.create(name="Gold", price=50000)
        self.me.premium_until = date.today() + timedelta(days=30); self.me.save()
        r = self.client.get(reverse("m_liked"))
        self.assertNotContains(r, "Upgrade to see"); self.assertContains(r, "Amina")

    def test_profile_views_are_recorded_once(self):
        self.client.get(reverse("member", args=[self.amina.pk]))
        self.client.get(reverse("member", args=[self.amina.pk]))
        self.assertEqual(ProfileView.objects.filter(viewer=self.user, member=self.amina).count(), 1)
        self.client.login(username="amina", password="S3cure-pass-123")
        self.assertContains(self.client.get(reverse("m_views")), "Juma")

    def test_privacy_and_visibility(self):
        r = self.client.post(reverse("m_safety"), {"profile_visibility": "hidden", "photo_visibility": "verified", "location_display": "city",
                                                  "allow_messages_from": "matched", "show_age": "on"})
        self.assertEqual(r.status_code, 302)
        self.me.refresh_from_db()
        self.assertEqual((self.me.profile_visibility, self.me.allow_messages_from, self.me.show_online), ("hidden", "matched", False))
        self.client.post(reverse("m_visibility"), {"profile_visibility": "all"})
        self.me.refresh_from_db(); self.assertEqual(self.me.profile_visibility, "all")

    def test_settings_sections_save_separately(self):
        r = self.client.post(reverse("m_settings"), {"section": "notify", "notify-notify_messages": "on"})
        self.assertEqual(r.status_code, 302)
        self.me.refresh_from_db()
        self.assertTrue(self.me.notify_messages); self.assertFalse(self.me.notify_likes)
        self.assertEqual(self.me.occupation, "Teacher")
        self.client.post(reverse("m_settings"), {"section": "prefs", "prefs-pref_age_min": "35", "prefs-pref_age_max": "25"})
        self.me.refresh_from_db(); self.assertIsNone(self.me.pref_age_min)
        self.client.post(reverse("m_settings"), {"section": "look", "look-ui_language": "en", "look-ui_theme": "dark"})
        self.assertContains(self.client.get(reverse("m_dashboard")), 'data-theme="dark"')

    def test_payment_request_is_pending(self):
        plan = Plan.objects.create(name="Gold", price=50000)
        from core.testing import packages_ready; packages_ready(self.user.member)
        r = self.client.post(reverse("m_membership"), {"plan": plan.pk, "months": 3, "gateway": "mpesa", "phone": "0712345678", "reference": "QWE123"})
        self.assertRedirects(r, reverse("m_membership") + "?tab=history")
        p = Payment.objects.get(user=self.user)
        self.assertEqual((p.status, p.amount, p.months), ("pending", 150000, 3))
        self.me.refresh_from_db(); self.assertFalse(self.me.is_premium)

    def test_help_ticket_and_verification(self):
        self.client.post(reverse("m_help"), {"kind": "report", "subject": "Fake profile", "message": "Please check"})
        self.assertTrue(SupportTicket.objects.filter(user=self.user, kind="report").exists())
        self.client.post(reverse("m_verify"), {"subject": "Verify me", "message": "ID attached"})
        self.assertFalse(SupportTicket.objects.filter(kind="verification").exists())

    def test_verification_request_with_id_photo(self):
        import tempfile
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        r = self.client.get(reverse("m_dashboard"))
        self.assertContains(r, 'class="vcta"'); self.assertContains(r, reverse("m_verify"))
        self.assertContains(self.client.get(reverse("m_profile")), 'class="vcta"')
        self.assertContains(r, 'class="mh-vb get"')          # the user menu offers the badge too
        page = self.client.get(reverse("m_verify"))
        self.assertContains(page, 'type="file" name="attachment"'); self.assertContains(page, 'name="id_type"')
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp):
            bad = self.client.post(reverse("m_verify"), {"id_type": "nida", "attachment": SimpleUploadedFile("id.exe", b"MZ", "application/octet-stream")})
            self.assertEqual(bad.status_code, 200)
            self.assertFalse(SupportTicket.objects.filter(kind="verification").exists())
            ok = self.client.post(reverse("m_verify"), {"id_type": "passport", "message": "",
                                                       "attachment": SimpleUploadedFile("id.jpg", b"\xff\xd8\xff fake", "image/jpeg")})
            self.assertRedirects(ok, reverse("m_verify"))
        t = SupportTicket.objects.get(kind="verification", user=self.user)
        self.assertIn("Passport", t.subject); self.assertTrue(t.message)
        self.assertContains(self.client.get(reverse("m_dashboard")), 'class="vcta wait"')    # the request now shows as being reviewed
        self.me.verified = True; self.me.save()
        d = self.client.get(reverse("m_dashboard"))
        self.assertNotContains(d, 'class="vcta'); self.assertContains(d, 'class="mh-vb"')
        self.assertContains(self.client.get(reverse("m_verify")), "img/verified-badge.webp")

    def test_verified_members_carry_the_badge(self):
        self.assertContains(self.client.get(reverse("m_find")), "img/verified-badge-sm.webp")   # Amina is verified
        self.assertContains(self.client.get(reverse("member", args=[self.amina.pk])), "img/verified-badge.webp")

    def test_home_hero_verified_card_leads_to_verification(self):
        from urllib.parse import quote
        card = 'class="chip c1 chip-go" href="%s"'
        home = self.client.get(reverse("home"))                       # an unverified member goes straight to the request page
        self.assertContains(home, card % reverse("m_verify")); self.assertContains(home, "vbdg vb-chip")
        self.assertNotContains(home, 'class="vband')                     # the old band below Featured matches is gone
        self.me.verified = True; self.me.save()                          # a verified member sees the badge, with no link
        home = self.client.get(reverse("home"))
        self.assertNotContains(home, "chip-go"); self.assertContains(home, "vbdg vb-chip")
        self.client.logout()                                             # a visitor logs in first, then lands on the request page
        home = self.client.get(reverse("home"))
        self.assertContains(home, card % (reverse("login") + "?next=" + quote(reverse("m_verify"))))

    def test_event_registration_rules(self):
        past = Event.objects.create(title="Old", date=date.today() - timedelta(days=3), city="Arusha")
        full = Event.objects.create(title="Full", date=date.today() + timedelta(days=3), city="Arusha", capacity=1)
        EventRegistration.objects.create(event=full, user=self.amina_user)
        open_ = Event.objects.create(title="Open", date=date.today() + timedelta(days=5), city="Arusha")
        for e in (past, full, open_): self.client.post(reverse("event_register", args=[e.pk]))
        self.assertEqual(list(EventRegistration.objects.filter(user=self.user).values_list("event__title", flat=True)), ["Open"])
        self.assertContains(self.client.get(reverse("m_events"), {"tab": "mine"}), "Open")
        self.assertEqual(self.client.get(reverse("m_event", args=[open_.pk])).status_code, 200)

    def test_delete_account_needs_password(self):
        self.client.post(reverse("m_delete"), {"password": "wrong"})
        self.me.refresh_from_db(); self.assertEqual(self.me.status, "active")
        self.client.post(reverse("m_delete"), {"password": "S3cure-pass-123"})
        self.me.refresh_from_db(); self.assertEqual(self.me.status, "deleting")   # waits 30 days (AccountDeletionTests)

    def test_export_and_deactivate(self):
        r = self.client.get(reverse("m_export"))
        self.assertEqual(r["Content-Type"], "application/json"); self.assertIn(b"Juma Ali", r.content)
        self.client.post(reverse("m_deactivate"))
        self.me.refresh_from_db(); self.assertEqual(self.me.profile_visibility, "hidden")


class RobustnessTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("juma", "juma@example.com")   # no password needed: force_login below
        self.me = Member.objects.create(user=self.user, name="Juma Ali", age=30, gender="M", city="Arusha", occupation="Teacher")
        self.other = Member.objects.create(name="Amina Hassan", age=27, gender="F", city="Arusha", occupation="Nurse")
        self.client.force_login(self.user)

    def test_conversation_with_deleted_member_goes_back_to_inbox(self):
        r = self.client.get(reverse("m_messages_with", args=[999999]))
        self.assertRedirects(r, reverse("m_messages"))

    def test_unblock_from_safety_page(self):
        url = reverse("m_block", args=[self.other.pk])
        self.client.post(url)
        r = self.client.post(url, {"next": reverse("m_safety") + "?tab=blocked"})
        self.assertRedirects(r, reverse("m_safety") + "?tab=blocked")
        self.assertFalse(Block.objects.exists())

    def test_bad_next_values_never_crash(self):
        for nxt in ["?tab=blocked", "https://evil.example.com/", "//evil.example.com", "javascript:alert(1)"]:
            r = self.client.post(reverse("m_block", args=[self.other.pk]), {"next": nxt})
            self.assertEqual(r.status_code, 302, nxt)
            self.assertTrue(r["Location"].startswith("/account/"), nxt)

    def test_restore_media_puts_back_missing_starter_images(self):
        import tempfile
        from django.core.files.base import ContentFile
        from django.core.management import call_command
        from django.test import override_settings
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp):
            from django.core.files.storage import default_storage
            self.other.photo.save("amina.jpg", ContentFile(b"x"), save=True)
            name = self.other.photo.name
            default_storage.delete(name)
            self.assertFalse(default_storage.exists(name))
            call_command("restore_media")
            self.assertTrue(default_storage.exists(name))


class HideFaceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("zahra")
        self.me = Member.objects.create(user=self.user, name="Zahra", age=26, gender="F", city="Mwanza")
        self.client.force_login(self.user)

    def upload(self, data, hide):
        from django.core.files.uploadedfile import SimpleUploadedFile
        post = {"image": SimpleUploadedFile("me.jpg", data, "image/jpeg")}
        if hide: post["hide_face"] = "on"
        return self.client.post(reverse("m_photos"), post)

    def test_member_chooses_to_hide_their_face(self):
        import tempfile
        from io import BytesIO
        from pathlib import Path
        from django.conf import settings
        from django.test import override_settings
        import numpy as np
        from PIL import Image
        from core.faces import detect, find_faces
        def masked(path):                                                      # both eyes now sit under the magenta mask
            img = Image.open(path).convert("RGB"); px = np.array(img).astype(int)
            f = detect(np.array(Image.open(face_src).convert("RGB")))[0]
            return all(abs(px[int(y), int(x)] - (190, 20, 100)).max() < 60 for x, y in (f[4:6], f[6:8]))
        face_src = Path(settings.BASE_DIR) / "seed_images" / "amina.jpg"
        face = (Path(settings.BASE_DIR) / "seed_images" / "amina.jpg").read_bytes()
        plain = BytesIO(); Image.new("RGB", (600, 600), (30, 120, 200)).save(plain, "JPEG")
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp):
            self.assertRedirects(self.upload(face, hide=True), reverse("m_photos"))
            self.me.refresh_from_db()
            self.assertTrue(self.me.hide_face)                                     # the switch is remembered
            self.assertTrue(masked(self.me.photo.path))                            # the eyes are covered
            r = self.upload(plain.getvalue(), hide=True)                           # no face: refuse instead of showing it
            self.assertContains(r, "could not find a face"); self.assertEqual(self.me.photos.count(), 0)
            self.upload(face, hide=False)
            p = self.me.photos.get(); self.assertTrue(find_faces(np.array(Image.open(p.image.path).convert("RGB"))))
            old = Path(p.image.path)
            self.client.post(reverse("m_photo_action", args=[p.pk]), {"act": "hide"})
            p.refresh_from_db()
            self.assertTrue(masked(p.image.path))
            self.assertFalse(old.exists())                                          # the original with the face is gone

    def test_settings_switch_saves_both_the_email_and_the_face_choice(self):
        self.client.post(reverse("m_settings"), {"section": "account", "account-name": "Zahra", "account-email": "zahra@example.com",
                                                 "account-gender": "F", "account-city": "Mwanza", "account-hide_face": "on"})
        self.me.refresh_from_db(); self.user.refresh_from_db()
        self.assertTrue(self.me.hide_face)
        self.assertEqual(self.user.email, "zahra@example.com")


class CallTests(TestCase):
    def setUp(self):
        from core.models import Like
        self.a = User.objects.create_user("omar"); self.b = User.objects.create_user("aisha"); self.c = User.objects.create_user("stranger")
        plan = Plan.objects.create(name="Gold", price=50000, daily_messages=-1, call_minutes=5)
        self.ma = Member.objects.create(user=self.a, name="Omar Ali", age=30, gender="M", city="Arusha", plan=plan, premium_until=date.today() + timedelta(days=30))
        self.mb = Member.objects.create(user=self.b, name="Aisha Salim", age=27, gender="F", city="Arusha", joined=timezone.now() - timedelta(days=30))
        self.mc = Member.objects.create(user=self.c, name="Other", age=28, gender="F", city="Arusha", joined=timezone.now() - timedelta(days=30))
        Like.objects.create(user=self.a, member=self.mb); Like.objects.create(user=self.b, member=self.ma)
        self.client.force_login(self.a)
        from core.testing import ready_all; ready_all(self)

    def start(self, member, kind="video"):
        return self.client.post(reverse("m_call_start", args=[member.pk]), {"kind": kind})

    def test_full_call_flow_and_call_log(self):
        import json
        from core.models import Call
        r = self.start(self.mb); self.assertEqual(r.status_code, 200)
        call = Call.objects.get(); self.assertEqual((call.caller, call.callee, call.kind, call.status), (self.a, self.b, "video", "ringing"))
        self.assertEqual(self.client.get(reverse("m_call", args=[call.pk])).status_code, 200)
        other = self.client_class(); other.force_login(self.b)
        inc = other.get(reverse("m_call_incoming")).json()["call"]; self.assertEqual((inc["id"], inc["name"]), (call.pk, "Omar Ali"))
        self.assertEqual(other.post(reverse("m_call_answer", args=[call.pk])).status_code, 200)
        self.client.post(reverse("m_call_signal", args=[call.pk]), json.dumps([{"kind": "offer", "data": {"type": "offer", "sdp": "x"}}]), content_type="application/json")
        st = other.get(reverse("m_call_state", args=[call.pk])).json()
        self.assertEqual((st["status"], [s["kind"] for s in st["signals"]]), ("accepted", ["offer"]))
        self.assertEqual(self.client.get(reverse("m_call_state", args=[call.pk])).json()["signals"], [])   # never your own signals
        other.post(reverse("m_call_end", args=[call.pk]))
        call.refresh_from_db(); self.assertEqual(call.status, "ended")
        self.assertTrue(Message.objects.filter(kind="call", body__startswith="Video call ·").exists())
        stranger = self.client_class(); stranger.force_login(self.c)
        self.assertEqual(stranger.get(reverse("m_call_state", args=[call.pk])).status_code, 404)

    def test_who_may_call(self):
        from core.models import Block, Call
        self.assertEqual(self.start(self.mc).status_code, 200)                       # a plan with call time is enough
        Call.objects.all().delete()
        self.client.force_login(self.b)
        r = self.start(self.ma); self.assertEqual(r.status_code, 403)               # Aisha has no plan: her free minutes need a chat first
        self.assertIn("send a message first", r.json()["error"])
        self.client.force_login(self.a)
        Block.objects.create(user=self.b, member=self.ma)
        self.assertEqual(self.start(self.mb).status_code, 403)                       # blocked
        self.assertFalse(Call.objects.exists())

    def test_the_plan_s_call_minutes_run_out(self):
        from core.models import Call
        Call.objects.create(caller=self.a, callee=self.b, status="ended", billed_seconds=300)
        r = self.start(self.mb)
        self.assertEqual(r.status_code, 403)
        self.assertIn("this week's call minutes", r.json()["error"])

    def test_free_members_get_ten_minutes_once(self):
        from core.models import Call
        self.client.force_login(self.b)                                              # Aisha: trial over, no plan
        Message.objects.create(sender=self.b, to=self.ma, body="Salaam")
        self.assertEqual(self.start(self.ma).status_code, 200)
        Call.objects.all().update(status="ended", billed_seconds=10 * 60)
        r = self.start(self.ma); self.assertEqual(r.status_code, 403)
        self.assertTrue(r.json()["premium"]); self.assertIn("free call minutes", r.json()["error"])

    def test_unanswered_call_becomes_missed(self):
        from django.utils import timezone
        from core.models import Call
        self.start(self.mb, "voice"); call = Call.objects.get()
        Call.objects.filter(pk=call.pk).update(created=timezone.now() - timedelta(minutes=2))
        other = self.client_class(); other.force_login(self.b)
        self.assertIsNone(other.get(reverse("m_call_incoming")).json()["call"])
        call.refresh_from_db(); self.assertEqual(call.status, "missed")
        self.assertTrue(Notification.objects.filter(user=self.b, title__startswith="Missed voice call").exists())
        self.assertEqual(self.start(self.mb).status_code, 200)                      # the line is free again

    def test_voice_notes(self):
        import tempfile
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        url = reverse("m_messages_with", args=[self.mb.pk])
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp):
            r = self.client.post(url, {"voice": SimpleUploadedFile("x.exe", b"MZ", "application/octet-stream"), "duration": 3}, HTTP_X_REQUESTED_WITH="fetch")
            self.assertEqual(r.status_code, 400)
            r = self.client.post(url, {"voice": SimpleUploadedFile("rec.webm", b"\x1aE\xdf\xa3" + b"0" * 2000, "audio/webm;codecs=opus"), "duration": 4},
                                 HTTP_X_REQUESTED_WITH="fetch")
            j = r.json()
            self.assertTrue(j["ok"])
            self.assertIn("data-voice", j["html"])      # the finished bubble comes back, so no page reload is needed
            m = Message.objects.get(); self.assertEqual((m.duration, m.audio.name.endswith(".webm")), (4, True))
            self.assertEqual(m.preview, "🎤 Voice message (0:04)")
            self.assertContains(self.client.get(url), "data-voice")


class AccountDeletionTests(TestCase):
    """"Delete my account": hidden from everyone at once, removed for good 30 days later, unless the member keeps it."""
    PW = "S3cure-pass-123"

    def setUp(self):
        self.user = User.objects.create_user("juma", "juma@example.com", self.PW)
        self.me = Member.objects.create(user=self.user, name="Juma Ali", age=30, gender="M", city="Arusha", occupation="Teacher")
        self.amina_user = User.objects.create_user("amina", "amina@example.com", self.PW)
        self.amina = Member.objects.create(user=self.amina_user, name="Amina Hassan", age=27, gender="F", city="Arusha", occupation="Nurse")
        from core.testing import ready_all; ready_all(self)
        # Amina and Juma know each other: a like each way and a message each way
        Like.objects.create(user=self.amina_user, member=self.me); Like.objects.create(user=self.user, member=self.amina)
        Message.objects.create(sender=self.user, to=self.amina, body="Salaam Amina")
        Message.objects.create(sender=self.amina_user, to=self.me, body="Salaam Juma")
        self.client.login(username="juma", password=self.PW)

    def delete(self):
        return self.client.post(reverse("m_delete"), {"password": self.PW}, follow=True)

    def test_delete_hides_the_account_tells_the_member_and_signs_out(self):
        from django.core import mail
        r = self.delete()
        self.me.refresh_from_db()
        self.assertEqual(self.me.status, "deleting")
        self.assertAlmostEqual((self.me.delete_after - timezone.now()).days, 29, delta=1)
        self.assertTrue(User.objects.filter(username="juma").exists())        # nothing removed yet
        day = timezone.localtime(self.me.delete_after).strftime("%d/%m/%Y")
        self.assertContains(r, day)                                          # told on screen, with the day
        self.assertEqual(len(mail.outbox), 1)                                # and by email
        self.assertEqual(mail.outbox[0].to, ["juma@example.com"]); self.assertIn(day, mail.outbox[0].body)
        self.assertNotIn("_auth_user_id", self.client.session)               # signed out

    def test_hidden_from_other_members_everywhere(self):
        self.delete()
        self.client.login(username="amina", password=self.PW)
        self.assertEqual(self.client.get(reverse("member", args=[self.me.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("m_find"), {"seek": "M", "age_min": 18, "age_max": 60}), "Juma Ali")
        self.assertNotContains(self.client.get(reverse("matches")), "Juma Ali")
        for tab in ("all", "mutual", "liked_you", "you_liked"):
            self.assertNotContains(self.client.get(reverse("m_matches"), {"tab": tab}), "Juma Ali")
        self.assertNotContains(self.client.get(reverse("m_messages")), "Juma Ali")
        self.assertNotContains(self.client.get(reverse("inbox")), "Juma Ali")
        self.assertNotContains(self.client.get(reverse("m_activity")), "Juma Ali")
        self.assertNotContains(self.client.get(reverse("my_likes")), "Juma Ali")
        self.assertEqual(self.client.get(reverse("thread", args=[self.me.pk])).status_code, 404)
        self.assertRedirects(self.client.get(reverse("m_messages_with", args=[self.me.pk])), reverse("m_messages"))
        from members.data import counts
        c = counts(self.amina_user, self.amina)
        self.assertEqual((c["unread"], c["new_likes"], c["n_matches"]), (0, 0, 0))

    def test_signing_in_again_offers_to_keep_the_account(self):
        self.delete()
        self.client.login(username="juma", password=self.PW)
        for name in ("m_dashboard", "m_find", "m_messages", "inbox", "m_settings"):
            self.assertRedirects(self.client.get(reverse(name)), reverse("m_leaving"), msg_prefix=name)
        self.assertContains(self.client.get(reverse("m_leaving")), "Keep my account")
        # nothing they send reaches anyone while they wait
        r = self.client.post(reverse("m_messages_with", args=[self.amina.pk]), {"body": "Hello"})
        self.assertEqual(r.status_code, 403); self.assertFalse(Message.objects.filter(body="Hello").exists())
        self.me.refresh_from_db(); self.assertEqual(self.me.status, "deleting")   # signing in alone does not cancel
        self.assertRedirects(self.client.post(reverse("m_keep")), reverse("m_dashboard"), fetch_redirect_response=False)
        self.me.refresh_from_db()
        self.assertEqual((self.me.status, self.me.delete_after), ("active", None))
        self.assertEqual(self.client.get(reverse("m_dashboard")).status_code, 200)

    def test_keeping_a_suspended_account_leaves_it_suspended(self):
        Member.objects.filter(pk=self.me.pk).update(status="suspended")
        self.delete()
        self.me.refresh_from_db(); self.assertEqual(self.me.status, "deleting")
        self.client.login(username="juma", password=self.PW)
        self.client.post(reverse("m_keep"))
        self.me.refresh_from_db(); self.assertEqual(self.me.status, "suspended")

    def test_purge_removes_only_accounts_past_30_days(self):
        from django.core.management import call_command
        self.delete()
        call_command("purge_deleted_accounts", stdout=open("/dev/null", "w"))
        self.assertTrue(User.objects.filter(username="juma").exists())       # still inside the 30 days
        Member.objects.filter(pk=self.me.pk).update(delete_after=timezone.now() - timedelta(minutes=1))
        call_command("purge_deleted_accounts", stdout=open("/dev/null", "w"))
        self.assertFalse(User.objects.filter(username="juma").exists())
        self.assertFalse(Member.objects.filter(pk=self.me.pk).exists())
        self.assertFalse(Message.objects.filter(body="Salaam Amina").exists())
        self.assertTrue(User.objects.filter(username="amina").exists())     # nobody else touched

    def test_staff_see_it_as_pending_deletion(self):
        from dashboard.views import member_state
        self.delete(); self.me.refresh_from_db()
        self.assertEqual(str(member_state(self.me)[0]), "Pending deletion")
