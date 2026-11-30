#!/bin/bash
set -e

npm install
npm run build:css

if command -v uv >/dev/null 2>&1; then
    uv venv .build_venv
    uv pip install --python .build_venv/bin/python -r requirements.txt
else
    python3 -m venv .build_venv
    .build_venv/bin/pip install -r requirements.txt
fi

.build_venv/bin/python manage.py collectstatic --noinput
rm -rf .build_venv
