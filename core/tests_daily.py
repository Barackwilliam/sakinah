"""Client's requests of 31 Dec 2026: info@ hears about every sign-up and ticket at once; the home page shows 20 random
people; a member discovers only 5 random people a day, never the same person twice (members/daily.py)."""
import secrets
from datetime import date, timedelta
from unittest import mock
from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from .models import DailyPick, Like, Member, SupportTicket, TicketReply


def pw(): return secrets.token_urlsafe(12) + "aA1!"


class TeamAlertTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()   # the help centre allows 5 tickets per IP an hour, and other tests share the cache
        Member.objects.create(name="Amina", age=28, gender="F", city="Arusha", occupation="Accountant", verified=True)

    def team_mail(self):
        return [m for m in mail.outbox if m.to == ["info@sakinah.co.tz"]]

    def test_member_signup_tells_info(self):
        p = pw()
        with self.captureOnCommitCallbacks(execute=True):
            r = self.client.post(reverse("signup"), dict(username="juma", name="Juma Ali", email="juma@example.com", gender="M", age=30,
                                 city="Arusha", religion="Islam", occupation="Teacher", password1=p, password2=p))
        self.assertEqual(r.status_code, 302)
        sent = self.team_mail()
        self.assertEqual(len(sent), 1)
        self.assertIn("Mwanachama mpya", sent[0].subject)
        self.assertIn("Juma Ali", sent[0].body); self.assertIn("juma@example.com", sent[0].body)
        self.assertIn("https://www.sakinah.co.tz/dashboard/members/?q=juma%40example.com", sent[0].body)
        html = sent[0].alternatives[0][0]
        self.assertIn('href="https://www.sakinah.co.tz/dashboard/members/?q=juma%40example.com"', html)
        self.assertIn("Mwone kwenye dashibodi", html); self.assertIn("Juma Ali", html)

    @override_settings(SITE_URL="")
    def test_links_keep_the_full_address(self):
        from . import team_alert
        self.assertTrue(team_alert._url("dashboard").startswith("https://www.sakinah.co.tz/"))

    def test_advertiser_signup_tells_info(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("ad_register"), dict(name="Neema Shop", phone="0712 345 678", email="neema@example.com", password=pw(), agree="on"))
        sent = self.team_mail()
        self.assertEqual(len(sent), 1)
        self.assertIn("Mtangazaji mpya", sent[0].subject)

    def test_ticket_and_person_reply_tell_info_staff_reply_does_not(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("support"), {"kind": "problem", "name": "Neema", "email": "neema@example.com",
                                                  "subject": "Can't pay", "message": "The page stops."})
        t = SupportTicket.objects.get()
        sent = self.team_mail()
        self.assertEqual(len(sent), 1)
        self.assertIn(t.number, sent[0].subject); self.assertIn("The page stops.", sent[0].body)
        self.assertIn(f"/dashboard/manage/tickets/{t.pk}/", sent[0].body)
        self.assertTrue(any(m.to == ["neema@example.com"] for m in mail.outbox))     # the person still gets their own mail
        with self.captureOnCommitCallbacks(execute=True):
            TicketReply.objects.create(ticket=t, staff=False, body="Still stuck")
            TicketReply.objects.create(ticket=t, staff=True, body="We are on it")
        sent = self.team_mail()
        self.assertEqual(len(sent), 2)
        self.assertIn("Still stuck", sent[1].body)

    def test_any_ticket_tells_info(self):
        u = User.objects.create_user("zuh", "zuh@example.com", pw())
        with self.captureOnCommitCallbacks(execute=True):
            SupportTicket.objects.create(user=u, kind="verification", subject="Verify me", message="ID attached")
        self.assertEqual(len(self.team_mail()), 1)

    @override_settings(TEAM_ALERT_EMAIL="")
    def test_switched_off(self):
        with self.captureOnCommitCallbacks(execute=True):
            SupportTicket.objects.create(kind="question", email="a@example.com", subject="Hi", message="Hello")
        self.assertEqual(self.team_mail(), [])

    def test_mail_error_never_breaks_ticket(self):
        with mock.patch("django.core.mail.EmailMessage.send", side_effect=OSError("down")):
            with self.captureOnCommitCallbacks(execute=True):
                SupportTicket.objects.create(kind="question", email="a@example.com", subject="Hi", message="Hello")
        self.assertEqual(SupportTicket.objects.count(), 1)


class HomePeopleTests(TestCase):
    def setUp(self):
        for i in range(30):
            Member.objects.create(name=f"Mtu {i}", age=25 + i % 10, gender="F" if i % 2 else "M", city="Arusha", occupation="Nurse")
        Member.objects.create(name="Hidden", age=30, gender="F", city="Arusha", occupation="Nurse", profile_visibility="hidden")

    def ids(self, r): return [m.pk for m in r.context["matches"]]

    def test_guest_sees_twenty_random_people(self):
        seen = [self.ids(self.client.get(reverse("home"))) for _ in range(4)]
        self.assertTrue(all(len(s) == 20 for s in seen))
        self.assertTrue(all(len(set(s)) == 20 for s in seen))
        self.assertGreater(len({tuple(s) for s in seen}), 1)          # a new draw on each visit
        self.assertNotIn(Member.objects.get(name="Hidden").pk, {pk for s in seen for pk in s})


class DailyPeopleTests(TestCase):
    def setUp(self):
        self.p = pw()
        self.user = User.objects.create_user("juma", "juma@example.com", self.p)
        self.me = Member.objects.create(user=self.user, name="Juma", age=30, gender="M", city="Arusha", occupation="Teacher")
        self.women = [Member.objects.create(name=f"Dada {i}", age=22 + i, gender="F", city="Arusha", occupation="Nurse") for i in range(12)]
        Member.objects.create(name="Kaka", age=30, gender="M", city="Arusha", occupation="Driver")
        from core.testing import ready_all; ready_all(self)
        self.client.login(username="juma", password=self.p)

    def find(self): return [m.pk for m in self.client.get(reverse("m_find")).context["members"]]

    def test_five_a_day_same_all_day_new_tomorrow_no_repeat(self):
        first = self.find()
        self.assertEqual(len(first), 5)
        self.assertEqual(self.find(), first)                                          # the same 5 all day
        self.assertEqual({m.gender for m in Member.objects.filter(pk__in=first)}, {"F"})
        self.assertEqual([m.pk for m in self.client.get(reverse("matches")).context["page"]], first)
        tomorrow = date.today() + timedelta(days=1)
        with mock.patch("django.utils.timezone.localdate", return_value=tomorrow):
            second = [m.pk for m in self.client.get(reverse("m_find")).context["members"]]
        self.assertEqual(len(second), 5)
        self.assertFalse(set(first) & set(second))                                    # nobody twice
        with mock.patch("django.utils.timezone.localdate", return_value=tomorrow + timedelta(days=1)):
            third = [m.pk for m in self.client.get(reverse("m_find")).context["members"]]
        self.assertEqual(len(third), 2)                                               # only 2 left unseen out of 12
        self.assertFalse((set(first) | set(second)) & set(third))
        with mock.patch("django.utils.timezone.localdate", return_value=tomorrow + timedelta(days=2)):
            fourth = [m.pk for m in self.client.get(reverse("m_find")).context["members"]]
        self.assertEqual(len(fourth), 5)                                              # everyone shown once: a new round

    def test_profiles_open_only_for_todays_people_or_people_in_touch(self):
        picks = set(self.find())
        other = next(w for w in self.women if w.pk not in picks)
        r = self.client.get(reverse("member", args=[other.pk]))
        self.assertTemplateUsed(r, "daily_limit.html")
        self.assertEqual(len(r.context["today"]), 5)
        self.assertEqual(self.client.post(reverse("like", args=[other.pk])).status_code, 404)
        self.assertRedirects(self.client.get(reverse("m_messages_with", args=[other.pk])), reverse("member", args=[other.pk]),
                             fetch_redirect_response=False)
        r = self.client.get(reverse("member", args=[next(iter(picks))]))
        self.assertTemplateUsed(r, "member.html")
        # someone who liked me stays open
        u = User.objects.create_user("dada", "dada@example.com", pw())
        other.user = u; other.save(update_fields=["user"])
        Like.objects.create(user=u, member=self.me)
        self.assertTemplateUsed(self.client.get(reverse("member", args=[other.pk])), "member.html")

    def test_dashboard_and_home_show_todays_people(self):
        picks = self.find()
        self.assertEqual([m.pk for m in self.client.get(reverse("m_dashboard")).context["suggested"]], picks)
        self.assertEqual([m.pk for m in self.client.get(reverse("home")).context["matches"]], picks)

    def test_staff_and_switch_off_not_limited(self):
        with override_settings(DAILY_PEOPLE=0):
            self.assertGreater(len(self.client.get(reverse("matches")).context["page"]), 5)
            self.assertEqual(DailyPick.objects.count(), 0)
