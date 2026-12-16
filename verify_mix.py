"""Run with portrait, landscape and building paths, optionally -platform offscreen."""
import sys
from pathlib import Path
from time import monotonic, sleep
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from PySide6.QtWidgets import QApplication
from ui import Window
from hatching_engine import regional_weights, STYLES

app = QApplication(sys.argv)
win = Window()
win.show()
out = Path("results")
out.mkdir(exist_ok=True)
font = ImageFont.truetype("msyh.ttc", 19)
board = Image.new("RGB",(1140,1020),"#212427")
detail = Image.new("RGB",(960,640),"#212427")


def wait():
    start = monotonic()
    while win.jobs or win.delay.isActive():
        app.processEvents()
        sleep(.005)
        assert monotonic()-start < 90


def tile(sheet, arr, x, y, width, height, title):
    img = Image.fromarray(arr)
    img.thumbnail((width-10,height-40), Image.Resampling.LANCZOS)
    sheet.paste(img,(x+(width-img.width)//2,y+33+(height-40-img.height)//2))
    ImageDraw.Draw(sheet).text((x+12,y+4),title,fill="#ecc58b",font=font)


for row, (label, file) in enumerate(zip(("人像","山湖","建筑"),sys.argv[1:4],strict=True)):
    win.reset()
    win.import_file(Path(file))
    wait()
    rgb, small, a = win.data
    assert win.path == Path(file)
    auto = win.result
    win.mode.setCurrentIndex(2)
    wait()
    old = win.result
    assert not np.array_equal(auto,old)
    weights = regional_weights(a,slice(None),np.clip((a.darkness-.5)*1.05+.5,0,1))
    shares = np.bincount(np.argmax(weights,axis=0).ravel(),minlength=5)/a.darkness.size
    print(file, shares.round(3),flush=True)
    assert (shares>.005).sum() >= 3
    for col, (title, arr) in enumerate(zip(("原图","P0 波浪线","P0.1 自动混合"),(small,old,auto))):
        tile(board,arr,col*380,row*340,380,340,label+"   /   "+title)
    win.mode.setCurrentIndex(1)
    layers = []
    for i, style in enumerate(STYLES):
        win.weights[i].setValue(100)
        for j, slider in enumerate(win.weights):
            if j!=i:
                slider.setValue(0)
        wait()
        assert win.data[2] is a
        layer = win.result
        assert all(np.mean(np.abs(layer.astype('f')-prev))>5 for prev in layers)
        layers.append(layer)
        if row == 0:
            tile(detail,layer[90:370,100:410],i%3*320,i//3*320,320,320,style)
    if row == 0:
        tile(detail,auto[90:370,100:410],640,320,320,320,"自动混合")
    win.weights[0].setValue(60)
    win.weights[4].setValue(40)
    wait()
    expected = .6*layers[0]+.4*layers[4]
    assert np.max(np.abs(win.result-expected)) <= 1.01
    win.original.click()
    win.original.click()
    win.sliders["grain"].setValue(55)
    wait()
    assert np.mean(np.abs(win.result-expected)) > .3
    win.reset()
    wait()
    assert np.array_equal(win.result,auto)
    if row == 2:
        target = out/"architecture.png"
        win.export_file(target)
        wait()
        assert np.array_equal(np.array(Image.open(target)), auto)
        win.mode.setCurrentIndex(1)
        wait()
        win.grab().save(str(out/"manual.png"))
        win.export_file(out/"manual-export.png")
        wait()
        assert np.array_equal(np.array(Image.open(out/"manual-export.png")),win.result)
board.save(out/"p01.png")
detail.save(out/"styles.png")
win.close()
print("PASS")
