#!/usr/bin/env bash
# Falla (código 2) si hay claves en el código, o si ruff o pytest fallan.
cd "$(dirname "$0")/../.." || exit 2

patron='sk-ant-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|[0-9]{8,10}:[A-Za-z0-9_-]{35}'
hallados=$(grep -rIlE "$patron" . \
  --exclude-dir=.venv --exclude-dir=.git --exclude-dir=data --exclude-dir=logs --exclude-dir=node_modules --exclude=.env)
if [ -n "$hallados" ]; then
  echo "Posibles claves en: $hallados" >&2
  exit 2
fi

python=.venv/Scripts/python
[ -x "$python" ] || python=.venv/bin/python
[ -x "$python" ] || python=python
"$python" -m ruff check . >&2 || exit 2
"$python" -m pytest -q >&2 || exit 2
