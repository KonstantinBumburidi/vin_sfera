---
name: vin-sfera-wagtail
description: Conventions and deploy workflow for the vin_sfera Wagtail/Django site (al-sfera.kz, PostgreSQL). Use for any code, migration, debugging or deploy task in vin_sfera.
---

# vin_sfera — рабочие правила

Репозиторий: `KonstantinBumburidi/vin_sfera` (GitHub), сайт https://al-sfera.kz.
Главный источник фактов о проекте — `CLAUDE.md` в корне репозитория (стек, приложения, SEO, скрипты).
Этот скилл добавляет к нему порядок работы. Если что-то здесь расходится с `CLAUDE.md`, прав `CLAUDE.md`.

Кратко о стеке (на декабрь 2026): Django 6.0, Wagtail 7.4 LTS, PostgreSQL (с MySQL переехали в октябре 2026),
разработка на ноутбуке (Ubuntu, PyCharm), прод — Ubuntu 24.04, systemd-сервис `vin_sfera`, nginx.

## Общение
- Отвечать по-русски, в командах писать `python3`.
- Каждый раз явно говорить, где выполнять команду: **на ноутбуке** или **на сервере**.
- Давать готовые команды и конкретные значения, а не «настройте по вкусу».

## Отладка — итеративно
1. Одна-две диагностические команды, посмотреть вывод.
2. Конкретное исправление.
3. Команда проверки.
Не предлагать сразу десяток вариантов.

Куда смотреть в первую очередь:
- ошибка 500 → `sudo journalctl -u vin_sfera -n 100 --no-pager`; часто причина — забытый в git новый файл (templatetags и т. п.);
- миграции → `python3 manage.py showmigrations <app>`;
- сервис не стартует → `systemctl status vin_sfera`, `ss -ltnp` (не занят ли порт/сокет другим процессом);
- `git pull` на сервере не проходит → `git status`: не правили ли что-то на сервере руками.

## Миграции
- `makemigrations` — **только на ноутбуке**, файлы миграций коммитятся в git.
- `migrate` — на сервере после `git pull`.
- **Никогда** не запускать `makemigrations` на сервере и не править там миграции.
- Конфликт номеров миграций из двух веток → на ноутбуке `python3 manage.py makemigrations --merge`, проверить, закоммитить.
- После любой правки моделей напомнить: `makemigrations` на ноутбуке + коммит миграций.

## Деплой
На ноутбуке:
```bash
python3 manage.py makemigrations     # если менялись модели
python3 manage.py migrate
git status                            # проверить, что все новые файлы добавлены
git add -A && git commit -m "..."
git push
```
На сервере (активацию venv легко забыть — всегда напоминать):
```bash
cd ~/vin_sfera/vin_sfera
source ../sfe_envir/bin/activate
git pull
pip install -r requirements.txt               # если менялся requirements.txt
python3 manage.py migrate                     # если были новые миграции
python3 manage.py collectstatic --noinput     # если менялась статика
sudo systemctl restart vin_sfera
sudo systemctl status vin_sfera --no-pager
```
Перед рискованными изменениями базы на сервере сначала сделать бэкап: `./scripts/backup_db.sh`.

## Код на Wagtail
- Новые модели страниц — с `SeoPageMixin` из `base/seo.py` (wagtail-metadata и `MetadataPageMixin` больше не используются); `content_panels` / `promote_panels` объявлять явно.
- У каждой модели страницы явно задавать `parent_page_types` и `subpage_types`.
- Гибкий контент — `StreamField`; блоки в `spblock/blocks.py`, новые блоки поддерживают `HideableMixin` («Скрыть на сайте»); в шаблонах, где важен порядок, перебирать `page.visible_body`.
- Картинки в шаблонах — только через `{% image %}` с явным размером (`fill-800x450`, `width-1200`), без отдачи оригиналов.
- Запросы в `get_context`: `.live().public().specific()`, сортировка задаётся явно, против N+1 — `select_related` / `prefetch_related`.
- Повторяющиеся данные (контакты и т. п.) — в настройки сайта (`BaseSiteSetting`) или сниппеты, не хардкодить в шаблонах.
- Меню шапки задано в коде (`base/site_menu.py`): при смене slug страницы обновить и его; после добавления пункта проверить ширины 768 и 1024 px.
- SEO-тексты — через `seo/pages.yaml` и `export_seo` / `apply_seo` (см. `CLAUDE.md`), не вручную в админке.

## Чек-лист перед ответом
- Команда для ноутбука или сервера — сказано явно?
- На сервере не забыта активация venv?
- Нужны ли после изменения миграции, collectstatic, перезапуск `vin_sfera`?
- Новые файлы попадут в git?

## Уроки и самообучение
- Если владелец поправил меня, переспросил или сделал шаг руками — в конце ответа предложить `/lesson`.
- Уроки копятся в `LEARNINGS.md` рядом с этим файлом. Этот SKILL.md меняется только через `/improve-skill`
  и с одобрения владельца (схема — `docs/self-improving-skills.md`), потому что непроверенная правка повторяется в каждой сессии.
- Держать этот файл не длиннее ~300 строк.
