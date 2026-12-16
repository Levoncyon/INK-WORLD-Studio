"""Exercise the desktop workflow with two supplied photos and a generated ramp."""
import sys
from pathlib import Path
from time import perf_counter, sleep
from dataclasses import replace
import numpy as np
from PIL import Image
from PySide6.QtWidgets import QApplication
from ui import Window
from renderer import render
from tonal_analyzer import analyze
from hatching_engine import Settings

out = Path("results")
out.mkdir(exist_ok=True)
ramp = out / "灰阶.png"
Image.fromarray(np.tile(np.linspace(0,255,768,dtype=np.uint8),(320,1))).save(ramp)
app = QApplication([])
window = Window()
window.show()
sheet = Image.new("RGB",(940,990),"#212427")


def wait():
    start = last = perf_counter()
    gap = 0
    while window.jobs or window.delay.isActive():
        app.processEvents()
        sleep(.004)
        now = perf_counter()
        gap = max(gap, now-last)
        assert now-start < 45
        last = now
    print(f"{last-start:.3f}s max event gap {gap*1000:.1f} ms", flush=True)


for i, (name, path) in enumerate(zip(("portrait","landscape","ramp"),
        (Path(sys.argv[1]),Path(sys.argv[2]),ramp))):
    print(name, flush=True)
    window.reset()
    window.import_file(path)
    wait()
    rgb, small, analysis = window.data
    assert window.path == path and window.result is not None
    first = window.result
    assert not window.canvas.pixmap().isNull()
    if i == 0:
        window.grab().save(str(out/"desktop.png"))
        for key, value in dict(width=75, spacing=8, angle=40, contrast=145,
                               density=150, paper=(255,255,255)).items():
            assert not np.array_equal(first, render(analysis,replace(Settings(),**{key:value}),
                                                    partition=window.regions.part)), key
    for v in range(-30,56):
        window.sliders["angle"].setValue(v)
        app.processEvents()
    wait()
    assert analysis is window.data[2] and not np.array_equal(first,window.result)
    assert np.array_equal(window.result, render(analysis,window.settings(),partition=window.regions.part))
    window.reset()
    wait()
    assert np.array_equal(window.result,first)
    target = out / (name+".png")
    window.export_file(target)
    wait()
    with Image.open(target) as im:
        assert im.format == "PNG" and im.size == (rgb.shape[1],rgb.shape[0])
        result = np.array(im)
    print(rgb.shape, small.shape)
    for j, arr in enumerate((rgb,result)):
        thumb = Image.fromarray(arr)
        thumb.thumbnail((450,310))
        sheet.paste(thumb,(235+j*470-thumb.width//2,165+330*i-thumb.height//2))
    if i == 2:
        means = np.array([a.mean() for a in np.array_split(result[:,:,0],12,axis=1)])
        print(means.round(1))
        assert (np.diff(means)>0).all() and means[-1]>225 and means[0]<45
        assert (result[:,-1] == Settings().paper).all()
sheet.save(out/"compare.png")
for h,w in [(1,1),(1,80),(135,1),(67,59)]:
    assert render(analyze(np.zeros((h,w,3),np.uint8)),Settings()).shape == (h,w,3)
window.close()
print("PASS")
