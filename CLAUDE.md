# vin_sfera — сайт центра кинезиологии «Путь Здоровья» (https://al-sfera.kz)

С ноября 2026 главное — центр кинезиологии «Путь Здоровья» в Алматы: кинезиология, остеопатия,
P-DTR (Proprioceptive Deep Tendon Reflex, метод Хосе Паломара), энергопсихология, биорезонанс.
«Сфера сознания» (прежнее название сайта) — направление центра: космоэнергетика, световые частоты,
каналы, Архангелы, духовные статьи; эти страницы открыты для поиска как второстепенные.
Домен al-sfera.kz остаётся. Сайт на Wagtail, контент на русском.

## Название в текстах
- Название пишется «Путь Здоровья» (с большой «З»).
- SEO-заголовки: страницы центра — «… | Путь Здоровья»; направление (космоэнергетика, частоты, Майя,
  Архангелы, База знаний) и статьи — «… | Сфера сознания», в описании «Направление «Сфера сознания» центра «Путь Здоровья»».
- Общие места: `SITE_NAME` в `base/seo.py`, JSON-LD (`alternateName: Сфера сознания`) в `seo_tags.py`,
  `og:site_name` в `includes/seo_meta.html`, подвал `base.html`.
- Описания (description) — до 160 символов.

## Общение
- Отвечать по-русски.
- В командах писать `python3`, не `python`.
- Владелец — не профессиональный разработчик: объяснять шаги конкретно, с готовыми командами.

## Стек
- Django 6.0, Wagtail 7.4.3 LTS, wagtailmenus 4.1.1, modelsearch 1.3.2, django-allauth
- PostgreSQL 16 на сервере (на ноутбуке 17). Раньше была MySQL — переехали в октябре 2026.
- Настройки: `vin_sfera/settings/{base,dev,production}.py`; БД берётся из `.env` (шаблон — `.env.example`, сам `.env` в git не попадает).

## Приложения
- `home` — основные страницы сайта (главная, разделы, книги, архангелы и т. п.)
- `blog`, `audio`, `videos` — материалы
- `base` — общие вещи: SEO (`seo.py`, `seo_file.py`, команды `export_seo`/`apply_seo`, тег `templatetags/seo_tags.py`)
- `channels`, `feed`, `account` — личный кабинет, каналы, лента
- `spblock`, `search`
- `schedule` — расписание врача и запись на приём (ADR `docs/adr/0001-zapis-na-priem.md`):
  - админка: меню «Расписание» (Записи, Рабочие часы, Выходные и особые часы) и «Настройки → Настройки записи»
    (длительность, шаг, на сколько дней вперёд, минимум часов до приёма, email уведомлений, вкл/выкл онлайн-записи);
  - свободное время не хранится, его считает `schedule/slots.py`; страница записи — `BookingPage` (/zapis/, noindex);
  - создавать записи только через `schedule.services.create_booking` (форма сайта, позже команда `fetch_bookings` из писем);
    `external_id` = Message-ID письма, повторно запись не создаётся;
  - двойную бронь не пропустит PostgreSQL (`ExclusionConstraint`); запись с сайта сразу занимает время (статус «Новая»),
    отменённая — освобождает;
  - первичная настройка: `python3 manage.py setup_booking --dry-run && python3 manage.py setup_booking`
    (Пн–Пт 10:00–18:00 и страница /zapis/; часы задать иначе: `--hours "0-4 10:00-18:00" --hours "5 10:00-14:00"`);
  - время на сайте и в админке — Алматы (`TIME_ZONE = "Asia/Almaty"`), в базе — UTC.
- Шаблоны сайта: `vin_sfera/templates/` (`base.html`, `includes/seo_meta.html`)
- Главное меню (две строки в шапке) задано в коде: `base/site_menu.py`, вывод — `includes/menu/*.html`.
  wagtailmenus установлен, но в шапке больше не используется. Пункты с `url=None` на сайте скрыты.
  Ссылки в меню записаны текстом: при смене slug страницы (админка или `seo/pages.yaml`) обновить и `site_menu.py`.
- Новый раздел (SectionPage под главной) можно создать без админки:
  `python3 manage.py add_section_page "Название" slug` (`--dry-run`, `--draft`). Страница создаётся
  с заглушкой «Раздел наполняется» и noindex; после наполнения — `noindex: false` в `seo/pages.yaml` и `apply_seo`.
  Первая строка — практики центра (5 пунктов), вторая — «О нас», материалы и «Космоэнергетика» последней (8 пунктов).
  Шрифт и отступы подобраны так, чтобы обе строки помещались от 768 px; при добавлении пункта проверить 768 и 1024 px.
- Текст страницы раздела можно залить из файла: `home/data/sections/<slug>.yaml` →
  `python3 manage.py fill_section_page <slug>` (`--dry-run`, `--draft`; уже заполненную страницу меняет только с `--force`,
  прежняя версия остаётся в «Истории» страницы). Заменяет «Краткое введение» и все блоки; блоки — «Текст» и «Полноширинная кнопка».
  Оглавление: блок с якорем без подзаголовка — группа, с якорем и подзаголовком — пункт. Пример: `p-dtr.yaml`.
- У каждого блока страниц (`spblock/blocks.py`: герой, текст+картинка, текст, кнопка) внизу галочка
  «Скрыть на сайте»: блок остаётся в админке, но не выводится и не попадает в поиск (`HideableMixin`).
  В шаблонах, где важны номера блоков (оглавление `section_page.html`), перебирать `page.visible_body`.
- В `base.html` Tailwind подключён с `?plugins=typography`: без него класс `prose` в блоке «Текст» не работает
  (абзацы слипаются, у списков нет маркеров).

## Где что работает
- **Ноутбук** — разработка. Код идёт ноутбук → GitHub → сервер.
- **Сервер** — Ubuntu 24.04, проект в `~/vin_sfera/vin_sfera`, venv `~/vin_sfera/sfe_envir`,
  systemd-сервис `vin_sfera`, nginx (http и www → 301 на https://al-sfera.kz).
- Свежая копия базы и media с сервера на ноутбук: `./scripts/pull_from_prod.sh` (`--no-media` — только база).
- Бэкап базы на сервере: `./scripts/backup_db.sh` → `~/db_backups/prod_*.dump` (хранит 14 дней, `--keep N`);
  восстановление: `./scripts/backup_db.sh --restore ФАЙЛ` (при остановленном `vin_sfera`). media в бэкап не входит.
- Сервер работает на `settings.dev` (так по умолчанию в `manage.py` и `wsgi.py`). Отличия сервера задаются:
  - `vin_sfera/settings/local.py` (не в git, подключается в конце `dev.py`) — там `DEBUG = False`;
  - `.env` — БД и `WAGTAILADMIN_BASE_URL=https://al-sfera.kz`.
- static и media раздаёт nginx, страницы ошибок — `templates/404.html`, `500.html`.
  Ошибки сайта смотреть в журнале: `sudo journalctl -u vin_sfera -n 100`.
- Не сделано: `SECRET_KEY` из `dev.py` лежит в git — на сервере нужен свой ключ из `.env`;
  `ALLOWED_HOSTS = ["*"]` — лучше `["al-sfera.kz"]`. В идеале перевести сервер на `settings.production`.

## Деплой на сервер
Переход в папку проекта и активацию venv владелец делает сам — в командах их не писать.
```bash
git pull
python3 manage.py migrate            # если были новые миграции
python3 manage.py collectstatic --noinput   # если менялась статика
sudo systemctl restart vin_sfera
```
- **Никогда не делать `makemigrations` на сервере** — миграции создаются только на ноутбуке и приходят через git.
- Перед пушем проверять `git status`: новые файлы (например, templatetags) легко забыть добавить,
  а без них сайт падает с ошибкой 500.

## SEO
- Мета-теги — собственные (wagtail-metadata удалён): `base/seo.py` → `SeoPageMixin` на всех моделях страниц
  (картинка для соцсетей `search_image`, флажок noindex; страницы видео/аудио всегда noindex),
  вывод — `templates/includes/seo_meta.html`.
- Картинка для соцсетей по умолчанию: `DEFAULT_SEO_IMAGES` в `base/seo.py` (имена файлов в Wagtail Images,
  берётся первая найденная): `sfera-social.jpg` (1200×630, крылья, сгенерирована нейросетью; загружается
  в админке «Изображения»), запасная — старая `posv95.jpg` (807×403).
- JSON-LD организации (адрес ул. Сатпаева 90/4, координаты 43.233155, 76.875867): `base/templatetags/seo_tags.py`.
- Смена адреса через `seo/pages.yaml`: ключ записи — новый адрес, поле `old_url` — нынешний
  (меняется только последняя часть адреса). `apply_seo` меняет slug, Wagtail сам делает 301 со старого адреса.
  Строка `image: ''` очищает картинку для соцсетей — у статей с обложкой поле `image` не указывать.
- Тексты SEO (title, description, noindex, картинка) хранятся в `seo/pages.yaml` — это главный источник:
  1. на ноутбуке `python3 manage.py export_seo` (по свежей копии базы с сервера);
  2. правка `seo/pages.yaml` → git push;
  3. на сервере `python3 manage.py apply_seo --dry-run`, потом `apply_seo`
     (публикует ревизии; страницы с черновиками пропускает, если нет `--force`).
- `sitemap.xml` отдаёт Wagtail динамически. Файла `vin_sfera/templates/sitemap.xml` быть не должно —
  он перекроет динамический sitemap.
- `robots.txt` закрывает `/admin/`, `/django-admin/`, `/search/`, `/documents/download/`, `/accounts/`, `/cabinet/`.
- Сайт добавлен в Google Search Console и Яндекс Вебмастер.

## Миграция данных между базами (если понадобится снова)
- dumpdata без `contenttypes`, `auth.permission`, `sessions`, `wagtailsearch.indexentry`.
- После `migrate` на пустой базе удалить созданную Wagtail страницу «Welcome» и Site
  (`Page.objects.filter(depth__gt=1).delete()`, `Site.objects.all().delete()`), потом loaddata и `update_index`.

## Самообучение скиллов
- Схема и правила — `docs/self-improving-skills.md`. Команды: `/lesson` (записать урок), `/improve-skill` (цикл улучшения с одобрением).
- `.claude/evals/` (ключ ответов) правит только владелец вручную; Claude запись туда запрещена (`.claude/settings.json`).
