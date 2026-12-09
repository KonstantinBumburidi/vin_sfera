"""Расчёт свободного времени.

Свободный слот = рабочий интервал дня (обычные часы или исключение DayOff)
минус уже занятые записи, не раньше чем «сейчас + минимум часов» и
не дальше горизонта записи из настроек.
"""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from .models import Booking, DayOff, ScheduleSettings, WorkingHours
from .tz import TZ, now_local


@dataclass
class Day:
    date: date
    slots: list = field(default_factory=list)   # aware datetime начала, по Алматы

    @property
    def key(self):
        return self.date.isoformat()


def day_intervals(dates, hours=None, exceptions=None):
    """{date: [(time_from, time_to), ...]} — рабочие интервалы по датам."""
    if hours is None:
        hours = list(WorkingHours.objects.all())
    if exceptions is None:
        first, last = min(dates), max(dates)
        exceptions = list(DayOff.objects.filter(date_from__lte=last).exclude(
            date_to__lt=first).exclude(date_to__isnull=True, date_from__lt=first))
    by_weekday = {}
    for h in hours:
        by_weekday.setdefault(h.weekday, []).append((h.start, h.end))

    result = {}
    for d in dates:
        special = [e for e in exceptions if e.date_from <= d <= e.last_day]
        if special:
            # Есть исключение: выходной перекрывает всё, иначе — только особые часы
            if any(not e.is_working for e in special):
                result[d] = []
            else:
                result[d] = sorted((e.start, e.end) for e in special)
        else:
            result[d] = sorted(by_weekday.get(d.weekday(), []))
    return result


def free_days(now=None, conf=None, start_date=None, days=None):
    """Список Day на весь горизонт записи (включая дни без свободного времени)."""
    conf = conf or ScheduleSettings.load()
    now = now.astimezone(TZ) if now else now_local()
    earliest = now + timedelta(hours=conf.min_notice_hours)
    first = start_date or now.date()
    count = days if days is not None else conf.horizon_days
    dates = [first + timedelta(days=i) for i in range(count + 1)]

    duration = timedelta(minutes=conf.duration)
    step = timedelta(minutes=conf.step or conf.duration)

    range_start = datetime.combine(dates[0], datetime.min.time(), TZ)
    range_end = datetime.combine(dates[-1] + timedelta(days=1), datetime.min.time(), TZ)
    busy = list(Booking.objects.exclude(status=Booking.Status.CANCELLED)
                .filter(start__lt=range_end, end__gt=range_start)
                .values_list("start", "end"))

    result = []
    for d, intervals in day_intervals(dates).items():
        day = Day(d)
        for t_from, t_to in intervals:
            t = datetime.combine(d, t_from, TZ)
            stop = datetime.combine(d, t_to, TZ)
            while t + duration <= stop:
                if t >= earliest and not any(b_start < t + duration and b_end > t for b_start, b_end in busy):
                    day.slots.append(t)
                t += step
        result.append(day)
    return result


def is_free(start, conf=None, now=None):
    """Можно ли записаться на это время с сайта (есть такой свободный слот)."""
    start = start.astimezone(TZ)
    for day in free_days(now=now, conf=conf, start_date=start.date(), days=0):
        if start in day.slots:
            conf = conf or ScheduleSettings.load()
            now = now.astimezone(TZ) if now else now_local()
            return start.date() <= now.date() + timedelta(days=conf.horizon_days)
    return False
