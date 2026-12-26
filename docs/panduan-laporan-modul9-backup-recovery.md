# Panduan Eksekusi Mandiri & Draf Laporan Praktikum Modul IX: Backup & Recovery Secure Configuration — TrailGear Rent (Windows 11 + PostgreSQL 18)

> **Cara Menggunakan Dokumen Ini:**
> - Dokumen ini disusun siap pakai sesuai format **MODUL IX PRAKTIKUM — Backup & Recovery Secure Configuration** (Bab I s.d. Bab VI lengkap dengan **Tujuan**, **Penjelasan Teknis**, **Perintah PowerShell 5.1 Siap Salin**, **Hasil yang Diharapkan**, **Slot Screenshot `Gambar 1`–`Gambar 15`**, **Analisis**, dan **Indikator Keberhasilan**).
> - Fokus **100% pada lingkungan Windows Lokal** (`d:\Nyoba`, `D:\Apps\PostgreSQL18`, `127.0.0.1:5432`, `OpenSSL 3.5.2`) dan memakai database asli proyek **`TrailGear_auth`** (`18` tabel, `10238 kB`) sebagai sumber backup.
> - **Keamanan Eksekusi:** Seluruh simulasi kerusakan (`DELETE` & `DROP DATABASE`) dan pemulihan dijalankan pada database uji terisolasi **`TrailGear_recovery_test`**, sehingga database asli **`TrailGear_auth`** beserta seluruh hasil praktikum Modul VI–X tetap utuh 100%. Arsip backup disimpan di **`D:\TrailGear_Backups\modul9`** (di luar repo Git `d:\Nyoba`).
> - Jalankan perintah secara berurutan di satu jendela **Windows PowerShell**. Setiap slot **`[Tempel Screenshot: Gambar X]`** menandai momen tepat untuk mengambil gambar laporan.

---

## BAB I. TUJUAN & LINGKUP PRAKTIKUM

### 1. Tujuan Praktikum
1. Melakukan *backup* database PostgreSQL 18 proyek **TrailGear Rent** secara aman (format plain SQL, format custom terkompresi, serta *global roles*).
2. Melakukan *recovery* (*restore*) database secara penuh dari arsip *backup* yang telah dienkripsi dan diverifikasi integritasnya.
3. Memahami pentingnya integritas (*SHA-256*), kerahasiaan (*AES-256-CBC PBKDF2*), dan pembatasan izin berkas (*Windows ACL `icacls`*) pada *backup*.
4. Mencegah kehilangan data permanen akibat kesalahan operasional (*human error*), serangan *ransomware*, maupun kegagalan sistem, sekaligus memastikan kontrol *hardening* (*append-only* `accounts_securityevent` dan kepemilikan role `tg_user`) tetap terjaga pasca-*restore*.

### 2. Pemetaan Ruang Lingkup & Baseline Aktual (`127.0.0.1:5432`)

Modul IX menggunakan contoh sintaks **MySQL** (`backup_db` & `data_karyawan`), sedangkan proyek **TrailGear Rent** berjalan di atas **Django 6.1.3 + PostgreSQL 18.6 + OpenSSL 3.5.2**. Berikut pemetaan adaptasinya terhadap kondisi aktual database lokal:

| Langkah Modul IX (MySQL) | Adaptasi Ruang Lingkup TrailGear (PostgreSQL 18 + Windows 11) | Kondisi Baseline Aktual |
| :--- | :--- | :--- |
| **5.1 Membuat Database**<br>`CREATE DATABASE backup_db;` | Sumber backup: database asli **`TrailGear_auth`** (`18` tabel, `10238 kB`).<br>Target simulasi kerusakan & *recovery*: database uji **`TrailGear_recovery_test`** (`OWNER postgres`) agar `TrailGear_auth` asli tidak pernah di-`DROP`. | `TrailGear_auth`: `accounts_user=7`, `accounts_securityevent=0`, `catalog_category=23`, `catalog_product=156`, `catalog_inventory_log=168`, `rentals_rental_order=2`. |
| **5.2 Backup Database**<br>`mysqldump -u root -p ...` | 1. Backup role cluster: `pg_dumpall.exe --globals-only --no-role-passwords`<br>2. Full backup plain SQL: `pg_dump.exe --format=plain -f ...sql` (mempertahankan `OWNER TO` & `GRANT/REVOKE`)<br>3. Full backup custom binary terkompresi: `pg_dump.exe --format=custom -f ...dump` | `pg_dump (PostgreSQL) 18.6` dan `pg_dumpall.exe` tersedia di `D:\Apps\PostgreSQL18\bin\`. |
| **5.5 Backup Secure**<br>Folder terbatas, `zip`, `openssl enc -aes-256-cbc` | 1. Kunci folder `D:\TrailGear_Backups\modul9` dengan **`icacls`** (cabut *inheritance*, hanya user aktif + `SYSTEM`).<br>2. Kompresi `Compress-Archive` $\rightarrow$ `.zip`.<br>3. Enkripsi **`OpenSSL 3.5.2`** `enc -aes-256-cbc -pbkdf2 -iter 100000 -salt` $\rightarrow$ `.zip.enc`.<br>4. Hitung & simpan checksum **`SHA-256`** (`Get-FileHash`).<br>5. Hapus file plaintext `.sql` & `.zip` setelah enkripsi (*backup-at-rest* aman). | `OpenSSL 3.5.2` tersedia di `C:\Program Files\OpenSSL-Win64\bin\openssl.exe`. |
| **5.3 Simulasi Kerusakan**<br>`DROP DATABASE backup_db;` | Dijalankan pada **`TrailGear_recovery_test`**:<br>1. **Kerusakan Parsial:** `DELETE` data pesanan & produk.<br>2. **Kerusakan Total (*Disaster*):** `DROP DATABASE "TrailGear_recovery_test";`. | `TrailGear_auth` asli tidak tersentuh selama simulasi. |
| **5.4 Recovery Database**<br>`mysql -u root -p < backup_db.sql` | Verifikasi hash `SHA-256` file `.zip.enc` $\rightarrow$ dekripsi `openssl enc -d` $\rightarrow$ ekstrak `.zip` $\rightarrow$ `CREATE DATABASE "TrailGear_recovery_test" OWNER postgres;` $\rightarrow$ *restore* penuh dengan `psql.exe -v ON_ERROR_STOP=1` (+ uji alternatif `pg_restore.exe`). | Memverifikasi pemulihan penuh dari berkas terenkripsi, termasuk kepemilikan `postgres` & *append-only* `accounts_securityevent`. |

---

## BAB II. PERSIAPAN & CATATAN PENTING SEBELUM EKSEKUSI

1. **Buka 1 Jendela Windows PowerShell** (tidak wajib *Run as Administrator* karena folder `D:\TrailGear_Backups\modul9` berada di drive data `D:\`).
2. **Gunakan Akun Superuser `postgres` Saat Backup & Restore:**
   - Pada Modul X, role aplikasi `tg_user` sudah di-hardening menjadi `NOSUPERUSER NOCREATEDB` dan bukan pemilik `accounts_securityevent`. Oleh karena itu, proses *backup* & *restore* penuh wajib memakai akun DBA **`postgres`** (dengan password lokal yang Anda simpan secara aman), sedangkan aplikasi Django tetap memakai `tg_user`.
3. **Jangan Gunakan Redirect `>` pada `pg_dump` di PowerShell 5.1:**
   - Operator `>` di PowerShell 5.1 menulis encoding UTF-16/UTF-8 BOM yang dapat membuat `psql -f` gagal membaca baris pertama. Semua perintah pada panduan ini memakai flag resmi **`-f "<path>"`** agar output tetap UTF-8 murni tanpa BOM.
4. **Simpan File Backup di Luar Repositori Git:**
   - Direktori `D:\TrailGear_Backups\modul9` sengaja dipisahkan dari `d:\Nyoba` agar berkas `.zip`/`.enc`/`.dump` tidak berisiko ikut ter-commit ke Git.
5. **Siapkan Variabel Sesi PowerShell (Jalankan Sekali di Awal Sesi):**

```powershell
$PgBin     = "D:\Apps\PostgreSQL18\bin"
$Psql      = Join-Path $PgBin "psql.exe"
$PgDump    = Join-Path $PgBin "pg_dump.exe"
$PgDumpAll = Join-Path $PgBin "pg_dumpall.exe"
$PgRestore = Join-Path $PgBin "pg_restore.exe"
$OpenSSL   = "C:\Program Files\OpenSSL-Win64\bin\openssl.exe"
$BackupDir = "D:\TrailGear_Backups\modul9"
$WorkDir   = "D:\TrailGear_Backups\modul9_restore_tmp"

# Set password postgres lokal untuk sesi PowerShell ini (jangan hardcode di script, hapus di akhir sesi)
$env:PGPASSWORD = Read-Host -Prompt "Password postgres lokal" -AsSecureString | ForEach-Object { [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($_)) }
```

---

## BAB III. LANGKAH PRAKTIKUM DAN HASIL

### Langkah 5.0 — Audit Kondisi Awal (*Baseline Sebelum Backup*)

**Tujuan:** Mencatat kondisi aktual database **`TrailGear_auth`**, daftar seluruh tabel, jumlah baris tiap tabel penting, daftar role, kepemilikan & hak *append-only* `accounts_securityevent`, serta versi perkakas `pg_dump` dan `OpenSSL`.

**Penjelasan:** Data *baseline* ini menjadi pembanding objektif pada Bab IV (Pengujian) untuk membuktikan tidak ada satu pun tabel, baris data, atau aturan *hardening* yang hilang setelah proses *recovery*.

```powershell
& $PgDump --version
& $OpenSSL version

& $Psql -h 127.0.0.1 -p 5432 -U postgres -d TrailGear_auth -c "
SELECT current_database() AS db,
       current_setting('server_version') AS pg_ver,
       pg_size_pretty(pg_database_size('TrailGear_auth')) AS ukuran_db;
"

& $Psql -h 127.0.0.1 -p 5432 -U postgres -d TrailGear_auth -c "
SELECT 'accounts_user' AS tabel, count(*) AS jumlah_baris FROM accounts_user
UNION ALL SELECT 'accounts_securityevent', count(*) FROM accounts_securityevent
UNION ALL SELECT 'catalog_category', count(*) FROM catalog_category
UNION ALL SELECT 'catalog_product', count(*) FROM catalog_product
UNION ALL SELECT 'catalog_inventory_log', count(*) FROM catalog_inventory_log
UNION ALL SELECT 'rentals_rental_order', count(*) FROM rentals_rental_order
ORDER BY tabel;
"

& $Psql -h 127.0.0.1 -p 5432 -U postgres -d TrailGear_auth -c "
SELECT tablename, tableowner FROM pg_tables WHERE schemaname = 'public' AND tablename = 'accounts_securityevent';
SELECT grantee, table_name, string_agg(privilege_type, ', ' ORDER BY privilege_type) AS hak_akses
FROM information_schema.role_table_grants
WHERE table_schema = 'public' AND table_name = 'accounts_securityevent' AND grantee = 'tg_user'
GROUP BY grantee, table_name;
"
```

**Hasil yang Diharapkan:**
- `pg_dump (PostgreSQL) 18.6` dan `OpenSSL 3.5.2`.
- `TrailGear_auth` berukuran sekitar `10238 kB` dengan jumlah baris baseline: `accounts_user = 7`, `accounts_securityevent = 0`, `catalog_category = 23`, `catalog_product = 156`, `catalog_inventory_log = 168`, `rentals_rental_order = 2`.
- `accounts_securityevent` dimiliki oleh `postgres` dan hak `tg_user` adalah `INSERT, SELECT`.

> **[Tempel Screenshot: Gambar 1 — Kondisi Awal (Baseline) Database `TrailGear_auth`, Jumlah Baris, Hak Append-Only, dan Versi Tools]**

---

### Langkah 5.1 — Persiapan Direktori Backup Aman (*ACL Terbatas*) & Database Uji Recovery

**Tujuan:** Membuat direktori penyimpanan *backup* di luar proyek Git (`D:\TrailGear_Backups\modul9`), mengunci hak akses foldernya dengan Windows ACL (`icacls`), serta membuat database kosong **`TrailGear_recovery_test`** untuk ruang simulasi kerusakan dan *recovery*.

**Penjelasan:** Mengadaptasi Langkah 5.1 modul, kita tidak merusak `TrailGear_auth`, melainkan menyiapkan `TrailGear_recovery_test` (`OWNER postgres`) agar simulasi penghapusan data dan `DROP DATABASE` tetap nyata namun aman. Penguncian `icacls /inheritance:r` memutus pewarisan izin default Windows sehingga akun pengguna lokal lain di mesin tersebut tidak dapat membuka isi direktori backup.

```powershell
# 1. Buat direktori backup aman & folder kerja dekripsi sementara
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
New-Item -ItemType Directory -Force -Path $WorkDir   | Out-Null

# 2. Kunci izin direktori backup: cabut inheritance, hanya user aktif + SYSTEM yang memiliki akses penuh
icacls $BackupDir /inheritance:r /grant:r "$($env:USERNAME):(OI)(CI)F" "SYSTEM:(OI)(CI)F"
icacls $BackupDir

# 3. Buat database uji TrailGear_recovery_test (kosong) untuk skenario simulasi & recovery
& $Psql -h 127.0.0.1 -p 5432 -U postgres -d postgres -v ON_ERROR_STOP=1 -c "
DROP DATABASE IF EXISTS ""TrailGear_recovery_test"";
CREATE DATABASE ""TrailGear_recovery_test"" OWNER postgres;
"
& $Psql -h 127.0.0.1 -p 5432 -U postgres -d postgres -c "\l"
```

**Hasil yang Diharapkan:**
- `icacls` menampilkan hanya 2 entri izin pada `D:\TrailGear_Backups\modul9`: `<HOSTNAME>\<USERNAME>:(OI)(CI)(F)` dan `NT AUTHORITY\SYSTEM:(OI)(CI)(F)`.
- Daftar `\l` menampilkan `TrailGear_auth` dan `TrailGear_recovery_test` (keduanya `Owner = postgres`).

> **[Tempel Screenshot: Gambar 2 — Penguncian Folder Backup via `icacls` dan Pembuatan Database Uji `TrailGear_recovery_test`]**

---

### Langkah 5.2 — Full Backup Database (Plain SQL, Custom Binary `-Fc`, & Global Roles)

**Tujuan:** Membuat tiga artefak *backup* penuh dari **`TrailGear_auth`**:
1. **Plain SQL (`trailgear_full.sql`)** — berisi skema, data, `OWNER TO`, dan `GRANT/REVOKE` (termasuk aturan *append-only*).
2. **Custom Binary Terkompresi (`trailgear_full.dump`)** — format biner terkompresi native PostgreSQL untuk *restore* cepat/selektif lewat `pg_restore`.
3. **Cluster Global Roles (`trailgear_globals_roles.sql`)** — mencatat definisi role cluster (`tg_user`, `role_auditor_db`, `role_customer_db`, `role_kasir_db`) tanpa menyertakan hash password (`--no-role-passwords`).

**Penjelasan:** Di PostgreSQL, `pg_dump` hanya mencadangkan satu database dan **tidak** mengekspor `CREATE ROLE` karena role berada pada level cluster. Memadukan `pg_dump` + `pg_dumpall --globals-only` memastikan pemulihan tetap bisa dilakukan di server baru yang masih kosong.

```powershell
$Stamp      = Get-Date -Format "yyyyMMdd_HHmmss"
$SqlFile    = Join-Path $BackupDir "trailgear_full_$Stamp.sql"
$DumpFile   = Join-Path $BackupDir "trailgear_full_$Stamp.dump"
$GlobalFile = Join-Path $BackupDir "trailgear_globals_roles_$Stamp.sql"

# 1. Full backup format plain SQL (mempertahankan OWNER & GRANT/REVOKE)
& $PgDump -h 127.0.0.1 -p 5432 -U postgres --format=plain --encoding=UTF8 -f $SqlFile TrailGear_auth

# 2. Full backup format custom binary terkompresi (-Fc)
& $PgDump -h 127.0.0.1 -p 5432 -U postgres --format=custom --compress=9 --encoding=UTF8 -f $DumpFile TrailGear_auth

# 3. Backup metadata global roles (tanpa hash password)
& $PgDumpAll -h 127.0.0.1 -p 5432 -U postgres --globals-only --no-role-passwords -f $GlobalFile

# Cek hasil & bandingkan ukuran file plain vs custom terkompresi
Get-ChildItem $BackupDir | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize
```

**Hasil yang Diharapkan:**
- Ketiga file terbentuk tanpa pesan error (`$LASTEXITCODE = 0`).
- Ukuran `trailgear_full_<timestamp>.dump` (`-Fc`) jauh lebih kecil dibanding `trailgear_full_<timestamp>.sql` karena kompresi internal PostgreSQL.

> **[Tempel Screenshot: Gambar 3 — Eksekusi `pg_dump` (Plain & Custom) serta `pg_dumpall --globals-only` dan Perbandingan Ukuran File]**

---

### Langkah 5.5 — Backup Secure (Kompresi ZIP, Enkripsi OpenSSL AES-256-CBC PBKDF2, Checksum SHA-256, & Hapus Plaintext)

*(Catatan urutan: Langkah 5.5 dijalankan **sebelum** simulasi kerusakan 5.3 agar pada Langkah 5.4 kita langsung membuktikan recovery penuh dari arsip backup yang sudah terenkripsi dan terverifikasi integritasnya.)*

**Tujuan:** Mengamankan berkas backup *at-rest* dengan kompresi `.zip`, enkripsi simetris **`AES-256-CBC`** berbasis **`PBKDF2` (`100.000` iterasi + `salt`)**, pencatatan checksum **`SHA-256`**, dan penghapusan salinan plaintext `.sql` & `.zip` dari direktori backup.

**Penjelasan:** Flag `-pbkdf2 -iter 100000 -salt` pada OpenSSL 3.5.2 menggantikan *key derivation* lama (`EVP_BytesToKey`) yang rentan *brute-force*. Passphrase dikirim melalui variabel lingkungan (`-pass env:BACKUP_PASS`) agar tidak terbaca di daftar argumen proses.

```powershell
$ZipFile  = Join-Path $BackupDir "trailgear_backup_$Stamp.zip"
$EncFile  = "$ZipFile.enc"
$HashFile = Join-Path $BackupDir "trailgear_backup_$Stamp.sha256.txt"

# 1. Kompres plain SQL + global roles ke dalam 1 arsip ZIP
Compress-Archive -Path $SqlFile, $GlobalFile -DestinationPath $ZipFile -CompressionLevel Optimal -Force

# 2. Enkripsi arsip ZIP menggunakan OpenSSL AES-256-CBC + PBKDF2 (100.000 iterasi) + salt
$env:BACKUP_PASS = "<PASSPHRASE_BACKUP_KUAT>"
& $OpenSSL enc -aes-256-cbc -pbkdf2 -iter 100000 -salt -in $ZipFile -out $EncFile -pass env:BACKUP_PASS

# 3. Enkripsi juga arsip custom binary (.dump) agar tidak ada salinan DB plaintext tersisa
$EncDumpFile = "$DumpFile.enc"
& $OpenSSL enc -aes-256-cbc -pbkdf2 -iter 100000 -salt -in $DumpFile -out $EncDumpFile -pass env:BACKUP_PASS

# 4. Hitung & simpan checksum SHA-256 sebelum plaintext dihapus
$Hashes = @(
    (Get-FileHash -Algorithm SHA256 -Path $SqlFile),
    (Get-FileHash -Algorithm SHA256 -Path $ZipFile),
    (Get-FileHash -Algorithm SHA256 -Path $EncFile),
    (Get-FileHash -Algorithm SHA256 -Path $EncDumpFile)
)
$Hashes | ForEach-Object { "$($_.Hash)  $(Split-Path $_.Path -Leaf)" } | Set-Content -Path $HashFile -Encoding ascii

# 5. Hapus seluruh berkas plaintext (.sql, .zip, .dump) dari folder penyimpanan backup
Remove-Item -Path $SqlFile, $GlobalFile, $ZipFile, $DumpFile -Force

# 6. Tampilkan isi folder backup akhir & isi manifest SHA-256
Get-ChildItem $BackupDir | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize
Get-Content $HashFile
```

**Hasil yang Diharapkan:**
- Folder `D:\TrailGear_Backups\modul9` **hanya** menyimpan 3 berkas aman: `trailgear_backup_<timestamp>.zip.enc`, `trailgear_full_<timestamp>.dump.enc`, dan `trailgear_backup_<timestamp>.sha256.txt` — **0 berkas `.sql` atau `.zip` plaintext tersisa**.
- Manifest `.sha256.txt` menampilkan hash 64 karakter heksadesimal untuk tiap arsip.

> **[Tempel Screenshot: Gambar 4 — Proses Kompresi ZIP, Enkripsi OpenSSL AES-256-CBC PBKDF2, Manifest SHA-256, dan Penghapusan Plaintext]**

---

### Langkah 5.3 — Simulasi Kerusakan Database (Data Terhapus & `DROP DATABASE`)

**Tujuan:** Mensimulasikan skenario insiden sesuai modul: (a) penghapusan data operasional (*human error* / serangan) dan (b) kehilangan database total (`DROP DATABASE`) pada **`TrailGear_recovery_test`**.

**Penjelasan:** Pertama kita isi `TrailGear_recovery_test` terlebih dahulu (dari salinan hasil dekripsi sementara) agar keadaannya mencerminkan database aktif perusahaan, lalu kita jalankan simulasi kerusakan parsial (`DELETE`) dan kerusakan total (`DROP DATABASE`).

#### 5.3.1 Isi awal `TrailGear_recovery_test` (simulasi kondisi normal sebelum insiden)
```powershell
# Dekripsi sementara untuk mengisi kondisi awal database simulasi
$InitZip = Join-Path $WorkDir "init.zip"
& $OpenSSL enc -d -aes-256-cbc -pbkdf2 -iter 100000 -in $EncFile -out $InitZip -pass env:BACKUP_PASS
Expand-Archive -Path $InitZip -DestinationPath $WorkDir -Force
$InitSql = (Get-ChildItem $WorkDir -Filter "trailgear_full_*.sql" | Select-Object -First 1).FullName

& $Psql -h 127.0.0.1 -p 5432 -U postgres -d TrailGear_recovery_test -v ON_ERROR_STOP=1 -q -f $InitSql

# Pastikan data simulasi terisi penuh (156 produk, 2 pesanan) lalu bersihkan folder kerja sementara
& $Psql -h 127.0.0.1 -p 5432 -U postgres -d TrailGear_recovery_test -c "
SELECT (SELECT count(*) FROM catalog_product) AS produk,
       (SELECT count(*) FROM rentals_rental_order) AS pesanan,
       (SELECT count(*) FROM accounts_user) AS users;
"
Remove-Item "$WorkDir\*" -Force -Recurse
```

#### 5.3.2 Simulasi Kerusakan 1 — Data Terhapus (Insiden Operasional)
```powershell
& $Psql -h 127.0.0.1 -p 5432 -U postgres -d TrailGear_recovery_test -v ON_ERROR_STOP=1 -c "
DELETE FROM rentals_rental_order_item;
DELETE FROM rentals_rental_order;
DELETE FROM catalog_inventory_log;
DELETE FROM catalog_product;
SELECT (SELECT count(*) FROM catalog_product) AS produk_tersisa,
       (SELECT count(*) FROM rentals_rental_order) AS pesanan_tersisa;
"
```

**Hasil yang Diharapkan:** `produk_tersisa = 0` dan `pesanan_tersisa = 0` (seluruh data katalog & transaksi di database simulasi musnah).

> **[Tempel Screenshot: Gambar 5 — Simulasi Kerusakan Parsial (`DELETE` Produk & Pesanan hingga 0 Baris pada `TrailGear_recovery_test`)]**

#### 5.3.3 Simulasi Kerusakan 2 — Database Musnah (`DROP DATABASE`)
```powershell
& $Psql -h 127.0.0.1 -p 5432 -U postgres -d postgres -v ON_ERROR_STOP=1 -c "
SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'TrailGear_recovery_test' AND pid <> pg_backend_pid();
DROP DATABASE ""TrailGear_recovery_test"";
"
& $Psql -h 127.0.0.1 -p 5432 -U postgres -d postgres -c "\l"
```

**Hasil yang Diharapkan:** Output `DROP DATABASE`, dan pada daftar `\l` database `TrailGear_recovery_test` sudah hilang total (sementara `TrailGear_auth` asli tetap aman).

> **[Tempel Screenshot: Gambar 6 — Simulasi Kerusakan Total (`DROP DATABASE "TrailGear_recovery_test"`) dan Bukti Hilang dari `\l`]**

---

### Langkah 5.4 — Recovery Database dari Arsip Terenkripsi (Verifikasi SHA-256 $\rightarrow$ Dekripsi $\rightarrow$ Restore)

**Tujuan:** Memulihkan `TrailGear_recovery_test` secara menyeluruh dari berkas terenkripsi `.zip.enc` yang tersimpan di `D:\TrailGear_Backups\modul9`, dengan mendahului langkah validasi integritas `SHA-256`.

#### 5.4.1 Verifikasi Integritas SHA-256 Sebelum Restore
```powershell
$ExpectedEncHash = (Select-String -Path $HashFile -Pattern ([regex]::Escape((Split-Path $EncFile -Leaf)))).Line.Split(" ")[0]
$ActualEncHash   = (Get-FileHash -Algorithm SHA256 -Path $EncFile).Hash

Write-Output "Expected SHA-256 : $ExpectedEncHash"
Write-Output "Actual   SHA-256 : $ActualEncHash"
Write-Output ("Integrity Status : " + $(if ($ExpectedEncHash -eq $ActualEncHash) { "VALID (MATCH)" } else { "CORRUPTED / TAMPERED!" }))
```

**Hasil yang Diharapkan:** `Integrity Status : VALID (MATCH)`.

> **[Tempel Screenshot: Gambar 7 — Verifikasi Integritas Checksum SHA-256 File Terenkripsi Sebelum Proses Recovery]**

#### 5.4.2 Dekripsi, Ekstrak, Buat Ulang Database, & Restore via `psql`
```powershell
$RestoredZip = Join-Path $WorkDir "restored.zip"

# 1. Dekripsi berkas .zip.enc menggunakan passphrase sah
& $OpenSSL enc -d -aes-256-cbc -pbkdf2 -iter 100000 -in $EncFile -out $RestoredZip -pass env:BACKUP_PASS

# 2. Ekstrak file SQL dari arsip ZIP
Expand-Archive -Path $RestoredZip -DestinationPath $WorkDir -Force
$RestoredSql = (Get-ChildItem $WorkDir -Filter "trailgear_full_*.sql" | Select-Object -First 1).FullName

# 3. Verifikasi SHA-256 file .sql hasil dekripsi terhadap manifest awal
$ExpectedSqlHash = (Select-String -Path $HashFile -Pattern ([regex]::Escape((Split-Path $RestoredSql -Leaf)))).Line.Split(" ")[0]
$ActualSqlHash   = (Get-FileHash -Algorithm SHA256 -Path $RestoredSql).Hash
Write-Output ("SQL Plaintext Hash Match: " + ($ExpectedSqlHash -eq $ActualSqlHash))

# 4. Buat ulang database kosong & jalankan restore penuh (berhenti langsung bila ada error)
& $Psql -h 127.0.0.1 -p 5432 -U postgres -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE ""TrailGear_recovery_test"" OWNER postgres;"
& $Psql -h 127.0.0.1 -p 5432 -U postgres -d TrailGear_recovery_test -v ON_ERROR_STOP=1 -q -f $RestoredSql

# 5. Bersihkan file plaintext sementara hasil dekripsi segera setelah restore selesai
Remove-Item "$WorkDir\*" -Force -Recurse
```

**Hasil yang Diharapkan:**
- `SQL Plaintext Hash Match: True`.
- `CREATE DATABASE` berhasil dan `psql -f` selesai dengan exit code `0` tanpa error.

> **[Tempel Screenshot: Gambar 8 — Dekripsi OpenSSL, Validasi Hash SQL, `CREATE DATABASE`, dan Eksekusi Restore Penuh via `psql`]**

#### 5.4.3 Demonstrasi Restore Alternatif Menggunakan Format Custom Binary (`pg_restore`)
```powershell
$RestoredDump = Join-Path $WorkDir "restored.dump"
& $OpenSSL enc -d -aes-256-cbc -pbkdf2 -iter 100000 -in $EncDumpFile -out $RestoredDump -pass env:BACKUP_PASS

# Tampilkan daftar isi arsip custom binary (-l) tanpa mengekstrak plaintext SQL ke disk
& $PgRestore -l $RestoredDump | Select-Object -First 25

# Uji restore bersih (--clean --if-exists) ke TrailGear_recovery_test
& $PgRestore -h 127.0.0.1 -p 5432 -U postgres -d TrailGear_recovery_test --clean --if-exists $RestoredDump
Remove-Item $RestoredDump -Force
```

**Hasil yang Diharapkan:** `pg_restore -l` menampilkan TOC (*Table of Contents*) seluruh objek database, dan `pg_restore --clean --if-exists` memulihkan `TrailGear_recovery_test` tanpa error.

> **[Tempel Screenshot: Gambar 9 — Inspeksi TOC & Uji Restore Format Custom Binary Menggunakan `pg_restore`]**

---

## BAB IV. PENGUJIAN & VERIFIKASI KEAMANAN

### Uji 1 (Wajib Modul #1 & #2) — Komparasi Data 1:1 Sebelum Backup vs Sesudah Recovery

**Tujuan:** Memastikan seluruh 18 tabel dan jumlah baris pada `TrailGear_recovery_test` hasil *recovery* identik 100% dengan `TrailGear_auth` asli.

```powershell
$CompareQuery = @"
SELECT 'total_tables' AS metrik, count(*)::text AS nilai FROM information_schema.tables WHERE table_schema = 'public'
UNION ALL SELECT 'accounts_user', count(*)::text FROM accounts_user
UNION ALL SELECT 'accounts_securityevent', count(*)::text FROM accounts_securityevent
UNION ALL SELECT 'catalog_category', count(*)::text FROM catalog_category
UNION ALL SELECT 'catalog_product', count(*)::text FROM catalog_product
UNION ALL SELECT 'catalog_inventory_log', count(*)::text FROM catalog_inventory_log
UNION ALL SELECT 'rentals_rental_order', count(*)::text FROM rentals_rental_order
UNION ALL SELECT 'sample_admin', username || ' (' || email || ')' FROM accounts_user WHERE username = 'admin1'
ORDER BY metrik;
"@

Write-Output "=== SUMBER ASLI: TrailGear_auth ==="
& $Psql -h 127.0.0.1 -p 5432 -U postgres -d TrailGear_auth -c $CompareQuery

Write-Output "=== HASIL RECOVERY: TrailGear_recovery_test ==="
& $Psql -h 127.0.0.1 -p 5432 -U postgres -d TrailGear_recovery_test -c $CompareQuery
```

**Hasil yang Diharapkan:** Seluruh nilai (`total_tables = 18`, `accounts_user = 7`, `catalog_category = 23`, `catalog_product = 156`, `catalog_inventory_log = 168`, `rentals_rental_order = 2`, serta baris `admin1`) **identik 100%** antara kedua database.

> **[Tempel Screenshot: Gambar 10 — Perbandingan 1:1 Jumlah Tabel, Jumlah Baris, dan Sampel Data Asli vs Hasil Recovery]**

---

### Uji 2 (Keamanan) — Verifikasi Kepemilikan & Hak *Append-Only* Pasca-Restore

**Tujuan:** Memastikan *recovery* tidak merusak *hardening* Modul X: tabel `accounts_securityevent` di `TrailGear_recovery_test` harus tetap dimiliki `postgres`, dan `tg_user` hanya memiliki `INSERT, SELECT` (percobaan `DELETE` tetap ditolak).

```powershell
& $Psql -h 127.0.0.1 -p 5432 -U postgres -d TrailGear_recovery_test -c "
SELECT tablename, tableowner FROM pg_tables WHERE schemaname = 'public' AND tablename = 'accounts_securityevent';
SELECT grantee, table_name, string_agg(privilege_type, ', ' ORDER BY privilege_type) AS hak_akses
FROM information_schema.role_table_grants
WHERE table_schema = 'public' AND table_name = 'accounts_securityevent' AND grantee = 'tg_user'
GROUP BY grantee, table_name;
"

# Uji negatif: tg_user mencoba menghapus data accounts_securityevent di DB hasil recovery (harus ditolak)
& $Psql -h 127.0.0.1 -p 5432 -U postgres -d TrailGear_recovery_test -c "
SET ROLE tg_user;
DELETE FROM accounts_securityevent;
"
```

**Hasil yang Diharapkan:**
- `tableowner = postgres`, `hak_akses = INSERT, SELECT`.
- Perintah `DELETE` oleh `tg_user` gagal dengan **`ERROR: permission denied for table accounts_securityevent`**.

> **[Tempel Screenshot: Gambar 11 — Verifikasi Kepemilikan `postgres` dan Penolakan `DELETE` (`permission denied`) pada `accounts_securityevent` Pasca-Restore]**

---

### Uji 3 (Keamanan) — Uji Penolakan Dekripsi dengan Password Salah

**Tujuan:** Membuktikan bahwa pihak tidak berwenang yang mencuri file `*.zip.enc` tetap tidak dapat membaca isi database tanpa *passphrase* enkripsi yang sah.

```powershell
$WrongOut = Join-Path $WorkDir "wrong_decrypt.zip"
$env:WRONG_PASS = "PasswordNgawur123!"
& $OpenSSL enc -d -aes-256-cbc -pbkdf2 -iter 100000 -in $EncFile -out $WrongOut -pass env:WRONG_PASS
Write-Output "ExitCode OpenSSL (harus bukan 0): $LASTEXITCODE"
Remove-Item Env:\WRONG_PASS -ErrorAction SilentlyContinue
Remove-Item $WrongOut -ErrorAction SilentlyContinue
```

**Hasil yang Diharapkan:** OpenSSL menolak dengan error **`bad decrypt`** dan `ExitCode` bernilai **`1`**.

> **[Tempel Screenshot: Gambar 12 — Penolakan Dekripsi OpenSSL (`bad decrypt`) Saat Memakai Passphrase Salah]**

---

### Uji 4 (Keamanan) — Simulasi *Tampering* (Modifikasi 1 Byte) & Deteksi Integritas SHA-256

**Tujuan:** Membuktikan bahwa manipulasi sekecil **1 byte** (misalnya oleh *malware* / kerusakan disk / *bit-rot*) pada arsip backup terenkripsi langsung terdeteksi oleh verifikasi `SHA-256` sebelum proses *restore*.

```powershell
$TamperedEnc = Join-Path $WorkDir "tampered_copy.zip.enc"
Copy-Item -Path $EncFile -Destination $TamperedEnc -Force

# Ubah 1 byte di tengah file salinan (tidak menyentuh file asli)
$Bytes = [System.IO.File]::ReadAllBytes($TamperedEnc)
$Bytes[64] = $Bytes[64] -bxor 0xFF
[System.IO.File]::WriteAllBytes($TamperedEnc, $Bytes)

$OrigHash    = (Get-FileHash -Algorithm SHA256 -Path $EncFile).Hash
$TamperHash  = (Get-FileHash -Algorithm SHA256 -Path $TamperedEnc).Hash

Write-Output "Hash Asli      : $OrigHash"
Write-Output "Hash Tampered  : $TamperHash"
Write-Output ("Deteksi Tamper : " + $(if ($OrigHash -ne $TamperHash) { "TERDETEKSI (HASH BERBEDA — RESTORE DIBATALKAN)" } else { "GAGAL" }))

# Coba dekripsi file yang dimodifikasi
$TamperZip = Join-Path $WorkDir "tampered.zip"
& $OpenSSL enc -d -aes-256-cbc -pbkdf2 -iter 100000 -in $TamperedEnc -out $TamperZip -pass env:BACKUP_PASS
Write-Output "ExitCode Dekripsi File Tampered: $LASTEXITCODE"
Remove-Item $TamperedEnc, $TamperZip -ErrorAction SilentlyContinue
```

**Hasil yang Diharapkan:** Hash `SHA-256` berubah total (*avalanche effect*), menampilkan **`TERDETEKSI (HASH BERBEDA — RESTORE DIBATALKAN)`**, dan bila dipaksa dekripsi/ekstrak akan gagal validasi integritas.

> **[Tempel Screenshot: Gambar 13 — Simulasi Modifikasi 1 Byte (*Tampering*) Terdeteksi Langsung oleh SHA-256]**

---

### Uji 5 (Keamanan) — Verifikasi Izin Folder (`icacls`) & Ketiadaan File Plaintext

**Tujuan:** Memastikan direktori `D:\TrailGear_Backups\modul9` tidak memiliki file `.sql`/`.zip` mentah dan izin foldernya tetap terkunci.

```powershell
Write-Output "=== ISI FOLDER BACKUP AMAN ==="
Get-ChildItem $BackupDir | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize

Write-Output "=== VERIFIKASI ACL WINDOWS ==="
icacls $BackupDir

Write-Output "=== CEK FILE PLAINTEXT (.sql / .zip) ==="
$PlainLeft = Get-ChildItem $BackupDir -Include *.sql, *.zip, *.dump -Recurse
Write-Output ("Jumlah file plaintext tersisa (harus 0): " + ($PlainLeft | Measure-Object).Count)
```

**Hasil yang Diharapkan:** `Jumlah file plaintext tersisa (harus 0): 0`, dan `icacls` hanya menampilkan user aktif + `SYSTEM`.

> **[Tempel Screenshot: Gambar 14 — Verifikasi Akhir Folder Backup Aman (0 File Plaintext & ACL Terbatas)]**

---

### Uji 6 — Pembersihan Database Uji & Verifikasi Aplikasi TrailGear Rent Tetap Normal

**Tujuan:** Menghapus database simulasi `TrailGear_recovery_test`, membersihkan variabel sensitif dari memori PowerShell, dan membuktikan bahwa aplikasi Django lokal (`TrailGear_auth`) tetap sehat 100%.

```powershell
# 1. Hapus database sementara & folder kerja tmp
& $Psql -h 127.0.0.1 -p 5432 -U postgres -d postgres -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS ""TrailGear_recovery_test"";"
Remove-Item -Path $WorkDir -Recurse -Force -ErrorAction SilentlyContinue

# 2. Hapus variabel password dari sesi PowerShell
Remove-Item Env:\PGPASSWORD -ErrorAction SilentlyContinue
Remove-Item Env:\BACKUP_PASS -ErrorAction SilentlyContinue

# 3. Verifikasi aplikasi Django TrailGear Rent terhadap TrailGear_auth asli
cd d:\Nyoba
& d:\Nyoba\.venv\Scripts\python.exe d:\Nyoba\manage.py check
git status --short
```

**Hasil yang Diharapkan:**
- `DROP DATABASE` berhasil (`TrailGear_auth` asli tetap utuh).
- `manage.py check` menghasilkan `System check identified no issues (0 silenced)`.
- Tidak ada berkas backup (`.sql`/`.zip`/`.enc`) yang mengotori repositori `d:\Nyoba`.

> **[Tempel Screenshot: Gambar 15 — Pembersihan Database Uji dan Verifikasi `manage.py check` TrailGear Rent Tetap Normal]**

---

## BAB V. PEMBAHASAN ANALISIS

### 1. Mengapa *backup* database penting?
Pada aplikasi **TrailGear Rent**, database `TrailGear_auth` menyimpan aset bisnis dan bukti kepatuhan yang tidak dapat dibuat ulang dari kode sumber:
- **Kelangsungan Operasional Transaksi:** Data pelanggan (`accounts_user`), pesanan aktif dan nominal sewa (`rentals_rental_order`, `rentals_rental_order_item`), serta posisi ketersediaan stok & riwayat pergerakannya (`catalog_product`, `catalog_inventory_log`). Tanpa *backup*, kesalahan perintah `DELETE`/`DROP` atau kerusakan disk membuat toko kehilangan catatan alat apa saja yang sedang dipinjam dan siapa peminjamnya.
- **Pemulihan dari Serangan *Ransomware* & Kegagalan Sistem:** Jika sistem operasi, *storage*, atau DBMS terenkripsi oleh *ransomware* atau korup saat *crash*, *backup* terverifikasi adalah satu-satunya mekanisme untuk memenuhi target *Recovery Point Objective* (RPO) dan *Recovery Time Objective* (RTO).
- **Kepatuhan Audit & Forensik:** Tabel `accounts_securityevent` merupakan catatan audit trail *append-only* untuk investigasi insiden keamanan (Modul VIII & X); *backup* memastikan rekam jejak forensik tidak ikut hilang saat terjadi kegagalan perangkat keras.

### 2. Apa risiko jika file *backup* tidak diamankan?
File *backup* plaintext (`.sql` atau `.dump` tanpa enkripsi) pada hakikatnya adalah **salinan penuh seluruh rahasia database dalam satu berkas portabel** yang melewati seluruh lapisan kontrol akses DBMS (`pg_hba.conf`, TLS, *Least Privilege*, dan *append-only*):
- **Kebocoran Data Pribadi (PII):** Di TrailGear Rent, tabel `rentals_rental_order` memuat nama lengkap, nomor HP, serta **16 digit NIK KTP** penyewa (`id_card_number`), dan `accounts_user` memuat email, alamat, serta hash password PBKDF2-SHA256.
- **Pembajakan Sesi Aktif:** Tabel `django_session` menyimpan data sesi server-side; kebocoran *backup* mentah berisiko membuka peluang *session hijacking* selama sesi belum kedaluwarsa.
- **Risiko *Tampering* & Penghapusan oleh *Ransomware*:** Jika file *backup* diletakkan di folder publik, di dalam repositori Git, atau dengan izin tulis bebas tanpa verifikasi *checksum*, penyerang dapat menyisipkan akun admin palsu ke dalam file `.sql` (serangan *poisoned restore*) atau menghapus/mengenkripsi *backup* bersamaan dengan database utama.

### 3. Bagaimana cara melindungi file *backup* secara menyeluruh?
Perlindungan *backup* menerapkan prinsip *Defense-in-Depth* (yang seluruh fondasinya diuji pada praktikum ini):
1. **Enkripsi *At-Rest* Kuat:** Enkripsi arsip sebelum disimpan memakai `AES-256-CBC` dengan *key derivation* `PBKDF2` (`-iter 100000 -salt`) — atau *authenticated encryption* seperti `age`/GPG — lalu segera hapus file `.sql`/`.zip` plaintext dari disk.
2. **Pembatasan Izin Sistem Operasi (*Least Privilege* Berkas):** Simpan di luar direktori web/repositori Git dan kunci aksesnya memakai Windows ACL (`icacls /inheritance:r`) atau `chmod 700` (folder) & `chmod 600` (berkas) di Linux (`vm-db`).
3. **Verifikasi Integritas (*Checksum*):** Simpan hash `SHA-256` di manifest terpisah dan wajib validasi kesesuaian hash sebelum menjalankan *restore* guna mendeteksi *tampering* maupun korup media.
4. **Pemisahan Kunci (*Key Management*):** *Passphrase* enkripsi tidak pernah disimpan di dalam folder yang sama dengan file `.enc`, tidak di-hardcode di repositori Git, dan tidak dikirim lewat argumen CLI plaintext.
5. **Strategi 3-2-1 & Uji *Restore* Berkala:** Simpan minimal **3** salinan data pada **2** media berbeda dengan **1** salinan *offsite*/*offline* (tahan *ransomware*), serta lakukan *restore drill* berkala ke database terisolasi (`TrailGear_recovery_test`) karena *backup* yang tidak pernah diuji *restore*-nya belum terbukti dapat menyelamatkan sistem.

---

## BAB VI. INDIKATOR KEBERHASILAN MODUL IX

| No | Indikator | Bukti Screenshot & Verifikasi | Hasil |
| :---: | :--- | :--- | :---: |
| 1 | Melakukan backup database | **Gambar 1, Gambar 3** (`pg_dump` plain SQL, `pg_dump -Fc` custom binary, & `pg_dumpall --globals-only` dari `TrailGear_auth`) | `[ ]` |
| 2 | Membuat file backup | **Gambar 3, Gambar 4** (`trailgear_backup_*.zip.enc`, `trailgear_full_*.dump.enc`, dan manifest `*.sha256.txt` di `D:\TrailGear_Backups\modul9`) | `[ ]` |
| 3 | Melakukan recovery database | **Gambar 5, Gambar 6, Gambar 7, Gambar 8, Gambar 9** (simulasi `DELETE` + `DROP DATABASE`, cek SHA-256, dekripsi OpenSSL, restore via `psql` & `pg_restore`) | `[ ]` |
| 4 | Data berhasil dipulihkan | **Gambar 10, Gambar 11, Gambar 15** (komparasi 1:1 `18` tabel & seluruh baris identik dengan `TrailGear_auth` asli + hak *append-only* `accounts_securityevent` tetap utuh) | `[ ]` |
| 5 | Menerapkan backup secure | **Gambar 2, Gambar 4, Gambar 12, Gambar 13, Gambar 14** (`icacls` folder terbatas, kompresi ZIP, enkripsi AES-256-CBC PBKDF2, uji password salah `bad decrypt`, uji *tampering* 1 byte SHA-256, dan 0 plaintext tersisa) | `[ ]` |
