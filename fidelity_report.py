"""Compare native-resolution structural contrast and assemble review sheets."""
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

out = Path("results/p12")
font = ImageFont.truetype("msyh.ttc",20)
names = ("source","p11","final")
pictures = [Image.open(out/(name+".png")) for name in names]
titles = ("原图","P1.1","P1.2")
assert len({im.size for im in pictures})==1
sheet = Image.new("RGB",(1128,920),"#1f2327")
pen = ImageDraw.Draw(sheet)
tiles = [("翼羽",175,276),("远山与云缘",820,367),("岩壁与云层",0,1052)]
for row,(name,x,y) in enumerate(tiles):
    for j,im in enumerate(pictures):
        pos = (j*376+6,row*307+38)
        sheet.paste(im.crop((x,y,x+364,y+260)),pos)
        pen.text((pos[0]+4,pos[1]-33),name+"   /   "+titles[j],fill="#ebc489",font=font)
sheet.save(out/"crops.png")
board = Image.new("RGB",(1056,1452),"#1f2327")
pen = ImageDraw.Draw(board)
for n,(name,title) in enumerate(zip(("source","segments","edges","final"),
                                    ("原图","区域分割","边缘分析 · 橙色为强边界","P1.2 原尺寸渲染缩览"))):
    im = Image.open(out/(name+".png"))
    im.thumbnail((515,680),Image.Resampling.LANCZOS)
    x,y = 528*(n%2)+7,726*(n//2)
    board.paste(im,(x,y+40))
    pen.text((x+6,y+6),title,fill="#eac491",font=font)
board.save(out/"overview.png")
# Normalize each print to its paper and ink, before comparing signed bandpass.
arrays = [np.asarray(im.convert("L"),dtype="f") for im in pictures]
arrays[0] /= 255
for a in arrays[1:]:
    a -= 12
    a /= 234
high = [a-cv2.GaussianBlur(a,(0,0),1.6) for a in arrays]
for name,x,y in tiles+[("full",0,0)]:
    sl = np.s_[:,:] if name=="full" else np.s_[y:y+260,x:x+364]
    print(name, "highpass r", [round(float(np.corrcoef(high[0][sl].ravel(),a[sl].ravel())[0,1]),3)
                            for a in high[1:]],"ink", [round(float(1-a[sl].mean()),3) for a in arrays])
