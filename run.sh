#!/usr/bin/env bash
# Запуск в один крок (Linux/macOS): створює .venv, встановлює залежності,
# формує звіт і відкриває PDF. Аргументи передаються в main.py, напр.: ./run.sh --months 3
set -euo pipefail
cd "$(dirname "$0")"

PY=$(command -v python3 || command -v python || true)
if [ -z "$PY" ]; then
    echo "Python 3.10+ не знайдено. Встановіть його з https://www.python.org/downloads/" >&2
    exit 1
fi

if [ ! -d .venv ]; then
    echo "Створення віртуального середовища..."
    "$PY" -m venv .venv
fi

if [ -x .venv/bin/python ]; then VPY=.venv/bin/python; else VPY=.venv/Scripts/python; fi

echo "Встановлення залежностей..."
"$VPY" -m pip install -q --disable-pip-version-check -r requirements.txt

"$VPY" main.py "$@"

PDF=output/report.pdf
if [ -f "$PDF" ]; then
    echo "Звіт: $(pwd)/$PDF"
    if command -v xdg-open >/dev/null; then xdg-open "$PDF" >/dev/null 2>&1 &
    elif command -v open >/dev/null; then open "$PDF"
    fi
fi
