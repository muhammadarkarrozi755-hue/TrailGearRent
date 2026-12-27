# Balikin file .tg_locked -> asli.
# Pemakaian:  .\decrypt.ps1 -Key "27731D1C7C4D963B9CC223EFB06D16C1" [-Root "$env:USERPROFILE"]
param(
  [Parameter(Mandatory=$true)][string]$Key,
  [string]$Root = $env:USERPROFILE
)
$k = [byte[]](-split (($Key -replace '(..)', '$1 ').Trim()) | ForEach-Object { [Convert]::ToByte($_, 16) })
$n = 0
Get-ChildItem -Path $Root -Recurse -File -Filter *.tg_locked -Force | ForEach-Object {
  try {
    $b = [System.IO.File]::ReadAllBytes($_.FullName)
    for ($i = 0; $i -lt $b.Length; $i++) { $b[$i] = $b[$i] -bxor $k[$i % $k.Length] }
    [System.IO.File]::WriteAllBytes($_.FullName.Substring(0, $_.FullName.Length - 10), $b)
    Remove-Item -LiteralPath $_.FullName -Force
    $n++
  } catch { Write-Warning $_.Exception.Message }
}
Write-Host "decrypted $n file"
