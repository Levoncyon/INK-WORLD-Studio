"""Run with -platform offscreen so clipboard tests never modify the system clipboard."""
import sys,json,time,tempfile
from pathlib import Path
from itertools import combinations
from unittest.mock import patch
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from PySide6.QtCore import QMimeData,QUrl,QPoint,Qt,QTimer
from PySide6.QtGui import QDragEnterEvent,QDropEvent,QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QMessageBox,QFileDialog,QInputDialog,QPushButton
from ui import Window
from studio import Presets
from languages import PRESETS,LANGUAGES

app = QApplication(sys.argv)
assert app.platformName()=="offscreen"
from PySide6.QtGui import QFontDatabase
for font in ("msyh.ttc","georgia.ttf"):
    QFontDatabase.addApplicationFont("C:/Windows/Fonts/"+font)
out = Path("results/p17")
out.mkdir(exist_ok=True,parents=True)
src = Path("results/p15")
def source(name):
    return (src/f"{name}-source.png").resolve()

errors = []
QMessageBox.warning = lambda parent,title,text:errors.append((title,text))
tmp = tempfile.TemporaryDirectory()
path = Path(tmp.name)/"预设.json"

def window():
    w = Window(path)
    w.resize(1260,820)
    w.show()
    app.processEvents()
    w.activateWindow()
    app.processEvents()
    return w

w = window()
def wait():
    start = time.monotonic()
    while w.jobs or w.delay.isActive():
        app.processEvents()
        assert time.monotonic()-start<110
        time.sleep(.005)
    app.processEvents()
    assert not errors,errors

def grab(name):
    app.processEvents()
    assert w.grab().save(str(out/(name+".png")))

def drag(files,pos=QPoint(50,120),shot=False):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(f)) for f in files])
    args = (pos,Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier)
    enter = QDragEnterEvent(*args)
    QApplication.sendEvent(w,enter)
    assert enter.isAccepted() and w.canvas.styleSheet()
    if shot:
        grab("drag")
    drop = QDropEvent(*args)
    QApplication.sendEvent(w,drop)
    assert drop.isAccepted() and not w.canvas.styleSheet()

def shortcut(key):
    w.activateWindow()
    app.processEvents()
    assert w.isActiveWindow()
    QTest.keyClick(app.focusWidget() or w,key,Qt.ControlModifier)
    app.processEvents()

def choose(key):
    w.language.setCurrentIndex(w.language.findData(key))

choose("impression")
w.sliders["grain"].setValue(15)
w.sliders["width"].setValue(122)
w.paper = (243,241,226)
w.custom_paper = True
w.origin = (.22,.43)
expected = w.settings()
with patch.object(QInputDialog,"getText",return_value=("春日",True)):
    w.store_button.click()
assert Presets(path).items["春日"]==expected
for name in ("春日","木刻版画","dore","  "):
    try:
        w.presets.save(name,w.defaults)
        raise AssertionError(name)
    except ValueError:
        pass
w.close()
w = window()
def dialog_action(title):
    def press():
        d = app.activeModalWidget()
        if title=="加载":
            d.grab().save(str(out/"library.png"))
        next(b for b in d.findChildren(QPushButton) if b.text()==title).click()
    QTimer.singleShot(60,press)
    w.library.click()
dialog_action("加载")
assert w.settings()==expected
with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
    dialog_action("删除")
assert not Presets(path).items
print("presets PASS",flush=True)
with patch.object(QFileDialog,"getOpenFileName",return_value=(str(source("forest")),"")) as dlg:
    shortcut(Qt.Key_O)
    assert dlg.called
wait()
assert w.path==source("forest")
w.inspect.click()
r = w.regions
r.ids = [max(r.part.regions,key=lambda i:r.part.regions[i].area)]
r.refresh()
r.local_language.setCurrentIndex(r.local_language.findData("wood"))
r.apply_local.click()
wait()
assert r.part.regions[r.ids[0]].strategy.local
w.inspect.click()
w.pin.click()
drag([source("moon")],shot=True)
job = w.jobs["load"]
drag([source("moon")])
assert job is w.jobs["load"]
drag([source("forest")],QPoint(550,375))
drag([source("night")],QPoint(30,30))
wait()
assert w.path==source("night") and w.reference is None
assert w.settings()==expected and not r.ids and r.previous is None
assert not any(reg.strategy for reg in r.part.regions.values())
assert w.result.shape==w.data[1].shape
previous = w.data
drag([path])
assert "不支持" in w.status.text()
drag([path,path])
assert "一张" in w.status.text()
bad = path.with_suffix(".png")
bad.write_bytes(b"broken image")
drag([bad])
while "load" in w.jobs:
    app.processEvents()
    time.sleep(.005)
assert errors.pop()[0]=="无法导入图片"
wait()
assert w.data is previous
img = QImage(str(source("mural"))).scaled(512,310)
app.clipboard().setImage(img)
w.inspect.setChecked(True)
r.precision.setFocus()
app.processEvents()
shortcut(Qt.Key_V)
wait()
assert w.data[0].shape==(310,512,3)
w.compare.setCurrentIndex(1)
target = out/"clipboard.png"
with patch.object(QFileDialog,"getSaveFileName",return_value=(str(target),"")) as dlg:
    shortcut(Qt.Key_S)
    assert dlg.called
wait()
assert np.array_equal(np.asarray(Image.open(target)),w.result)
print("drop, replacement, invalid image, shortcuts PASS",flush=True)
w.reset()
names = ("moon","night","forest","mural")
log = {}
sheet = Image.new("RGB",(1572,1200),"#1e2124")
draw = ImageDraw.Draw(sheet)
font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc",19)
for j,name in enumerate(names):
    drag([source(name)])
    wait()
    a = w.data[2]
    images = {}
    for i,key in enumerate(PRESETS):
        choose(key)
        wait()
        assert w.data[2] is a and w.ready_version==w.version
        images[key] = w.result
        if name=="forest":
            assert np.array_equal(w.result,np.array(Image.open(f"results/p16/style-{key}.png")))
        im = Image.fromarray(w.result)
        im.thumbnail((304,250))
        x,y = 6+312*i,300*j
        sheet.paste(im,(x+(304-im.width)//2,y+40+(250-im.height)//2))
        draw.text((x+7,y+5),LANGUAGES[key],fill="#ebc489",font=font)
        if name=="moon" and key=="dore":
            w.compare.setCurrentIndex(1)
            w.divider.setValue(42)
            grab("original")
        if name=="forest" and key=="copper":
            w.pin.click()
        if name=="forest" and key=="impression":
            assert w.reference is images["copper"]
            QTest.mouseClick(w.canvas,Qt.LeftButton,pos=QPoint(w.canvas.width()//3,220))
            assert 20<w.divider.value()<40
            for pos in (16,70,50):
                w.divider.setValue(pos)
            grab("split")
            w.original.click()
            assert not w.split_bar.isVisible()
            w.original.click()
            assert w.split_bar.isVisible() and not w.jobs and not w.delay.isActive()
    diffs = {k+"-"+l:round(float(np.abs(images[k].astype("f")-images[l]).mean()),2)
             for k,l in combinations(PRESETS,2)}
    assert min(diffs.values())>0
    log[name] = diffs
    print(name,min(diffs.values()),flush=True)
    w.compare.setCurrentIndex(0)
sheet.save(out/"styles.png")
(out/"metrics.json").write_text(json.dumps(log,indent=2))
w.close()
tmp.cleanup()
print("PASS")
