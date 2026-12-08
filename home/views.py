from pathlib import Path

from django.http import Http404, HttpResponse
from django.conf import settings
from django.shortcuts import render
from django.template.loader import render_to_string

def robots_txt(request):
    content = render_to_string(
        "robots.txt",
        {
            "debug": settings.DEBUG,
            "sitemap_url": request.build_absolute_uri("/sitemap.xml"),
            # "host": request.get_host().split(":")[0],
        },
    )
    return HttpResponse(content, content_type="text/plain")


# -----------------------------------------------------------------------------------
# Тестовые страницы с картинкой: /preview/<имя>/ показывает media/preview/<имя>.png
# (или .jpg/.jpeg/.webp) в натуральную ширину, без шапки и подвала.
# Новый эскиз выкладывается без деплоя: scp файла в media/preview/ на сервере.
# Страницы закрыты от поисковиков (X-Robots-Tag, meta noindex, robots.txt).
PREVIEW_DIR = "preview"
PREVIEW_EXTS = (".png", ".jpg", ".jpeg", ".webp")


def _preview_files():
    folder = Path(settings.MEDIA_ROOT) / PREVIEW_DIR
    if not folder.is_dir():
        return []
    files = [f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in PREVIEW_EXTS]
    return sorted(files, key=lambda f: f.stat().st_mtime, reverse=True)


def _noindex(response):
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def preview_image(request, name):
    for f in _preview_files():
        if f.stem == name:
            # ?v=время изменения — после замены файла браузер не покажет старую версию из кеша
            url = f"{settings.MEDIA_URL}{PREVIEW_DIR}/{f.name}?v={int(f.stat().st_mtime)}"
            return _noindex(render(request, "home/preview_image.html", {"name": name, "url": url}))
    raise Http404("Нет такого эскиза")


def preview_index(request):
    items = [{"name": f.stem, "file": f.name} for f in _preview_files()]
    return _noindex(render(request, "home/preview_index.html", {"items": items}))
