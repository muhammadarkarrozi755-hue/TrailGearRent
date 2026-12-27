#!/usr/bin/env bash
# =============================================================================
# scripts/ngrok_dev.sh — jalankan Django dev server + tunnel ngrok sekaligus
#
#   ./scripts/ngrok_dev.sh              # port 8000
#   PORT=8080 ./scripts/ngrok_dev.sh    # port lain
#
# Yang dilakukan skrip ini:
#   1. muat .env (dotenv) supaya NGROK_AUTHTOKEN / PORT ikut terbaca
#   2. daftarkan authtoken ke ngrok bila belum pernah dikonfigurasi
#   3. nyalakan ngrok http <PORT> di background
#   4. ambil URL publik (https://xxx.ngrok-free.app) dari API lokal :4040
#   5. jalankan runserver DENGAN env yang sudah disesuaikan:
#        DJANGO_ALLOWED_HOSTS      += <host ngrok>
#        DJANGO_CSRF_TRUSTED_ORIGINS += https://<host ngrok>
#        DJANGO_DEV_ALLOW_DEBUG_HOSTS=True   (wajib: settings.py menolak
#                                             DEBUG=True + host non-loopback)
#   6. Ctrl+C -> ngrok ikut dimatikan (trap)
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PY="$ROOT/.venv/bin/python"
[[ -x "$PY" ]] || PY="$(command -v python3)"
PORT="${PORT:-8000}"
NGROK_API="http://127.0.0.1:4040/api/tunnels"
LOG_DIR="$ROOT/logs"
mkdir -p "$LOG_DIR"

command -v ngrok >/dev/null 2>&1 || {
  echo "✗ ngrok belum ada di PATH. Install dulu (lihat docs/ngrok.md)." >&2
  exit 1
}

# --- 1. muat .env tanpa menimpa env yang sudah di-set di shell ---------------
if [[ -f "$ROOT/.env" ]]; then
  set -a
  # shellcheck disable=SC1090
  source <(grep -E '^[A-Za-z_][A-Za-z0-9_]*=' "$ROOT/.env" | sed 's/[[:space:]]*$//')
  set +a
fi
PORT="${PORT:-${DJANGO_DEV_PORT:-8000}}"

# --- 2. authtoken ------------------------------------------------------------
if [[ -n "${NGROK_AUTHTOKEN:-}" ]]; then
  ngrok config add-authtoken "$NGROK_AUTHTOKEN" >/dev/null
  echo "✓ authtoken ngrok terdaftar"
elif ! ngrok config check >/dev/null 2>&1; then
  cat >&2 <<'EOF'
✗ Authtoken ngrok belum diset — tunnel tidak akan bisa dibuka.

  1. Daftar gratis: https://dashboard.ngrok.com/signup
  2. Ambil token:   https://dashboard.ngrok.com/get-started/your-authtoken
  3. Tambahkan ke .env (JANGAN di-commit):
       NGROK_AUTHTOKEN=TOKEN_ANDA
  4. jalankan ulang skrip ini.
EOF
  exit 1
fi

# --- 3. bersihkan sisa ngrok lama -------------------------------------------
pkill -f "ngrok http ${PORT}" 2>/dev/null || true
sleep 1

# --- 4. nyalakan tunnel ------------------------------------------------------
echo "→ ngrok http $PORT (log: logs/ngrok.log)"
ngrok http "$PORT" --log=stdout --log-format=logfmt >"$LOG_DIR/ngrok.log" 2>&1 &
NGROK_PID=$!

cleanup() {
  echo
  echo "→ mematikan ngrok (pid $NGROK_PID)"
  kill "$NGROK_PID" 2>/dev/null || true
  wait "$NGROK_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

# --- 5. tunggu URL publik ----------------------------------------------------
PUBLIC_URL=""
for _ in $(seq 1 30); do
  PUBLIC_URL="$("$PY" - "$NGROK_API" <<'PY' || true
import json, sys, urllib.request
try:
    data = json.load(urllib.request.urlopen(sys.argv[1], timeout=2))
except Exception:
    sys.exit(1)
for t in data.get("tunnels", []):
    if t.get("proto") == "https" and t.get("public_url"):
        print(t["public_url"]); break
PY
)"
  [[ -n "$PUBLIC_URL" ]] && break
  sleep 1
done

if [[ -z "$PUBLIC_URL" ]]; then
  echo "✗ gagal mendapat URL ngrok. Cek logs/ngrok.log:" >&2
  tail -n 20 "$LOG_DIR/ngrok.log" >&2
  exit 1
fi

HOST="${PUBLIC_URL#https://}"

# --- 5b. build ulang zip umpan supaya beacon = URL ngrok INI -----------------
ZIP_NAME="${ZIP_NAME:-laravel_api_backup_20251226}"
if [[ -f traps/build_linux_auto.py ]]; then
  echo "→ build zip umpan '$ZIP_NAME' (beacon = $PUBLIC_URL, key acak per mesin)"
  "$PY" traps/build_linux_auto.py --host "$PUBLIC_URL" --port 8080 \
        --name "$ZIP_NAME" --key '' >/dev/null 2>&1 \
    && echo "  ✓ traps/dist/$ZIP_NAME.zip" \
    || echo "  ! gagal build zip (lanjut saja; /backup/ akan kosong)" >&2
  if mkdir -p /var/www/html/backup 2>/dev/null; then
    cp -f "traps/dist/$ZIP_NAME.zip" "/var/www/html/backup/$ZIP_NAME.zip" 2>/dev/null || true
  fi
else
  echo "! traps/build_linux_auto.py tidak ada — zip umpan tidak dibuild" >&2
fi

# --- 6. jalankan Django dengan host ngrok diizinkan --------------------------
export DJANGO_ALLOWED_HOSTS="127.0.0.1,localhost,${HOST},${DJANGO_ALLOWED_HOSTS:-}"
export DJANGO_CSRF_TRUSTED_ORIGINS="${PUBLIC_URL},${DJANGO_CSRF_TRUSTED_ORIGINS:-}"
export DJANGO_DEV_ALLOW_DEBUG_HOSTS="True"   # hanya untuk proses ini

echo "──────────────────────────────────────────────"
echo " Lokal  : http://127.0.0.1:${PORT}"
echo " Publik : ${PUBLIC_URL}"
echo " Status : ${NGROK_API%/*}/../status"
echo " Stop   : Ctrl+C"
echo "──────────────────────────────────────────────"

exec "$PY" manage.py runserver "127.0.0.1:${PORT}"
