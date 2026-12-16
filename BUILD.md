# Windows x64 packaging

Use a clean checkout in a writable directory. The validated toolchain is CPython 3.14.5 x64, PyInstaller 6.22.3 and Inno Setup 6.7.4. Use PowerShell from the repository root. The build uses the existing ICO file. Run `packaging_tools/icon.py` only when regenerating that asset.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r packaging_tools/windows-lock.txt
.\.venv\Scripts\python.exe -m pip check
.\packaging_tools\build.ps1 -ISCC 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe'
```

Pass the actual compiler path if it differs. The current workspace also supports `-ISCC .\build\tools\Inno\ISCC.exe`. A compatible unpinned runtime may be installed using requirements-build.txt instead of the release lock. The build replaces the generated application directory under dist. It creates a windowed PyInstaller onedir application with an embedded Windows icon, version resources, the Qt icon asset, dependency notices, a per-user installer and a portable ZIP in release. Keep the Inno Setup AppId unchanged for upgrades.

## Validate the binaries

```powershell
.\packaging_tools\check.ps1 -Exe '.\dist\INK WORLD Studio\INK WORLD Studio.exe' -Output 'build\qa-01'
Get-FileHash release\* -Algorithm SHA256
```

Use an empty output directory for each run. The script launches the executable twice with only the Windows system directories in PATH. It generates its own image, uses a separate test preset file, invokes UI actions, verifies PNG dimensions, and saves screenshots and JSON. Pass the installed executable to repeat the test after Setup. For a separate clean-machine check, use a fresh x64 Windows VM without Python, install the package, drag a file from Explorer, save a personal preset, restart, export a PNG and uninstall.

## Release

Use the same reviewed commit for the source archive and the Windows build. Check the GitHub account and existing repositories before adding a remote. Keep the repository private. If an existing project has history, reconcile it before tagging or publishing. Never force-push over that history. Attach the two Windows packages, source ZIP and SHA256SUMS.txt to a draft with [release notes](RELEASE.md).
