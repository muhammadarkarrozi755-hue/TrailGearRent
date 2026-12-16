# Security Console (`secops`)

Lapisan **analitik read-only** di atas audit trail TrailGear. Ia membaca
`accounts_securityevent`, `logs/security.log`, dan `secops_requestevent`, lalu
menyajikannya sebagai satu aliran peristiwa + temuan rule engine.

Menulis ke tabel audit bukan tugas app ini. Satu-satunya tulisan yang ia
lakukan adalah meta-audit `SECURITY_CONSOLE_VIEWED` (siapa membuka console) dan
baris telemetri HTTP miliknya sendiri.

## Permukaan

| URL | Isi |
|---|---|
| `/dashboard/admin/security-console/` | halaman console (role **Admin**; non-admin dicatat `ACCESS_DENIED`) |
| `/api/secops/events?limit=&kind=&since=` | umpan gabungan `audit`/`log`/`http`, terbaru dulu |
| `/api/secops/detections?hours=` | temuan rule engine saja |
| `/api/secops/summary?hours=` | agregat (di-cache 30 detik) |
| `/api/secops/health` | status tiap sumber + `availability` per `kind` |

API memakai `admin_required`: `401` untuk anonim, `403` untuk non-Admin.

## Tiga keadaan `signals`

`secops_requestevent.signals` **bukan** boolean "aman/tidak":

| Nilai | Arti |
|---|---|
| `NULL` | belum diperiksa (request tanpa payload untuk dipindai, atau matcher gagal) |
| `[]` | sudah dipindai, tidak ada pola |
| `["sqli_strong", ...]` | pola terdeteksi |

Aturan untuk kode UI mana pun: **jangan pernah** menampilkan `NULL` sebagai
"aman". Migrasi `0002` memindahkan semua `[]` historis menjadi `NULL` karena
kita tidak bisa memastikan baris lama benar-benar dipindai.

Pola "lemah" (mis. `' OR 1=1--`) sengaja tidak berdiri sendiri — butuh sinyal
kedua — supaya pencarian biasa seperti "black or white" tidak dituduh SQL
injection.

## Retensi telemetri

```bash
manage.py secops_purge --dry-run                 # hitung saja
manage.py secops_purge                           # pakai SECOPS['HTTP_RETENTION_DAYS'] (default 30)
manage.py secops_purge --days 7 --batch 2000 --vacuum
```

Jadwalkan harian, mis. cron:

```
15 3 * * *  cd /path/TrailGearRent && .venv/bin/python manage.py secops_purge --vacuum
```

`accounts_securityevent` **tidak pernah** disentuh perintah ini: ia bukti,
bukan log. Penghapusan bukti harus keputusan manusia.

## Konfigurasi (`settings.SECOPS`)

| Kunci | Env | Default | Catatan |
|---|---|---|---|
| `LOG_PATH` | — | `LOG_DIR/security.log` | berkas log audit |
| `LOG_ENABLED` | `SECOPS_LOG_ENABLED` | `true` | ikut/gak ikut sumber log |
| `HTTP_ENABLED` | `SECOPS_HTTP_ENABLED` | `true` | ikut/gak ikut sumber telemetri |
| `TELEMETRY_ENABLED` | `SECOPS_TELEMETRY` | `true` | master switch middleware |
| `CAPTURE_PAYLOAD` | `SECOPS_CAPTURE_PAYLOAD` | `false` | payload mentah **tidak** disimpan bila mati |
| `SAMPLE_GET` | `SECOPS_SAMPLE_GET` | `1.0` | sampling GET; POST/PUT/DELETE selalu dicatat |
| `TELEMETRY_IN_TESTS` | `SECOPS_TELEMETRY_IN_TESTS` | `false` | middleware dimatikan saat test |
| `HTTP_RETENTION_DAYS` | `SECOPS_HTTP_RETENTION_DAYS` | `30` | dipakai `secops_purge` |
| `PURGE_BATCH` | `SECOPS_PURGE_BATCH` | `5000` | baris per DELETE |

## Menjalankan test

Butuh database uji sendiri. `tg_user` harus punya `CREATEDB`, dan `pg_hba.conf`
harus mengizinkannya ke `test_tg_vm` **dan** ke database maintenance `postgres`
(Django membuat/menghapus DB uji lewat koneksi ke sana):

```bash
sudo -u postgres psql -c "ALTER ROLE tg_user CREATEDB;"
```

```conf
# /etc/postgresql/17/main/pg_hba.conf — tambahan khusus test suite.
# Sengaja bukan "all": tg_user tetap hanya bisa menyentuh tg_vm + DB uji.
hostssl test_tg_vm  tg_user  127.0.0.1/32  scram-sha-256
hostssl test_tg_vm  tg_user  ::1/128       scram-sha-256
hostssl postgres    tg_user  127.0.0.1/32  scram-sha-256
hostssl postgres    tg_user  ::1/128       scram-sha-256
```

```bash
.venv/bin/python manage.py test secops        # 130 test
.venv/bin/python manage.py test               # 489 test (seluruh proyek)
```

Tanpa `CREATEDB`, gejalanya `permission denied to create database`; tanpa entri
`pg_hba` untuk `postgres`, gejalanya `cannot drop the currently open database`
saat teardown (DB uji tertinggal dan harus di-`DROP` manual).

## Struktur

```
secops/
  envelope.py      # Envelope = bentuk seragam peristiwa (audit|log|http)
  registry.py      # k-way merge antar sumber + dedupe DB<->log
  sources/         # db_events, log_tail, http_events (+ base = kontrak)
  engine/          # matchers (pola), rules (deteksi), detect (korelasi)
  api.py views.py urls.py
  middleware.py    # RequestTelemetryMiddleware
  management/commands/secops_purge.py
  tests/           # 130 test
```

Kontrak antar sumber: `fetch()` selalu terbaru-dulu dan berupa generator;
`health()` tidak boleh melempar dan wajib melaporkan `status="down"` — sumber
mati harus tampak mati, bukan tampak aman.