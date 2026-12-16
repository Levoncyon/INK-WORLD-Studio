"""Compile the supplied brand artwork into the Windows multi-resolution icon."""
from pathlib import Path
from PIL import Image

assets = Path(__file__).resolve().parents[1] / "assets"
sizes = [(n,n) for n in (16,20,24,32,40,48,64,96,128,256)]
with Image.open(assets/"studio.png") as master:
    master.convert("RGBA").save(assets/"studio.ico",format="ICO",sizes=sizes)
with Image.open(assets/"studio.ico") as icon:
    assert icon.ico.sizes()==set(sizes)
