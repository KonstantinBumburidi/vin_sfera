"""Главное меню сайта (шапка в base.html).

Меню задано здесь, в коде, а не в админке. Чтобы поменять пункт —
правьте списки ниже, потом git push и деплой (миграции не нужны).

  item(название, ссылка, [подпункты])
  ссылка=None — раздела ещё нет: на сайте пункт НЕ показывается.
                Группа с подпунктами показывается, если в ней есть хоть один готовый пункт.
  Подпункт тоже может быть группой (третий уровень): в выпадающем списке
  он выводится подзаголовком, а его пункты — под ним. Глубже не бывает.

ВАЖНО: ссылки записаны текстом. Если поменяли адрес (slug) страницы
в админке или через seo/pages.yaml — поменяйте ссылку и здесь.
"""

def item(title, url=None, children=None):
    return {"title": title, "url": url, "children": children or []}


# Строка 1 — практики центра (крупно)
ROW_1 = [
    item("Кинезиология", "/kineziolog/"),
    item("Остеопатия", "/osteopatiya/"),
    item("P-DTR", "/p-dtr/"),
    item("Биорезонанс", "/biorezonans/"),
    item("Энергопсихология", "/energopsihologiya/"),
]

# Строка 2 — о центре, материалы и направление «Сфера сознания» (мельче, на более тёмной полосе)
ROW_2 = [
    item("О нас", "/about/"),
    item("Шпаргалки", None, [
        item("Поля", "/materials/obolochka/"),
        item("Эмоции и точки", "/materials/emocii-i-tochki/"),
    ]),
    item("База знаний", None),  # скрыто временно; вернуть: item("База знаний", "/baza-znaniy/"),
    item("Библиотека", None, [
        item("Книги", "/materials/books/"),
        item("Статьи", "/materials/blogs/"),
    ]),
    item("Музыка", "/materials/music/"),
    item("Новости", None),  # скрыто временно; вернуть: item("Новости", "/novosty/"),
    item("Космоэнергетика", None, [
        item("Матрицы Архангелов", "/svet_freq/"),
        item("Классические каналы", "/kosmoenergy/"),
        item("Каналы Майя", "/kanaly-maya/"),
        # подгруппа: в выпадающем списке — подзаголовок «Обучение» и пункты под ним
        item("Обучение", None, [
            item("Видеоуроки", "/videos/"),
            item("Аудиоуроки", "/materials/audio/"),
        ]),
    ]),
]

def _is_active(url, path):
    return bool(url) and (path == url or path.startswith(url))

def _build_child(ch, path):
    """Подпункт выпадающего списка; если у него свои пункты — это подзаголовок."""
    grandchildren = [
        {**g, "active": _is_active(g["url"], path)}
        for g in ch["children"] if g["url"]
    ]
    if not ch["url"] and not grandchildren:
        return None
    return {
        "title": ch["title"],
        "url": ch["url"],
        "children": grandchildren,
        "active": _is_active(ch["url"], path) or any(g["active"] for g in grandchildren),
    }


def build_row(row, path):
    """Убирает неготовые пункты и отмечает раздел, в котором находится посетитель."""
    result = []
    for it in row:
        children = [c for c in (_build_child(ch, path) for ch in it["children"]) if c]
        if not it["url"] and not children:
            continue
        result.append({
            "title": it["title"],
            "url": it["url"],
            "children": children,
            "active": _is_active(it["url"], path) or any(ch["active"] for ch in children),
        })
    return result


def all_urls():
    """Все ссылки меню — для проверки, что страницы существуют."""
    def walk(items):
        for x in items:
            if x["url"]:
                yield x["title"], x["url"]
            yield from walk(x["children"])
    yield from walk(ROW_1 + ROW_2)
