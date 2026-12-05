"""Наполняет страницу раздела (SectionPage) текстом из файла home/data/sections/<slug>.yaml.

    python3 manage.py fill_section_page p-dtr --dry-run   # показать, что будет записано
    python3 manage.py fill_section_page p-dtr             # записать и опубликовать
    python3 manage.py fill_section_page p-dtr --draft     # записать черновиком (посмотреть в админке)

Заменяет «Краткое введение» и все блоки «Контент раздела». Чтобы случайно не затереть
ручную работу, страницу с уже заполненным содержимым команда не трогает без --force.
Прежняя версия при этом не теряется: её можно вернуть в админке («История» → «Ревизии»).
SEO (title, description, noindex) здесь не меняется — для этого seo/pages.yaml и apply_seo.

Картинки для блоков лежат в home/data/sections/<slug>/ и при первом запуске загружаются
в «Изображения» Wagtail (повторно не загружаются: ищутся по названию image_title).

Формат файла — см. комментарий в начале home/data/sections/p-dtr.yaml.
"""
import json
import re
from pathlib import Path

import yaml
from django.core.exceptions import ValidationError
from django.core.files.images import ImageFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.html import escape, strip_tags
from wagtail.images import get_image_model

from base.seo_file import find_page, get_site
from home.models import SectionPage

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "sections"
ANCHOR_RE = re.compile(r"^[A-Za-z0-9_-]{1,54}$")
PLACEHOLDER_INTROS = {"", "раздел наполняется"}


def clean_html(html):
    """Схлопывает переносы строк и отступы из YAML, чтобы редактор Wagtail видел ровный HTML."""
    html = " ".join(str(html or "").split())
    return re.sub(r">\s+<", "><", html)


def plain(html, limit=70):
    text = " ".join(strip_tags(html).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


class Command(BaseCommand):
    help = "Наполняет страницу раздела из home/data/sections/<slug>.yaml"

    def add_arguments(self, parser):
        parser.add_argument("slug", help="Адрес страницы, например p-dtr (файл home/data/sections/p-dtr.yaml)")
        parser.add_argument("--dry-run", action="store_true", help="Только показать, ничего не менять")
        parser.add_argument("--draft", action="store_true", help="Сохранить черновиком, не публиковать")
        parser.add_argument("--force", action="store_true",
                            help="Заменить уже заполненную страницу (или страницу с черновиком)")

    def handle(self, *args, slug, dry_run, draft, force, **opts):
        path = DATA_DIR / f"{slug}.yaml"
        if not path.exists():
            raise CommandError(f"Нет файла {path}")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}

        page = find_page(f"/{slug}/", get_site())
        if page is None:
            raise CommandError(f"Страницы /{slug}/ нет. Создайте её: python3 manage.py add_section_page \"Название\" {slug}")
        page = page.specific
        if not isinstance(page, SectionPage):
            raise CommandError(f"/{slug}/ — это {type(page).__name__}, а команда наполняет только страницы раздела (SectionPage)")

        intro = clean_html(data.get("intro"))
        self.images_dir = DATA_DIR / slug
        self.dry_run = True  # первый проход только проверяет: картинки не загружаются
        self.images = []  # (название, файл, уже есть в Wagtail)
        blocks = data.get("blocks") or []
        for b in blocks:
            self.check_image(b)
        self.report_images()
        filled = len(page.body) > 0 or plain(page.intro or "", 1000).lower().rstrip(".") not in PLACEHOLDER_INTROS
        raw_body = [self.build_block(b, i) for i, b in enumerate(blocks, 1)]
        self.check_anchors(raw_body)
        self.validate(raw_body)
        self.report(page, intro, raw_body, filled)

        if not force:
            if filled:
                raise CommandError("Страница уже заполнена. Чтобы заменить её содержимое, добавьте --force "
                                   "(старую версию можно будет вернуть в админке через «Историю»)")
            if page.has_unpublished_changes:
                raise CommandError("У страницы есть неопубликованный черновик — опубликуйте или удалите его в админке, "
                                   "либо добавьте --force")
        if dry_run:
            self.stdout.write(f"Это была проверка (--dry-run), ничего не записано. "
                              f"Чтобы записать: python3 manage.py fill_section_page {slug}"
                              + (" --force" if filled else ""))
            return

        with transaction.atomic():
            # Картинки загружаются только сейчас: блоки собираются заново уже с их настоящими id
            self.dry_run = False
            body = self.validate([self.build_block(b, i) for i, b in enumerate(blocks, 1)])
            page.intro = intro
            page.body = body
            revision = page.save_revision(log_action=True)
            if not draft:
                revision.publish()
        state = "сохранена черновиком" if draft else "опубликована"
        self.stdout.write(self.style.SUCCESS(f"Готово: страница «{page.title}» {state} — /{slug}/"))

    def build_block(self, b, n):
        kind = b.get("type")
        if kind == "text":
            if not b.get("content"):
                raise CommandError(f"Блок {n}: пустой content")
            content = clean_html(b.get("content"))
            if b.get("image"):
                figure = self.image_html(b)
                content = figure + content if b.get("image_position") == "before" else content + figure
            return {"type": "text_only", "value": {
                "anchor": (b.get("anchor") or "").strip(),
                "title": (b.get("title") or "").strip(),
                "description": clean_html(b.get("description")),
                "content": content,
            }}
        if kind == "button":
            if not (b.get("text") and b.get("url")):
                raise CommandError(f"Блок {n}: у кнопки нужны text и url")
            return {"type": "width_button", "value": {
                "button_text": b["text"].strip(),
                "link_page": None,
                "link_type": "url",
                "external_url": b["url"].strip(),
            }}
        raise CommandError(f"Блок {n}: неизвестный type «{kind}» (бывает text или button)")

    # ---------- картинки ----------
    def image_title(self, b):
        return (b.get("image_title") or Path(b["image"]).stem).strip()

    def check_image(self, b):
        if not b.get("image"):
            return
        if b.get("type") != "text":
            raise CommandError(f"Картинка {b['image']}: картинки бывают только у блоков type: text")
        path = self.images_dir / b["image"]
        exists = get_image_model().objects.filter(title=self.image_title(b)).exists()
        if not exists and not path.exists():
            raise CommandError(f"Нет файла картинки {path}. Положите его в папку {self.images_dir}/")
        self.images.append((self.image_title(b), b["image"], exists))

    def report_images(self):
        for title, filename, exists in self.images:
            state = "уже есть в «Изображениях»" if exists else "будет загружена"
            self.stdout.write(f"Картинка {filename} («{title}»): {state}")

    def get_or_upload(self, b):
        Image = get_image_model()
        title = self.image_title(b)
        image = Image.objects.filter(title=title).first()
        if image:
            return image
        with open(self.images_dir / b["image"], "rb") as f:
            image = Image(title=title, file=ImageFile(f, name=Path(b["image"]).name))
            image.save()
        self.stdout.write(f"  загружена картинка {b['image']}")
        return image

    def image_html(self, b):
        """Картинка во всю ширину блока (как «Вставить изображение» в редакторе) и подпись под ней."""
        image_id = 0 if self.dry_run else self.get_or_upload(b).pk
        alt = escape(" ".join(str(b.get("image_alt") or self.image_title(b)).split()))
        html = f'<embed embedtype="image" id="{image_id}" format="fullwidth" alt="{alt}"/>'
        if b.get("image_caption"):
            html += f'<p><i>{clean_html(b["image_caption"])}</i></p>'
        return html

    def check_anchors(self, raw_body):
        seen = set()
        for n, block in enumerate(raw_body, 1):
            anchor = block["value"].get("anchor")
            if not anchor:
                continue
            if not ANCHOR_RE.match(anchor):
                raise CommandError(f"Блок {n}: якорь «{anchor}» — только латиница, цифры, - и _, до 54 символов")
            if anchor in seen:
                raise CommandError(f"Блок {n}: якорь «{anchor}» повторяется")
            seen.add(anchor)

    def validate(self, raw_body):
        """Та же проверка, что при сохранении в админке (обязательные поля, формат ссылок)."""
        stream_block = SectionPage._meta.get_field("body").stream_block
        try:
            value = stream_block.to_python(raw_body)
            return stream_block.clean(value)
        except ValidationError as e:
            raise CommandError(f"Содержимое не прошло проверку Wagtail: {e}")

    def report(self, page, intro, raw_body, filled):
        now = "уже заполнена — будет заменена" if filled else "пустая (заглушка)"
        self.stdout.write(f"Страница «{page.title}» /{page.slug}/: сейчас {now}")
        self.stdout.write(f"Введение: {plain(intro)}")
        self.stdout.write(f"Блоков: {len(raw_body)}")
        for n, block in enumerate(raw_body, 1):
            v = block["value"]
            if block["type"] == "text_only":
                mark = f"#{v['anchor']}" if v["anchor"] else "(вне оглавления)"
                pic = " + картинка" if "embedtype=\"image\"" in v["content"] else ""
                self.stdout.write(f"  {n:2}. Текст  «{v['title'] or '—'}» {mark}{pic}")
            else:
                self.stdout.write(f"  {n:2}. Кнопка «{v['button_text']}» → {v['external_url']}")
