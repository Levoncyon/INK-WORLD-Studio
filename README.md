# INK WORLD Studio 1.0

[Windows x64 installer](https://github.com/Levoncyon/INK-WORLD-Studio/releases/download/v1.0.0/INK-WORLD-Studio-1.0-Windows-x64-Setup.exe) · [Portable ZIP](https://github.com/Levoncyon/INK-WORLD-Studio/releases/download/v1.0.0/INK-WORLD-Studio-1.0-Windows-x64-Portable.zip) · [Linux x86-64](https://github.com/Levoncyon/INK-WORLD-Studio/releases/download/v1.0.0/INK-WORLD-Studio-1.0-Linux-x86_64.tar.gz) · [Release notes and checksums](https://github.com/Levoncyon/INK-WORLD-Studio/releases/tag/v1.0.0)

Turn photographs, illustrations and paintings into engraved prints on Windows and Linux. Shape the light with crosshatching, carve highlights into dark areas and compare two treatments on the same canvas. Processing runs locally on the CPU without a model or a network service.

[中文操作指南](docs/guide-zh.md) · [Windows build](BUILD.md) · [Release checks](docs/TESTING.md) · [Interface checks](docs/BRAND.md) · [Changes](CHANGELOG.md)

| Claude Monet · Oil on canvas | INK WORLD · Engraving study |
|:---:|:---:|
| [![Two figures beside the Epte, reflected in the water](docs/monet-epte.jpg)](docs/monet-epte.jpg) | [![Black-and-white rendering of the same scene with fine hatching](docs/monet-epte-ink.png)](docs/monet-epte-ink.png) |

*Jean-Pierre Hoschedé and Michel Monet on the Bank of the Epte*, c. 1887–1890. The [public-domain reproduction on Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Claude_Monet_-_Jean-Pierre_Hosched%C3%A9_and_Michel_Monet_on_the_Bank_of_the_Epte.jpg) credits the National Gallery of Canada. The engraving is a digital interpretation made with INK WORLD. Select either image to inspect the full-size detail.

## Install and run

The Windows x64 and Linux x86-64 packages include Python, Qt and the imaging libraries. The interface is in Simplified Chinese with bilingual preset names. Use `v1.0.0` for the first public release. The older `v1.0` and `v1.0-brand` tags preserve development snapshots.

- **Installer** — Run `INK-WORLD-Studio-1.0-Windows-x64-Setup.exe` and launch INK WORLD Studio from Start. The default installation is per user. Uninstall through Windows Settings.
- **Windows portable** — Extract the entire portable ZIP and run `INK WORLD Studio.exe` inside its folder. Keep the adjacent `_internal` directory. Personal presets still use the Windows profile.
- **Linux x86-64** — Extract the entire tar.gz on a Linux filesystem and run `./"INK WORLD Studio/INK WORLD Studio"` from the extraction directory. The first Linux build targets Ubuntu 24.04 desktop (glibc 2.39, X11 or XWayland). Install a Chinese font such as `fonts-noto-cjk` if labels appear as squares. ARM64 and older systems are untested.

The binaries are unsigned. Compare the SHA-256 of a downloaded asset with the digest from a trusted copy of the release manifest.

## Make a print

![INK WORLD Studio comparing the painting with a live Doré-style preview](docs/monet-studio.png)

1. Drop one PNG, JPEG, WebP, BMP or TIFF file anywhere on the window. Ctrl+O opens the file picker and Ctrl+V pastes an image.
2. Choose a preset under 主风格. Copper Engraving and Woodcut emulate printmaking techniques. Doré-inspired and Impressionist Print describe artistic styles. Atmospheric prioritizes the visual expression of haze and shadow. Adjust ink, spacing, paper and the balance of dark masses and light cuts. Seven mark types include radial lines and stippling.
3. Open 区域分析 to select regions. Ctrl-click to extend the selection. Apply a local treatment or restore global behavior.
4. Click 固定左图 to pin a preview. Change a setting and drag the split to compare. Save global settings with 保存预设 and reload them from 我的预设.
5. Press Ctrl+S to render the full image to PNG. The comparison divider and editor overlays are excluded.

## Run from source

Use 64-bit Python 3.12 or newer with compatible package wheels. The Windows build uses Python 3.14.5 and the Linux build uses Python 3.12.3.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

An optional input path can be followed by `--language=dore`, `--language=copper`, `--language=wood`, `--language=impression` or `--language=mist`. To package, install the [locked build environment](packaging_tools/windows-lock.txt) and Inno Setup, then run `packaging_tools\build.ps1` as described in [BUILD.md](BUILD.md).

## Storage and limitations

- On Linux, presets normally live in `~/.local/share/INK WORLD/presets.json` and logs in `~/INK WORLD/logs`. The About dialog shows a Windows example for the log location.
- Presets retain the P1.7 location under the Windows local data folder, normally `%LOCALAPPDATA%\INK WORLD\presets.json`. About → Show Details displays the resolved path. The installer does not manage this file. Back it up before migrating to another computer.
- Logs rotate under `%LOCALAPPDATA%\INK WORLD\logs`. Errors can include local paths. Review logs before sharing them.
- Region assignments, the last unsaved settings and the comparison image are session-only. Region detection follows visual edges, so some objects need manual merging or splitting.
- Large exports need additional RAM. The preview may be smaller than the source. Transparent input is composited on white. One image is edited at a time.
- The bundled smoke test generates its own artwork. Earlier development tests may require external samples and local baseline images excluded from this repository.

## License

INK WORLD Studio is licensed under **GPL-3.0-only**. See [LICENSE](LICENSE). Third-party components retain their own terms. Binary distributions include a ThirdParty directory with notices. The software license does not change the public-domain status of Monet’s painting.
