#!/usr/bin/env bash
set -euo pipefail
python -m pip install -r requirements.txt
python download_model.py
python manage.py collectstatic --noinput
# Migrations usam o papel de DDL quando existir; runtime usa DATABASE_URL (papel _app).
DATABASE_URL="${DATABASE_MIGRATE_URL:-$DATABASE_URL}" python manage.py migrate --noinput
python manage.py bootstrap_admin
