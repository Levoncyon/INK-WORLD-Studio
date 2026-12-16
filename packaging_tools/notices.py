"""Carry license texts from the exact runtime wheels into both archives."""
from importlib.metadata import distribution
from pathlib import Path
import sys
import shutil

dest = Path("dist/INK WORLD Studio")
folder = dest/"ThirdParty"
folder.mkdir(exist_ok=True)
shutil.copyfile("LICENSE",dest/"LICENSE.txt")
shutil.copy("packaging_tools/LGPL-3.0.txt",folder)
shutil.copyfile(Path(sys.base_prefix)/"LICENSE.txt",folder/"Python.txt")
lines = ["INK WORLD Studio 1.0 | GPL-3.0-only",
         "Python "+sys.version.split()[0]+" https://www.python.org/downloads/",
         "Qt / PySide6 / Shiboken (shared libraries): https://download.qt.io/archive/",
         "Qt source: https://code.qt.io/cgit/qt/qtbase.git/",
         "Qt for Python: https://code.qt.io/cgit/pyside/pyside-setup.git/",
         "Qt libraries are replaceable in _internal/PySide6.",
         "OpenCV: https://github.com/opencv/opencv-python",
         "Pillow: https://github.com/python-pillow/Pillow",
         "NumPy: https://github.com/numpy/numpy",
         "PyInstaller bootloader: https://github.com/pyinstaller/pyinstaller",
         "Bundled package versions:"]
for name in ("numpy","opencv-python-headless","Pillow","PySide6-Essentials","shiboken6","PyInstaller"):
    item = distribution(name)
    lines.append(name+" "+item.version)
    for f in item.files:
        if ".dist-info/" not in str(f) or not f.name.upper().startswith(("COPYING","LICENSE")):
            continue
        if "Commercial" in f.name:
            continue
        target = folder/name/Path(*f.parts[1:])
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(item.locate_file(f),target)
(folder/"NOTICE.txt").write_text("\n".join(lines),encoding="utf8")
