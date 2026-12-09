from datetime import timedelta

from django.core import signing
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.utils import timezone

from .forms import BookingForm
from .models import Booking, ScheduleSettings
from .services import SlotUnavailable, create_booking
from .slots import free_days
from .tz import local

DONE_SALT = "schedule.booking.done"
MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля",
          "августа", "сентября", "октября", "ноября", "декабря"]
MONTHS_NOM = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль",
              "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
WEEKDAYS_SHORT = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
WEEKDAYS_FULL = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]


MONTHS_SHORT = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]


def plural(n, one, few, many):
    n = abs(n) % 100
    if 11 <= n <= 14:
        return many
    return {1: one, 2: few, 3: few, 4: few}.get(n % 10, many)


def human_date(d):
    return f"{d.day} {MONTHS[d.month - 1]}, {WEEKDAYS_FULL[d.weekday()]}"


def client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return (forwarded.split(",")[0].strip() or request.META.get("REMOTE_ADDR")) or None


def calendar_weeks(days):
    """Дни горизонта → недели по 7 клеток (Пн…Вс), пустые клетки = None."""
    if not days:
        return []
    cells = [None] * days[0].date.weekday() + list(days)
    cells += [None] * (-len(cells) % 7)
    return [cells[i:i + 7] for i in range(0, len(cells), 7)]


def serve_booking_page(page, request, *args, **kwargs):
    conf = ScheduleSettings.load(request_or_site=request)
    context = page.get_context(request, *args, **kwargs)
    context.update(conf=conf, weekdays=WEEKDAYS_SHORT)
    template = page.get_template(request, *args, **kwargs)

    # Экран «Вы записаны» после редиректа (?done=<подпись>)
    token = request.GET.get("done")
    if token:
        try:
            pk = signing.loads(token, salt=DONE_SALT, max_age=60 * 60 * 24)
            booking = Booking.objects.get(pk=pk)
            context["done"] = {"booking": booking, "start": local(booking.start),
                               "date": human_date(local(booking.start).date())}
        except (signing.BadSignature, Booking.DoesNotExist):
            pass
        return TemplateResponse(request, template, context)

    form = BookingForm(request.POST or None)
    if request.method == "POST" and conf.booking_enabled:
        if form.is_valid() and not form.is_bot:
            ip = client_ip(request)
            since = timezone.now() - timedelta(days=1)
            if ip and Booking.objects.filter(ip=ip, created_at__gte=since).count() >= conf.max_per_ip_day:
                form.add_error(None, "Слишком много записей с этого устройства. Пожалуйста, позвоните нам.")
            else:
                cd = form.cleaned_data
                try:
                    booking, _ = create_booking(cd["slot"], name=cd["name"], phone=cd["phone"],
                                                comment=cd["comment"], source=Booking.Source.SITE, ip=ip)
                except SlotUnavailable:
                    form.add_error("slot", "Это время только что заняли — выберите, пожалуйста, другое")
                else:
                    return redirect(f"{page.url}?done={signing.dumps(booking.pk, salt=DONE_SALT)}")
        elif form.is_bot:
            # ботам — вид успеха без записи
            return redirect(page.url)

    days = free_days(conf=conf) if conf.booking_enabled else []
    open_days = [d for d in days if d.slots]
    selected = form.data.get("slot", "")
    selected_day = selected[:10] if selected else (open_days[0].key if open_days else "")
    for i, d in enumerate(days):
        d.label = human_date(d.date)
        d.count_label = f"{len(d.slots)} {plural(len(d.slots), 'окно', 'окна', 'окон')}"
        # подпись месяца у первого дня и у 1-го числа
        d.month_mark = MONTHS_SHORT[d.date.month - 1] if i == 0 or d.date.day == 1 else ""
    context.update(
        form=form,
        weeks=calendar_weeks(days),
        open_days=open_days,
        selected_slot=selected,
        selected_day=selected_day,
    )
    return TemplateResponse(request, template, context)
