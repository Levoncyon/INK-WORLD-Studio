"""P1.2 desktop acceptance with an independent full-resolution P1.1 baseline."""
import sys
from pathlib import Path
from time import monotonic,sleep
import shutil
import cv2
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from PySide6.QtWidgets import QApplication,QMessageBox
from PySide6.QtGui import QFontDatabase
from ui import Window
from structure_view import visualize

out = Path("results/p12")
out.mkdir(exist_ok=True,parents=True)
app = QApplication(sys.argv)
if app.platformName()=="offscreen":
    for font in ("msyh.ttc","georgia.ttf"):
        QFontDatabase.addApplicationFont("C:/Windows/Fonts/"+font)
errors = []
QMessageBox.warning = lambda parent,title,text: errors.append(text)
win = Window()
win.show()
panel = win.regions


def wait():
    start = last = monotonic()
    gap = 0
    while win.jobs or win.delay.isActive():
        app.processEvents()
        sleep(.005)
        now = monotonic()
        gap = max(gap,now-last)
        last = now
        assert now-start<60 and not errors, errors
    app.processEvents()
    assert not errors, errors
    print(round(last-start,3),"s max gap",round(gap*1000,1),"ms",flush=True)


path = Path(sys.argv[1])
win.import_file(path)
wait()
shutil.copyfile(path,out/"original.jpg")
rgb,small,a = win.data
p = panel.part
default = win.result
print("default",len(p.regions),min(r.area for r in p.regions.values()))
assert (np.asarray(Image.open(out/"source.png"))==rgb).all()
for key in ("detail","protect"):
    win.sliders[key].setValue(0)
    wait()
    assert np.mean(cv2.absdiff(default,win.result))>1
    win.sliders[key].setValue(getattr(win.defaults,key))
    wait()
    assert np.array_equal(default,win.result) and panel.part is p
win.inspect.click()
for level,merge in [(30,50),(60,85)]:
    panel.precision.setValue(level)
    panel.amount.setValue(merge)
    panel.rebuild.click()
    wait()
    q = panel.part
    print("precision",level,"merge",merge,len(q.regions),flush=True)
    assert q.maps is p.maps and not np.array_equal(q.labels,p.labels)
    assert not np.array_equal(default,win.result)
    if merge>50:
        assert len(q.regions)<len(p.regions)
    panel.undo.click()
    wait()
    assert panel.part is p and np.array_equal(win.result,default)
for i,name in [(2,"segments"),(11,"edges"),(4,"direction")]:
    panel.view.setCurrentIndex(i)
    app.processEvents()
    Image.fromarray(visualize(small,p,i)).save(out/(name+".png"))
win.grab().save(str(out/"desktop.png"))
win.export_file(out/"final.png")
wait()
win.close()
assert np.asarray(Image.open(out/"final.png")).shape==rgb.shape
print("PASS")
