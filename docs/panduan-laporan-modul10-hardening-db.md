# Panduan Eksekusi Mandiri & Draf Laporan Praktikum Modul X: Hardening Database — TrailGear Rent (Windows 11 + PostgreSQL 18)

> **Cara Menggunakan Dokumen Ini:**
> - Dokumen ini disusun siap pakai sesuai format **MODUL X PRAKTIKUM — Hardening Database** (Bab I s.d. Bab VIII lengkap dengan **Tujuan**, **Penjelasan**, **Perintah PowerShell**, **Hasil yang Diharapkan**, **Slot Screenshot `Gambar 1`–`Gambar 16`**, **Analisis**, dan **Indikator Keberhasilan**).
> - Fokus **100% pada lingkungan Windows Lokal** (`d:\Nyoba`, `D:\Apps\PostgreSQL18`, `127.0.0.1:5432`, database `TrailGear_auth`) dan memanfaatkan langsung **role & data sisa praktikum sebelumnya** (`normal_user`, `secure_user`, `tg_user`, `role_*_db`, serta akun `admin1`, `kasir1`, dll.) **tanpa membuat data dummy permanen baru**.
> - Jalankan perintah secara berurutan. Setiap slot **`[Tempel Screenshot: Gambar X]`** menandai momen tepat untuk mengambil gambar laporan.

---

## BAB I. TUJUAN & LINGKUP PRAKTIKUM

### 1. Tujuan Praktikum
1. Mengamankan konfigurasi database PostgreSQL 18 pada proyek **TrailGear Rent**.
2. Mengurangi celah keamanan (*vulnerability*) dan memperkecil *attack surface* pada server database.
3. Menerapkan *secure configuration baseline* secara berlapis (*Defense-in-Depth*) di sisi DBMS dan aplikasi Django tanpa layanan keamanan eksternal (*Zero Third-Party & Zero External Security*).

### 2. Pemetaan Ruang Lingkup & Status Kondisi Saat Ini (*Baseline Nyata*)

Modul X menggunakan contoh sintaks **MySQL**, sedangkan sistem **TrailGear Rent** dibangun di atas **Django 6.1.3 + PostgreSQL 18.6**. Berikut pemetaan kondisi nyata database lokal saat sebelum *hardening* dilakukan:

| Langkah Modul X (MySQL) | Implementasi Ruang Lingkup TrailGear (PostgreSQL 18 + Django) | Kondisi Aktual Sebelum Modul X | Tindak Lanjut pada Praktikum Ini |
| :--- | :--- | :--- | :--- |
| **5.1 Hapus User Tidak Diperlukan**<br>`DROP USER 'anonymous'@'localhost';` | Audit `pg_roles`, hapus role login sisa uji TLS Modul VII (**`normal_user`**, **`secure_user`**), pertahankan 3 group role `NOLOGIN` (`role_auditor_db`, `role_customer_db`, `role_kasir_db`) untuk bukti UAR, & cabut hak `CREATE` dari `PUBLIC`. | ⚠️ **Belum Bersih** — Masih tersisa `normal_user` & `secure_user` dari praktikum sebelumnya. | Dijalankan pada **Langkah 5.1**. |
| **5.2 Batasi Akses Root**<br>`UPDATE mysql.user SET Host='localhost' WHERE User='root';` | 1. Cabut hak `SUPERUSER` pada akun aplikasi **`tg_user`** (`NOSUPERUSER NOCREATEDB NOCREATEROLE` + `GRANT pg_read_all_settings`).<br>2. Kunci tabel audit `accounts_securityevent` menjadi *append-only*.<br>3. Hapus aturan `trust` (tanpa password) pada `pg_hba.conf` & batasi `postgres` hanya dari `127.0.0.1`/`::1` (`scram-sha-256`). | ❌ **Belum Hardening** — `tg_user` masih berstatus `SUPERUSER` (`rolsuper = t`), dan `pg_hba.conf` lokal masih memakai **`trust`**. | Dijalankan pada **Langkah 5.2**. |
| **5.3 Password Policy**<br>`validate_password.length=8`<br>`validate_password.policy=STRONG` | 1. Pastikan `password_encryption = 'scram-sha-256'`.<br>2. Aktifkan modul native **`passwordcheck.dll`** (`shared_preload_libraries = 'passwordcheck'`, min 8 karakter).<br>3. Set **`VALID UNTIL` 90 hari** pada `tg_user`.<br>4. Selaras dengan **8 validator strict Django** + `PASSWORD_MAX_AGE_DAYS = 30`. | ⚠️ **Parsial** — `scram-sha-256` sudah aktif, tetapi `shared_preload_libraries` masih kosong & `rolvaliduntil` `tg_user` masih `NULL`. | Dijalankan pada **Langkah 5.3**. |
| **5.4 Batasi Koneksi**<br>`max_connections = 50` | Set `max_connections = 50` pada level server PostgreSQL **ditambah** `ALTER ROLE tg_user CONNECTION LIMIT 40;` (menyisakan 10 slot darurat khusus DBA `postgres`). | ❌ **Masih Default** — Server `max_connections = 100`, `tg_user` `rolconnlimit = -1`. | Dijalankan pada **Langkah 5.4**. |
| **5.5 Nonaktifkan Remote Access**<br>`bind-address = 127.0.0.1` | Pertahankan **`listen_addresses = 'localhost'`** dan port **`5432`** (sesuai kebutuhan lingkungan lokal), lalu tambahkan aturan **`reject`** eksplisit pada `pg_hba.conf` untuk seluruh IP luar (`0.0.0.0/0` & `::/0`). | ⚠️ **Sudah Lokal (`localhost`)**, namun `pg_hba.conf` belum diberi aturan `scram-sha-256` & `reject` eksplisit. | Dijalankan pada **Langkah 5.5**. |
| **5.6 Restart Database**<br>`sudo systemctl restart mysql` | Restart service Windows **`postgresql-x64-18`** lewat PowerShell Administrator. | ⏳ Menunggu konfigurasi 5.1–5.5 selesai. | Dijalankan pada **Langkah 5.6**. |

---

## BAB II. PERSIAPAN & CATATAN PENTING SEBELUM EKSEKUSI

1. **Siapkan 2 Jendela PowerShell:**
   - **PowerShell Biasa** di `d:\Nyoba` untuk menjalankan Django & `psql.exe`.
   - **PowerShell (Run as Administrator)** untuk mengedit/membackup `pg_hba.conf` dan me-restart service `postgresql-x64-18`.
2. **Jangan Ubah Password `tg_user` Tanpa Mengupdate `.env`:**
   - File `d:\Nyoba\.env` memakai `DB_USER=tg_user` dan `DB_PASSWORD=...`. Biarkan password `tg_user` tetap sama dengan isi `.env` agar `manage.py runserver` langsung terhubung tanpa error setelah `pg_hba.conf` diubah dari `trust` ke `scram-sha-256`.
3. **Pastikan Ingat Password Akun `postgres`:**
   - Begitu `trust` diganti ke `scram-sha-256` pada Langkah 5.2, setiap login `psql -U postgres` akan meminta password. Gunakan perintah cek awal pada Langkah 5.0 untuk memastikan password `postgres` sudah siap jika perlu diset ulang sebelum mengganti `pg_hba.conf`.
4. **Catatan Khusus `NOCREATEDB` & `manage.py test`:**
   - Setelah Langkah 5.2 dijalankan (`tg_user` menjadi `NOSUPERUSER NOCREATEDB`), perintah `python manage.py test` standar akan ditolak membuat `test_TrailGear_auth` karena pembatasan *Least Privilege* berhasil bekerja. Apabila setelah praktikum kamu ingin menjalankan ulang `manage.py test`, gunakan opsi `--keepdb` (jika DB test sudah ada) atau berikan sementara `CREATEDB` khusus saat sesi testing.

---

## BAB III. LANGKAH PRAKTIKUM DAN HASIL

### Langkah 5.0 — Pemeriksaan Kondisi Awal (*Baseline Sebelum Hardening*)

**Tujuan:** Mencatat kondisi awal seluruh role DBMS, aturan `pg_hba.conf`, batas koneksi, dan parameter keamanan PostgreSQL 18 sebelum perubahan dilakukan.

**Penjelasan:** Dokumentasi *baseline* membuktikan secara objektif celah keamanan awal yang ada di sistem (masih adanya role sisa praktikum `normal_user`/`secure_user`, status `SUPERUSER` pada `tg_user`, aturan `trust`, `max_connections = 100`, serta `passwordcheck` yang belum dimuat).

#### 5.0.1 Cek daftar role, parameter konfigurasi, dan aturan `pg_hba.conf` awal
```powershell
cd d:\Nyoba
& "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U postgres -d TrailGear_auth -c "
SELECT rolname, rolsuper, rolcreaterole, rolcreatedb, rolcanlogin, rolconnlimit, rolvaliduntil
FROM pg_roles WHERE rolname NOT LIKE 'pg_%' ORDER BY rolname;
SHOW listen_addresses;
SHOW port;
SHOW max_connections;
SHOW shared_preload_libraries;
SHOW password_encryption;
SHOW ssl;
SELECT line_number, type, database, user_name, address, auth_method FROM pg_hba_file_rules;
"
```

**Keterangan:** Menampilkan tabel `pg_roles` (7 role saat ini), konfigurasi jaringan/koneksi, status `passwordcheck`, serta aturan autentikasi aktif di `pg_hba.conf`.  
**Hasil yang Diharapkan:** Terlihat `normal_user` & `secure_user` masih ada, `tg_user` memiliki `rolsuper = t` dan `rolconnlimit = -1`, `max_connections = 100`, `shared_preload_libraries` kosong, dan `pg_hba_file_rules` masih memakai `trust`.

> *[Tempel Screenshot: **Gambar 1.** Kondisi awal (*baseline*) `pg_roles`, parameter server, dan aturan `pg_hba_file_rules` sebelum hardening]*

#### 5.0.2 Cek kondisi awal aplikasi & jumlah data eksisting
```powershell
.\.venv\Scripts\python.exe manage.py check
& "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U postgres -d TrailGear_auth -c "
SELECT id, username, is_active, is_staff, is_superuser FROM accounts_user ORDER BY id;
SELECT 'accounts_securityevent' AS tabel, count(*) FROM accounts_securityevent
UNION ALL SELECT 'catalog_product', count(*) FROM catalog_product
UNION ALL SELECT 'catalog_inventory_log', count(*) FROM catalog_inventory_log
UNION ALL SELECT 'rentals_rental_order', count(*) FROM rentals_rental_order;
"
```

**Keterangan:** Memastikan aplikasi Django sehat (`0 issues`) dan mencatat data eksisting (`7` akun aplikasi, `156` produk, `57` log keamanan, `168` log inventaris, `2` pesanan sewa) sebagai bukti tidak ada data dummy tambahan.  
**Hasil yang Diharapkan:** `System check identified no issues (0 silenced).` dan tabel jumlah baris tampil normal.

> *[Tempel Screenshot: **Gambar 2.** Pemeriksaan kesehatan Django (`manage.py check`) dan daftar data akun/tabel eksisting]*

---

### Langkah 5.1 — Menghapus User Tidak Diperlukan & Hardening Schema `PUBLIC`

**Tujuan:** Memperkecil *attack surface* dengan menghapus role login sisa praktikum terdahulu (`normal_user`, `secure_user`) yang sudah tidak terpakai dan mencabut hak pembuatan objek default dari grup `PUBLIC`.

**Penjelasan:** Role sisa pengujian (`normal_user`, `secure_user`) masih memiliki dependensi hak `CONNECT` pada database `TrailGear_auth` sehingga perlu dilakukan `REVOKE ALL ON DATABASE "TrailGear_auth"` terlebih dahulu sebelum dihapus dengan `DROP ROLE`. Sementara itu, 3 *group role* `NOLOGIN` (`role_auditor_db`, `role_customer_db`, `role_kasir_db`) dipertahankan untuk menjaga dokumentasi UAR Modul VII. Selain itu, hak `CREATE` pada schema `public` dicabut dari pseudo-role `PUBLIC`.

```powershell
$sql51 = @'
-- 1. Cabut izin database yang melekat pada role sisa sebelum menghapus role
REVOKE ALL ON DATABASE "TrailGear_auth" FROM normal_user, secure_user;
DROP ROLE IF EXISTS normal_user, secure_user;

-- 2. Cabut hak default CREATE & USAGE bebas dari pseudo-role PUBLIC pada schema public
ALTER DATABASE "TrailGear_auth" OWNER TO postgres;
ALTER SCHEMA public OWNER TO postgres;
REVOKE ALL ON SCHEMA public FROM PUBLIC, tg_user;
GRANT USAGE ON SCHEMA public TO tg_user, role_auditor_db, role_customer_db, role_kasir_db;

-- 3. Cek role yang tersisa
SELECT rolname, rolsuper, rolcreaterole, rolcreatedb, rolcanlogin, rolconnlimit
FROM pg_roles WHERE rolname NOT LIKE 'pg_%' ORDER BY rolname;
'@
$sql51 | & "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U postgres -d TrailGear_auth -X -a -v ON_ERROR_STOP=1
```

**Keterangan:** `normal_user` dan `secure_user` dihapus bersih dari klaster PostgreSQL 18. Catatan: metode pipe (`$sql | psql ... -X -a`) dipakai agar PowerShell tidak bermasalah dengan tanda kutip ganda `"TrailGear_auth"`.  
**Hasil yang Diharapkan:** Output menampilkan `REVOKE`, `DROP ROLE`, `REVOKE`, `GRANT`, dan jumlah baris di `pg_roles` berkurang dari `7` menjadi `5` (`postgres`, `role_auditor_db`, `role_customer_db`, `role_kasir_db`, `tg_user`).

> *[Tempel Screenshot: **Gambar 3.** Penghapusan role sisa (`normal_user`, `secure_user`) dan pencabutan hak `PUBLIC` pada schema `public`]*

---

### Langkah 5.2 — Membatasi Akses Superuser (`postgres`), *Least Privilege* `tg_user`, & Pengetatan `pg_hba.conf`

**Tujuan:** Memastikan akun `postgres` (padanan `root` MySQL) hanya dapat diakses secara lokal dengan autentikasi terenkripsi `scram-sha-256` (bukan `trust`), mencabut hak `SUPERUSER` dari akun aplikasi `tg_user`, serta mengunci tabel audit `accounts_securityevent` agar bersifat *append-only*.

**Penjelasan:** Jika akun koneksi aplikasi (`tg_user`) tetap dibiarkan sebagai `SUPERUSER`, maka satu celah SQL Injection atau kebocoran kontrol di aplikasi akan memberi penyerang kendali penuh atas seluruh server DBMS. Oleh karena itu:
1. Pastikan akun **`postgres` sudah memiliki password** terenkripsi `scram-sha-256` sebelum mengubah aturan `trust` di `pg_hba.conf` (agar tidak terkunci).
2. `tg_user` diturunkan menjadi `NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT` dan hanya diberi role baca bawaan `pg_read_all_settings` agar halaman Dashboard Admin Security tetap bisa membaca parameter `SHOW log_*`.
3. Kepemilikan `accounts_securityevent` dialihkan ke `postgres`, dan `tg_user` hanya diberi izin `SELECT, INSERT` (*append-only*).
4. `pg_hba.conf` dibersihkan dari baris usang (`secure_user`/`normal_user`) dan seluruh aturan `trust` (tanpa password) diubah ke `scram-sha-256`, khusus `127.0.0.1/32` dan `::1/128`, dengan penolakan eksplisit (`reject`) untuk semua host lain.

#### 5.2.1 Set password `postgres` (jika belum ada), terapkan *Least Privilege* pada `tg_user`, & kunci *append-only* `accounts_securityevent`
```powershell
$sql52 = @'
-- 1. Pastikan superuser postgres memiliki password sebelum trust dimatikan
ALTER ROLE postgres WITH PASSWORD '<GANTI_PASSWORD_POSTGRES_ANDA>';

-- 2. Cabut hak SUPERUSER dari akun aplikasi tg_user
ALTER ROLE tg_user WITH NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
GRANT pg_read_all_settings TO tg_user WITH INHERIT TRUE;

-- 3. Kunci tabel log keamanan menjadi Append-Only (hanya baca & tambah baris)
ALTER TABLE accounts_securityevent OWNER TO postgres;
REVOKE ALL ON TABLE accounts_securityevent FROM tg_user, PUBLIC;
GRANT SELECT, INSERT ON TABLE accounts_securityevent TO tg_user;
GRANT USAGE, SELECT ON SEQUENCE accounts_securityevent_id_seq TO tg_user;

-- 4. Verifikasi hak akses role saat ini
SELECT rolname, rolsuper, rolcreaterole, rolcreatedb, rolcanlogin
FROM pg_roles WHERE rolname IN ('postgres', 'tg_user') ORDER BY rolname;
'@
$sql52 | & "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U postgres -d TrailGear_auth -X -a -v ON_ERROR_STOP=1
```

**Hasil yang Diharapkan:** Output menampilkan `ALTER ROLE`, `GRANT ROLE`, `ALTER TABLE`, `REVOKE`, `GRANT`, serta `tg_user` kini berstatus `rolsuper = f`, `rolcreaterole = f`, `rolcreatedb = f`.

> *[Tempel Screenshot: **Gambar 4.** Penurunan hak akses `tg_user` menjadi *Least Privilege* dan penguncian *append-only* `accounts_securityevent`]*

#### 5.2.2 Backup dan perketat `D:\Apps\PostgreSQL18\data\pg_hba.conf` (`trust` $\rightarrow$ `scram-sha-256`)
*(Jalankan di **PowerShell Run as Administrator**. Catatan: pastikan kamu ingat password akun `postgres` dan tidak mengubah password `tg_user` agar sinkron dengan `.env`.)*

```powershell
# 1. Buat backup pg_hba.conf asli sebelum diubah
Copy-Item "D:\Apps\PostgreSQL18\data\pg_hba.conf" "D:\Apps\PostgreSQL18\data\pg_hba.conf.bak" -Force

# 2. Tulis ulang aturan pg_hba.conf yang sudah di-hardening (0 baris trust, tolak IP luar)
@'
# TrailGear Hardened pg_hba.conf (Windows Lokal - Modul X)
# TYPE  DATABASE        USER            ADDRESS                 METHOD

# Hanya izinkan akses lokal terautentikasi SCRAM-SHA-256 (menolak login tanpa password / trust)
host    all             postgres        127.0.0.1/32            scram-sha-256
host    all             postgres        ::1/128                 scram-sha-256
host    TrailGear_auth  tg_user         127.0.0.1/32            scram-sha-256
host    TrailGear_auth  tg_user         ::1/128                 scram-sha-256

# Nonaktifkan akses remote secara eksplisit dari seluruh jaringan luar (Default Deny)
host    all             all             0.0.0.0/0               reject
host    all             all             ::/0                    reject
'@ | Set-Content -Path "D:\Apps\PostgreSQL18\data\pg_hba.conf" -Encoding Ascii

# 3. Lihat isi pg_hba.conf yang baru
Get-Content "D:\Apps\PostgreSQL18\data\pg_hba.conf"
```

**Keterangan:** Baris `trust` (yang sebelumnya mengizinkan siapa saja di lokal masuk tanpa password) dan baris sisa `secure_user`/`normal_user` dihapus total. Akun `postgres` dan `tg_user` hanya boleh masuk dari localhost (`127.0.0.1/32` dan `::1/128`) dengan autentikasi `scram-sha-256`, sementara alamat lainnya ditolak (`reject`).  
**Hasil yang Diharapkan:** File `pg_hba.conf` berhasil diperbarui dan cadangan `pg_hba.conf.bak` tersimpan aman.

> *[Tempel Screenshot: **Gambar 5.** Isi `pg_hba.conf` baru setelah mengganti `trust` menjadi `scram-sha-256` dan menolak akses luar]*

---

### Langkah 5.3 — Menerapkan Password Policy (`passwordcheck.dll`, `SCRAM-SHA-256`, & `VALID UNTIL`)

**Tujuan:** Memastikan seluruh password role database disimpan dengan hash modern `scram-sha-256`, memaksa penolakan password lemah di level mesin DBMS melalui modul native `passwordcheck.dll`, serta membatasi masa pakai kredensial `tg_user` selama 90 hari.

**Penjelasan:** PostgreSQL 18 menyertakan pustaka C hook **`passwordcheck.dll`** di `D:\Apps\PostgreSQL18\lib\`. Dengan mendaftarkannya pada `shared_preload_libraries`, DBMS akan menolak setiap pembuatan atau perubahan password yang panjangnya `< 8` karakter atau mengandung nama user (selaras dengan kebijakan `length >= 8, policy = STRONG` di Modul X). Di sisi aplikasi, TrailGear melengkapinya dengan 8 validator password Django (`min 8`, kapital, kecil, angka, simbol) dan rotasi password 30 hari.

```powershell
# Catatan: karena ALTER SYSTEM tidak boleh berjalan di dalam satu blok transaksi -c,
# kirimkan perintah melalui pipe -X -a.
$validUntil = (Get-Date).AddDays(90).ToString("yyyy-MM-dd HH:mm:ss+07", [System.Globalization.CultureInfo]::InvariantCulture)

@"
ALTER SYSTEM SET password_encryption = 'scram-sha-256';
ALTER SYSTEM SET shared_preload_libraries = 'passwordcheck';
ALTER ROLE tg_user VALID UNTIL '$validUntil';
SELECT rolname, rolvaliduntil, left(rolpassword, 14) AS hash_prefix
FROM pg_authid WHERE rolname IN ('postgres', 'tg_user') ORDER BY rolname;
"@ | & "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U postgres -d TrailGear_auth -X -a -v ON_ERROR_STOP=1
```

**Keterangan:** Mengaktifkan `passwordcheck` via `ALTER SYSTEM` (disimpan ke `postgresql.auto.conf`) dan menetapkan tanggal kedaluwarsa `VALID UNTIL` 90 hari ke depan pada `tg_user` tanpa mengubah password aslinya.  
**Hasil yang Diharapkan:** `ALTER SYSTEM` dan `ALTER ROLE` berhasil, serta `hash_prefix` pada `pg_authid` menampilkan **`SCRAM-SHA-256$`** (bukan `md5` maupun teks polos).

> *[Tempel Screenshot: **Gambar 6.** Aktivasi `passwordcheck`, penetapan `VALID UNTIL` 90 hari pada `tg_user`, dan verifikasi hash `SCRAM-SHA-256$`]*

---

### Langkah 5.4 — Membatasi Koneksi Database (`max_connections = 50` & `CONNECTION LIMIT 40`)

**Tujuan:** Mencegah serangan *connection flood / exhaustion* yang dapat menghabiskan memori server dan melumpuhkan database.

**Penjelasan:** Batas server diatur tepat ke **`max_connections = 50`** (menggantikan default `100`). Selain itu, role aplikasi `tg_user` dibatasi maksimal **`CONNECTION LIMIT 40`** agar masih tersisa minimal 10 slot koneksi eksklusif untuk superuser `postgres` jika terjadi keadaan darurat (*anti-DBA lockout*).

```powershell
@'
ALTER SYSTEM SET max_connections = 50;
ALTER ROLE tg_user CONNECTION LIMIT 40;
'@ | & "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U postgres -d TrailGear_auth -X -a -v ON_ERROR_STOP=1
```

**Keterangan:** `max_connections` bersifat *postmaster parameter*, sehingga nilai `50` akan aktif penuh setelah PostgreSQL di-restart pada Langkah 5.6.  
**Hasil yang Diharapkan:** Muncul output `ALTER SYSTEM` dan `ALTER ROLE`.

---

### Langkah 5.5 — Memastikan Penutupan Akses Remote (`listen_addresses = 'localhost'`)

**Tujuan:** Memastikan engine database hanya membuka socket pada antarmuka loopback lokal (`127.0.0.1` / `localhost`), sehingga tidak ada koneksi dari LAN maupun internet luar yang bisa menjangkau port `5432` (padanan `bind-address = 127.0.0.1` pada MySQL).

**Penjelasan:** Port tetap dipertahankan pada `5432` agar seluruh skrip lokal proyek dan `.env` tetap sinkron, sedangkan `listen_addresses` dikunci ketat pada `'localhost'` dan diperkuat dengan aturan `reject` di `pg_hba.conf`.

```powershell
@'
ALTER SYSTEM SET listen_addresses = 'localhost';
SHOW port;
'@ | & "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U postgres -d TrailGear_auth -X -a -v ON_ERROR_STOP=1
Get-Content "D:\Apps\PostgreSQL18\data\postgresql.auto.conf"
```

**Keterangan:** Memastikan `listen_addresses = 'localhost'` tersimpan di `postgresql.auto.conf` bersama parameter audit Modul VIII (`logging_collector`, `log_statement`, `log_connections`), `shared_preload_libraries = 'passwordcheck'`, dan `max_connections = 50`.  
**Hasil yang Diharapkan:** Isi `postgresql.auto.conf` menampilkan seluruh parameter hardening aktif dengan benar.

> *[Tempel Screenshot: **Gambar 7.** Konfigurasi `max_connections = 50`, `listen_addresses = 'localhost'`, `shared_preload_libraries = 'passwordcheck'` di `postgresql.auto.conf`]*

---

### Langkah 5.6 — Restart Service PostgreSQL 18 & Verifikasi Parameter Aktif

**Tujuan:** Mengaktifkan seluruh perubahan yang memerlukan *restart server* (`pg_hba.conf`, `shared_preload_libraries = 'passwordcheck'`, dan `max_connections = 50`).

*(Jalankan perintah restart pada **PowerShell Run as Administrator**:)*
```powershell
Restart-Service postgresql-x64-18
Get-Service postgresql-x64-18
```

Lalu verifikasi di PowerShell (saat menjalankan `psql` sekarang akan diminta password `postgres` karena aturan `scram-sha-256` sudah aktif!):
```powershell
& "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U postgres -d TrailGear_auth -c "
SHOW listen_addresses;
SHOW port;
SHOW max_connections;
SHOW shared_preload_libraries;
SHOW password_encryption;
"
```

**Hasil yang Diharapkan:** Service `postgresql-x64-18` berstatus `Running`, `max_connections = 50`, `shared_preload_libraries = passwordcheck`, `listen_addresses = localhost`, dan `psql` mewajibkan password (`scram-sha-256`).

> *[Tempel Screenshot: **Gambar 8.** Service `postgresql-x64-18` kembali `Running` dan parameter hardening aktif sesudah restart]*

---

## BAB IV. PENGUJIAN & HASIL (3 WAJIB MODUL + 5 PENGUJIAN TAMBAHAN)

### Pengujian 1 (Wajib Modul X #1) — Uji Pembatasan Akses & Login Tanpa Password / Dari Luar (Harus Gagal)

**Tujuan:** Membuktikan bahwa setelah hardening `pg_hba.conf` dan `listen_addresses = 'localhost'`, koneksi tanpa password yang valid (yang sebelumnya lolos karena `trust`) maupun akses dari alamat non-localhost kini **ditolak**.

#### 1A. Uji Login dengan Password Salah / Tanpa Kredensial Sah (`scram-sha-256`)
```powershell
# Coba masuk sebagai postgres dengan password kosong / salah -> HARUS DITOLAK:
$env:PGPASSWORD = "PasswordSalah123!"
& "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U postgres -d TrailGear_auth -c "SELECT 1;"
Remove-Item Env:\PGPASSWORD

# Coba masuk dengan role lama yang sudah dihapus (secure_user) -> HARUS DITOLAK:
$env:PGPASSWORD = "apa_saja"
& "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U secure_user -d TrailGear_auth -c "SELECT 1;"
Remove-Item Env:\PGPASSWORD
```

**Hasil yang Diharapkan:** Kedua percobaan ditolak dengan pesan `FATAL: password authentication failed for user "postgres"` dan `FATAL: password authentication failed for user "secure_user"`.

#### 1B. Verifikasi Port `5432` Tidak Mendengarkan di IP Jaringan Luar (`0.0.0.0`)
```powershell
Get-NetTCPConnection -LocalPort 5432 -State Listen | Format-Table LocalAddress, LocalPort, State, OwningProcess -AutoSize
```

**Hasil yang Diharapkan:** Hanya tampil alamat loopback **`127.0.0.1`** dan **`::1`** (tidak pernah `0.0.0.0` maupun IP WiFi/LAN PC), membuktikan akses remote fisik/jaringan tertutup total.

> *[Tempel Screenshot: **Gambar 9.** Penolakan autentikasi password salah / user terhapus & verifikasi socket hanya listen di loopback lokal]*

---

### Pengujian 2 (Wajib Modul X #2) — Cek User/Role yang Tersisa & *Least Privilege*

**Tujuan:** Memastikan seluruh akun tidak perlu (`normal_user`, `secure_user`) sudah bersih dan hanya tersisa role resmi beserta batasan hak akses dan kuota koneksinya.

```powershell
& "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U postgres -d TrailGear_auth -c "
SELECT rolname, rolsuper, rolcreaterole, rolcreatedb, rolcanlogin, rolconnlimit, rolvaliduntil
FROM pg_roles WHERE rolname NOT LIKE 'pg_%' ORDER BY rolname;
SELECT line_number, type, database, user_name, address, auth_method FROM pg_hba_file_rules;
"
```

**Hasil yang Diharapkan:**
- `normal_user` & `secure_user` sudah tidak ada (`5 rows` tersisa: `postgres`, 3 group role `NOLOGIN`, dan `tg_user`).
- `tg_user` menampilkan `rolsuper = f`, `rolcreaterole = f`, `rolcreatedb = f`, `rolconnlimit = 40`, dan `rolvaliduntil` terisi 90 hari ke depan.
- `pg_hba_file_rules` menampilkan aturan `scram-sha-256` untuk loopback dan `reject` untuk `0.0.0.0/0` & `::/0`.

> *[Tempel Screenshot: **Gambar 10.** Verifikasi akhir daftar role tersisa pada `pg_roles` dan aturan aktif `pg_hba_file_rules`]*

---

### Pengujian 3 (Wajib Modul X #3) — Uji Password Policy (`passwordcheck.dll` & Django)

**Tujuan:** Membuktikan bahwa kebijakan password kuat bekerja di level DBMS maupun level web TrailGear **tanpa meninggalkan role/user uji permanen**.

#### 3A. Uji `passwordcheck.dll` di PostgreSQL (`psql`)
```powershell
& "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U postgres -d TrailGear_auth -c "
-- 1. Password pendek (< 8 karakter) -> HARUS DITOLAK oleh passwordcheck:
CREATE ROLE uji_policy LOGIN PASSWORD '12345';
"
& "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U postgres -d TrailGear_auth -c "
-- 2. Password sama dengan username -> HARUS DITOLAK oleh passwordcheck:
CREATE ROLE uji_policy LOGIN PASSWORD 'uji_policy';
"
& "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U postgres -d TrailGear_auth -c "
-- 3. Password kuat diuji dalam transaksi ROLLBACK agar 0 sisa role dummy:
BEGIN;
CREATE ROLE uji_policy LOGIN PASSWORD 'Tg#StrongDB2026!';
SELECT current_timestamp AS password_kuat_diterima;
ROLLBACK;
"
```

**Hasil yang Diharapkan:**
- Uji 1 gagal: `ERROR: password is too short` / `DETAIL: password must be at least "passwordcheck.min_password_length" (8) bytes long`.
- Uji 2 gagal: `ERROR: password must not contain user name`.
- Uji 3 berhasil menerima `CREATE ROLE` lalu di-`ROLLBACK` sehingga database tetap bersih tanpa role dummy baru.

> *[Tempel Screenshot: **Gambar 11.** Pengujian `passwordcheck.dll` menolak password lemah & menerima password kuat dalam transaksi bersih]*

#### 3B. Uji Password Policy pada Halaman Register Web TrailGear
1. Jalankan server lokal di terminal terpisah:
   ```powershell
   cd d:\Nyoba
   .\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
   ```
2. Buka `http://127.0.0.1:8000/register/` di browser lalu isikan password lemah (mis. `password123`) tanpa menekan submit atau saat submit. Periksa checklist *Persyaratan Password* menolak karena kurang huruf kapital dan simbol. *(Tidak perlu menyelesaikan pembuatan akun baru agar `accounts_user` tetap bersih.)*

> *[Tempel Screenshot: **Gambar 12.** Penolakan password lemah oleh validator password di halaman `/register/` TrailGear]*

---

### Pengujian Tambahan 4 — Uji Penolakan Eskalasi Privilege pada Akun Aplikasi (`tg_user`)

**Tujuan:** Membuktikan bahwa setelah status `SUPERUSER` dicabut pada Langkah 5.2, koneksi `tg_user` tidak dapat membuat database liar, tidak dapat membuat role backdoor, dan tidak dapat menaikkan hak dirinya menjadi superuser.

```powershell
# Ganti sementara password dari .env atau masukkan password tg_user saat diminta psql:
& "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U tg_user -d TrailGear_auth -c "
CREATE DATABASE db_backdoor;
CREATE ROLE hacker_admin SUPERUSER LOGIN PASSWORD 'Hacker#123';
ALTER ROLE tg_user WITH SUPERUSER;
"
```

**Hasil yang Diharapkan:** Ketiga perintah **wajib gagal** dengan pesan:
- `ERROR: permission denied to create database`
- `ERROR: permission denied to create role`
- `ERROR: must be superuser to alter superuser roles`

> *[Tempel Screenshot: **Gambar 13.** Bukti `tg_user` ditolak melakukan eskalasi privilege (`CREATE DATABASE`, `CREATE ROLE`, `ALTER ROLE SUPERUSER`)]*

---

### Pengujian Tambahan 5 — Uji Proteksi *Append-Only* Tabel Audit (`accounts_securityevent`)

**Tujuan:** Membuktikan bahwa akun aplikasi `tg_user` dapat membaca (`SELECT`) log keamanan, tetapi **tidak dapat menghapus atau mengubah** catatan insiden keamanan di `accounts_securityevent`.

```powershell
& "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U tg_user -d TrailGear_auth -c "
SELECT count(*) AS jumlah_event_saat_ini FROM accounts_securityevent;
DELETE FROM accounts_securityevent;
UPDATE accounts_securityevent SET ip_address = '0.0.0.0';
DROP TABLE accounts_securityevent;
"
```

**Hasil yang Diharapkan:** Query `SELECT count(*)` berhasil menampilkan jumlah baris (mis. `57`), sedangkan `DELETE`, `UPDATE`, dan `DROP TABLE` seluruhnya ditolak dengan `ERROR: permission denied for table accounts_securityevent` dan `ERROR: must be owner of table accounts_securityevent`.

> *[Tempel Screenshot: **Gambar 14.** Penolakan `DELETE`, `UPDATE`, dan `DROP TABLE` oleh `tg_user` pada tabel `accounts_securityevent`]*

---

### Pengujian Tambahan 6 — Uji Enkripsi TLS Lokal (`ssl = on`) & Pembatasan Kuota Koneksi (`rolconnlimit = 40`)

**Tujuan:** Membuktikan bahwa meskipun berjalan di localhost Windows, PostgreSQL 18 mengenkripsi sesi melalui SSL/TLS (`pg_stat_ssl`) dan kuota koneksi `tg_user` dibatasi `40` dari `50` slot server.

```powershell
& "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U tg_user -d TrailGear_auth -c "
SELECT inet_client_addr(), ssl, version, cipher FROM pg_stat_ssl WHERE pid = pg_backend_pid();
SELECT rolname, rolconnlimit FROM pg_roles WHERE rolname = 'tg_user';
"
```

**Hasil yang Diharapkan:** Menampilkan `ssl = t` (`TLSv1.3`), serta `rolconnlimit = 40` (terhadap `max_connections = 50`).

> *[Tempel Screenshot: **Gambar 15.** Verifikasi sesi SSL `TLSv1.3` dan batas koneksi `rolconnlimit = 40` pada `tg_user`]*

---

### Pengujian Tambahan 7 — Verifikasi Integrasi di Dashboard Admin Security TrailGear (Memakai Akun `admin1` Eksisting)

**Tujuan:** Membuktikan bahwa setelah database di-hardening (`tg_user` menjadi non-superuser, `pg_hba.conf` memakai `scram-sha-256`, & `accounts_securityevent` *append-only*), aplikasi TrailGear tetap berjalan normal **dan** tabel *User Access Review (UAR)* di Dashboard Admin menampilkan `tg_user` sudah berstatus **`Sesuai Skema Least Privilege`**.

1. Pastikan `manage.py runserver 127.0.0.1:8000` berjalan tanpa error koneksi DB.
2. Buka `http://127.0.0.1:8000/login/` di browser lalu login menggunakan akun **`admin1`** yang sudah ada.
3. Buka **`http://127.0.0.1:8000/dashboard/admin/security/`**.
4. Gulir ke bagian **User Access Review (UAR) — Role Database PostgreSQL (`pg_roles`)**.

**Hasil yang Diharapkan:**
- Halaman termuat normal (event login baru tercatat di tabel `SecurityEvent`, membuktikan hak `INSERT` *append-only* `tg_user` bekerja).
- Pada tabel UAR role PostgreSQL, baris **`tg_user`** berstatus **`Sesuai Skema Least Privilege — MAINTAIN (Pertahankan)`** (tidak ada lagi temuan `Superuser DBMS` pada `tg_user`), dan `normal_user` / `secure_user` sudah tidak tampil.

> *[Tempel Screenshot: **Gambar 16.** Halaman `/dashboard/admin/security/` menampilkan `tg_user` berstatus *Least Privilege* dan event login tercatat normal pasca-hardening]*

---

## BAB V. ANALISIS (JAWABAN PERTANYAAN MODUL X)

1. **Apa tujuan hardening database?**
   - Hardening database bertujuan **memperkecil permukaan serangan (*attack surface*)** dengan menutup konfigurasi bawaan yang longgar sebelum sistem dipakai. Pada PostgreSQL proyek TrailGear, hardening memastikan: (a) tidak ada role sisa tak terpakai (`normal_user`, `secure_user`) atau hak default `PUBLIC` yang terbuka; (b) akun aplikasi (`tg_user`) mematuhi *Principle of Least Privilege* (`NOSUPERUSER`, *append-only* log audit); (c) autentikasi selalu terenkripsi (`scram-sha-256` + `passwordcheck.dll` + `VALID UNTIL` 90 hari); (d) ketersediaan server terjaga lewat batas `max_connections = 50` dan `CONNECTION LIMIT 40`; serta (e) port database hanya menerima koneksi terotorisasi dari loopback lokal (`listen_addresses = 'localhost'`, `pg_hba.conf` menolak host luar).

2. **Apa risiko jika database tidak di-hardening?**
   - **Akses tanpa password & pencurian data lokal (`trust`):** Sebelum di-hardening, aturan `trust` di `pg_hba.conf` mengizinkan proses/user mana pun di mesin lokal login sebagai superuser `postgres` tanpa password.
   - **Eskalasi hak akses penuh (*Full DB Takeover*):** Sebelum di-hardening, `tg_user` memiliki status `rolsuper = t` (`SUPERUSER`). Jika aplikasi memiliki celah injeksi atau kredensial bocor, penyerang dapat membuat database/role backdoor, membaca seluruh hash akun, hingga menghapus jejak log `accounts_securityevent`.
   - **Penggunaan password lemah & koneksi berlebih (DoS):** Tanpa `passwordcheck.dll` dan batas koneksi, kredensial lemah mudah ditebak dan lonjakan koneksi hingga `max_connections = 100` tanpa slot cadangan dapat memicu kegagalan memori atau mengunci DBA.

3. **Bagaimana hardening mencegah serangan?**
   - Hardening bekerja dengan pendekatan **Defense-in-Depth (Pertahanan Berlapis)**:
     - **Lapisan Jaringan & Autentikasi (`listen_addresses = 'localhost'`, `pg_hba.conf` `scram-sha-256` + `reject`):** Menutup akses jaringan dari luar mesin dan memaksa verifikasi *challenge-response* SCRAM-SHA-256 yang tahan penyadapan/*replay*, menghilangkan celah login tanpa password (`trust`).
     - **Lapisan Kredensial (`passwordcheck.dll` + `VALID UNTIL` + 8 Validator Django):** Menolak password pendek (`< 8` karakter) atau identik username sejak tahap pembuatan role maupun registrasi web, serta membatasi masa berlaku role `tg_user` maksimal 90 hari.
     - **Lapisan Otorisasi (`NOSUPERUSER NOCREATEDB NOCREATEROLE` + *Append-Only Audit*):** Membatasi dampak kerusakan (*blast radius*); sekalipun koneksi `tg_user` dipakai oleh kode berbahaya, engine PostgreSQL tetap menolak `CREATE DATABASE`, `CREATE ROLE`, serta `DELETE`/`UPDATE`/`DROP` pada `accounts_securityevent`.
     - **Lapisan Ketersediaan (`max_connections = 50`, `CONNECTION LIMIT 40`):** Menahan *connection exhaustion* aplikasi maksimal di angka 40 sehingga sisa 10 slot tetap aman bagi DBA `postgres` untuk investigasi dan pemulihan.

---

## BAB VI. INDIKATOR KEBERHASILAN

| No | Indikator Modul X | Bukti Implementasi di TrailGear (Windows + PostgreSQL 18) | Hasil |
| :-: | :--- | :--- | :---: |
| 1 | Menghapus user tidak diperlukan | `DROP ROLE IF EXISTS normal_user, secure_user;` & `REVOKE CREATE ON SCHEMA public FROM PUBLIC;` (tersisa `5` role resmi) | `[ ]` |
| 2 | Mengamankan akun root (`postgres` & `tg_user`) | `pg_hba.conf` mewajibkan `scram-sha-256` (menghapus `trust`), `tg_user` diturunkan ke `NOSUPERUSER NOCREATEDB NOCREATEROLE`, dan `accounts_securityevent` dikunci *append-only* | `[ ]` |
| 3 | Mengaktifkan password policy | `shared_preload_libraries = 'passwordcheck'`, `password_encryption = 'scram-sha-256'`, `VALID UNTIL` 90 hari, dan 8 validator Django | `[ ]` |
| 4 | Membatasi koneksi database | `max_connections = 50` di server + `ALTER ROLE tg_user CONNECTION LIMIT 40` | `[ ]` |
| 5 | Menonaktifkan akses remote | `listen_addresses = 'localhost'` (loopback `127.0.0.1` / `::1` saja) + `reject` eksplisit untuk `0.0.0.0/0` & `::/0` di `pg_hba.conf` | `[ ]` |
| 6 | Konfigurasi keamanan aktif | Service `postgresql-x64-18` berjalan normal pasca-restart, lolos Pengujian 1–7, dan terverifikasi di `/dashboard/admin/security/` | `[ ]` |
