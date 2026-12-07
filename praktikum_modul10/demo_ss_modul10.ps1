<#
.SYNOPSIS
    Runner Interaktif & Perekam Bukti Screenshot Praktikum Modul X: Hardening Database
    Proyek TrailGear Rent (Windows 11 + PostgreSQL 18.6 Lokal)

.DESCRIPTION
    Menjalankan perintah PostgreSQL 18 & PowerShell satu-per-satu dengan tampilan
    identik sesi terminal interaktif (TrailGear_auth=# <query> diikuti langsung
    hasil nyatanya tepat di bawahnya) serta judul jelas untuk setiap Gambar (1 s.d. 16)
    sesuai dokumen docs/panduan-laporan-modul10-hardening-db.md.

    Setiap output nyata juga direkam otomatis ke d:\Nyoba\praktikum_modul10\gambar_XX_*.txt.

.EXAMPLE
    # Mode interaktif penuh (bersihkan layar & jeda per Gambar agar mudah di-screenshot):
    .\praktikum_modul10\demo_ss_modul10.ps1

.EXAMPLE
    # Jalankan Gambar tertentu saja (misal Gambar 3 atau setelah restart Admin: Gambar 8 & 11):
    .\praktikum_modul10\demo_ss_modul10.ps1 -Gambar 3
    .\praktikum_modul10\demo_ss_modul10.ps1 -Gambar 8,11

.EXAMPLE
    # Jalankan tanpa jeda Enter & tanpa Clear-Host (mode perekaman cepat):
    .\praktikum_modul10\demo_ss_modul10.ps1 -NoPause
#>

[CmdletBinding()]
param(
    [int[]]$Gambar = @(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16),
    [switch]$NoPause,
    [string]$PostgresPassword = ""
)

$ErrorActionPreference = "Continue"

# --- Konfigurasi Path Proyek & PostgreSQL 18 ---
$ProjectRoot = "d:\Nyoba"
$OutDir      = Join-Path $ProjectRoot "praktikum_modul10"
$EnvFile     = Join-Path $ProjectRoot ".env"
$PythonExe   = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$PsqlExe     = "D:\Apps\PostgreSQL18\bin\psql.exe"
$PgDataDir   = "D:\Apps\PostgreSQL18\data"
$PgHbaPath   = Join-Path $PgDataDir "pg_hba.conf"
$PgHbaBak    = Join-Path $PgDataDir "pg_hba.conf.bak"
$PgAutoConf  = Join-Path $PgDataDir "postgresql.auto.conf"
$BaselineTxt = Join-Path $OutDir "00_baseline_hardening.txt"
$Step51Orig  = Join-Path $OutDir "01_langkah_5_1_eksekusi_awal.txt"

if (-not (Test-Path $OutDir)) {
    New-Item -ItemType Directory -Path $OutDir -Force | Out-Null
}

# --- Baca DB_PASSWORD untuk tg_user secara diam-diam dari .env (tanpa mencetaknya) ---
function Get-EnvValue {
    param([string]$FilePath, [string]$Key)
    if (-not (Test-Path $FilePath)) { return "" }
    foreach ($line in Get-Content -Path $FilePath) {
        if ($line -match "^\s*$([regex]::Escape($Key))\s*=\s*(.*)\s*$") {
            return $Matches[1].Trim().Trim('"').Trim("'")
        }
    }
    return ""
}

$TgUserPass = Get-EnvValue -FilePath $EnvFile -Key "DB_PASSWORD"
if ([string]::IsNullOrEmpty($TgUserPass)) {
    Write-Host "[ERROR] DB_PASSWORD tidak ditemukan di $EnvFile" -ForegroundColor Red
    exit 1
}

# --- Ambil password superuser postgres (param / env / prompt tersembunyi) ---
$NeedsPostgres = $false
foreach ($g in $Gambar) {
    if ($g -in @(2, 3, 4, 5, 6, 7, 8, 10, 11)) {
        $NeedsPostgres = $true
        break
    }
}

$PgSuperPass = $PostgresPassword
if ([string]::IsNullOrEmpty($PgSuperPass) -and -not [string]::IsNullOrEmpty($env:TG_PG_SUPER_PASS)) {
    $PgSuperPass = $env:TG_PG_SUPER_PASS
}
if ($NeedsPostgres -and [string]::IsNullOrEmpty($PgSuperPass)) {
    $sec = Read-Host "Masukkan password superuser PostgreSQL (postgres)" -AsSecureString
    $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
    try {
        $PgSuperPass = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
    } finally {
        [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    }
}

# --- Buffer perekam per Gambar ---
$script:CurrentBuffer = New-Object System.Collections.Generic.List[string]

function Add-Line {
    param(
        [string]$Text = "",
        [ConsoleColor]$Color = [ConsoleColor]::Gray,
        [switch]$UseDefaultColor
    )
    $script:CurrentBuffer.Add($Text)
    if ($UseDefaultColor) {
        Write-Host $Text
    } else {
        Write-Host $Text -ForegroundColor $Color
    }
}

function Start-GambarSection {
    param(
        [int]$Num,
        [string]$Langkah,
        [string]$Judul,
        [string]$Keterangan = ""
    )
    $script:CurrentBuffer = New-Object System.Collections.Generic.List[string]
    if (-not $NoPause) {
        Clear-Host
    }
    $sep = "=" * 78
    Add-Line $sep -Color DarkCyan
    Add-Line ("  GAMBAR {0}  |  {1}" -f $Num, $Langkah) -Color Cyan
    Add-Line ("  {0}" -f $Judul) -Color Yellow
    if (-not [string]::IsNullOrEmpty($Keterangan)) {
        Add-Line ("  Catatan : {0}" -f $Keterangan) -Color DarkGray
    }
    Add-Line $sep -Color DarkCyan
    Add-Line ""
}

function Save-GambarSection {
    param(
        [string]$FileName,
        [int]$Num
    )
    $fullPath = Join-Path $OutDir $FileName
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllLines($fullPath, $script:CurrentBuffer, $utf8NoBom)

    Write-Host ("--- [Tersimpan ke: praktikum_modul10\{0}] ---" -f $FileName) -ForegroundColor DarkGreen
    if (-not $NoPause) {
        Write-Host ""
        Read-Host ("Screenshot GAMBAR {0} sekarang, lalu tekan ENTER untuk lanjut" -f $Num) | Out-Null
    } else {
        Write-Host ""
    }
}

function Write-SqlPromptLines {
    param(
        [string]$PromptHead,
        [string]$PromptCont,
        [string]$Sql
    )
    $lines = ($Sql -replace "`r`n", "`n").Trim().Split("`n")
    for ($i = 0; $i -lt $lines.Count; $i++) {
        $p = if ($i -eq 0) { $PromptHead } else { $PromptCont }
        $fullLine = "$p$($lines[$i])"
        $script:CurrentBuffer.Add($fullLine)
        Write-Host $p -ForegroundColor Green -NoNewline
        Write-Host $lines[$i] -ForegroundColor White
    }
}

function Invoke-PsqlStep {
    param(
        [string]$Sql,
        [string]$User = "postgres",
        [string]$Password = "",
        [string]$Comment = ""
    )
    if (-not [string]::IsNullOrEmpty($Comment)) {
        Add-Line ("-- {0}" -f $Comment) -Color DarkYellow
    }

    $promptHead = if ($User -eq "postgres") { "TrailGear_auth=# " } else { "TrailGear_auth=> " }
    $promptCont = if ($User -eq "postgres") { "TrailGear_auth-# " } else { "TrailGear_auth-> " }

    Write-SqlPromptLines -PromptHead $promptHead -PromptCont $promptCont -Sql $Sql

    $prevPass = $env:PGPASSWORD
    try {
        $env:PGPASSWORD = $Password
        $rawOut = ($Sql + "`n") | & $PsqlExe -h 127.0.0.1 -p 5432 -U $User -d TrailGear_auth -w -X 2>&1
        $outLines = New-Object System.Collections.Generic.List[string]
        foreach ($item in $rawOut) {
            $line = if ($item -is [System.Management.Automation.ErrorRecord]) {
                $item.Exception.Message
            } else {
                "$item"
            }
            $outLines.Add($line)
        }
        while ($outLines.Count -gt 0 -and [string]::IsNullOrWhiteSpace($outLines[$outLines.Count - 1])) {
            $outLines.RemoveAt($outLines.Count - 1)
        }
        foreach ($line in $outLines) {
            if ($line -match "^(ERROR|FATAL):") {
                Add-Line $line -Color Red
            } elseif ($line -match "^(NOTICE|DETAIL|HINT|WARNING):") {
                Add-Line $line -Color Yellow
            } else {
                Add-Line $line -UseDefaultColor
            }
        }
    } finally {
        if ($null -eq $prevPass) {
            Remove-Item Env:\PGPASSWORD -ErrorAction SilentlyContinue
        } else {
            $env:PGPASSWORD = $prevPass
        }
    }
    Add-Line ""
}

function Invoke-PsStep {
    param(
        [string]$DisplayCmd,
        [scriptblock]$Action,
        [string]$Comment = ""
    )
    if (-not [string]::IsNullOrEmpty($Comment)) {
        Add-Line ("# {0}" -f $Comment) -Color DarkYellow
    }
    $cmdLine = "PS D:\Nyoba> $DisplayCmd"
    $script:CurrentBuffer.Add($cmdLine)
    Write-Host "PS D:\Nyoba> " -ForegroundColor Green -NoNewline
    Write-Host $DisplayCmd -ForegroundColor White

    $rawOut = & $Action 2>&1
    $outLines = New-Object System.Collections.Generic.List[string]
    foreach ($item in $rawOut) {
        $text = if ($item -is [System.Management.Automation.ErrorRecord]) {
            $item.Exception.Message
        } else {
            "$item"
        }
        foreach ($sub in ($text -replace "`r`n", "`n").Split("`n")) {
            $outLines.Add($sub)
        }
    }
    while ($outLines.Count -gt 0 -and [string]::IsNullOrWhiteSpace($outLines[0])) {
        $outLines.RemoveAt(0)
    }
    while ($outLines.Count -gt 0 -and [string]::IsNullOrWhiteSpace($outLines[$outLines.Count - 1])) {
        $outLines.RemoveAt($outLines.Count - 1)
    }
    foreach ($line in $outLines) {
        if ($line -match "(FATAL|ERROR):") {
            Add-Line $line -Color Red
        } else {
            Add-Line $line -UseDefaultColor
        }
    }
    Add-Line ""
}

function Get-PgSettingValue {
    param([string]$SettingName)
    $prevPass = $env:PGPASSWORD
    try {
        $env:PGPASSWORD = $PgSuperPass
        $val = ("SHOW $SettingName;`n") | & $PsqlExe -h 127.0.0.1 -p 5432 -U postgres -d TrailGear_auth -w -X -t -A 2>&1
        return (($val | Out-String).Trim())
    } finally {
        if ($null -eq $prevPass) {
            Remove-Item Env:\PGPASSWORD -ErrorAction SilentlyContinue
        } else {
            $env:PGPASSWORD = $prevPass
        }
    }
}

# --- Helper khusus Gambar 1: pecah blok 00_baseline_hardening.txt asli satu-per-satu ---
function Show-Gambar1 {
    Start-GambarSection -Num 1 `
        -Langkah "Langkah 5.0.1 (Kondisi Awal / Baseline Sebelum Hardening)" `
        -Judul "Baseline pg_roles, Parameter Server, dan pg_hba_file_rules Sebelum Hardening" `
        -Keterangan "Sumber data asli sebelum hardening: praktikum_modul10\00_baseline_hardening.txt"

    if (-not (Test-Path $BaselineTxt)) {
        Add-Line "[ERROR] File baseline $BaselineTxt tidak ditemukan." -Color Red
        Save-GambarSection -FileName "gambar_01_langkah_5_0_1_baseline.txt" -Num 1
        return
    }

    $rawText = ([System.IO.File]::ReadAllText($BaselineTxt) -replace "`r`n", "`n").Trim("`r", "`n")
    $blocks = $rawText -split "`n`n+"

    $baselineQueries = @(
        "SELECT rolname, rolsuper, rolcreaterole, rolcreatedb, rolcanlogin, rolconnlimit, rolvaliduntil`nFROM pg_roles WHERE rolname NOT LIKE 'pg_%' ORDER BY rolname;",
        "SHOW listen_addresses;",
        "SHOW port;",
        "SHOW max_connections;",
        "SHOW shared_preload_libraries;",
        "SHOW password_encryption;",
        "SHOW ssl;",
        "SELECT line_number, type, database, user_name, address, auth_method FROM pg_hba_file_rules;"
    )

    for ($i = 0; $i -lt $baselineQueries.Count; $i++) {
        Write-SqlPromptLines -PromptHead "TrailGear_auth=# " -PromptCont "TrailGear_auth-# " -Sql $baselineQueries[$i]
        if ($i -lt $blocks.Count) {
            foreach ($bLine in $blocks[$i].Split("`n")) {
                Add-Line $bLine -UseDefaultColor
            }
        }
        Add-Line ""
    }

    Save-GambarSection -FileName "gambar_01_langkah_5_0_1_baseline.txt" -Num 1
}

function Show-Gambar2 {
    Start-GambarSection -Num 2 `
        -Langkah "Langkah 5.0.2 (Cek Kesehatan Django & Data Eksisting)" `
        -Judul "Pemeriksaan manage.py check dan Daftar Data Akun/Tabel Eksisting"

    Invoke-PsStep -DisplayCmd ".\.venv\Scripts\python.exe manage.py check" -Action {
        Push-Location $ProjectRoot
        try {
            & $PythonExe manage.py check
        } finally {
            Pop-Location
        }
    }

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass -Sql @"
SELECT id, username, is_active, is_staff, is_superuser
FROM accounts_user ORDER BY id;
"@

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass -Sql @"
SELECT 'accounts_securityevent' AS tabel, count(*) FROM accounts_securityevent
UNION ALL SELECT 'catalog_product', count(*) FROM catalog_product
UNION ALL SELECT 'catalog_inventory_log', count(*) FROM catalog_inventory_log
UNION ALL SELECT 'rentals_rental_order', count(*) FROM rentals_rental_order;
"@

    Save-GambarSection -FileName "gambar_02_langkah_5_0_2_django_dan_data.txt" -Num 2
}

function Show-Gambar3 {
    Start-GambarSection -Num 3 `
        -Langkah "Langkah 5.1 (Hapus User Tidak Diperlukan & Hardening Schema PUBLIC)" `
        -Judul "Penghapusan Role Sisa (normal_user, secure_user) & Pencabutan Hak PUBLIC" `
        -Keterangan "REVOKE & DROP ROLE diambil dari riwayat eksekusi asli (04/12/2026 15:12:50 WIB)"

    Add-Line "-- 1. Cabut izin database & hapus role sisa (rekaman asli: 01_langkah_5_1_eksekusi_awal.txt)" -Color DarkYellow
    if (Test-Path $Step51Orig) {
        $origLines = Get-Content -Path $Step51Orig
        $revokeIdx = [Array]::IndexOf($origLines, 'REVOKE ALL ON DATABASE "TrailGear_auth" FROM normal_user, secure_user;')
        if ($revokeIdx -ge 0 -and ($revokeIdx + 1) -lt $origLines.Count) {
            Write-SqlPromptLines -PromptHead "TrailGear_auth=# " -PromptCont "TrailGear_auth-# " -Sql $origLines[$revokeIdx]
            Add-Line $origLines[$revokeIdx + 1] -UseDefaultColor
            Add-Line ""
        }
        $dropIdx = [Array]::IndexOf($origLines, 'DROP ROLE IF EXISTS normal_user, secure_user;')
        if ($dropIdx -ge 0 -and ($dropIdx + 1) -lt $origLines.Count) {
            Write-SqlPromptLines -PromptHead "TrailGear_auth=# " -PromptCont "TrailGear_auth-# " -Sql $origLines[$dropIdx]
            Add-Line $origLines[$dropIdx + 1] -UseDefaultColor
            Add-Line ""
        }
    } else {
        Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
            -Sql 'DROP ROLE IF EXISTS normal_user, secure_user;'
    }

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Comment "2. Alihkan kepemilikan database & schema public ke superuser postgres" `
        -Sql 'ALTER DATABASE "TrailGear_auth" OWNER TO postgres;'

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Sql 'ALTER SCHEMA public OWNER TO postgres;'

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Comment "3. Cabut hak CREATE/ALL bebas dari PUBLIC & tg_user, beri hanya USAGE" `
        -Sql 'REVOKE ALL ON SCHEMA public FROM PUBLIC, tg_user;'

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Sql 'GRANT USAGE ON SCHEMA public TO tg_user, role_auditor_db, role_customer_db, role_kasir_db;'

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Comment "4. Verifikasi role tersisa (5 role resmi) & hak akses schema public" `
        -Sql @"
SELECT rolname, rolsuper, rolcreaterole, rolcreatedb, rolcanlogin, rolconnlimit
FROM pg_roles WHERE rolname NOT LIKE 'pg_%' ORDER BY rolname;
"@

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass -Sql '\dn+ public'

    Save-GambarSection -FileName "gambar_03_langkah_5_1_hapus_user_public.txt" -Num 3
}

function Show-Gambar4 {
    Start-GambarSection -Num 4 `
        -Langkah "Langkah 5.2.1 (Least Privilege tg_user & Append-Only Audit Log)" `
        -Judul "Penurunan Hak tg_user (NOSUPERUSER) & Penguncian accounts_securityevent"

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Comment "1. Cabut hak SUPERUSER dari akun aplikasi tg_user" `
        -Sql 'ALTER ROLE tg_user WITH NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;'

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Comment "2. Izinkan tg_user membaca parameter audit (SHOW log_*) untuk Dashboard Security" `
        -Sql 'GRANT pg_read_all_settings TO tg_user WITH INHERIT TRUE;'

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Comment "3. Kunci tabel accounts_securityevent menjadi Append-Only (SELECT & INSERT saja)" `
        -Sql 'ALTER TABLE accounts_securityevent OWNER TO postgres;'

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Sql 'REVOKE ALL ON TABLE accounts_securityevent FROM tg_user, PUBLIC;'

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Sql 'GRANT SELECT, INSERT ON TABLE accounts_securityevent TO tg_user;'

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Sql 'GRANT USAGE, SELECT ON SEQUENCE accounts_securityevent_id_seq TO tg_user;'

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Comment "4. Verifikasi hak akses postgres & tg_user saat ini" `
        -Sql @"
SELECT rolname, rolsuper, rolcreaterole, rolcreatedb, rolcanlogin
FROM pg_roles WHERE rolname IN ('postgres', 'tg_user') ORDER BY rolname;
"@

    Save-GambarSection -FileName "gambar_04_langkah_5_2_1_least_privilege.txt" -Num 4
}

function Show-Gambar5 {
    Start-GambarSection -Num 5 `
        -Langkah "Langkah 5.2.2 (Hardening pg_hba.conf: trust -> scram-sha-256 & reject)" `
        -Judul "Verifikasi Backup pg_hba.conf.bak, Isi pg_hba.conf Baru, & Reload Konfigurasi"

    Invoke-PsStep -DisplayCmd 'Get-Item "D:\Apps\PostgreSQL18\data\pg_hba.conf.bak" | Format-Table Name, Length, LastWriteTime -AutoSize' -Action {
        Get-Item $PgHbaBak | Format-Table Name, Length, LastWriteTime -AutoSize | Out-String | ForEach-Object { $_.TrimEnd() }
    }

    Invoke-PsStep -DisplayCmd 'Get-Content "D:\Apps\PostgreSQL18\data\pg_hba.conf"' -Action {
        Get-Content $PgHbaPath
    }

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass -Sql 'SELECT pg_reload_conf();'

    Save-GambarSection -FileName "gambar_05_langkah_5_2_2_pg_hba_conf.txt" -Num 5
}

function Show-Gambar6 {
    Start-GambarSection -Num 6 `
        -Langkah "Langkah 5.3 (Password Policy: SCRAM-SHA-256, passwordcheck, VALID UNTIL)" `
        -Judul "Aktivasi passwordcheck.dll, VALID UNTIL 90 Hari, & Verifikasi Hash SCRAM-SHA-256"

    $validUntil = (Get-Date).AddDays(90).ToString("yyyy-MM-dd HH:mm:ss+07", [System.Globalization.CultureInfo]::InvariantCulture)

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Sql "ALTER SYSTEM SET password_encryption = 'scram-sha-256';"

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Sql "ALTER SYSTEM SET shared_preload_libraries = 'passwordcheck';"

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Sql "ALTER ROLE tg_user VALID UNTIL '$validUntil';"

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Sql @"
SELECT rolname, rolvaliduntil, left(rolpassword, 14) AS hash_prefix
FROM pg_authid WHERE rolname IN ('postgres', 'tg_user') ORDER BY rolname;
"@

    Save-GambarSection -FileName "gambar_06_langkah_5_3_password_policy.txt" -Num 6
}

function Show-Gambar7 {
    Start-GambarSection -Num 7 `
        -Langkah "Langkah 5.4 & 5.5 (Batas Koneksi & Penutupan Remote Access)" `
        -Judul "Konfigurasi max_connections = 50, CONNECTION LIMIT 40, & listen_addresses = localhost"

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Sql 'ALTER SYSTEM SET max_connections = 50;'

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Sql 'ALTER ROLE tg_user CONNECTION LIMIT 40;'

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Sql "ALTER SYSTEM SET listen_addresses = 'localhost';"

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Sql 'SHOW port;'

    Invoke-PsStep -DisplayCmd 'Get-Content "D:\Apps\PostgreSQL18\data\postgresql.auto.conf"' -Action {
        Get-Content $PgAutoConf
    }

    Save-GambarSection -FileName "gambar_07_langkah_5_4_dan_5_5_koneksi_remote.txt" -Num 7
}

function Show-Gambar8 {
    Start-GambarSection -Num 8 `
        -Langkah "Langkah 5.6 (Restart Service PostgreSQL 18 & Verifikasi Parameter Aktif)" `
        -Judul "Status Service postgresql-x64-18 & Parameter Hardening Aktif Pasca-Restart"

    $activeMaxConn = Get-PgSettingValue -SettingName "max_connections"
    $activePreload = Get-PgSettingValue -SettingName "shared_preload_libraries"

    if ($activeMaxConn -ne "50" -or $activePreload -notmatch "passwordcheck") {
        Add-Line "[PERINGATAN] Service postgresql-x64-18 BELUM di-restart sebagai Administrator!" -Color Red
        Add-Line ("  Saat ini di memori: max_connections = '{0}', shared_preload_libraries = '{1}'" -f $activeMaxConn, $activePreload) -Color Yellow
        Add-Line "  Jalankan perintah berikut di PowerShell (Run as Administrator):" -Color Yellow
        Add-Line "      Restart-Service postgresql-x64-18" -Color Cyan
        Add-Line "  Lalu jalankan ulang untuk screenshot Gambar 8 & 11:" -Color Yellow
        Add-Line "      .\praktikum_modul10\demo_ss_modul10.ps1 -Gambar 8,11" -Color Cyan
        Add-Line ""
    }

    Invoke-PsStep -DisplayCmd 'Get-Service postgresql-x64-18 | Format-Table Status, Name, DisplayName -AutoSize' -Action {
        Get-Service postgresql-x64-18 | Format-Table Status, Name, DisplayName -AutoSize | Out-String | ForEach-Object { $_.TrimEnd() }
    }

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass -Sql 'SHOW listen_addresses;'
    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass -Sql 'SHOW port;'
    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass -Sql 'SHOW max_connections;'
    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass -Sql 'SHOW shared_preload_libraries;'
    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass -Sql 'SHOW password_encryption;'

    Save-GambarSection -FileName "gambar_08_langkah_5_6_restart_verifikasi.txt" -Num 8
}

function Show-Gambar9 {
    Start-GambarSection -Num 9 `
        -Langkah "Pengujian 1 (Wajib Modul X #1 — Uji Akses Ditolak & Cek Port Loopback)" `
        -Judul "Penolakan Password Salah / Role Terhapus (secure_user) & Socket Loopback 5432"

    Invoke-PsStep -Comment "1A-1. Uji login postgres memakai password salah (HARUS DITOLAK oleh scram-sha-256)" `
        -DisplayCmd '$env:PGPASSWORD="PasswordSalah123!"; & "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U postgres -d TrailGear_auth -w -c "SELECT 1;"' `
        -Action {
            $prev = $env:PGPASSWORD
            try {
                $env:PGPASSWORD = "PasswordSalah123!"
                & $PsqlExe -h 127.0.0.1 -p 5432 -U postgres -d TrailGear_auth -w -c "SELECT 1;"
            } finally {
                if ($null -eq $prev) { Remove-Item Env:\PGPASSWORD -ErrorAction SilentlyContinue } else { $env:PGPASSWORD = $prev }
            }
        }

    Invoke-PsStep -Comment "1A-2. Uji login memakai role lama yang sudah dihapus: secure_user (HARUS DITOLAK)" `
        -DisplayCmd '$env:PGPASSWORD="apa_saja"; & "D:\Apps\PostgreSQL18\bin\psql.exe" -h 127.0.0.1 -U secure_user -d TrailGear_auth -w -c "SELECT 1;"' `
        -Action {
            $prev = $env:PGPASSWORD
            try {
                $env:PGPASSWORD = "apa_saja"
                & $PsqlExe -h 127.0.0.1 -p 5432 -U secure_user -d TrailGear_auth -w -c "SELECT 1;"
            } finally {
                if ($null -eq $prev) { Remove-Item Env:\PGPASSWORD -ErrorAction SilentlyContinue } else { $env:PGPASSWORD = $prev }
            }
        }

    Invoke-PsStep -Comment "1B. Verifikasi port 5432 hanya listen di loopback lokal (127.0.0.1 & ::1)" `
        -DisplayCmd 'Get-NetTCPConnection -LocalPort 5432 -State Listen | Format-Table LocalAddress, LocalPort, State, OwningProcess -AutoSize' `
        -Action {
            Get-NetTCPConnection -LocalPort 5432 -State Listen | Format-Table LocalAddress, LocalPort, State, OwningProcess -AutoSize | Out-String | ForEach-Object { $_.TrimEnd() }
        }

    Save-GambarSection -FileName "gambar_09_uji1_akses_dan_port.txt" -Num 9
}

function Show-Gambar10 {
    Start-GambarSection -Num 10 `
        -Langkah "Pengujian 2 (Wajib Modul X #2 — Verifikasi Akhir Role & pg_hba_file_rules)" `
        -Judul "Daftar 5 Role Resmi Tersisa pada pg_roles dan Aturan Aktif pg_hba_file_rules"

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass -Sql @"
SELECT rolname, rolsuper, rolcreaterole, rolcreatedb, rolcanlogin, rolconnlimit, rolvaliduntil
FROM pg_roles WHERE rolname NOT LIKE 'pg_%' ORDER BY rolname;
"@

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass -Sql @"
SELECT line_number, type, database, user_name, address, auth_method
FROM pg_hba_file_rules;
"@

    Save-GambarSection -FileName "gambar_10_uji2_role_dan_pg_hba.txt" -Num 10
}

function Show-Gambar11 {
    Start-GambarSection -Num 11 `
        -Langkah "Pengujian 3A (Wajib Modul X #3 — Uji passwordcheck.dll di PostgreSQL)" `
        -Judul "Penolakan Password Lemah (<8 Karakter / Sama dengan Username) & Transaksi ROLLBACK"

    $activePreload = Get-PgSettingValue -SettingName "shared_preload_libraries"
    if ($activePreload -notmatch "passwordcheck") {
        Add-Line "[MENUNGGU RESTART ADMIN] Modul passwordcheck.dll belum aktif di memori PostgreSQL!" -Color Red
        Add-Line ("  shared_preload_libraries aktif saat ini: '{0}'" -f $activePreload) -Color Yellow
        Add-Line "  Uji CREATE ROLE sengaja dilewati agar tidak membuat role uji saat modul belum aktif." -Color Yellow
        Add-Line ""
        Add-Line "  Langkah yang perlu kamu jalankan:" -Color Cyan
        Add-Line "  1. Buka PowerShell (Run as Administrator), lalu jalankan:" -Color White
        Add-Line "       Restart-Service postgresql-x64-18" -Color Green
        Add-Line "  2. Jalankan ulang skrip ini khusus Gambar 8 dan 11:" -Color White
        Add-Line "       .\praktikum_modul10\demo_ss_modul10.ps1 -Gambar 8,11" -Color Green
        Add-Line ""
        Save-GambarSection -FileName "gambar_11_uji3a_passwordcheck.txt" -Num 11
        return
    }

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Comment "1. Password pendek (< 8 karakter) -> HARUS DITOLAK oleh passwordcheck.dll" `
        -Sql "CREATE ROLE uji_policy LOGIN PASSWORD '12345';"

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Comment "2. Password sama dengan username -> HARUS DITOLAK oleh passwordcheck.dll" `
        -Sql "CREATE ROLE uji_policy LOGIN PASSWORD 'uji_policy';"

    Invoke-PsqlStep -User "postgres" -Password $PgSuperPass `
        -Comment "3. Password kuat diuji dalam transaksi ROLLBACK (0 sisa role dummy)" `
        -Sql @"
BEGIN;
CREATE ROLE uji_policy LOGIN PASSWORD 'Tg#StrongDB2026!';
SELECT current_timestamp AS password_kuat_diterima;
ROLLBACK;
"@

    Save-GambarSection -FileName "gambar_11_uji3a_passwordcheck.txt" -Num 11
}

function Show-Gambar12 {
    Start-GambarSection -Num 12 `
        -Langkah "Pengujian 3B (Wajib Modul X #3 — Screenshot Browser Halaman /register/)" `
        -Judul "Penolakan Password Lemah oleh 8 Validator Django di Web TrailGear" `
        -Keterangan "Gambar 12 diambil dari Browser (bukan terminal SQL)"

    Add-Line "Langkah ambil Screenshot Gambar 12 di Browser:" -Color Cyan
    Add-Line "  1. Jalankan server lokal di terminal terpisah:" -Color White
    Add-Line "       cd d:\Nyoba; .\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000" -Color Green
    Add-Line "  2. Buka browser ke: http://127.0.0.1:8000/register/" -Color White
    Add-Line "  3. Ketik password lemah (contoh: password123) pada kolom password." -Color White
    Add-Line "  4. Screenshot checklist 'Persyaratan Password' yang menolak (tanpa perlu submit" -Color White
    Add-Line "     pembuatan akun baru agar tabel accounts_user tetap bersih)." -Color White
    Add-Line ""

    Save-GambarSection -FileName "gambar_12_uji3b_instruksi_browser.txt" -Num 12
}

function Show-Gambar13 {
    Start-GambarSection -Num 13 `
        -Langkah "Pengujian Tambahan 4 (Penolakan Eskalasi Privilege pada tg_user)" `
        -Judul "Uji Login sebagai tg_user (Non-Superuser) Menolak CREATE DATABASE, CREATE ROLE, ALTER SUPERUSER" `
        -Keterangan "Prompt 'TrailGear_auth=>' menandakan sesi terhubung sebagai non-superuser tg_user"

    Invoke-PsqlStep -User "tg_user" -Password $TgUserPass `
        -Comment "1. Coba buat database liar -> HARUS DITOLAK" `
        -Sql 'CREATE DATABASE db_backdoor;'

    Invoke-PsqlStep -User "tg_user" -Password $TgUserPass `
        -Comment "2. Coba buat role backdoor superuser -> HARUS DITOLAK" `
        -Sql "CREATE ROLE hacker_admin SUPERUSER LOGIN PASSWORD 'Hacker#123';"

    Invoke-PsqlStep -User "tg_user" -Password $TgUserPass `
        -Comment "3. Coba naikkan hak sendiri menjadi SUPERUSER -> HARUS DITOLAK" `
        -Sql 'ALTER ROLE tg_user WITH SUPERUSER;'

    Save-GambarSection -FileName "gambar_13_uji4_eskalasi_privilege.txt" -Num 13
}

function Show-Gambar14 {
    Start-GambarSection -Num 14 `
        -Langkah "Pengujian Tambahan 5 (Proteksi Append-Only Tabel accounts_securityevent)" `
        -Judul "tg_user Bisa Membaca (SELECT) tetapi Ditolak DELETE, UPDATE, dan DROP TABLE" `
        -Keterangan "Prompt 'TrailGear_auth=>' menandakan sesi terhubung sebagai non-superuser tg_user"

    Invoke-PsqlStep -User "tg_user" -Password $TgUserPass `
        -Comment "1. SELECT diperbolehkan untuk membaca log keamanan" `
        -Sql 'SELECT count(*) AS jumlah_event_saat_ini FROM accounts_securityevent;'

    Invoke-PsqlStep -User "tg_user" -Password $TgUserPass `
        -Comment "2. DELETE -> HARUS DITOLAK (append-only)" `
        -Sql 'DELETE FROM accounts_securityevent;'

    Invoke-PsqlStep -User "tg_user" -Password $TgUserPass `
        -Comment "3. UPDATE -> HARUS DITOLAK (append-only)" `
        -Sql "UPDATE accounts_securityevent SET ip_address = '0.0.0.0';"

    Invoke-PsqlStep -User "tg_user" -Password $TgUserPass `
        -Comment "4. DROP TABLE -> HARUS DITOLAK (owner tabel adalah postgres)" `
        -Sql 'DROP TABLE accounts_securityevent;'

    Save-GambarSection -FileName "gambar_14_uji5_append_only.txt" -Num 14
}

function Show-Gambar15 {
    Start-GambarSection -Num 15 `
        -Langkah "Pengujian Tambahan 6 (Enkripsi SSL/TLS Lokal & Kuota Koneksi tg_user)" `
        -Judul "Verifikasi Sesi TLSv1.3 pada pg_stat_ssl dan rolconnlimit = 40 pada tg_user" `
        -Keterangan "Prompt 'TrailGear_auth=>' menandakan sesi terhubung sebagai non-superuser tg_user"

    Invoke-PsqlStep -User "tg_user" -Password $TgUserPass `
        -Sql 'SELECT inet_client_addr(), ssl, version, cipher FROM pg_stat_ssl WHERE pid = pg_backend_pid();'

    Invoke-PsqlStep -User "tg_user" -Password $TgUserPass `
        -Sql "SELECT rolname, rolconnlimit FROM pg_roles WHERE rolname = 'tg_user';"

    Save-GambarSection -FileName "gambar_15_uji6_ssl_dan_connlimit.txt" -Num 15
}

function Show-Gambar16 {
    Start-GambarSection -Num 16 `
        -Langkah "Pengujian Tambahan 7 (Screenshot Browser Dashboard Admin Security)" `
        -Judul "Verifikasi Integrasi UAR Role PostgreSQL (tg_user = Least Privilege) di Web TrailGear" `
        -Keterangan "Gambar 16 diambil dari Browser (bukan terminal SQL)"

    Add-Line "Langkah ambil Screenshot Gambar 16 di Browser:" -Color Cyan
    Add-Line "  1. Pastikan server lokal berjalan:" -Color White
    Add-Line "       cd d:\Nyoba; .\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000" -Color Green
    Add-Line "  2. Login di http://127.0.0.1:8000/login/ menggunakan akun admin eksisting (admin1)." -Color White
    Add-Line "  3. Buka http://127.0.0.1:8000/dashboard/admin/security/" -Color White
    Add-Line "  4. Gulir ke bagian 'User Access Review (UAR) — Role Database PostgreSQL (pg_roles)'" -Color White
    Add-Line "     dan pastikan tg_user berstatus 'Sesuai Skema Least Privilege — MAINTAIN'." -Color White
    Add-Line ""

    Save-GambarSection -FileName "gambar_16_uji7_instruksi_browser.txt" -Num 16
}

# --- Dispatcher Utama ---
foreach ($num in $Gambar) {
    switch ($num) {
        1  { Show-Gambar1 }
        2  { Show-Gambar2 }
        3  { Show-Gambar3 }
        4  { Show-Gambar4 }
        5  { Show-Gambar5 }
        6  { Show-Gambar6 }
        7  { Show-Gambar7 }
        8  { Show-Gambar8 }
        9  { Show-Gambar9 }
        10 { Show-Gambar10 }
        11 { Show-Gambar11 }
        12 { Show-Gambar12 }
        13 { Show-Gambar13 }
        14 { Show-Gambar14 }
        15 { Show-Gambar15 }
        16 { Show-Gambar16 }
        default {
            Write-Host "[WARNING] Nomor Gambar tidak dikenali: $num (gunakan 1 s.d. 16)" -ForegroundColor Yellow
        }
    }
}
