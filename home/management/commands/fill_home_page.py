"""Наполняет главную страницу (HomePage) блоками из файла home/data/home.yaml.

    python3 manage.py fill_home_page --dry-run          # показать, что будет записано
    python3 manage.py fill_home_page --force            # записать и опубликовать
    python3 manage.py fill_home_page --force --draft    # записать черновиком (посмотреть в админке)

Заменяет все блоки «Контент (блоки)» главной. Первый экран (hero) и картинка блока «О Центре»
берутся с текущей главной как есть. Прежняя версия остаётся в «Истории» страницы.
SEO главной здесь не меняется — для этого seo/pages.yaml и apply_seo.

Формат файла — см. комментарий в начале home/data/home.yaml.
"""
import re
from pathlib import Path

import yaml
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from base.seo_file import find_page, find_image, get_site
from home.models import HomePage

DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "home.yaml"
ANCHOR_RE = re.compile(r"^[A-Za-z0-9_-]{1,54}$")
ICONS = {"kinesiology", "osteopathy", "pdtr", "bioresonance", "energy", "plus"}


def clean_html(html):
    """Схлопывает переносы строк и отступы из YAML, чтобы редактор Wagtail видел ровный HTML."""
    html = " ".join(str(html or "").split())
    return re.sub(r">\s+<", "><", html)


def text(value):
    return " ".join(str(value or "").split())


class Command(BaseCommand):
    help = "Наполняет главную страницу из home/data/home.yaml"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Только показать, ничего не менять")
        parser.add_argument("--draft", action="store_true", help="Сохранить черновиком, не публиковать")
        parser.add_argument("--force", action="store_true",
                            help="Заменить уже заполненную главную (или главную с черновиком)")

    def handle(self, *args, dry_run, draft, force, **opts):
        if not DATA_FILE.exists():
            raise CommandError(f"Нет файла {DATA_FILE}")
        data = yaml.safe_load(DATA_FILE.read_text(encoding="utf-8")) or {}
        self.site = get_site()
        page = self.site.root_page.specific
        if not isinstance(page, HomePage):
            raise CommandError(f"Корень сайта — {type(page).__name__}, а не HomePage")
        self.current = list(page.content_blocks.raw_data)

        raw = []
        for n, b in enumerate(data.get("blocks") or [], 1):
            self.n = n
            raw.append(self.build(b))
        self.check_anchors(raw)
        body = self.validate(raw)
        self.report(page, raw)

        filled = len(self.current) > 0
        if not force:
            if filled:
                raise CommandError("Главная уже заполнена. Чтобы заменить блоки, добавьте --force "
                                   "(старую версию можно будет вернуть в админке через «Историю»)")
            if page.has_unpublished_changes:
                raise CommandError("У главной есть неопубликованный черновик — опубликуйте или удалите его, "
                                   "либо добавьте --force")
        if dry_run:
            self.stdout.write("Это была проверка (--dry-run), ничего не записано. "
                              "Чтобы записать: python3 manage.py fill_home_page" + (" --force" if filled else ""))
            return

        with transaction.atomic():
            page.content_blocks = body
            revision = page.save_revision(log_action=True)
            if not draft:
                revision.publish()
        state = "сохранена черновиком" if draft else "опубликована"
        self.stdout.write(self.style.SUCCESS(f"Готово: главная «{page.title}» {state}"))

    # ---------- сборка блоков ----------
    def fail(self, msg):
        raise CommandError(f"Блок {self.n}: {msg}")

    def page_id(self, path, required=False):
        if not path:
            if required:
                self.fail("нужен адрес страницы")
            return None
        found = find_page(str(path), self.site)
        if found is None:
            self.fail(f"нет страницы {path}")
        return found.pk

    def link(self, item):
        return {"page": self.page_id(item.get("page")), "url": text(item.get("url"))}

    def current_block(self, block_type, title_start=None):
        for item in self.current:
            if item.get("type") != block_type:
                continue
            title = text(item.get("value", {}).get("title")).lower()
            if title_start is None or title.startswith(title_start):
                return item["value"]
        return None

    def build(self, b):
        kind = b.get("type")
        method = getattr(self, f"build_{kind}", None)
        if method is None:
            self.fail(f"неизвестный type «{kind}»")
        block_type, value = method(b)
        if "anchor" in value or b.get("anchor"):
            value["anchor"] = text(b.get("anchor"))
        value.setdefault("hidden", False)
        return {"type": block_type, "value": value}

    def build_hero(self, b):
        hero = self.current_block("hero")
        if hero is None:
            self.fail("на текущей главной нет первого экрана (hero), брать нечего")
        return "hero", dict(hero)

    def build_about(self, b):
        image = b.get("image")
        if image == "keep":
            old = self.current_block("section", "о центре")
            if not old or not old.get("image"):
                self.fail("нет блока «О Центре» с картинкой на текущей главной; укажите image: имя файла")
            image_id = old["image"]
        else:
            img = find_image(image) if image else None
            if img is None:
                self.fail(f"нет картинки «{image}» в «Изображениях»")
            image_id = img.pk
        return "section", {
            "anchor": "",
            "title": text(b.get("title")),
            "text": clean_html(b.get("text")),
            "image": image_id,
            "show_button": bool(b.get("button_page")),
            "button_text": text(b.get("button_text")) or "Подробнее",
            "button_page": self.page_id(b.get("button_page")),
        }

    def build_methods(self, b):
        items = []
        for it in b.get("items") or []:
            if it.get("icon", "plus") not in ICONS:
                self.fail(f"значок «{it.get('icon')}» — бывает: {', '.join(sorted(ICONS))}")
            items.append({"title": text(it.get("title")), "text": text(it.get("text")),
                          "icon": it.get("icon", "plus"), "link_text": text(it.get("link_text")),
                          **self.link(it)})
        return "methods", {"title": text(b.get("title")), "intro": text(b.get("intro")), "items": items}

    def build_steps(self, b):
        items = [{"title": text(it.get("title")), "text": text(it.get("text"))} for it in b.get("items") or []]
        return "steps", {"title": text(b.get("title")), "items": items}

    def build_concerns(self, b):
        items = [{"title": text(it.get("title")), "methods": text(it.get("methods")), **self.link(it)}
                 for it in b.get("items") or []]
        return "concerns", {"title": text(b.get("title")), "intro": text(b.get("intro")), "items": items}

    def build_accent(self, b):
        links = [{"text": text(l.get("text")), **self.link(l)} for l in b.get("links") or []]
        return "accent", {"title": text(b.get("title")), "text": clean_html(b.get("text")),
                          "links": links, "style": b.get("style") or "dark"}

    def build_faq(self, b):
        items = [{"question": text(it.get("question")), "answer": clean_html(it.get("answer"))}
                 for it in b.get("items") or []]
        return "faq", {"title": text(b.get("title")), "items": items}

    def build_reviews(self, b):
        items = [{"text": str(it.get("text") or "").strip(), "author": text(it.get("author"))}
                 for it in b.get("items") or []]
        return "reviews", {"title": text(b.get("title")), "items": items}

    def build_contacts(self, b):
        return "contacts", {
            "title": text(b.get("title")), "address": text(b.get("address")), "phone": text(b.get("phone")),
            "button_text": text(b.get("button_text")), "button_url": text(b.get("button_url")),
            "map_lat": b.get("map_lat"), "map_lon": b.get("map_lon"),
        }

    # ---------- проверки ----------
    def check_anchors(self, raw):
        seen = set()
        for n, block in enumerate(raw, 1):
            anchor = block["value"].get("anchor")
            if not anchor:
                continue
            if not ANCHOR_RE.match(anchor):
                raise CommandError(f"Блок {n}: якорь «{anchor}» — только латиница, цифры, - и _, до 54 символов")
            if anchor in seen:
                raise CommandError(f"Блок {n}: якорь «{anchor}» повторяется")
            seen.add(anchor)

    def validate(self, raw):
        """Та же проверка, что при сохранении в админке (обязательные поля, формат ссылок)."""
        stream_block = HomePage._meta.get_field("content_blocks").stream_block
        try:
            return stream_block.clean(stream_block.to_python(raw))
        except ValidationError as e:
            raise CommandError(f"Содержимое не прошло проверку Wagtail: {e}")

    def report(self, page, raw):
        self.stdout.write(f"Главная «{page.title}»: сейчас блоков {len(self.current)}, будет {len(raw)}")
        names = {"hero": "Первый экран (как есть)", "section": "Текст + изображение", "methods": "Методы",
                 "steps": "Шаги", "concerns": "С чем обращаются", "accent": "Акцент", "faq": "Вопросы",
                 "reviews": "Отзывы", "contacts": "Контакты"}
        for n, block in enumerate(raw, 1):
            v = block["value"]
            count = len(v.get("items") or v.get("links") or [])
            extra = f", пунктов: {count}" if count else ""
            if block["type"] == "reviews" and not count:
                extra = " (пусто — на сайте не показывается)"
            self.stdout.write(f"  {n:2}. {names.get(block['type'], block['type'])}: «{v.get('title', '')}»{extra}")
