"""Exercise the real window and async original-size export with the P1.5 originals."""
from pathlib import Path
from time import monotonic,sleep
import sys,json
import numpy as np
import cv2
from PIL import Image
from PySide6.QtCore import Qt,QPoint
from PySide6.QtTest import QTest
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication,QMessageBox
from ui import Window
from languages import PRESETS

src,out = Path("results/p15"),Path("results/p16")
out.mkdir(exist_ok=True)
app = QApplication(sys.argv)
for font in ("msyh.ttc","georgia.ttf"):
    QFontDatabase.addApplicationFont("C:/Windows/Fonts/"+font)
errors = []
QMessageBox.warning = lambda parent,title,text: errors.append(text)
win = Window()
win.show()
panel = win.regions
log = {}
def wait():
    start = monotonic()
    while win.jobs or win.delay.isActive():
        app.processEvents()
        sleep(.005)
        assert not errors and monotonic()-start<120,errors
    app.processEvents()
    assert not errors,errors
    return round(monotonic()-start,3)

def choose(box,key):
    i = box.findData(key)
    assert i>=0
    box.setCurrentIndex(i)

def export(file):
    win.export_file(out/file)
    wait()
    rgb = np.array(Image.open(out/file))
    assert rgb.shape==win.data[0].shape
    return rgb

def click(u,v):
    c = win.canvas
    pm = c.pixmap().deviceIndependentSize()
    pos = QPoint(round(c.width()/2+(u-.5)*pm.width()),round(c.height()/2+(v-.5)*pm.height()))
    QTest.mouseClick(c,Qt.LeftButton,Qt.NoModifier,pos)
    app.processEvents()

# Spatial selections are proof recipes only. The renderer is unaware of these images.
cases = {
    "moon":("dore",[("copper","radial",4,lambda x,y,b:y<.52 and b>130),
                    ("copper","curve",10,lambda x,y,b:y>.68)]),
    "night":("mist",[("impression","short",12,lambda x,y,b:.25<x<.76 and .40<y<.8 and b>48),
                     ("mist","dots",19,lambda x,y,b:y>.80)]),
    "forest":("impression",[("copper","flow",14,lambda x,y,b:x<.44 and y<.64 and b<166),
                           ("mist","straight",22,lambda x,y,b:y>.78)]),
    "mural":("copper",[("dore","cross",0,lambda x,y,b:.32<x<.92 and .32<y<.73),
                       ("wood","flow",5,lambda x,y,b:y<.15 or y>.83)])}
for name,(key,recipe) in cases.items():
    win.reset()
    win.import_file(src/f"{name}-source.png")
    wait()
    part,a = panel.part,win.data[2]
    rec = log[name] = {}
    h,w = part.labels.shape
    rec["size"] = win.data[0].shape[1::-1]
    for edition in (("faithful","bold","art","p13") if name=="forest" else ("faithful",)):
        choose(win.edition,edition)
        wait()
        ref = np.array(Image.open(src/f"{name}-{edition}.png"))
        actual = win.result if ref.shape==win.result.shape else export(name+"-compat.png")
        assert np.array_equal(ref,actual),(name,edition,np.abs(ref.astype(float)-actual).mean())
    if name=="forest":
        for style in PRESETS:
            choose(win.language,style)
            wait()
            Image.fromarray(win.result).save(out/f"style-{style}.png")
    choose(win.language,key)
    wait()
    before = win.result.copy()
    base = export(name+"-global.png")
    win.inspect.setChecked(True)
    panel.view.setCurrentIndex(2)
    click(.45,.41)
    assert len(panel.ids)==1
    taken = []
    for lang,pattern,amount,test in recipe:
        ids = []
        for i,r in part.regions.items():
            x,y,bw,bh = r.bounding_box
            if i not in taken and test((x+bw/2)/w,(y+bh/2)/h,r.brightness_map[r.mask].mean()):
                ids.append(i)
        assert ids,(name,pattern)
        panel.ids = ids
        panel.refresh()
        choose(panel.local_language,lang)
        choose(panel.local_pattern,pattern)
        if pattern=="radial":
            win.pick_center.click()
            click(.74,.17)
            assert abs(win.origin[0]-.74)<.01
        panel.local_compression.setValue(amount)
        panel.apply_local.click()
        rec[pattern] = [len(ids),wait()]
        assert panel.part.maps is part.maps and win.data[2] is a
        taken.extend(ids)
        mask = np.isin(part.labels,taken)
        assert np.array_equal(win.result[~mask],before[~mask])
        changed = np.any(win.result!=before,axis=2)
        assert changed[np.isin(part.labels,ids)].any()
    if name=="forest":
        win.grab().save(str(out/"desktop.png"))
    mixed = export(name+"-local.png")
    native = cv2.resize(part.labels,base.shape[1::-1],interpolation=cv2.INTER_NEAREST)
    changed = np.any(mixed!=base,axis=2)
    assert not changed[~np.isin(native,taken)].any() and changed.any()
    if win.data[0] is win.data[1]:
        assert np.array_equal(mixed,win.result)
    # Changing the global language cannot replace an assigned region's settings.
    original_strategy = panel.part.regions[taken[0]].strategy
    choose(win.language,"wood")
    wait()
    assert panel.part.regions[taken[0]].strategy is original_strategy
    choose(win.language,key)
    wait()
    rec["changed_pct"] = round(100*changed.mean(),2)
    rec["outside"] = 0
    panel.ids = taken
    panel.refresh()
    panel.follow.click()
    wait()
    assert np.array_equal(before,win.result)
    win.inspect.setChecked(False)
    print(name,rec,flush=True)
    (out/"metrics.json").write_text(json.dumps(log,indent=2))
win.close()
print("PASS")
