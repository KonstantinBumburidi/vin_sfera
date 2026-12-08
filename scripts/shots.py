"""Снимки страницы сайта через Playwright на нескольких ширинах + простой отчёт.

Запуск:  python3 scripts/shots.py https://al-sfera.kz/ screens/home
Что делает на каждой ширине: открывает страницу, ждёт, пока сеть затихнет, прокручивает
до низа (чтобы подгрузились «ленивые» картинки), собирает ошибки консоли, упавшие запросы,
битые картинки и горизонтальную прокрутку, снимает страницу целиком.
"""
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://al-sfera.kz/"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "screens")
WIDTHS = [1280, 768, 375]

OUT.mkdir(parents=True, exist_ok=True)
report = {"url": URL, "widths": {}}

with sync_playwright() as p:
    browser = p.chromium.launch()
    for w in WIDTHS:
        ctx = browser.new_context(
            viewport={"width": w, "height": 900},
            is_mobile=w < 600,
            has_touch=w < 600,
            device_scale_factor=2 if w < 600 else 1,
            locale="ru-RU",
        )
        page = ctx.new_page()
        console, failed, bad_status = [], [], []
        page.on("console", lambda m: m.type in ("error", "warning") and console.append(f"{m.type}: {m.text}"))
        page.on("pageerror", lambda e: console.append(f"pageerror: {e}"))
        page.on("requestfailed", lambda r: failed.append(f"{r.url} ({r.failure})"))
        page.on("response", lambda r: r.status >= 400 and bad_status.append(f"{r.status} {r.url}"))

        t0 = time.time()
        resp = page.goto(URL, wait_until="networkidle", timeout=60000)
        load_s = round(time.time() - t0, 2)

        # прокрутка вниз шагами, чтобы сработали loading="lazy"
        page.evaluate("""async () => {
            for (let y = 0; y < document.body.scrollHeight; y += 600) {
                window.scrollTo(0, y); await new Promise(r => setTimeout(r, 150));
            }
            window.scrollTo(0, 0);
        }""")
        page.wait_for_load_state("networkidle")

        info = page.evaluate("""() => ({
            title: document.title,
            height: document.documentElement.scrollHeight,
            hscroll: document.documentElement.scrollWidth > window.innerWidth,
            scrollWidth: document.documentElement.scrollWidth,
            images: document.images.length,
            broken: [...document.images].filter(i => i.complete && i.naturalWidth === 0).map(i => i.currentSrc || i.src),
            noAlt: [...document.images].filter(i => !i.getAttribute('alt')).map(i => i.currentSrc || i.src),
            h1: [...document.querySelectorAll('h1')].map(h => h.textContent.trim()),
        })""")

        shot = OUT / f"home_{w}.png"
        page.screenshot(path=str(shot), full_page=True)
        report["widths"][w] = {
            "status": resp.status if resp else None,
            "load_seconds": load_s,
            **info,
            "console": console,
            "requests_failed": failed,
            "http_errors": bad_status,
            "screenshot": str(shot),
        }
        ctx.close()
    browser.close()

(OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
