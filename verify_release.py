"""Diagnostics for the installed executable. Uses an isolated preset store."""
import hashlib
import json
import sys
import time
import traceback
from pathlib import Path
from PIL import Image
import numpy as np
from PySide6.QtCore import QMimeData,QUrl,QPoint,Qt,QTimer
from PySide6.QtGui import QDragEnterEvent,QDropEvent
from PySide6.QtWidgets import QMessageBox
from ui import Window
from bird_fixture import fixture
from languages import PRESETS
from studio import Presets


def verify(app,root,phase):
    if phase not in ("first","restart"):
        return 2
    root.mkdir(parents=True,exist_ok=True)
    checks = {"frozen":getattr(sys,"frozen",False),"instance":phase}
    errors = []
    warn = QMessageBox.warning
    QMessageBox.warning = lambda parent,title,message: errors.append(title)
    w = Window(root/"settings"/"presets.json")
    w.resize(1210,800)
    w.show()
    app.processEvents()

    def wait(expected=None):
        start = time.monotonic()
        while w.jobs or w.delay.isActive():
            app.processEvents()
            time.sleep(.005)
            assert time.monotonic()-start < 100,errors
        app.processEvents()
        assert errors==([expected] if expected else []),errors
        errors.clear()

    def drop(path):
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path.resolve()))])
        args = (QPoint(75,155),Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier)
        for typ in (QDragEnterEvent,QDropEvent):
            event = typ(*args)
            app.sendEvent(w,event)
            assert event.isAccepted()

    try:
        real = Presets().path.resolve()
        assert real.is_absolute() and not real.is_relative_to(Path(sys.executable).parent)
        assert not w.windowIcon().pixmap(32,32).isNull()
        checks["icon_and_user_path"] = True
        src = root/"飞鹰 示例.png"
        if phase=="first":
            Image.fromarray(fixture()[0]).save(src)
            drop(src)
            wait()
            assert w.path==src.resolve()
            checks["drop"] = True
            analysis = w.data[2]
            styles = {}
            for key in PRESETS:
                w.language.setCurrentIndex(w.language.findData(key))
                wait()
                assert w.data[2] is analysis
                styles[key] = hashlib.sha256(w.result.tobytes()).hexdigest()
                if key=="dore":
                    w.pin.click()
                if key=="copper":
                    w.grab().save(str(root/"studio.png"))
            assert len(set(styles.values()))==5
            checks["styles"] = styles
            w.compare.setCurrentIndex(0)
            w.language.setCurrentIndex(w.language.findData("dore"))
            wait()
            w.sliders["spacing"].setValue(9)
            wait()
            assert styles["dore"]!=hashlib.sha256(w.result.tobytes()).hexdigest()
            w.presets.save("Studio QA",w.settings())
            checks["changed_and_saved"] = True
            def capture():
                modal = app.activeModalWidget()
                if modal:
                    modal.grab().save(str(root/"about.png"))
                    modal.accept()
            QTimer.singleShot(220,capture)
            w.about.click()
            assert (root/"about.png").exists()
            old = w.data
            w.import_file(root/"missing.png")
            wait("无法导入图片")
            assert w.data is old
            w.export_file(root/"missing"/"no.png")
            wait("PNG 导出失败")
            checks["error_dialogs"] = True
        else:
            w.load_style("Studio QA")
            assert w.settings().spacing==9 and w.settings().language=="dore"
            checks["persisted"] = True
            second = root/"第二张.jpg"
            with Image.open(src) as im:
                im.resize((1600,1056)).save(second)
            for path in (src,second,src,second):
                drop(path)
            wait()
            assert w.path==second.resolve() and w.data[1].shape[1]==1400
            target = root/"导出.png"
            w.export_file(target)
            wait()
            with Image.open(target) as im:
                assert im.format=="PNG" and im.size==(1600,1056)
                im.verify()
            checks["replacement_and_full_png"] = True
        checks["passed"] = True
    except Exception:
        checks["failure"] = traceback.format_exc()
    finally:
        QMessageBox.warning = warn
        (root/(phase+".json")).write_text(json.dumps(checks,indent=2),encoding="utf8")
        w.close()
    return 0 if checks.get("passed") else 1
