#!/usr/bin/env bash
# Backup database TrailGearRent (pg_dump -Fp) + .env, simpan ke backups/.
# Pemakaian: scripts/backup.sh   (cron: 10 2 * * * /path/scripts/backup.sh)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
[ -f "$ROOT/.env" ] && set -a && . "$ROOT/.env" && set +a

STAMP="$(date +%Y%m%d)"
OUT="$ROOT/backups/db_${STAMP}"
mkdir -p "$OUT"

pg_dump -h "${DB_HOST:-127.0.0.1}" -p "${DB_PORT:-5432}" -U "${DB_USER:-tg_user}" \
        -Fp -O -x "${DB_NAME:-TrailGear_auth}" > "$OUT/dump.sql"
cp "$ROOT/.env" "$OUT/.env.bak"
sha256sum "$OUT/dump.sql" > "$OUT/dump.sql.sha256"

echo "backup selesai: $OUT ($(wc -c < "$OUT/dump.sql") bytes)"
