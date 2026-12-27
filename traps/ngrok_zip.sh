#!/usr/bin/env bash
# =============================================================================
# traps/ngrok_zip.sh — build ulang zip umpan supaya beacon-nya = URL ngrok
#
#   ./traps/ngrok_zip.sh [nama_zip]
#
# Prasyarat: ngrok sudah jalan dan Django tersaji lewat ngrok
#            (paling mudah: ./scripts/ngrok_dev.sh  -> ngrok + runserver)
#
# Yang dilakukan:
#   1. ambil URL publik https://xxx.ngrok-free.dev dari API lokal 127.0.0.1:4040
#   2. python3 traps/build_linux_auto.py --host <URL>  (BEACON = URL penuh https)
#   3. salin zip ke /var/www/html/backup/ (kalau bisa ditulis)
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
NAME="${1:-laravel_api_backup_20251226}"
API="http://127.0.0.1:4040/api/tunnels"

PY="$ROOT/.venv/bin/python"
[[ -x "$PY" ]] || PY="$(command -v python3)"

URL="$("$PY" - "$API" <<'PY' || true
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

if [[ -z "$URL" ]]; then
  cat >&2 <<'EOF'
✗ URL ngrok tidak ditemukan (API 127.0.0.1:4040 tidak menjawab).
  Jalankan dulu:  ./scripts/ngrok_dev.sh
  lalu ulangi:    ./traps/ngrok_zip.sh
EOF
  exit 1
fi

echo "→ URL ngrok : $URL"
echo "→ build zip : $NAME (key acak per mesin)"
python3 traps/build_linux_auto.py --host "$URL" --port 8080 --name "$NAME" --key ''

if [[ -w /var/www/html/backup ]] || mkdir -p /var/www/html/backup 2>/dev/null; then
  cp -f "traps/dist/$NAME.zip" "/var/www/html/backup/$NAME.zip" 2>/dev/null && \
    echo "→ disalin ke /var/www/html/backup/$NAME.zip"
fi

echo
echo "Selesai. Zip ini sekarang 'menelepon' balik ke: $URL"
echo "Cek:  unzip -p traps/dist/$NAME.zip '*/restore.py' | grep '^BEACON'"
