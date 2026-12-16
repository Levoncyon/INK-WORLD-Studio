"""Render four originals via Qt; compare P1.3, cut support, focus and cache reuse."""
import sys
import json
from time import monotonic,sleep
from pathlib import Path
from dataclasses import replace
import cv2
import numpy as np
from PIL import Image
from PySide6.QtWidgets import QApplication,QMessageBox
from PySide6.QtGui import QFontDatabase
from ui import Window
from renderer import render
from tone_design import Design
from ink_blocks import divide
from structure_view import boundaries
from tonal_analyzer import analyze

out = Path("results/p15")
out.mkdir(parents=True,exist_ok=True)
app = QApplication(sys.argv)
if app.platformName()=="offscreen":
    for font in ("msyh.ttc","georgia.ttf"):
        QFontDatabase.addApplicationFont("C:/Windows/Fonts/"+font)
errors = []
QMessageBox.warning = lambda parent,title,text:errors.append(text)
win = Window()
win.show()
log = {}


def wait():
    start = last = monotonic()
    gap = 0
    while win.jobs or win.delay.isActive():
        app.processEvents()
        sleep(.005)
        now = monotonic()
        gap = max(gap,now-last)
        last = now
        assert last-start<100 and not errors,errors
    app.processEvents()
    assert not errors,errors
    return round(last-start,3),round(gap*1000,1)


def check_cuts(a,part,settings,printed,name):
    h,w = a.gray.shape
    design = Design(part,(h,w))
    # Compare fully composited outputs with the identical block distribution.
    without = render(a,replace(settings,negative=0),partition=part)
    Image.fromarray(without).save(out/f"{name}-uncut.png")
    change = cv2.absdiff(without,printed).max(axis=2)
    changed = change>0
    assert changed.any()
    labels = cv2.resize(part.labels,(w,h),interpolation=cv2.INTER_NEAREST)
    seam = boundaries(labels)
    assert not (changed&seam).any()
    allowed = np.zeros((h,w),bool)
    for start in range(0,h,192):
        rows = slice(start,min(h,start+192))
        sample = design.sample(rows)
        d,f,m = design.reconstruct(a,settings,rows,sample)
        masks = divide(d,f,m,settings)
        assert np.allclose(sum(masks),1,atol=2e-6)
        allowed[rows] = sample[2] & (masks.black>.08)
    assert not (changed&~allowed).any()
    Image.fromarray(change).save(out/f"{name}-cuts.png")
    return int(changed.sum())


for name,path in zip(("forest","night","mural","moon"),sys.argv[1:5],strict=True):
    win.import_file(Path(path))
    rec = log[name] = {"load":wait()}
    rgb,small,a = win.data
    part = win.regions.part
    rec["size"] = list(rgb.shape[1::-1])
    Image.fromarray(rgb).save(out/f"{name}-source.png")
    checksum = [hash(x.tobytes()) for x in (a.gray,a.direction,part.labels)]
    for code in ("p13","faithful","bold","art"):
        win.edition.setCurrentIndex(win.edition.findData(code))
        timing = wait()
        assert win.regions.part is part and win.data[2] is a
        target = out/f"{name}-{code if code!='p13' else 'compat'}.png"
        win.export_file(target)
        export = wait()
        printed = np.array(Image.open(target))
        assert printed.shape==rgb.shape
        if rgb is small:
            assert np.array_equal(win.result,printed)
        if code=="p13":
            assert np.array_equal(printed,np.array(Image.open(out/f"{name}-p13.png")))
        else:
            paper = win.settings().paper
            rec[code] = {"preview":timing,"export":export,
                         "black":round(100*float((printed.max(2)==0).mean()),2),
                         "paper":round(100*float((printed==paper).all(2).mean()),2)}
        if code=="bold":
            rec["cut_pixels"] = check_cuts(a if rgb is small else analyze(rgb,a.profile),
                                           part,win.settings(),printed,name)
            if name=="night":
                win.plate_button.click()
                app.processEvents()
                win.grab().save(str(out/"desktop.png"))
                win.plate_button.click()
    assert rec["bold"]["black"]>rec["faithful"]["black"]
    assert rec["bold"]["paper"]>rec["faithful"]["paper"]
    assert checksum==[hash(x.tobytes()) for x in (a.gray,a.direction,part.labels)]
    if name=="night":
        original = win.result
        win.inspect.click()
        idx = max(part.regions,key=lambda i:part.regions[i].area)
        panel = win.regions
        panel.ids=[idx]
        panel.refresh()
        panel.focus_button.click()
        wait()
        mask = part.labels==idx
        assert panel.part.regions[idx].focus
        assert np.array_equal(win.result[~mask],original[~mask])
        assert np.any(win.result[mask]!=original[mask])
        panel.focus_button.click()
        wait()
        assert np.array_equal(win.result,original)
        win.inspect.click()
        for key,slider in win.plate_sliders.items():
            value = slider.value()
            slider.setValue(0)
            wait()
            assert np.any(win.result!=original),key
            slider.setValue(value)
            wait()
            assert np.array_equal(win.result,original)
    print(name,rec,flush=True)
win.close()
(out/"metrics.json").write_text(json.dumps(log,indent=2),encoding="utf8")
print("PASS")
