#!/bin/bash
set -euo pipefail

echo "==> Building Tailwind CSS..."
npm install
npm run build:css

echo "==> Installing Python dependencies into temporary build venv..."
if command -v uv >/dev/null 2>&1; then
    uv venv .build_venv
    uv pip install --python .build_venv/bin/python -r requirements.txt
else
    python3 -m venv .build_venv
    .build_venv/bin/pip install -r requirements.txt
fi

echo "==> Checking database migrations for VERCEL_ENV=${VERCEL_ENV:-local}..."
if [ "${VERCEL_ENV:-}" = "production" ]; then
    if [ -z "${DATABASE_URL:-}" ]; then
        echo "ERROR: DATABASE_URL is not set for production deployment." >&2
        exit 1
    fi
    echo "==> Running Django database migrations (production)..."
    .build_venv/bin/python manage.py migrate --noinput
    .build_venv/bin/python manage.py migrate --check
    if [ -n "${ADMIN_PASSWORD:-}" ]; then
        echo "==> Bootstrapping initial admin if not present..."
        .build_venv/bin/python manage.py bootstrap_admin
    else
        echo "==> ADMIN_PASSWORD not set: skipping bootstrap_admin."
    fi
elif [ "${VERCEL_ENV:-}" = "preview" ]; then
    if [ -n "${PREVIEW_DATABASE_URL:-}" ]; then
        echo "==> Running Django database migrations (preview database)..."
        .build_venv/bin/python manage.py migrate --noinput
        .build_venv/bin/python manage.py migrate --check
    else
        echo "==> Preview deployment without PREVIEW_DATABASE_URL: skipping migrations to protect production DB."
    fi
else
    echo "==> Non-production/local build: skipping automatic production migrations."
fi

echo "==> Collecting static files..."
.build_venv/bin/python manage.py collectstatic --noinput

rm -rf .build_venv
echo "==> Build complete."
