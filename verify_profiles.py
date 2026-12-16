"""Exercise P1.3 through Qt. Inputs are a pixel city, an oil study and a photograph."""
from pathlib import Path
import sys
from time import monotonic,sleep
from itertools import combinations
import numpy as np
import cv2
from PIL import Image
from PySide6.QtWidgets import QApplication,QMessageBox
from PySide6.QtGui import QFontDatabase
from ui import Window
from image_modes import MODES
from tonal_analyzer import analyze

out = Path("results/p13")
out.mkdir(exist_ok=True,parents=True)
app = QApplication(sys.argv)
if app.platformName()=="offscreen":
    for font in ("msyh.ttc","georgia.ttf"):
        QFontDatabase.addApplicationFont("C:/Windows/Fonts/"+font)
errors = []
QMessageBox.warning = lambda parent,title,text:errors.append(text)
win = Window()
win.show()


def wait():
    start = last = monotonic()
    gap = 0
    while win.jobs or win.delay.isActive():
        app.processEvents()
        sleep(.005)
        now = monotonic()
        gap = max(gap,now-last)
        last = now
        assert last-start<90 and not errors,errors
    app.processEvents()
    assert not errors,errors
    return round(last-start,3),round(gap*1000,1)


for path,name,expected in zip(sys.argv[1:4],("city","oil","portrait"),("pixel","paint","photo"),strict=True):
    win.import_file(Path(path))
    print(name,"load",wait(),flush=True)
    rgb,small,a = win.data
    assert a.profile==win.detected==expected
    if name!="portrait":
        assert np.array_equal(np.asarray(Image.open(out/(name+".png"))),rgb)
    win.grab().save(str(out/(name+"-ui.png")))
    Image.fromarray(a.micro).save(out/(name+"-micro.png"))
    saved = win.regions.part
    old = win.result
    if expected=="paint":
        win.pigment.click()
        wait()
        assert not np.array_equal(old,win.result)
        Image.fromarray(win.result).save(out/"oil-monochrome.png")
        win.pigment.click()
        wait()
        assert np.array_equal(old,win.result)
    win.sliders["detail"].setValue(0)
    print("slider",wait(),float(cv2.absdiff(old,win.result).mean()),flush=True)
    assert not np.array_equal(old,win.result)
    win.sliders["detail"].setValue(82)
    wait()
    assert np.array_equal(old,win.result)
    prints = []
    for profile in (expected,*[i for i in MODES if i not in ("auto",expected)]):
        win.profile.setCurrentIndex(win.profile.findData(profile))
        print(profile,"switch",wait(),flush=True)
        assert win.data[2].profile==profile
        target = out/f"{name}-{profile}.png"
        win.export_file(target)
        print("export",wait(),flush=True)
        arr = np.array(Image.open(target))
        assert arr.shape==rgb.shape
        if rgb is win.data[1]:
            assert np.array_equal(arr,win.result)
        prints.append(arr)
    for left,right in combinations(prints,2):
        assert cv2.absdiff(left,right).mean()>3
    win.profile.setCurrentIndex(0)
    wait()
    assert win.data[2] is a and win.regions.part is saved and np.array_equal(old,win.result)
win.close()
# Equal gray, different chroma. A pin light and an enclosed outline.
sample = np.zeros((80,120,3),np.uint8)
sample[:,:60] = [255,0,0]
sample[:,60:] = [0,130,0]
sample[20,20] = 255
cv2.rectangle(sample,(75,40),(86,51),(255,255,255),1)
a = analyze(sample,"pixel")
assert a.micro[20,20]>200 and a.micro[45,80]>200 and a.micro[30,60]>200
assert abs(int(a.gray[30,10])-int(a.gray[30,100]))>10
print("PASS")
