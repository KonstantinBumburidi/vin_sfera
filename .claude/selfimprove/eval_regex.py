#!/usr/bin/env python3
"""Детерминированная проверка ответов скилла по кейсам (часть верификатора).

Запуск на ноутбуке, из корня репозитория:
    python3 .claude/selfimprove/eval_regex.py .claude/evals/cases.yaml .claude/selfimprove/runs/<прогон>/current

В папке прогона лежат ответы <id>.md. Результат — JSON в stdout.
Для каждого кейса проверяются регулярные выражения must_contain (все должны найтись)
и must_not_contain (ни одно не должно найтись). Регистр не важен.
Смысловую часть (поле expected) оценивает субагент skill-verifier.
"""
import json
import re
import sys
from pathlib import Path

import yaml

FLAGS = re.IGNORECASE | re.MULTILINE


def check_case(case: dict, text: str) -> dict:
    missing = [p for p in case.get("must_contain") or [] if not re.search(p, text, FLAGS)]
    forbidden = [p for p in case.get("must_not_contain") or [] if re.search(p, text, FLAGS)]
    return {
        "id": case["id"],
        "answer_found": True,
        "regex_pass": not missing and not forbidden,
        "missing": missing,
        "forbidden_found": forbidden,
    }


def main() -> None:
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    cases_file, run_dir = Path(sys.argv[1]), Path(sys.argv[2])
    cases = yaml.safe_load(cases_file.read_text(encoding="utf-8")).get("cases") or []

    results = []
    for case in cases:
        answer = run_dir / f"{case['id']}.md"
        if not answer.exists():
            results.append({"id": case["id"], "answer_found": False, "regex_pass": False,
                            "missing": [], "forbidden_found": []})
            continue
        results.append(check_case(case, answer.read_text(encoding="utf-8")))

    report = {
        "cases_file": str(cases_file),
        "run_dir": str(run_dir),
        "total": len(results),
        "regex_passed": sum(r["regex_pass"] for r in results),
        "results": results,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
