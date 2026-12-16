"""Qt workflow, visual diagnostics and synthetic mask measurements."""
import sys
from pathlib import Path
from time import monotonic,sleep
import numpy as np
import cv2
from PIL import Image,ImageDraw,ImageFont
from PySide6.QtWidgets import QApplication,QMessageBox
from PySide6.QtCore import Qt,QPoint
from PySide6.QtTest import QTest
from PySide6.QtGui import QFontDatabase
from bird_fixture import fixture
from ui import Window
from structure_view import visualize,VIEWS
from regions import tensor

out = Path("results/structure")
out.mkdir(exist_ok=True)
bird,truth = fixture()
Image.fromarray(bird).save(out/"bird.png")
app = QApplication(sys.argv)
if app.platformName()=="offscreen":
    QFontDatabase.addApplicationFont("C:/Windows/Fonts/msyh.ttc")
    QFontDatabase.addApplicationFont("C:/Windows/Fonts/georgia.ttf")
errors = []
QMessageBox.warning = lambda parent,title,text: errors.append(text)
win = Window()
win.show()
app.processEvents()
win.inspect.click()
panel = win.regions
font = ImageFont.truetype("msyh.ttc",19)
cases = [("portrait",sys.argv[1]),("landscape",sys.argv[2]),("bird",out/"bird.png")]
if len(sys.argv)>3:
    cases.append(("reference",sys.argv[3]))
board = Image.new("RGB",(1320,340*len(cases)),"#202326")


def wait():
    start = monotonic()
    while win.jobs or win.delay.isActive():
        app.processEvents()
        assert not errors, errors
        sleep(.005)
        assert monotonic()-start<90
    app.processEvents()


def point(x,y):
    canvas = win.canvas
    pm = canvas.pixmap().deviceIndependentSize()
    h,w = panel.part.labels.shape
    return QPoint(round((canvas.width()-pm.width())/2+x*pm.width()/w),
                  round((canvas.height()-pm.height())/2+y*pm.height()/h))


def click(idx,ctrl=False):
    mask = (panel.part.labels==idx).astype('uint8')
    dist = cv2.distanceTransform(np.pad(mask,1),cv2.DIST_L2,3)
    _,_,_,(x,y) = cv2.minMaxLoc(dist[1:-1,1:-1])
    QTest.mouseClick(win.canvas,Qt.LeftButton,Qt.ControlModifier if ctrl else Qt.NoModifier,point(x,y))
    assert idx in panel.ids


for row,(name,path) in enumerate(cases):
    start = monotonic()
    win.import_file(Path(path))
    wait()
    p = panel.part
    assert win.path==Path(path)
    small = win.data[1]
    sizes = sorted(p.regions,key=lambda i:-p.regions[i].area)
    print(name, "first preview", round(monotonic()-start,3),"regions",len(sizes),
          "min",p.regions[sizes[-1]].area,"max",p.regions[sizes[0]].area,flush=True)
    assert sum(r.area for r in p.regions.values())==p.labels.size
    for r in p.regions.values():
        assert r.mask.shape==r.curvature_map.shape==r.brightness_map.shape==r.direction_field.shape
    for j in range(1,len(VIEWS)):
        panel.view.setCurrentIndex(j)
        app.processEvents()
        arr = visualize(small,p,j)
        im = Image.fromarray(arr)
        im.save(out/f"{name}-{j}.png")
        if j in (1,2,4):
            x,y = (1,2,4).index(j)*440,row*340
            im.thumbnail((432,300))
            board.paste(im,(x+(440-im.width)//2,y+34+(300-im.height)//2))
            ImageDraw.Draw(board).text((x+10,y+3),VIEWS[j],font=font,fill="#e8c489")
    if name=="bird":
        for label in range(1,7):
            target = truth==label if label<6 else truth>=3
            counts = np.bincount(p.labels[target],minlength=max(sizes)+1)
            chosen = counts>np.bincount(p.labels.ravel())*.5
            prediction = chosen[p.labels]
            print(label,"majority IoU",round((prediction&target).sum()/(prediction|target).sum(),3),
                  "regions",chosen.sum(),flush=True)
    panel.view.setCurrentIndex(2)
    app.processEvents()
    click(sizes[0])
    win.grab().save(str(out/f"{name}-ui.png"))
    idx = sizes[0]
    original = win.result.copy()
    panel.align.click()
    wait()
    assert panel.part.regions[idx].strategy.angle==round(p.regions[idx].main_angle)
    panel.category.activated.emit(3)
    assert panel.part.regions[idx].category=="放射状结构"
    win.sliders["angle"].setValue(52)
    panel.apply.click()
    win.sliders["angle"].setValue(-32)
    wait()
    mask = p.labels==idx
    assert np.array_equal(win.result[~mask],original[~mask])
    assert not np.array_equal(win.result[mask],original[mask])
    panel.visibility.click()
    wait()
    assert (win.result[mask]==win.paper).all()
    if name=="landscape":
        target = out/"hidden.png"
        win.export_file(target)
        wait()
        full = np.asarray(Image.open(target))
        assert full.shape==win.data[0].shape
        mapped = cv2.resize(mask.astype('uint8'),full.shape[1::-1],interpolation=cv2.INTER_NEAREST)
        assert (full[mapped>0]==win.paper).all()
    panel.visibility.click()
    panel.follow.click()
    wait()
    assert np.array_equal(original,win.result)
    panel.view.setCurrentIndex(2)
    click(sizes[1],True)
    panel.merge.click()
    wait()
    assert len(panel.part.regions)==len(sizes)-1
    h,w = mask.shape
    x = np.median(np.where(mask)[1])
    panel.cut.click()
    QTest.mousePress(win.canvas,Qt.LeftButton,pos=point(x,5))
    QTest.mouseRelease(win.canvas,Qt.LeftButton,pos=point(x,h-5))
    wait()
    assert len(panel.part.regions)==len(sizes) and p.maps is panel.part.maps
    assert sum(r.area for r in panel.part.regions.values())==mask.size
    win.inspect.click()
    win.inspect.click()
board.save(out/"overview.png")
for angle in (0,30,60,90):
    y,x = np.mgrid[:160,:160]
    t = np.deg2rad(angle)
    stripes = (128+100*np.sin(.4*(y*np.cos(t)-x*np.sin(t)))).astype('uint8')
    error = np.abs(np.sin(tensor(stripes,5)[0][20:-20,20:-20]-t))
    assert np.degrees(np.arcsin(error.mean())) < 1
win.close()
print("PASS")
