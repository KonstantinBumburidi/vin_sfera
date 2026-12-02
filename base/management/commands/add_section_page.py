"""Создаёт страницу раздела (SectionPage) прямо из кода, без админки.

    python3 manage.py add_section_page "Остеопатия" osteopatiya --dry-run
    python3 manage.py add_section_page "Остеопатия" osteopatiya

Страница появляется под главной: https://al-sfera.kz/<slug>/ — с заглушкой «Раздел наполняется»
и флажком «Скрыть от поисковиков». Текст добавляется в админке, после наполнения
в seo/pages.yaml ставится noindex: false и выполняется apply_seo.
Если страница с таким адресом уже есть, команда ничего не меняет — её можно запускать повторно.
"""
import re

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from base.seo_file import get_site
from home.models import HomePage, SectionPage

PLACEHOLDER = "<p>Раздел наполняется.</p>"
SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


class Command(BaseCommand):
    help = "Создаёт страницу раздела (SectionPage) под главной страницей"

    def add_arguments(self, parser):
        parser.add_argument("title", help="Название страницы, например «Остеопатия»")
        parser.add_argument("slug", help="Адрес: латиница, цифры и дефис, например osteopatiya")
        parser.add_argument("--draft", action="store_true",
                            help="Сохранить черновиком, не публиковать (ссылка в меню будет вести на 404)")
        parser.add_argument("--dry-run", action="store_true",
                            help="Только показать, что будет сделано")

    def handle(self, *args, title, slug, draft, dry_run, **options):
        title = title.strip()
        if not title:
            raise CommandError("Пустое название")
        if not SLUG_RE.match(slug):
            raise CommandError(f"Адрес «{slug}»: только строчная латиница, цифры и дефис (например p-dtr)")

        site = get_site()
        parent = site.root_page.specific
        if not isinstance(parent, HomePage):
            raise CommandError(f"Корень сайта — не главная страница ({type(parent).__name__})")

        existing = parent.get_children().filter(slug=slug).first()
        if existing:
            state = "опубликована" if existing.live else "черновик"
            self.stdout.write(self.style.WARNING(
                f"/{slug}/ уже есть: «{existing.title}» ({existing.specific_class.__name__}, {state}). Ничего не меняю."
            ))
            return

        action = "черновик" if draft else "опубликовать"
        if dry_run:
            self.stdout.write(f"Будет создана страница «{title}» → /{slug}/ ({action}). "
                              f"Это проверка (--dry-run), ничего не записано.")
            return

        self.create(parent, title, slug, publish=not draft)
        self.stdout.write(self.style.SUCCESS(
            f"Создана страница «{title}» → /{slug}/ ({'опубликована' if not draft else 'черновик'}, скрыта от поисковиков)"
        ))

    @transaction.atomic
    def create(self, parent, title, slug, publish):
        # Как при создании в админке: страница-черновик (в истории — «создана»), ревизия,
        # затем публикация (в истории — «опубликована»).
        page = SectionPage(title=title, slug=slug, intro=PLACEHOLDER, noindex=True, live=False)
        parent.add_child(instance=page)
        revision = page.save_revision()
        if publish:
            revision.publish()
        return page
