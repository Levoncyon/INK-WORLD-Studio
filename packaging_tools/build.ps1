param([string]$Python = ".\.venv\Scripts\python.exe", [string]$ISCC = "ISCC.exe")
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)
& $Python -m PyInstaller --noconfirm --clean --onedir --windowed --noupx --name "INK WORLD Studio" --icon assets/studio.ico --add-data "assets/studio.ico:assets" --version-file packaging_tools/version.txt --specpath . --paths . main.py
if ($LASTEXITCODE) { throw "PyInstaller failed" }
& $Python packaging_tools/notices.py
if ($LASTEXITCODE) { throw "Notices failed" }
New-Item -ItemType Directory -Force release | Out-Null
& $ISCC packaging_tools/setup.iss
if ($LASTEXITCODE) { throw "Installer failed" }
& $Python -m zipfile -c release/INK-WORLD-Studio-1.0-Windows-x64-Portable.zip "dist/INK WORLD Studio"
if ($LASTEXITCODE) { throw "ZIP failed" }
