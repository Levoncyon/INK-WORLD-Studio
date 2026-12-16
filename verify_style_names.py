"""Check label and personal-library compatibility without touching user data."""
import json
from dataclasses import asdict, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from hatching_engine import Settings
from languages import STYLE_LABELS, PRESETS, preset
from studio import Presets, decode
from ui import Window


def check(path):
    # Both personal names were valid prior to the bilingual refresh.
    old = {"铜版雕刻":replace(Settings(),language="mist",grain=31),
           "Atmospheric":replace(Settings(),language="copper",angle=12)}
    original = json.dumps({name:asdict(p) for name,p in old.items()}).encode()
    path.write_bytes(original)
    win = Window(path)
    assert win.presets.items==old
    for name,p in old.items():
        win.load_style(name)
        assert win.settings()==p
    assert path.read_bytes()==original
    win.presets.save("新预设",win.settings())
    assert Presets(path).items==old | {"新预设":win.settings()}
    assert set(STYLE_LABELS)==set(PRESETS)|{"custom"}
    for key,info in STYLE_LABELS.items():
        for alias in (key,info.zh,info.en,info.title,info.previous):
            if alias:
                assert decode({"language":alias}).language==key
        for combo in (win.language,win.regions.local_language):
            i = combo.findData(key)
            assert i>=0 and combo.itemText(i)==info.title
            assert combo.itemData(i,Qt.ToolTipRole)==info.description
            combo.setCurrentIndex(i)
        assert win.regions.local_base()==preset(key,win.defaults)
    assert decode({})==Settings()
    win.close()


if __name__=="__main__":
    app = QApplication(["test","-platform","offscreen"])
    with TemporaryDirectory() as directory:
        check(Path(directory)/"presets.json")
    print("PASS")
