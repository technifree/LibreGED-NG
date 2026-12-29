$ErrorActionPreference = "Stop"
$Source = Split-Path -Parent $MyInvocation.MyCommand.Path

$Python = Get-Command python.exe -ErrorAction SilentlyContinue
if (-not $Python) {
    throw "Python 3 est requis. Installez Python 3 avec Tcl/Tk, puis relancez ce script."
}
$PythonPath = $Python.Source
$PythonW = Join-Path (Split-Path -Parent $PythonPath) "pythonw.exe"
if (-not (Test-Path $PythonW)) {
    throw "pythonw.exe est introuvable. Réinstallez Python 3 avec le composant Tcl/Tk."
}
& $PythonPath -c "import tkinter" 2>$null
if ($LASTEXITCODE -ne 0) { throw "Tkinter est absent de cette installation Python." }

$Install = Join-Path $env:LOCALAPPDATA "Programs\LibreGED Companion"
New-Item -ItemType Directory -Force -Path $Install | Out-Null
Copy-Item (Join-Path $Source "companion.py") (Join-Path $Install "companion.py") -Force
foreach ($Notice in @("LICENSE", "THIRD_PARTY_NOTICES.md")) {
    if (Test-Path (Join-Path $Source $Notice)) { Copy-Item (Join-Path $Source $Notice) (Join-Path $Install $Notice) -Force }
}

$Protocol = "HKCU:\Software\Classes\libreged"
New-Item -Path $Protocol -Force | Out-Null
Set-Item -Path $Protocol -Value "URL:LibreGED Companion Protocol"
New-ItemProperty -Path $Protocol -Name "URL Protocol" -Value "" -PropertyType String -Force | Out-Null
$Command = Join-Path $Protocol "shell\open\command"
New-Item -Path $Command -Force | Out-Null
$Value = '"' + $PythonW + '" "' + (Join-Path $Install "companion.py") + '" "%1"'
Set-Item -Path $Command -Value $Value

Write-Host "LibreGED Companion installé pour l'utilisateur courant."
Write-Host "Aucun service permanent ni port réseau n'a été créé."
