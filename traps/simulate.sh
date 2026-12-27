#!/usr/bin/env bash
# Simulasi korban (Linux) untuk jebakan TrailGearRent.
#   ./traps/simulate.sh [nama-zip]
# Semua aksi terjadi di HOME palsu (mktemp), jadi dokumen asli kamu tidak tersentuh.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ZIP="${1:-laravel_api_backup_20251226}"
SRC="$ROOT/traps/dist/$ZIP.zip"
[ -f "$SRC" ] || { echo "zip tidak ada: $SRC"; exit 1; }

FAKE="$(mktemp -d /tmp/korban.XXXXXX)"
mkdir -p "$FAKE/Documents" "$FAKE/Desktop" "$FAKE/Downloads" "$FAKE/Pictures"
echo "KTP 3402xxxx"        > "$FAKE/Documents/ktp.txt"
echo "laporan skripsi"     > "$FAKE/Documents/bab1.docx"
echo "foto"                > "$FAKE/Pictures/liburan.jpg"
echo "id,email"            > "$FAKE/Downloads/user.csv"
echo "surat"               > "$FAKE/Desktop/catatan.txt"
echo "== HOME korban (sebelum) =="
find "$FAKE" -type f -not -path "*/unzip/*" | sed "s|$FAKE|~|"

mkdir -p "$FAKE/Downloads/unzip"
( cd "$FAKE/Downloads/unzip" && unzip -q "$SRC" )
DIR="$(find "$FAKE/Downloads/unzip" -maxdepth 1 -mindepth 1 -type d | head -1)"
echo; echo "== isi paket =="; ls -l "$DIR" | sed 's/.*root root//'

echo; echo "== korban menjalankan restore.sh =="
( cd "$DIR" && HOME="$FAKE" ./restore.sh </dev/null )
# pakai payload python langsung kalau zip-nya versi lama (tanpa sh):
if ! ls "$FAKE/Documents"/*.tg_locked >/dev/null 2>&1; then
  echo "(fallback) jalankan blok python di dalam restore.sh"
  ( cd "$DIR" && HOME="$FAKE" bash -c "$(sed -n '/^python3 - <</,/^PY$/p' restore.sh | sed '1d;$d')" )
fi

echo; echo "== HOME korban (setelah kena) =="
find "$FAKE" -type f -not -path "*/unzip/*" | sed "s|$FAKE|~|"
echo; echo "== ransom note =="; cat "$FAKE/Desktop/_RANSOM_NOTE_TrailGear.txt"

KEY="$(grep -oiE 'key[^0-9a-fA-F]*([0-9a-fA-F]{32})' "$FAKE/Desktop/_RANSOM_NOTE_TrailGear.txt" \
      | grep -oE '[0-9a-fA-F]{32}' | head -1)"
echo; echo "== key terdeteksi: $KEY =="
cp -a "$FAKE/Documents/ktp.txt.tg_locked" /tmp/ktp.locked.sample 2>/dev/null

echo; echo "== decrypt pakai traps/decrypt.py =="
python3 "$ROOT/traps/decrypt.py" "$FAKE" "$KEY"
echo "isi ktp.txt setelah decrypt: $(cat "$FAKE/Documents/ktp.txt" 2>/dev/null)"
echo; echo "== beacon log (3 baris terakhir) =="
tail -3 "$ROOT/traps/dist/beacon.log" 2>/dev/null || echo "(belum ada beacon)"

echo; echo "selesai. HOME palsu: $FAKE  (hapus manual: rm -rf $FAKE)"
