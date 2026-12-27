<!DOCTYPE html>
<html lang="id">
<head><meta charset="utf-8"><title>Restore dataset - {{ config('app.name') }}</title></head>
<body>
<h1>Restore dataset user</h1>
<p>Tabel <code>users</code> masih kosong (0 rows). Ikuti langkah berikut:</p>
<ol>
  <li>Unduh backup: <a href="/backup/{{ config('backup.file') }}">/backup/{{ config('backup.file') }}</a>
      &mdash; <code>curl -O {{ url('/backup/'.config('backup.file')) }}</code></li>
  <li>Extract: <code>unzip {{ config('backup.file') }}</code></li>
  <li>Jalankan: <code>./restore.sh</code> (Linux) atau <code>restore.cmd</code> / <code>restore.lnk</code> (Windows)</li>
  <li>Refresh <code>/api/v1/users</code></li>
</ol>
<p>Butuh PowerShell (Windows 10+) atau python3 (Linux).</p>
</body>
</html>
