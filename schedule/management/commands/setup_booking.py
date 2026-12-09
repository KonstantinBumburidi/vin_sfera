"""Первичная настройка записи на приём: рабочие часы и страница /zapis/.

    python3 manage.py setup_booking --dry-run
    python3 manage.py setup_booking
    python3 manage.py setup_booking --hours "0-4 10:00-18:00" --hours "5 10:00-14:00"

Рабочие часы создаются, только если их ещё нет (по умолчанию Пн–Пт 10:00–18:00).
Страница «Запись на приём» создаётся под главной, если её ещё нет.
Повторный запуск ничего не ломает. Дальше всё меняется в админке: «Расписание» и «Настройки → Настройки записи».
"""
import re
from datetime import time

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from base.seo_file import get_site
from home.models import HomePage
from schedule.models import WEEKDAYS, BookingPage, WorkingHours

HOURS_RE = re.compile(r"^(\d)(?:-(\d))?\s+(\d{1,2}):(\d{2})-(\d{1,2}):(\d{2})$")


def parse_hours(spec):
    m = HOURS_RE.match(spec.strip())
    if not m:
        raise CommandError(f"Не понимаю «{spec}». Пример: \"0-4 10:00-18:00\" (0 = понедельник)")
    d1, d2, h1, m1, h2, m2 = m.groups()
    days = range(int(d1), int(d2 or d1) + 1)
    return [(d, time(int(h1), int(m1)), time(int(h2), int(m2))) for d in days]


class Command(BaseCommand):
    help = "Создаёт рабочие часы по умолчанию и страницу «Запись на приём» (/zapis/)"

    def add_arguments(self, parser):
        parser.add_argument("--hours", action="append", default=[],
                            help="Дни и часы: \"0-4 10:00-18:00\" (0 = Пн … 6 = Вс), можно несколько раз")
        parser.add_argument("--slug", default="zapis", help="Адрес страницы (по умолчанию zapis)")
        parser.add_argument("--dry-run", action="store_true", help="Только показать, что будет сделано")

    def handle(self, *args, hours, slug, dry_run, **options):
        plan = [h for spec in (hours or ["0-4 10:00-18:00"]) for h in parse_hours(spec)]
        names = dict(WEEKDAYS)

        with transaction.atomic():
            if WorkingHours.objects.exists():
                self.stdout.write("Рабочие часы уже заданы — не меняю:")
                for h in WorkingHours.objects.all():
                    self.stdout.write(f"  {h}")
            else:
                for d, t1, t2 in plan:
                    self.stdout.write(f"  + {names[d]} {t1:%H:%M}–{t2:%H:%M}")
                    if not dry_run:
                        WorkingHours.objects.create(weekday=d, start=t1, end=t2)

            page = BookingPage.objects.first()
            if page:
                self.stdout.write(f"Страница записи уже есть: {page.url_path} ({'опубликована' if page.live else 'черновик'})")
            else:
                site = get_site()
                parent = site.root_page.specific
                if not isinstance(parent, HomePage):
                    raise CommandError(f"Корень сайта — не главная страница ({type(parent).__name__})")
                if parent.get_children().filter(slug=slug).exists():
                    raise CommandError(f"/{slug}/ уже занят другой страницей, укажите --slug")
                self.stdout.write(f"  + страница «Запись на приём» → /{slug}/")
                if not dry_run:
                    page = BookingPage(
                        title="Запись на приём", slug=slug,
                        intro="<p>Выберите удобный день и время — это займёт минуту. "
                              "Мы перезвоним, чтобы подтвердить запись.</p>",
                    )
                    parent.add_child(instance=page)
                    page.save_revision().publish()

            if dry_run:
                self.stdout.write("Это проверка (--dry-run), ничего не записано. "
                                  "Чтобы записать: python3 manage.py setup_booking")
                transaction.set_rollback(True)
            else:
                self.stdout.write(self.style.SUCCESS("Готово. Проверьте: «Расписание» в админке и страницу записи."))
