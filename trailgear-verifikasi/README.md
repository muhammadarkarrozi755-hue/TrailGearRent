# Patch 6 Temuan TrailGearRent — Bukti Perubahan (Sesudah Patch)

**Repo:** `/home/arkunn/Documents/GitHub/TrailGearRent` · **Target uji:** `http://127.0.0.1:8010` (Django 6.1.3, PostgreSQL 17.10)
**Metode:** skill `campranger-lab-exploit` (backup → patch → test → screenshot) + `agent-browser` v0.43.0 (Chrome for Testing 157)
**Urutan patch:** C2 → C3 → C1b → H5 → H2 → M7 (sesuai tabel temuan)
**Test suite final:** `manage.py test` → **Ran 237 tests … OK** (tidak ada regresi)

Folder ini berisi **bukti SEBELUM dan SESUDAH patch**:
`screenshot/*.png` = perilaku baru setelah diperbaiki · `screenshot/sebelum-patch/*.png` = temuan lama (sebelum diperbaiki).

---

## Ringkasan patch

| # | Temuan | Sev | File yang diubah | Test | Screenshot sesudah |
|---|---|---|---|---|---|
| 1 | C2 lockout dilewati `/admin/login/` | KRITIS | `accounts/backends.py`, **baru** `accounts/admin_site.py`, `accounts/apps.py` | 134 OK | `01`, `02` |
| 2 | C3 downgrade sisakan `is_superuser` | KRITIS | `accounts/roles.py`, `accounts/views.py`, `accounts/management/commands/setrole.py` | 134 OK | `04a`, `04b` |
| 3 | C1b login admin tanpa audit | TINGGI | `accounts/admin_site.py` | 134 OK | `03` |
| 4 | H5 bukti bayar tanpa `Cache-Control` | TINGGI | `rentals/views.py` | 95 OK | `05` |
| 5 | H2 stok per-item bukan agregat | TINGGI | `rentals/services.py`, `rentals/admin.py` | 95 OK | `06` |
| 6 | M7 enumerasi kode + NIK penuh | SEDANG | `rentals/views.py`, `accounts/models.py` + migrasi `0011` | 95 OK | `07a`, `07b` |

`git diff --stat`: **9 file, +185 / −31** · file baru: `accounts/admin_site.py`, `accounts/migrations/0011_pii_revealed_event.py`

---

## 1. C2 — Account lockout + rate limit menutup jalur admin (KRITIS)

### Mekanisme sebelumnya
`config/urls.py:14` memasang `admin.site.urls` bawaan. `AdminSite.login()` →
`LoginView` + `AdminAuthenticationForm` → `authenticate()` **tidak pernah**
membaca `locked_until`, `ratelimit`, maupun `SecurityEvent`.

### Yang dipasang
**a) `accounts/backends.py`** — `EmailOrUsernameBackend.authenticate()` menolak
`user.is_locked` sebelum `check_password`.

**b) `accounts/admin_site.py` (BARU)** — subclass `AdminSite`:
- `login()` → `login_blocked(ip, identifier)` **sebelum** `authenticate()` → **HTTP 429**
  + event `RATE_LIMIT_LOGIN`;
- `login()` → `known.is_locked` **sebelum** `authenticate()` → pesan lockout
  (tanpa menaikkan counter, semantik sama `login_view`);
- `login_form = TrailGearAuthenticationForm` → penolakan kedua di
  `confirm_login_allowed()` (defence-in-depth);
- `_login_error()` merender ulang `admin/login.html` dengan pesan non-field
  (form unbound + `ErrorDict`/`cleaned_data` manual — lihat catatan di bawah).

**c) `accounts/apps.py`** — `ready()` memuat modul ini di runserver, test, dan
migrate. `admin.site.__class__ = TrailGearAdminSite` → registrasi model
`@admin.register` dan URL `/admin/...` tetap utuh.

### Penemuan turunan saat verifikasi runtime (penting!)
Patch backend **saja ternyata tidak cukup**: `AUTHENTICATION_BACKENDS` berisi
dua backend, dan `django.contrib.auth.backends.ModelBackend` kedua tetap
mengautentikasi akun terkunci (bukti awal: login admin terkunci masih
302 → `/admin/`). Karena itu penolakan dipasang di **dua lapis** (view + form).

### Catatan implementasi
`form.add_error()` memanggil `self.errors` → memaksa `full_clean()`. Bila form
ikut terikat dengan POST, pesan “kredensial salah” ikut tercipta dan pesan
pertahanan jadi bersembunyi di bawahnya; bila unbound, `cleaned_data` tidak ada
(padahal dibaca `add_error`) → harus diisi manual. Inilah sebabnya `_login_error`
memakai form unbound yang `ErrorDict()`/`cleaned_data`-nya diisi sendiri.

### Bukti
- **`01-c2-lockout-ditolak-admin-login.png`** — admin terkunci
  (`failed_login_attempts=10`), password **benar** lewat `/admin/login/` → tetap
  di form login, satu errornote: *“Akun sementara tidak dapat digunakan. Silakan coba lagi nanti.”*
- **`02-c2-rate-limit-429-admin.png`** — 6 percobaan gagal beruntun → errornote:
  *“Terlalu banyak percobaan login. Silakan coba lagi dalam beberapa menit.”*
  (status **HTTP 429** diverifikasi via curl; counter `rl:login:*` = 5/5).
- Sebelum patch (`sebelum-patch/02-lockout-dilewati-admin-dashboard.png`): kredensial
  yang sama **masuk dashboard**.

## 2. C3 — Downgrade role menegakkan invariant privilege (KRITIS)

### Mekanisme sebelumnya
`admin_user_manage` memakai guard `if not user_obj.is_superuser:` → `is_staff`
tidak pernah diturunkan untuk superuser; `assign_role()` **hanya menyentuh
tabel group**, sehingga `is_superuser` tidak pernah dicabut di jalur mana pun.

### Yang dipasang
**`accounts/roles.py: set_role()`** — `assign_role()` + invarian:
`is_staff == (role == Admin)` dan `is_superuser` dicabut saat penurunan.
Dipakai di `register`, `admin_user_add`, `admin_user_manage`, dan perintah `setrole`.

### Bukti
1. Setup: `siti` = Admin lama (`is_staff=True`, `is_superuser=True`, group `Admin`).
2. Turunkan lewat **UI sungguhan** (`POST action=profile_role role=Customer`):
   - **`04a-c3-role-customer-turun.png`** — halaman kelola memperlihatkan role `Customer`.
   - Hasil DB: `groups=['Customer']`, **`is_staff=False`, `is_superuser=False`**
     (sebelum patch: keduanya tetap `True`).
3. **`04b-c3-siti-ditolak-admin-login.png`** — `siti` login `/admin/login/` dengan
   password benar → ditolak (*“…akun staf…”*), tidak ada akses `/admin/` lagi.
- Sebelum patch (`sebelum-patch/03c-siti-akses-NIK-order.png`): siti tetap membuka
  data NIK `3201234567890001`.

## 3. C1b — Audit `SecurityEvent` untuk login admin (TINGGI)

### Mekanisme sebelumnya
`AdminSite.login()` tidak memanggil `log_event()` — login admin **berhasil**
maupun gagal menulis nol baris `SecurityEvent` (ukuran sebelum patch: `delta = 0`).

### Yang dipasang
`TrailGearAdminSite._audit_attempt()` setelah `super().login()`:
- sukses → `LOGIN_SUCCESS` + `reset_login_lock()` + `login_reset()`, deskripsi
  `user_id=N jalur=/admin/login/`;
- gagal → `login_bump()` + `LOGIN_FAILED` (`identifier=… jalur=/admin/login/`);
- saat counter mencapai ambang → `ACCOUNT_LOCKED`;
- akun terkunci tercatat **tanpa** menaikkan counter (hindari lock berkepanjangan).

### Bukti
- **`03-c1b-audit-login-admin-tercatat.png`** — `/dashboard/admin/security/?event=LOGIN_SUCCESS`:
  `26 Nov 2026 01:47:57 LOGIN_SUCCESS Success @admin 127.0.0.1 user_id=1 jalur=/admin/login/`.

## 4. H5 — `Cache-Control` penyaji bukti bayar (TINGGI)

### Yang dipasang (`rentals/views.py::payment_proof_file`)
```python
response["Cache-Control"] = "private, no-store, max-age=0"
response["Pragma"] = "no-cache"
```

### Bukti
- **`05-h5-cache-control-no-store.png`** — header respons nyata yang dibaca browser
  (`fetch` same-origin): `HTTP 200`, **`Cache-Control: private, no-store, max-age=0`**,
  `Pragma: no-cache`.
- Klarifikasi jujur: dugaan *orphan file* GUGUR (unggah-ulang memang menghapus berkas
  lama) — yang diperbaiki hanya larangan cache.

## 5. H2 — Validasi stok agregat (TINGGI)

### Yang dipasang
- **`rentals/services.py`**: `_order_quantities()` (total unit per `product_id`) +
  `_deduct_stock()` membandingkan **kebutuhan TOTAL** per produk dalam satu query
  `select_for_update().order_by("pk")` (urutan kunci deterministik, satu `InventoryLog`
  per produk, pesan galat memuat angka agregat).
- **`rentals/admin.py`**: `RentalOrderItemFormSet.clean()` — inline admin menolak baris
  yang totalnya melebihi `available_stock` (dilewati bila `stock_deducted=True`).

### Bukti (uji fungsional, bukan hanya baca kode)
- **`06-h2-konfirmasi-agregat.png`** — order 2 baris, satu produk (`2 + 1 = 3` unit,
  stok dipaksa `2`):
  - `outcome = StockError (ditolak)`
  - `message = "Stok Dry Sack Waterproof tidak cukup untuk pesanan ini (tersedia 2, dibutuhkan 3 unit)."`
  - `stock_after = 2` (tidak berubah), `order_status = MENUNGGU_PEMBAYARAN`,
    `stock_deducted = false` → **rollback penuh**.
- Sebelum patch: cek per-baris → pesan “tersedia 0, dibutuhkan 1”, potongan bisa setengah jalan.

## 6. M7 — Lookup kasir: prefix ditolak, NIK dimasking, audit baca (SEDANG)

### Yang dipasang (`rentals/views.py::staff_order_lookup`)
1. **Fallback `order_code__icontains` dihapus** — kini hanya kode utuh (termasuk hasil
   ekstraksi URL QR) atau NIK 16 digit.
2. **Masking di JSON**: `_mask_id_number()` → `3201********0001`, `_mask_phone()` →
   `0812****7890`; nilai penuh tetap ada di halaman detail terotorisasi.
3. **Audit baca**: event baru `PII_REVEALED` (`accounts/models.py` + migrasi
   `accounts/migrations/0011_pii_revealed_event.py`) mencatat
   `order=… nik=3201********0001 phone=0812****7890 jalur=staff_order_lookup`
   — nilai penuh tidak pernah masuk log.

### Bukti
- **`07a-m7-prefix-ditolak.png`** — ketik `“TG-”` → *“Pesanan dengan kode/NIK 'TG-' tidak ditemukan.”*
  (sebelum patch: kode order + NIK 16 digit langsung muncul).
- **`07b-m7-nik-masked.png`** — kode utuh tetap berfungsi, tampilan **NIK KTP
  `3201********0001`** + **WhatsApp `0812****7890`**; event `PII_REVEALED` tercatat (verifikasi DB).

---

## Struktur folder

```
trailgear-verifikasi/
├── README.md                                  ← laporan patch ini
├── screenshot/
│   ├── 01-c2-lockout-ditolak-admin-login.png     (sesudah patch)
│   ├── 02-c2-rate-limit-429-admin.png            (sesudah patch)
│   ├── 03-c1b-audit-login-admin-tercatat.png     (sesudah patch)
│   ├── 04a-c3-role-customer-turun.png            (sesudah patch)
│   ├── 04b-c3-siti-ditolak-admin-login.png       (sesudah patch)
│   ├── 05-h5-cache-control-no-store.png          (sesudah patch)
│   ├── 06-h2-konfirmasi-agregat.png              (sesudah patch)
│   ├── 07a-m7-prefix-ditolak.png                 (sesudah patch)
│   ├── 07b-m7-nik-masked.png                     (sesudah patch)
│   └── sebelum-patch/                             (bukti temuan SEBELUM diperbaiki)
│       ├── 01-lockout-ditolak-login.png
│       ├── 02-lockout-dilewati-admin-dashboard.png
│       ├── 03a..03d-role-siti-still-admin.png
│       ├── 04-enumerasi-kode-NIK.png
│       ├── 05-bukti-bayar-tanpa-cache-control.png
│       ├── 06-c1b-tanpa-audit-event.png
│       └── 07-h2-validasi-stok-per-item.png
```

## State yang ditinggalkan

- **Backup** kode & DB: `/root/.hermes/cache/scratch/tg_BAK/` (9 file + `db.dump`).
- **DB**: data uji sama seperti sebelum patch; `admin` tidak terkunci;
  `siti` = Customer dengan `is_staff/is_superuser = False`; cache rate-limit dibersihkan.
- **Kode**: hanya modifikasi sesuai tabel + 2 file baru; migrasi `0011` sudah `migrate`.
- **Test**: 237/237 OK (jalankan ulang: `.venv/bin/python manage.py test`).

## Cara menyalakan ulang

```bash
cd /home/arkunn/Documents/GitHub/TrailGearRent
.venv/bin/python manage.py runserver 127.0.0.1:8010 --noreload
```