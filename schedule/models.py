"""Расписание врача и записи на приём.

Свободное время не хранится: его считает schedule/slots.py из рабочих часов,
исключений (выходные, особые часы) и уже занятых записей.
Создавать записи нужно через schedule/services.py: create_booking — им пользуются
и форма на сайте, и (позже) команда fetch_bookings, которая разбирает письма.
"""
from datetime import timedelta

from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeBoundary, RangeOperators
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Func, Q
from django.utils import timezone
from wagtail.admin.panels import FieldPanel, FieldRowPanel, MultiFieldPanel
from wagtail.contrib.settings.models import BaseGenericSetting, register_setting
from wagtail.fields import RichTextField
from wagtail.models import Page

from base.seo import SeoPageMixin

from .tz import local

WEEKDAYS = [
    (0, "Понедельник"),
    (1, "Вторник"),
    (2, "Среда"),
    (3, "Четверг"),
    (4, "Пятница"),
    (5, "Суббота"),
    (6, "Воскресенье"),
]


@register_setting(icon="date")
class ScheduleSettings(BaseGenericSetting):
    duration = models.PositiveSmallIntegerField("Длительность приёма, мин", default=60)
    step = models.PositiveSmallIntegerField(
        "Шаг начала приёма, мин", default=60,
        help_text="Через сколько минут предлагать время: 60 → 10:00, 11:00…; 30 → 10:00, 10:30…",
    )
    horizon_days = models.PositiveSmallIntegerField("Запись открыта на, дней вперёд", default=30)
    min_notice_hours = models.PositiveSmallIntegerField(
        "Записаться можно не позже чем за, часов", default=12,
    )
    booking_enabled = models.BooleanField(
        "Онлайн-запись включена", default=True,
        help_text="Если выключить, на странице записи будет только телефон",
    )
    notify_email = models.EmailField(
        "Email для уведомлений о новых записях", blank=True,
        help_text="Пусто — письма не отправляются",
    )
    max_per_ip_day = models.PositiveSmallIntegerField(
        "Не больше записей с одного адреса за сутки", default=3,
        help_text="Защита от спама",
    )

    panels = [
        MultiFieldPanel([
            FieldRowPanel([FieldPanel("duration"), FieldPanel("step")]),
            FieldRowPanel([FieldPanel("horizon_days"), FieldPanel("min_notice_hours")]),
        ], "Время приёма"),
        MultiFieldPanel([
            FieldPanel("booking_enabled"),
            FieldPanel("notify_email"),
            FieldPanel("max_per_ip_day"),
        ], "Онлайн-запись"),
    ]

    class Meta:
        verbose_name = "Настройки записи"


class WorkingHours(models.Model):
    """Обычный рабочий интервал по дням недели. Перерыв = два интервала в один день."""

    weekday = models.PositiveSmallIntegerField("День недели", choices=WEEKDAYS)
    start = models.TimeField("С")
    end = models.TimeField("До")

    panels = [FieldPanel("weekday"), FieldRowPanel([FieldPanel("start"), FieldPanel("end")])]

    class Meta:
        verbose_name = "Рабочие часы"
        verbose_name_plural = "Рабочие часы"
        ordering = ["weekday", "start"]

    def __str__(self):
        return f"{self.get_weekday_display()} {self.start:%H:%M}–{self.end:%H:%M}"

    def clean(self):
        if self.start and self.end and self.end <= self.start:
            raise ValidationError({"end": "Конец должен быть позже начала"})


class DayOff(models.Model):
    """Исключение из обычных часов: выходной, отпуск, праздник или особые часы."""

    date_from = models.DateField("С даты")
    date_to = models.DateField("По дату включительно", blank=True, null=True,
                               help_text="Пусто — только один день")
    start = models.TimeField("Работа с", blank=True, null=True,
                             help_text="Пусто — весь день выходной")
    end = models.TimeField("Работа до", blank=True, null=True)
    note = models.CharField("Заметка", max_length=200, blank=True,
                            help_text="Для себя: «отпуск», «праздник»… На сайте не видна")

    panels = [
        FieldRowPanel([FieldPanel("date_from"), FieldPanel("date_to")]),
        FieldRowPanel([FieldPanel("start"), FieldPanel("end")]),
        FieldPanel("note"),
    ]

    class Meta:
        verbose_name = "Выходной / особые часы"
        verbose_name_plural = "Выходные и особые часы"
        ordering = ["-date_from"]

    def __str__(self):
        days = f"{self.date_from:%d.%m.%Y}"
        if self.date_to and self.date_to != self.date_from:
            days += f"–{self.date_to:%d.%m.%Y}"
        hours = f"{self.start:%H:%M}–{self.end:%H:%M}" if self.is_working else "выходной"
        return f"{days}: {hours}" + (f" ({self.note})" if self.note else "")

    @property
    def is_working(self):
        return bool(self.start and self.end)

    @property
    def last_day(self):
        return self.date_to or self.date_from

    def clean(self):
        errors = {}
        if self.date_to and self.date_from and self.date_to < self.date_from:
            errors["date_to"] = "Конечная дата раньше начальной"
        if bool(self.start) != bool(self.end):
            errors["end"] = "Заполните оба времени или оставьте оба пустыми (выходной)"
        elif self.start and self.end <= self.start:
            errors["end"] = "Конец должен быть позже начала"
        if errors:
            raise ValidationError(errors)


class TsTzRange(Func):
    function = "TSTZRANGE"
    output_field = DateTimeRangeField()


class Booking(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Новая"
        CONFIRMED = "confirmed", "Подтверждена"
        DONE = "done", "Состоялась"
        CANCELLED = "cancelled", "Отменена"

    class Source(models.TextChoices):
        SITE = "site", "Сайт"
        EMAIL = "email", "Письмо"
        ADMIN = "admin", "Админка / телефон"

    start = models.DateTimeField("Начало", db_index=True)
    end = models.DateTimeField("Конец", blank=True,
                               help_text="Пусто — начало + длительность из «Настроек записи»")
    name = models.CharField("Имя", max_length=120)
    phone = models.CharField("Телефон", max_length=30, blank=True)
    email = models.EmailField("Email", blank=True)
    comment = models.TextField("Комментарий клиента", blank=True)
    status = models.CharField("Статус", max_length=10, choices=Status.choices, default=Status.NEW)
    source = models.CharField("Источник", max_length=10, choices=Source.choices, default=Source.ADMIN)
    external_id = models.CharField(
        "Внешний ID", max_length=255, blank=True, null=True, unique=True,
        help_text="Например, Message-ID письма: одно письмо не создаст запись дважды",
    )
    admin_note = models.TextField("Заметка администратора", blank=True)
    ip = models.GenericIPAddressField("IP", blank=True, null=True, editable=False)
    created_at = models.DateTimeField("Создана", auto_now_add=True)
    updated_at = models.DateTimeField("Изменена", auto_now=True)

    panels = [
        FieldRowPanel([FieldPanel("start"), FieldPanel("end")]),
        FieldRowPanel([FieldPanel("status"), FieldPanel("source")]),
        FieldRowPanel([FieldPanel("name"), FieldPanel("phone"), FieldPanel("email")]),
        FieldPanel("comment"),
        FieldPanel("admin_note"),
        FieldPanel("external_id", read_only=True),
    ]

    class Meta:
        verbose_name = "Запись на приём"
        verbose_name_plural = "Записи на приём"
        ordering = ["-start"]
        constraints = [
            models.CheckConstraint(condition=Q(end__gt=models.F("start")),
                                   name="schedule_booking_end_after_start"),
            # Главная защита от двойной брони: интервалы неотменённых записей
            # не пересекаются. Проверяет сам PostgreSQL, даже при одновременных запросах.
            ExclusionConstraint(
                name="schedule_booking_no_overlap",
                expressions=[(TsTzRange("start", "end", RangeBoundary()), RangeOperators.OVERLAPS)],
                condition=~Q(status="cancelled"),
            ),
        ]

    def __str__(self):
        return f"{local(self.start):%d.%m.%Y %H:%M} — {self.name}"

    def save(self, *args, **kwargs):
        if self.start and not self.end:
            self.end = self.start + timedelta(minutes=ScheduleSettings.load().duration)
        super().save(*args, **kwargs)

    def overlapping(self):
        end = self.end or self.start + timedelta(minutes=ScheduleSettings.load().duration)
        qs = Booking.objects.exclude(status=Booking.Status.CANCELLED).filter(
            start__lt=end, end__gt=self.start)
        return qs.exclude(pk=self.pk) if self.pk else qs

    def clean(self):
        if not self.start:
            return
        if self.end and self.end <= self.start:
            raise ValidationError({"end": "Конец должен быть позже начала"})
        if self.status != Booking.Status.CANCELLED:
            other = self.overlapping().first()
            if other:
                raise ValidationError({"start": f"Это время уже занято: {other}"})

    # для списка в админке
    def local_start(self):
        return f"{local(self.start):%d.%m.%Y %H:%M}"
    local_start.short_description = "Когда"
    local_start.admin_order_field = "start"

    @property
    def phone_display(self):
        """+77011234567 → +7 701 123 45 67"""
        p = self.phone
        if len(p) == 12 and p.startswith("+7"):
            return f"+7 {p[2:5]} {p[5:8]} {p[8:10]} {p[10:]}"
        return p

    @property
    def is_future(self):
        return self.start > timezone.now()


class BookingPage(SeoPageMixin, Page):
    """Страница «Запись на приём»: свободное время и форма. Одна на сайт."""

    always_noindex = True  # содержимое меняется каждый день, в поиск не нужно

    intro = RichTextField("Вступление", blank=True, features=["bold", "italic", "link"])
    success_text = RichTextField(
        "Текст после записи", blank=True, features=["bold", "italic", "link"],
        default="<p>Мы позвоним, чтобы подтвердить запись. Если планы изменятся — позвоните нам.</p>",
    )
    closed_text = RichTextField(
        "Текст, когда свободного времени нет", blank=True, features=["bold", "italic", "link"],
        default="<p>Сейчас свободного времени для онлайн-записи нет. Позвоните нам — подберём удобное время.</p>",
    )
    address = models.CharField("Адрес", max_length=200, blank=True, default="Алматы, ул. Сатпаева 90/4")
    consent_text = models.CharField(
        "Текст согласия", max_length=300,
        default="Согласен(на) на обработку персональных данных для записи на приём",
    )

    content_panels = Page.content_panels + [
        FieldPanel("intro"),
        FieldPanel("success_text"),
        FieldPanel("closed_text"),
        FieldPanel("address"),
        FieldPanel("consent_text"),
    ]

    parent_page_types = ["home.HomePage"]
    subpage_types = []
    max_count = 1

    class Meta:
        verbose_name = "Страница записи на приём"

    def serve(self, request, *args, **kwargs):
        from .views import serve_booking_page
        return serve_booking_page(self, request, *args, **kwargs)
