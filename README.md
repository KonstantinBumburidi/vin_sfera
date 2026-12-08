# vin_sfera — сайт центра «Путь Здоровья»

Сайт https://al-sfera.kz: центр кинезиологии «Путь Здоровья» (Алматы) и его направление «Сфера сознания».
Wagtail 7.4 на Django 6.0, база PostgreSQL. Подробности для разработки — в `CLAUDE.md`.

## Запуск на ноутбуке

```bash
cd ~/vin_sfera/vin_sfera
source ../sfe_envir/bin/activate
python3 manage.py runserver
```

- python3 manage.py runserver  127.0.0.1:8000
- Админка Wagtail: http://127.0.0.1:8000/admin/
- Остановить сервер: `Ctrl+C` в окне терминала.
- Другой порт, если 8000 занят: `python3 manage.py runserver 8001`.

Сервер разработки сам перезапускается при изменении `.py`-файлов, шаблоны подхватываются сразу.
Если в git пришли новые миграции, перед запуском нужно выполнить `python3 manage.py migrate`.

## Первая установка

```bash
cd ~/vin_sfera
python3 -m venv sfe_envir
source sfe_envir/bin/activate
cd vin_sfera
pip install -r requirements.txt
cp .env.example .env          # вписать DB_NAME, DB_USER, DB_PASSWORD, DB_PORT
python3 manage.py migrate
./scripts/pull_from_prod.sh   # копия базы и media с сервера
python3 manage.py runserver
```

`.env` в git не попадает. На ноутбуке PostgreSQL 17 на порту 5433, на сервере — PostgreSQL 16.

## Копия базы с сервера

```bash
./scripts/pull_from_prod.sh             # база + media
./scripts/pull_from_prod.sh --no-media  # только база
```

Локальная база заменяется целиком (перед этим сохраняется её копия). Страницы, созданные
командами `manage.py` только на сервере, появляются на ноутбуке только после этой команды.

## Команды проекта


Все запускаются как `python3 manage.py КОМАНДА`; у большинства есть `--dry-run` и `--help`.

| Команда | Что делает |
|---|---|
| `add_section_page "Название" slug` | создать страницу раздела под главной (заглушка, noindex) |
| `fill_section_page` | наполнить страницу раздела из `home/data/sections/<slug>.yaml` |
| `export_seo` / `apply_seo` | выгрузить SEO-поля в `seo/pages.yaml` / записать их обратно в страницы |
| `import_posts` | статьи блога из `blog/data/posts/*.md` |
| `generate_covers` / `import_covers` | обложки статей: сгенерировать (на ноутбуке) / прикрепить |
| `import_music` | треки из `audio/data/music.yaml` на страницу «Музыка» |
| `import_glossary` | термины из `home/data/glossary.yaml` в «Базу знаний» |
| `import_emotion_points` | шпаргалка «Эмоции и точки» из `home/data/emotion_points.yaml` |
| `import_maya` | каналы Майя из `channels/data/kanaly_maya.md` |
| `page_tree` | дерево страниц сайта в консоли |
| `update_index` | пересобрать поисковый индекс (после смены настроек поиска) |

## Отправка изменений на сервер

На ноутбуке:

```bash
git status                 # проверить, что новые файлы добавлены
git add …
git commit -m "что сделано"
git push
```

На сервере (проект `~/vin_sfera/vin_sfera`, venv `~/vin_sfera/sfe_envir`):

```bash
git pull
python3 manage.py migrate                    # если были новые миграции
python3 manage.py collectstatic --noinput    # если менялась статика
sudo systemctl restart vin_sfera
```

- `makemigrations` — только на ноутбуке, никогда на сервере.
- Ошибки сайта: `sudo journalctl -u vin_sfera -n 100`.
- Бэкап базы на сервере: `./scripts/backup_db.sh` (→ `~/db_backups/`, хранится 14 дней).

## Где что лежит

| Папка | Что внутри |
|---|---|
| `home/` | главная, разделы, книги, Архангелы, База знаний, «Эмоции и точки» |
| `blog/`, `audio/`, `videos/` | статьи, аудиоуроки и музыка, видео |
| `channels/`, `feed/`, `account/` | каналы, лента новостей, личный кабинет |
| `base/` | SEO, главное меню (`site_menu.py`), общие команды |
| `search/` | страница поиска (журнал запросов — в админке, «Продвигаемые результаты поиска») |
| `spblock/` | блоки страниц: герой, текст + картинка, текст, кнопка |
| `seo/pages.yaml` | SEO-тексты всех страниц — главный источник |
| `vin_sfera/settings/` | настройки: `base.py`, `dev.py` (ноутбук и сервер), `production.py` |
| `vin_sfera/templates/` | общие шаблоны: `base.html`, меню, SEO-теги, страницы ошибок |
| `scripts/` | `pull_from_prod.sh`, `backup_db.sh` |
