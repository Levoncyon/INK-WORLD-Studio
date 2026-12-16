# INK WORLD Studio 1.0

Turn photographs, illustrations and paintings into engraved prints on Windows. Shape the light with crosshatching, carve highlights into dark areas and compare two treatments on the same canvas. Processing runs locally on the CPU without a model or a network service.

[中文操作指南](docs/guide-zh.md) · [Windows build](BUILD.md) · [Release checks](docs/TESTING.md) · [Interface checks](docs/BRAND.md) · [Changes](CHANGELOG.md)

![Packaged Windows app comparing Doré and copperplate treatments](docs/studio.png)

## Install and run

The Windows x64 packages include Python, Qt and the imaging libraries. The interface is in Simplified Chinese. Choose the `v1.0-brand` build for the sun and moon emblem and updated interface. The original `v1.0` tag preserves the earlier desktop design.

- **Installer** — Run `INK-WORLD-Studio-1.0-Windows-x64-Setup.exe` and launch INK WORLD Studio from Start. The default installation is per user. Uninstall through Windows Settings.
- **Portable** — Extract the entire portable ZIP and run `INK WORLD Studio.exe` inside its folder. Keep the adjacent `_internal` directory. Personal presets still use the Windows profile.

The binaries are unsigned. Compare the SHA-256 of a downloaded asset with the digest from a trusted copy of the release manifest.

## Make a print

1. Drop one PNG, JPEG, WebP, BMP or TIFF file anywhere on the window. Ctrl+O opens the file picker and Ctrl+V pastes an image.
2. Choose Doré, copperplate, woodcut, Impressionist or atmospheric rendering. Adjust ink, spacing, paper and the balance of dark masses and light cuts. Seven mark types include radial lines and stippling.
3. Open 区域分析 to select regions. Ctrl-click to extend the selection. Apply a local treatment or restore global behavior.
4. Click 固定左图 to pin a preview. Change a setting and drag the split to compare. Save global settings with 保存预设 and reload them from 我的预设.
5. Press Ctrl+S to render the full image to PNG. The comparison divider and editor overlays are excluded.

## Run from source

Use 64-bit Python 3.12 or newer with compatible package wheels. The release was built with Python 3.14.5 on Windows x64.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

An optional input path can be followed by `--language=dore`, `--language=copper`, `--language=wood`, `--language=impression` or `--language=mist`. To package, install the [locked build environment](packaging_tools/windows-lock.txt) and Inno Setup, then run `packaging_tools\build.ps1` as described in [BUILD.md](BUILD.md).

## Storage and limitations

- Presets retain the P1.7 location under the Windows local data folder, normally `%LOCALAPPDATA%\INK WORLD\presets.json`. About → Show Details displays the resolved path. The installer does not manage this file. Back it up before migrating to another computer.
- Logs rotate under `%LOCALAPPDATA%\INK WORLD\logs`. Errors can include local paths. Review logs before sharing them.
- Region assignments, the last unsaved settings and the comparison image are session-only. Region detection follows visual edges, so some objects need manual merging or splitting.
- Large exports need additional RAM. The preview may be smaller than the source. Transparent input is composited on white. One image is edited at a time.
- The bundled smoke test generates its own artwork. Earlier development tests may require external samples and local baseline images excluded from this repository.

## License

INK WORLD Studio is licensed under **GPL-3.0-only**. See [LICENSE](LICENSE). Third-party components retain their own terms. Binary distributions include a ThirdParty directory with notices. The screenshots show the project's procedural eagle fixture.
