"""Создание записей. Один вход для формы на сайте, админки и разбора писем (fetch_bookings).

    from schedule.services import create_booking, SlotUnavailable
    booking, created = create_booking(start, name="Анна", phone="+77011234567",
                                      source=Booking.Source.EMAIL,
                                      external_id=message_id, check_hours=False)

start — aware datetime (для наивного считается время Алматы).
external_id — например, Message-ID письма: повторный вызов вернёт ту же запись (created=False).
check_hours=True — время должно быть свободным слотом по расписанию (для сайта);
False — только проверка, что время не занято (письма из внешнего сервиса могут быть вне часов).
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Booking, ScheduleSettings
from .slots import is_free
from .tz import TZ, local

log = logging.getLogger(__name__)


class SlotUnavailable(Exception):
    """Время занято или вне расписания."""


def create_booking(start, *, name, phone="", email="", comment="", source=Booking.Source.SITE,
                   external_id=None, duration=None, check_hours=True, ip=None,
                   status=Booking.Status.NEW, notify=True):
    if timezone.is_naive(start):
        start = start.replace(tzinfo=TZ)
    conf = ScheduleSettings.load()

    if external_id:
        existing = Booking.objects.filter(external_id=external_id).first()
        if existing:
            return existing, False

    if check_hours and not is_free(start, conf=conf):
        raise SlotUnavailable("Это время уже недоступно")

    end = start + timedelta(minutes=duration or conf.duration)
    booking = Booking(start=start, end=end, name=name.strip(), phone=phone, email=email,
                      comment=comment.strip(), source=source, external_id=external_id or None,
                      ip=ip, status=status)
    try:
        with transaction.atomic():
            booking.save()
    except IntegrityError as exc:
        # Пересечение (ExclusionConstraint) или тот же external_id, записанный параллельно
        if external_id:
            existing = Booking.objects.filter(external_id=external_id).first()
            if existing:
                return existing, False
        raise SlotUnavailable("Это время уже занято") from exc

    if notify and conf.notify_email:
        transaction.on_commit(lambda: notify_new_booking(booking, conf.notify_email))
    return booking, True


def notify_new_booking(booking, to):
    base = getattr(settings, "WAGTAILADMIN_BASE_URL", "")
    text = (
        f"Новая запись на приём ({booking.get_source_display()})\n\n"
        f"Когда: {local(booking.start):%d.%m.%Y %H:%M}\n"
        f"Имя: {booking.name}\n"
        f"Телефон: {booking.phone or '—'}\n"
        f"Email: {booking.email or '—'}\n"
        f"Комментарий: {booking.comment or '—'}\n\n"
        f"Админка: {base}/admin/snippets/schedule/booking/edit/{booking.pk}/\n"
    )
    try:
        send_mail(f"Запись {local(booking.start):%d.%m %H:%M} — {booking.name}", text,
                  None, [to], fail_silently=False)
    except Exception:  # письмо не должно ломать запись
        log.exception("Не удалось отправить уведомление о записи %s", booking.pk)
