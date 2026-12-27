$ErrorActionPreference = "Stop"
Remove-Item "HKCU:\Software\Classes\libreged" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $env:LOCALAPPDATA "Programs\LibreGED Companion") -Recurse -Force -ErrorAction SilentlyContinue

$Answer = Read-Host "Supprimer aussi les serveurs approuvés et copies temporaires du compagnon ? (o/N)"
if ($Answer -match "^[oOyY]$") {
    Remove-Item (Join-Path $env:APPDATA "LibreGED\Companion") -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item (Join-Path $env:LOCALAPPDATA "LibreGED\Companion") -Recurse -Force -ErrorAction SilentlyContinue
}
Write-Host "Programme et association libreged:// supprimés."
