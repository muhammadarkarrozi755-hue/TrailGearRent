# Cheat Sheet Monitoring Log & Query Database — TrailGear Rent

Dokumen ringkas ini menyatukan **seluruh lokasi log server**, **cara masuk `psql`**, dan **query SQL siap pakai** untuk memeriksa tabel penting di **TrailGear Rent** (Produksi 3-Tier `<lb_host>` / `<web_host>` / `<db_host>` maupun Windows Lokal).

---

## 1. Lokasi & Perintah Cek Semua Log

Selain di halaman Web **`https://<domain_anda>/dashboard/admin/security/`** (login akun `<admin_user>`), seluruh log tersimpan di file dan journal berikut:

| Lapisan | Mesin | Lokasi Log | Fungsi / Isi Log | Perintah Cek Live (PowerShell) |
| :--- | :--- | :--- | :--- | :--- |
| **Keamanan Aplikasi & Honeypot** | `<web_host>` | `/opt/trailgear/app/logs/security.log` | Login/logout, register, lockout, akses ditolak, rate-limit, **serangan `[HONEYPOT]`** (`<honeypot_path>`), error request | `ssh <web_host> "sudo tail -f /opt/trailgear/app/logs/security.log"` |
| **Gunicorn & Request App** | `<web_host>` | `systemd` journal (`trailgear`) | Gabungan log `trailgear.security` + traffic HTTP masuk ke Gunicorn | `ssh <web_host> "sudo journalctl -u trailgear -f"` |
| **Port Decoy / Scan Nmap** | `<lb_host>` | `/var/log/trailgear-decoy/decoy.log` | Semua scan/percobaan login ke port pengecoh (`<decoy_ports>`) | `ssh <lb_host> "sudo tail -f /var/log/trailgear-decoy/decoy.log"` |
| **Nginx Load Balancer** | `<lb_host>` | `/var/log/nginx/access.log`<br>`/var/log/nginx/error.log` | Semua request HTTP/HTTPS masuk lewat edge proxy/LAN + error upstream | `ssh <lb_host> "sudo tail -f /var/log/nginx/access.log"` |
| **Nginx Web Server** | `<web_host>` | `/var/log/nginx/access.log`<br>`/var/log/nginx/error.log` | Request yang diteruskan LB ke node Web + akses static | `ssh <web_host> "sudo tail -f /var/log/nginx/access.log"` |
| **Cloudflare Tunnel** | `<lb_host>` | `systemd` journal (`cloudflared`) | Status koneksi QUIC/HTTP2 tunnel ke edge Cloudflare | `ssh <lb_host> "sudo journalctl -u cloudflared -n 40 --no-pager"` |
| **Audit Mesin PostgreSQL** | `<db_host>` | `/var/log/postgresql/postgresql-trailgear-<tgl>.log` | Query modifikasi (`log_statement = 'mod'`), koneksi, & diskoneksi DB | `ssh <db_host> "sudo tail -f /var/log/postgresql/postgresql-trailgear-*.log"` |
| **Log Keamanan Lokal** | Windows | `d:\Nyoba\logs\security.log` | Log aplikasi saat menjalankan `manage.py runserver` lokal | `Get-Content d:\Nyoba\logs\security.log -Tail 30 -Wait` |

### Perintah Filter Cepat (Anti-Spam)
- **Lihat serangan Honeypot HTTP terbaru saja:**
  ```powershell
  ssh <web_host> "sudo grep '\[HONEYPOT\]' /opt/trailgear/app/logs/security.log | tail -n 20"
  ```
- **Lihat 30 baris terakhir log `nginx` error di LB & Web:**
  ```powershell
  ssh <lb_host> "sudo tail -n 30 /var/log/nginx/error.log"
  ssh <web_host> "sudo tail -n 30 /var/log/nginx/error.log"
  ```

---

## 2. Cara Masuk `psql` (Interaktif & Cepat)

### A. Masuk ke Database Produksi (`<db_host>`, PostgreSQL port `<PG_PORT>`)
- **Cara 1 — Satu perintah langsung dari PowerShell** *(wajib pakai **`-t`** agar terminal interaktif aktif)*:
  ```powershell
  ssh -t <db_host> "sudo -u postgres psql -p <PG_PORT> -d TrailGear_auth"
  ```
- **Cara 2 — Masuk SSH dulu, lalu buka `psql`:**
  ```powershell
  ssh <db_host>
  ```
  Setelah masuk shell operator (`<operator>@<db_host>:~$`), jalankan:
  ```bash
  sudo -u postgres psql -p <PG_PORT> -d TrailGear_auth
  ```
- **Cara 3 — Menjalankan 1 query tanpa masuk prompt `psql`:**
  ```powershell
  ssh <db_host> "sudo -u postgres psql -p <PG_PORT> -d TrailGear_auth -c 'SELECT count(*) FROM accounts_securityevent;'"
  ```

### B. Masuk ke Database Windows Lokal (PostgreSQL 18 port `5432`)
```powershell
& "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U postgres -d TrailGear_auth
```
*(Masukkan password `postgres` lokal Anda — jangan pernah menulis password asli di dokumen/repo.)*

> **Navigasi singkat di dalam prompt `TrailGear_auth=#`:**
> - `\dt` : daftar semua tabel
> - `\d nama_tabel` : struktur kolom tabel
> - `\x` : aktifkan/matikan mode tampilan vertikal *(enak untuk kolom deskripsi panjang)*
> - `\q` : keluar dari `psql`

---

## 3. Query SQL untuk Semua Tabel Penting

### 3.1 Daftar Semua Tabel & Jumlah Baris
```sql
SELECT relname AS nama_tabel, n_live_tup AS perkiraan_baris
FROM pg_stat_user_tables
ORDER BY relname;
```

### 3.2 Tabel User & Role Aplikasi (`accounts_user`, `auth_group`)
```sql
SELECT u.id, u.username, u.email, u.phone_number,
       COALESCE(string_agg(g.name, ', '), '-') AS role,
       u.is_active, u.is_staff, u.failed_login_attempts,
       u.locked_until, u.password_changed_at, u.last_login
FROM accounts_user u
LEFT JOIN accounts_user_groups ug ON ug.user_id = u.id
LEFT JOIN auth_group g ON g.id = ug.group_id
GROUP BY u.id
ORDER BY u.id;
```

### 3.3 Log Keamanan & Serangan Honeypot (`accounts_securityevent`)
```sql
-- 1. 25 event keamanan terbaru
SELECT e.id, e.timestamp, e.event_type, e.status, e.ip_address,
       COALESCE(u.username, '-') AS username, e.description
FROM accounts_securityevent e
LEFT JOIN accounts_user u ON u.id = e.user_id
ORDER BY e.id DESC
LIMIT 25;

-- 2. Khusus serangan ke jebakan HTTP Honeypot (<honeypot_path>)
SELECT timestamp, ip_address, user_agent, description
FROM accounts_securityevent
WHERE description LIKE '[HONEYPOT]%'
ORDER BY id DESC
LIMIT 30;

-- 3. Rekap kejadian & top IP pemicu insiden
SELECT ip_address, event_type, status, count(*) AS total
FROM accounts_securityevent
GROUP BY ip_address, event_type, status
ORDER BY total DESC
LIMIT 20;
```

### 3.4 Pesanan Sewa, Pembayaran, & Detail Barang (`rentals_rental_order`, `rentals_rental_order_item`)
```sql
-- 1. 20 pesanan sewa terbaru
SELECT o.order_code, u.username AS akun, o.full_name, o.phone_number,
       o.status, o.payment_method, o.grand_total, o.total_fine,
       o.fine_payment_status, o.pickup_plan_date, o.return_plan_date, o.created_at
FROM rentals_rental_order o
JOIN accounts_user u ON u.id = o.user_id
ORDER BY o.id DESC
LIMIT 20;

-- 2. Rincian barang per pesanan
SELECT o.order_code, p.name AS produk, i.quantity, i.duration_days,
       i.unit_price, i.subtotal, i.condition_at_return, i.item_damage_fee
FROM rentals_rental_order_item i
JOIN rentals_rental_order o ON o.id = i.order_id
JOIN catalog_product p ON p.id = i.product_id
ORDER BY o.id DESC, i.id
LIMIT 30;
```

### 3.5 Katalog Produk, Kategori, & Log Perubahan Stok (`catalog_product`, `catalog_category`, `catalog_inventory_log`)
```sql
-- 1. Daftar produk beserta stok tersedia
SELECT p.id, c.name AS kategori, p.name AS produk, p.brand_name,
       p.price_per_day, p.available_stock, p.total_stock, p.condition, p.is_active
FROM catalog_product p
JOIN catalog_category c ON c.id = p.category_id
ORDER BY c."order", p.name
LIMIT 30;

-- 2. 25 riwayat perubahan stok / inventaris terbaru
SELECT l.created_at, p.name AS produk, l.action,
       l.quantity_change, l.stock_before, l.stock_after,
       COALESCE(u.username, 'system') AS oleh, l.notes
FROM catalog_inventory_log l
JOIN catalog_product p ON p.id = l.product_id
LEFT JOIN accounts_user u ON u.id = l.changed_by_id
ORDER BY l.id DESC
LIMIT 25;
```

### 3.6 Audit Role DBMS, Koneksi Aktif, & Sesi SSL (`pg_roles`, `pg_stat_activity`, `pg_stat_ssl`)
```sql
-- 1. Daftar role PostgreSQL & batas koneksinya
SELECT rolname, rolsuper, rolcreaterole, rolcreatedb,
       rolcanlogin, rolconnlimit, rolvaliduntil
FROM pg_roles
WHERE rolname NOT LIKE 'pg_%'
ORDER BY rolname;

-- 2. Koneksi aktif ke TrailGear_auth & status enkripsi TLS
SELECT a.pid, a.usename, a.datname, a.client_addr,
       s.ssl, s.version, a.state
FROM pg_stat_activity a
LEFT JOIN pg_stat_ssl s ON s.pid = a.pid
WHERE a.datname = 'TrailGear_auth';
```
