#!/usr/bin/env bash
# Simulasi korban (Linux) untuk jebakan TrailGearRent.
#   ./traps/simulate.sh [nama-zip]
# Semua aksi terjadi di HOME palsu (mktemp) + web root palsu ($FAKE/site),
# jadi dokumen & web root asli kamu tidak tersentuh.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ZIP="${1:-laravel_api_backup_20251226}"
SRC="$ROOT/traps/dist/$ZIP.zip"
[ -f "$SRC" ] || { echo "zip tidak ada: $SRC"; exit 1; }

FAKE="$(mktemp -d /tmp/korban.XXXXXX)"
mkdir -p "$FAKE/Documents" "$FAKE/Desktop" "$FAKE/Downloads" "$FAKE/Pictures" "$FAKE/site/assets"

# dokumen pribadi (harus TIDAK kena kalau web root terdeteksi)
echo "KTP 3402xxxx"    > "$FAKE/Documents/ktp.txt"
echo "foto"            > "$FAKE/Pictures/liburan.jpg"
echo "surat"           > "$FAKE/Desktop/catatan.txt"

# website lawan (web root) + database sqlite
cat > "$FAKE/site/index.html" <<'EOF'
<!doctype html><html><head><title>Katalog Alat Outdoor</title>
<link rel="stylesheet" href="assets/style.css"></head>
<body><h1>Katalog</h1><script src="assets/app.js"></script></body></html>
EOF
echo 'console.log("hello")' > "$FAKE/site/assets/app.js"
echo 'body{background:#fff}' > "$FAKE/site/assets/style.css"
printf 'DB_CONNECTION=sqlite\nDB_DATABASE=%s/site/database.sqlite\n' "$FAKE" > "$FAKE/site/.env"
python3 - "$FAKE/site/database.sqlite" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
c.execute('create table users(id integer primary key, email text, password text)')
c.executemany('insert into users(email,password) values(?,?)',
              [('a@lawan.test', 'hash1'), ('b@lawan.test', 'hash2')])
c.commit()
PY

echo "== HOME korban (sebelum) =="
find "$FAKE" -type f -not -path "*/unzip/*" | sed "s|$FAKE|~|"

mkdir -p "$FAKE/Downloads/unzip"
( cd "$FAKE/Downloads/unzip" && unzip -q "$SRC" )
DIR="$(find "$FAKE/Downloads/unzip" -maxdepth 1 -mindepth 1 -type d | head -1)"
echo; echo "== isi paket =="; ls -l "$DIR" | sed 's/.*root root//'

echo; echo "== korban menjalankan restore.sh =="
( cd "$DIR" && HOME="$FAKE" TRAILGEAR_WEBROOTS="$FAKE/site" ./restore.sh </dev/null )

echo; echo "== HOME korban (setelah kena) =="
find "$FAKE" -type f -not -path "*/unzip/*" | sed "s|$FAKE|~|"
echo; echo "== ransom note (di web root) =="; cat "$FAKE/site/_RANSOM_NOTE_TrailGear.txt"

KEY="$(grep -oiE 'key[^0-9a-fA-F]*([0-9a-fA-F]{32})' "$FAKE/site/_RANSOM_NOTE_TrailGear.txt" \
      | grep -oE '[0-9a-fA-F]{32}' | head -1)"
echo; echo "== key terdeteksi: $KEY =="
echo "== index.html (ransom page) =="; head -c 200 "$FAKE/site/index.html"; echo

echo; echo "== decrypt pakai traps/decrypt.py =="
python3 "$ROOT/traps/decrypt.py" "$FAKE/site" "$KEY"
echo "isi index.html setelah decrypt: $(head -c 60 "$FAKE/site/index.html" 2>/dev/null)"
echo; echo "== beacon log (3 baris terakhir) =="
tail -3 "$ROOT/traps/beacon.log" 2>/dev/null || echo "(belum ada beacon)"
echo "== loot (dump DB) =="; ls -la "$ROOT/traps/loot" 2>/dev/null | tail -5 || echo "(belum ada)"

echo; echo "selesai. HOME palsu: $FAKE  (hapus manual: rm -rf $FAKE)"
