# Peta Bukti Screenshot — Modul X: Hardening Database (`Gambar 1` s.d. `Gambar 16`)

Dokumen ini memetakan **1-ke-1** setiap slot screenshot di [panduan-laporan-modul10-hardening-db.md](../docs/panduan-laporan-modul10-hardening-db.md) ke skrip interaktif [`demo_ss_modul10.ps1`](demo_ss_modul10.ps1) dan file rekaman nyata di folder `praktikum_modul10\`.

---

## Cara Menjalankan Skrip untuk Screenshot Langsung di PowerShell Asli

Buka **PowerShell** di `d:\Nyoba`:

1. **Mode satu-per-satu (layar bersih & berhenti tiap Gambar supaya santai screenshot):**
   ```powershell
   cd d:\Nyoba
   .\praktikum_modul10\demo_ss_modul10.ps1
   ```
   *(Skrip akan meminta password superuser `postgres` sekali secara tersembunyi, lalu menampilkan 1 Gambar per layar lengkap dengan prompt `TrailGear_auth=#` / `TrailGear_auth=>` + hasil langsung di bawah tiap perintah.)*

2. **Jalankan nomor Gambar tertentu saja (tidak perlu ulang dari awal):**
   ```powershell
   # Contoh: hanya tampilkan Gambar 3 (Langkah 5.1)
   .\praktikum_modul10\demo_ss_modul10.ps1 -Gambar 3

   # Contoh: setelah restart service Admin, jalankan Gambar 8 & 11
   .\praktikum_modul10\demo_ss_modul10.ps1 -Gambar 8,11
   ```

3. **Khusus Gambar 8 & Gambar 11 (wajib restart PostgreSQL dulu di PowerShell Run as Administrator):**
   ```powershell
   # Jalankan di PowerShell (Run as Administrator):
   Restart-Service postgresql-x64-18
   ```
   Setelah service selesai restart, jalankan kembali:
   ```powershell
   cd d:\Nyoba
   .\praktikum_modul10\demo_ss_modul10.ps1 -Gambar 8,11
   ```

---

## Daftar Lengkap `Gambar 1` – `Gambar 16`

| Slot Laporan | Langkah / Pengujian di Panduan | File Bukti Rekaman Nyata | Sumber Screenshot | Status Saat Ini |
| :-: | :--- | :--- | :-: | :--- |
| **Gambar 1** | **Langkah 5.0.1** — Kondisi awal (*baseline*) `pg_roles`, parameter server, & `pg_hba_file_rules` sebelum hardening | [`gambar_01_langkah_5_0_1_baseline.txt`](gambar_01_langkah_5_0_1_baseline.txt) | Terminal (`-Gambar 1`) | ✅ Siap SS *(dari rekaman awal asli `00_baseline_hardening.txt`)* |
| **Gambar 2** | **Langkah 5.0.2** — `manage.py check` & daftar data eksisting (`accounts_user`, jumlah baris tabel) | [`gambar_02_langkah_5_0_2_django_dan_data.txt`](gambar_02_langkah_5_0_2_django_dan_data.txt) | Terminal (`-Gambar 2`) | ✅ Siap SS |
| **Gambar 3** | **Langkah 5.1** — Hapus role sisa (`normal_user`, `secure_user`), hardening `SCHEMA public`, `pg_roles` (5 rows), & `\dn+ public` | [`gambar_03_langkah_5_1_hapus_user_public.txt`](gambar_03_langkah_5_1_hapus_user_public.txt) | Terminal (`-Gambar 3`) | ✅ Siap SS |
| **Gambar 4** | **Langkah 5.2.1** — *Least Privilege* `tg_user` (`NOSUPERUSER`) & penguncian *append-only* `accounts_securityevent` | [`gambar_04_langkah_5_2_1_least_privilege.txt`](gambar_04_langkah_5_2_1_least_privilege.txt) | Terminal (`-Gambar 4`) | ✅ Siap SS |
| **Gambar 5** | **Langkah 5.2.2** — Bukti backup `pg_hba.conf.bak`, isi `pg_hba.conf` hardened (`scram-sha-256` & `reject`), & `pg_reload_conf()` | [`gambar_05_langkah_5_2_2_pg_hba_conf.txt`](gambar_05_langkah_5_2_2_pg_hba_conf.txt) | Terminal (`-Gambar 5`) | ✅ Siap SS |
| **Gambar 6** | **Langkah 5.3** — Password policy (`scram-sha-256`, `passwordcheck`, `VALID UNTIL` 90 hari, & `hash_prefix` di `pg_authid`) | [`gambar_06_langkah_5_3_password_policy.txt`](gambar_06_langkah_5_3_password_policy.txt) | Terminal (`-Gambar 6`) | ✅ Siap SS |
| **Gambar 7** | **Langkah 5.4 & 5.5** — `max_connections = 50`, `CONNECTION LIMIT 40`, `listen_addresses = 'localhost'`, & isi `postgresql.auto.conf` | [`gambar_07_langkah_5_4_dan_5_5_koneksi_remote.txt`](gambar_07_langkah_5_4_dan_5_5_koneksi_remote.txt) | Terminal (`-Gambar 7`) | ✅ Siap SS |
| **Gambar 8** | **Langkah 5.6** — `Get-Service postgresql-x64-18` & `SHOW` parameter aktif pasca-restart | [`gambar_08_langkah_5_6_restart_verifikasi.txt`](gambar_08_langkah_5_6_restart_verifikasi.txt) | Terminal (`-Gambar 8`) | ⏳ Tunggu `Restart-Service postgresql-x64-18` (Admin) |
| **Gambar 9** | **Pengujian 1 (Wajib #1)** — Login password salah & role terhapus `secure_user` ditolak + `Get-NetTCPConnection -LocalPort 5432` loopback only | [`gambar_09_uji1_akses_dan_port.txt`](gambar_09_uji1_akses_dan_port.txt) | Terminal (`-Gambar 9`) | ✅ Siap SS |
| **Gambar 10** | **Pengujian 2 (Wajib #2)** — Daftar akhir 5 role resmi `pg_roles` & aturan aktif `pg_hba_file_rules` | [`gambar_10_uji2_role_dan_pg_hba.txt`](gambar_10_uji2_role_dan_pg_hba.txt) | Terminal (`-Gambar 10`) | ✅ Siap SS |
| **Gambar 11** | **Pengujian 3A (Wajib #3)** — Uji `passwordcheck.dll` tolak `'12345'` & `'uji_policy'`, terima password kuat via `ROLLBACK` | [`gambar_11_uji3a_passwordcheck.txt`](gambar_11_uji3a_passwordcheck.txt) | Terminal (`-Gambar 11`) | ⏳ Tunggu `Restart-Service postgresql-x64-18` (Admin) |
| **Gambar 12** | **Pengujian 3B (Wajib #3)** — Penolakan password lemah di web `/register/` | [`gambar_12_uji3b_instruksi_browser.txt`](gambar_12_uji3b_instruksi_browser.txt) | 🌐 Browser | 🌐 Buka `http://127.0.0.1:8000/register/` |
| **Gambar 13** | **Pengujian Tambahan 4** — Penolakan eskalasi `tg_user` (`CREATE DATABASE`, `CREATE ROLE`, `ALTER ROLE SUPERUSER`) | [`gambar_13_uji4_eskalasi_privilege.txt`](gambar_13_uji4_eskalasi_privilege.txt) | Terminal (`-Gambar 13`) | ✅ Siap SS |
| **Gambar 14** | **Pengujian Tambahan 5** — Proteksi *append-only* `accounts_securityevent` (`SELECT` OK; `DELETE`, `UPDATE`, `DROP TABLE` ditolak) | [`gambar_14_uji5_append_only.txt`](gambar_14_uji5_append_only.txt) | Terminal (`-Gambar 14`) | ✅ Siap SS |
| **Gambar 15** | **Pengujian Tambahan 6** — Enkripsi TLS lokal (`TLSv1.3`) di `pg_stat_ssl` & `rolconnlimit = 40` | [`gambar_15_uji6_ssl_dan_connlimit.txt`](gambar_15_uji6_ssl_dan_connlimit.txt) | Terminal (`-Gambar 15`) | ✅ Siap SS |
| **Gambar 16** | **Pengujian Tambahan 7** — Dashboard Admin Security (`/dashboard/admin/security/`) menampilkan `tg_user` = *Least Privilege* | [`gambar_16_uji7_instruksi_browser.txt`](gambar_16_uji7_instruksi_browser.txt) | 🌐 Browser | 🌐 Login `admin1` lalu buka `/dashboard/admin/security/` |
