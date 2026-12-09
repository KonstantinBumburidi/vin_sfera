from datetime import date, datetime, time, timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from wagtail.models import Page, Site

from home.models import HomePage
from schedule.models import Booking, BookingPage, DayOff, ScheduleSettings, WorkingHours
from schedule.services import SlotUnavailable, create_booking
from schedule.slots import free_days
from schedule.tz import TZ

# Понедельник 14.12.2026, 08:00 по Алматы
NOW = datetime(2026, 12, 14, 8, 0, tzinfo=TZ)
MONDAY = date(2026, 12, 14)
TUESDAY = date(2026, 12, 15)


def at(d, h, m=0):
    return datetime.combine(d, time(h, m), TZ)


class ScheduleBase(TestCase):
    def setUp(self):
        conf = ScheduleSettings.load()
        conf.duration, conf.step, conf.min_notice_hours, conf.horizon_days = 60, 60, 2, 14
        conf.save()
        self.conf = conf
        for wd in range(5):
            WorkingHours.objects.create(weekday=wd, start=time(10), end=time(13))
        patcher = mock.patch("django.utils.timezone.now", return_value=NOW)
        patcher.start()
        self.addCleanup(patcher.stop)

    def slots(self, d):
        return next(day.slots for day in free_days(start_date=d, days=0) if day.date == d)


class SlotsTests(ScheduleBase):
    def test_working_day(self):
        self.assertEqual(self.slots(TUESDAY), [at(TUESDAY, 10), at(TUESDAY, 11), at(TUESDAY, 12)])

    def test_weekend_empty(self):
        self.assertEqual(self.slots(date(2026, 12, 19)), [])

    def test_min_notice(self):
        # сейчас 08:00, минимум 2 часа → 10:00 ещё можно, 9:59 уже нет
        self.conf.min_notice_hours = 3
        self.conf.save()
        self.assertEqual(self.slots(MONDAY), [at(MONDAY, 11), at(MONDAY, 12)])

    def test_booking_takes_slot_cancelled_frees_it(self):
        b = Booking.objects.create(start=at(TUESDAY, 11), name="Анна")
        self.assertEqual(self.slots(TUESDAY), [at(TUESDAY, 10), at(TUESDAY, 12)])
        b.status = Booking.Status.CANCELLED
        b.save()
        self.assertIn(at(TUESDAY, 11), self.slots(TUESDAY))

    def test_half_hour_booking_blocks_overlapping_slots(self):
        Booking.objects.create(start=at(TUESDAY, 10, 30), end=at(TUESDAY, 11), name="Анна")
        self.assertEqual(self.slots(TUESDAY), [at(TUESDAY, 11), at(TUESDAY, 12)])

    def test_day_off_and_special_hours(self):
        DayOff.objects.create(date_from=TUESDAY, note="праздник")
        self.assertEqual(self.slots(TUESDAY), [])
        DayOff.objects.create(date_from=date(2026, 12, 19), start=time(15), end=time(17))
        self.assertEqual(self.slots(date(2026, 12, 19)), [at(date(2026, 12, 19), 15), at(date(2026, 12, 19), 16)])

    def test_day_off_range(self):
        DayOff.objects.create(date_from=MONDAY, date_to=date(2026, 12, 16))
        days = {d.date: d.slots for d in free_days(start_date=MONDAY, days=3)}
        self.assertEqual([bool(days[MONDAY + timedelta(i)]) for i in range(4)], [False, False, False, True])


class ServiceTests(ScheduleBase):
    def test_create_and_double_booking(self):
        b, created = create_booking(at(TUESDAY, 10), name="Анна", phone="+77011234567")
        self.assertTrue(created)
        self.assertEqual(b.end, at(TUESDAY, 11))
        with self.assertRaises(SlotUnavailable):
            create_booking(at(TUESDAY, 10), name="Борис")

    def test_outside_hours_rejected_for_site(self):
        with self.assertRaises(SlotUnavailable):
            create_booking(at(TUESDAY, 15), name="Анна")

    def test_email_booking_outside_hours_but_not_overlapping(self):
        b, _ = create_booking(at(TUESDAY, 15), name="Анна", source=Booking.Source.EMAIL,
                              external_id="<msg-1@mail>", check_hours=False)
        self.assertEqual(b.source, "email")
        # то же письмо второй раз — та же запись
        again, created = create_booking(at(TUESDAY, 15), name="Анна", source=Booking.Source.EMAIL,
                                        external_id="<msg-1@mail>", check_hours=False)
        self.assertFalse(created)
        self.assertEqual(again.pk, b.pk)
        # другое письмо на пересекающееся время — отказ базы
        with self.assertRaises(SlotUnavailable):
            create_booking(at(TUESDAY, 15, 30), name="Вера", source=Booking.Source.EMAIL,
                           external_id="<msg-2@mail>", check_hours=False)

    def test_database_constraint(self):
        Booking.objects.create(start=at(TUESDAY, 10), name="Анна")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Booking.objects.create(start=at(TUESDAY, 10, 30), name="Борис")

    def test_notification_email(self):
        self.conf.notify_email = "admin@example.com"
        self.conf.save()
        from django.core import mail
        with self.captureOnCommitCallbacks(execute=True):
            create_booking(at(TUESDAY, 10), name="Анна", phone="+77011234567")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("15.12.2026 10:00", mail.outbox[0].body)


class PageTests(ScheduleBase):
    def setUp(self):
        super().setUp()
        root = Page.get_first_root_node()
        self.home = HomePage(title="Home", slug="home-test")
        root.add_child(instance=self.home)
        site = Site.objects.get(is_default_site=True)
        site.root_page = self.home
        site.save()
        call_command("setup_booking", stdout=mock.MagicMock())
        self.page = BookingPage.objects.get()

    def post(self, **data):
        payload = {"slot": at(TUESDAY, 11).isoformat(), "name": "Анна", "phone": "8 (701) 123-45-67",
                   "consent": "on", "comment": ""}
        payload.update(data)
        return self.client.post(self.page.url, payload, REMOTE_ADDR="10.0.0.1")

    def test_get(self):
        r = self.client.get(self.page.url)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, at(TUESDAY, 11).isoformat())
        self.assertContains(r, "Записаться на приём")

    def test_post_creates_booking_and_shows_done(self):
        r = self.post()
        self.assertEqual(r.status_code, 302)
        b = Booking.objects.get()
        self.assertEqual((b.phone, b.source, b.start), ("+77011234567", "site", at(TUESDAY, 11)))
        done = self.client.get(r["Location"])
        self.assertContains(done, "Вы записаны")
        self.assertContains(done, "15 декабря, вторник")
        self.assertContains(done, "11:00")
        # слот исчез из списка
        self.assertNotContains(self.client.get(self.page.url), at(TUESDAY, 11).isoformat())

    def test_taken_slot_shows_error(self):
        Booking.objects.create(start=at(TUESDAY, 11), name="Борис")
        r = self.post()
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "только что заняли")

    def test_validation(self):
        r = self.post(phone="123", consent="")
        self.assertContains(r, "Проверьте номер")
        self.assertContains(r, "Нужно согласие")
        self.assertFalse(Booking.objects.exists())

    def test_honeypot(self):
        self.post(website="http://spam")
        self.assertFalse(Booking.objects.exists())

    def test_rate_limit(self):
        self.conf.max_per_ip_day = 1
        self.conf.save()
        self.post()
        r = self.post(slot=at(TUESDAY, 12).isoformat())
        self.assertContains(r, "Слишком много записей")
        self.assertEqual(Booking.objects.count(), 1)

    def test_setup_is_idempotent(self):
        call_command("setup_booking", stdout=mock.MagicMock())
        self.assertEqual(BookingPage.objects.count(), 1)
        self.assertEqual(WorkingHours.objects.count(), 5)


class AdminTests(ScheduleBase):
    def test_admin_lists(self):
        user = get_user_model().objects.create_superuser("adm", "a@a.kz", "pw")
        self.client.force_login(user)
        Booking.objects.create(start=at(TUESDAY, 10), name="Анна", phone="+77011234567")
        for url in ["/admin/snippets/schedule/booking/", "/admin/snippets/schedule/workinghours/",
                    "/admin/snippets/schedule/dayoff/", "/admin/snippets/schedule/booking/add/",
                    "/admin/settings/schedule/schedulesettings/"]:
            r = self.client.get(url, follow=True)
            self.assertEqual(r.status_code, 200, url)
        self.assertContains(self.client.get("/admin/snippets/schedule/booking/"), "15.12.2026 10:00")

    def test_admin_overlap_validation(self):
        user = get_user_model().objects.create_superuser("adm", "a@a.kz", "pw")
        self.client.force_login(user)
        Booking.objects.create(start=at(TUESDAY, 10), name="Анна")
        r = self.client.post("/admin/snippets/schedule/booking/add/", {
            "start": "2026-12-15 10:30", "end": "", "status": "new", "source": "admin",
            "name": "Борис", "phone": "", "email": "", "comment": "", "admin_note": ""})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "уже занято")
        self.assertEqual(Booking.objects.count(), 1)
