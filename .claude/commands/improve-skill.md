---
description: Цикл самообучения скилла (уровень 2) — прогон кейсов, верификатор, коуч, кандидат, сравнение. Ничего не применяет без одобрения владельца.
argument-hint: "[имя скилла, по умолчанию vin-sfera-wagtail]"
---

Скилл: `$ARGUMENTS` (если пусто — `vin-sfera-wagtail`). Файл: `.claude/skills/<скилл>/SKILL.md`.
Создай папку прогона `.claude/selfimprove/runs/<ГГГГ-ММ-ДД-ЧЧММ>/` — дальше `<прогон>`.

1. **Текущая версия.** Для каждого кейса из `.claude/evals/cases.yaml` и `.claude/evals/holdout.yaml`
   вызови субагента `skill-runner`: передай путь к SKILL.md и ТОЛЬКО поле `task` (без expected).
   Ответ сохрани в `<прогон>/current/<id>.md`. Кейсы независимы — запускай параллельно.
2. Запусти на ноутбуке:
   ```bash
   python3 .claude/selfimprove/eval_regex.py .claude/evals/cases.yaml <прогон>/current > <прогон>/current/regex.json
   python3 .claude/selfimprove/eval_regex.py .claude/evals/holdout.yaml <прогон>/current > <прогон>/current/regex_holdout.json
   ```
3. Вызови `skill-verifier` для `<прогон>/current`. Отчёт сохрани в `<прогон>/current/report.md`.
4. Если все рабочие и holdout-кейсы PASS — сообщи и остановись.
5. Вызови `skill-coach`: путь к SKILL.md, отчёт верификатора **только по рабочим кейсам**
   (раздел holdout не передавай) и путь к `.claude/skills/<скилл>/LEARNINGS.md`.
   - раздел `candidate` сохрани в `.claude/selfimprove/candidates/<скилл>-<ГГГГ-ММ-ДД-ЧЧММ>.md`;
   - раздел `change_note` — в `<прогон>/change_note.md`.
   Если коуч кандидата не предложил — покажи его объяснение и остановись.
6. Повтори шаги 1–3 для файла кандидата → `<прогон>/candidate/`.
7. Покажи мне:
   - рабочие кейсы PASS: было → стало; holdout PASS: было → стало;
   - какие кейсы исправились и какие сломались (регрессии);
   - change_note;
   - `git diff --no-index .claude/skills/<скилл>/SKILL.md <файл кандидата>`.
   Рекомендация: принимать, только если рабочих PASS стало больше, holdout не упал и регрессий нет.
8. **Ничего не применяй.** Жди ответа «одобряю» или «отклоняю».
   - «одобряю»: скопируй кандидата поверх SKILL.md, покажи `git diff`, предложи коммит
     `skill(<скилл>): <кратко из change_note>`. Учтённые уроки в LEARNINGS.md перенеси в раздел «Учтено» с датой.
   - «отклоняю»: SKILL.md не трогай, кандидат остаётся в `candidates/` для истории.

Папку `.claude/evals/` не меняй ни при каких условиях.
