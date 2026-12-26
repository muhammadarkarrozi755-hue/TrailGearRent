#!/usr/bin/env bash
# =============================================================================
# scripts/serve_lan.sh — jalankan Django dev server agar bisa diakses
#                        laptop lain di jaringan lokal yang sama (LAN/WiFi)
#
#   ./scripts/serve_lan.sh                 # port 8000, IP LAN terdeteksi otomatis
#   PORT=8080 ./scripts/serve_lan.sh       # port lain
#   LAN_IP=192.168.1.50 ./scripts/serve_lan.sh   # paksa IP tertentu
#
# Yang dilakukan:
#   • deteksi IP LAN (interface yang dipakai ke internet)
#   • bind ke 0.0.0.0 agar tidak hanya loopback
#   • set DJANGO_ALLOWED_HOSTS  += <IP LAN>  (+ host tambahan via EXTRA_HOSTS)
#   • set DJANGO_CSRF_TRUSTED_ORIGINS += http://<IP LAN>:<PORT>
#     (+ https://host ngrok via EXTRA_ORIGINS)
#   • DJANGO_DEV_ALLOW_DEBUG_HOSTS=True — wajib: settings.py menolak
#     DEBUG=True bila ALLOWED_HOSTS berisi host non-loopback
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PY="$ROOT/.venv/bin/python"
[[ -x "$PY" ]] || PY="$(command -v python3)"

# --- muat .env (tanpa menimpa variabel yang sudah ada di shell) --------------
if [[ -f "$ROOT/.env" ]]; then
  set -a
  # shellcheck disable=SC1090
  source <(grep -E '^[A-Za-z_][A-Za-z0-9_]*=' "$ROOT/.env")
  set +a
fi

PORT="${PORT:-${DJANGO_DEV_PORT:-8000}}"

# --- deteksi IP LAN ----------------------------------------------------------
detect_ip() {
  ip -4 route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1); exit}}'
}
LAN_IP="${LAN_IP:-$(detect_ip)}"
if [[ -z "$LAN_IP" ]]; then
  echo "✗ tidak bisa mendeteksi IP LAN. Set manual: LAN_IP=192.168.x.y ./scripts/serve_lan.sh" >&2
  exit 1
fi

# --- susun env ---------------------------------------------------------------
ALLOWED="127.0.0.1,localhost,${LAN_IP}"
ORIGINS="http://${LAN_IP}:${PORT}"
[[ -n "${EXTRA_HOSTS:-}" ]]   && ALLOWED="${ALLOWED},${EXTRA_HOSTS}"
[[ -n "${EXTRA_ORIGINS:-}" ]] && ORIGINS="${ORIGINS},${EXTRA_ORIGINS}"

export DJANGO_ALLOWED_HOSTS="${ALLOWED},${DJANGO_ALLOWED_HOSTS:-}"
export DJANGO_CSRF_TRUSTED_ORIGINS="${ORIGINS},${DJANGO_CSRF_TRUSTED_ORIGINS:-}"
export DJANGO_DEV_ALLOW_DEBUG_HOSTS="True"

# --- cek port sudah dipakai? ------------------------------------------------
if ss -ltn "sport = :${PORT}" 2>/dev/null | grep -q LISTEN; then
  echo "! port ${PORT} sudah dipakai — mematikan instance lama"
  pkill -f "manage.py runserver .*:${PORT}" 2>/dev/null || true
  sleep 1
fi

echo "──────────────────────────────────────────────"
echo " Lokal  : http://127.0.0.1:${PORT}"
echo " Laptop lain (satu jaringan):"
echo "        http://${LAN_IP}:${PORT}"
[[ -n "${EXTRA_HOSTS:-}" ]] && echo " Host tambahan : ${EXTRA_HOSTS}"
echo " ALLOWED_HOSTS : ${DJANGO_ALLOWED_HOSTS}"
echo " Stop   : Ctrl+C"
echo "──────────────────────────────────────────────"
echo " Uji dari laptop lain:"
echo "   curl -I http://${LAN_IP}:${PORT}/login/"
echo "──────────────────────────────────────────────"

exec "$PY" manage.py runserver "0.0.0.0:${PORT}"
