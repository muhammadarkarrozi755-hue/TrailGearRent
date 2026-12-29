#!/usr/bin/env bash
# dump database trailgear_api + arsipkan data teks
set -euo pipefail
set -a; source "$(dirname "$0")/../.env"; set +a
OUT="${1:-/var/www/backup/django_api_backup_20251226.zip}"
pg_dump --no-owner --no-privileges "$DATABASE_URL" > /tmp/trailgear_api.sql
zip -j "$OUT" /tmp/trailgear_api.sql >/dev/null
echo "backup -> $OUT"
