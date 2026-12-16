"""Create same-coordinate review sheets and measurements from exported PNGs."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import numpy as np
import cv2

out = Path("results/p13")
font = ImageFont.truetype("msyh.ttc",18)


def load(name):
    return Image.open(out/(name+".png")).convert("RGB")


def board(cols,rows,w,h):
    return Image.new("RGB",(cols*(w+12),rows*(h+44)),"#1c2024")


def cell(sheet,im,c,r,w,h,label):
    x,y = c*(w+12)+6,r*(h+44)
    ImageDraw.Draw(sheet).text((x+4,y+5),label,fill="#edc790",font=font)
    sheet.paste(im.resize((w,h),Image.Resampling.NEAREST if im.width<=w else Image.Resampling.LANCZOS),(x,y+36))


def lum(im):
    return np.asarray(im.convert("L"),dtype="f")


def corr(a,b):
    return round(float(np.corrcoef(a.ravel(),b.ravel())[0,1]),3)


def grad(a):
    return np.hypot(cv2.Sobel(a,-1,1,0),cv2.Sobel(a,-1,0,1))


city = [load(n) for n in ("city","city-p12","city-pixel")]
oil = [load(n) for n in ("oil","oil-p12","oil-paint")]
versions = ("原图","P1.2","P1.3")
signs = board(3,4,360,168)
for row,(name,x,y) in enumerate([("ROG",138,87),("PLAY HARD",1260,28),
                                  ("街灯与灯带",380,435),("建筑窗格",790,220)]):
    pieces = [im.crop((x,y,x+360,y+168)) for im in city]
    edges = [grad(lum(im)) for im in pieces]
    print("edge",row,[corr(edges[0],e) for e in edges[1:]])
    for i,im in enumerate(pieces):
        cell(signs,im,i,row,360,168,name+"  /  "+versions[i])
signs.save(out/"city-details.png")
sheet = board(3,1,360,288)
for i,im in enumerate(oil):
    cell(sheet,im,i,0,360,288,versions[i])
sheet.save(out/"oil-compare.png")
sheet = board(3,3,320,256)
for row,(sample,box) in enumerate([("city",(1240,0,1560,256)),("oil",None),("portrait",(96,90,416,346))]):
    for col,(code,title) in enumerate([("pixel","像素艺术"),("photo","写实摄影"),("paint","油画 / 插画")]):
        im = load(sample+"-"+code)
        cell(sheet,im.crop(box) if box else im,col,row,320,256,title)
sheet.save(out/"modes.png")
sheet = board(1,3,960,540)
for i,im in enumerate(city):
    cell(sheet,im,0,i,960,540,versions[i])
sheet.save(out/"city-compare.png")
for label,box in [("trees",(85,82,200,200)),("rocks",(0,70,65,232)),("shore",(88,202,240,256))]:
    gray = [lum(im.crop(box)) for im in oil]
    low = [cv2.GaussianBlur(a,(0,0),2.5) for a in gray]
    print(label,"tone r",[corr(low[0],a) for a in low[1:]],"dark fraction",
          [round(float((a<22).mean()),3) for a in gray],"texture rms",
          [round(float((a-b).std()),1) for a,b in zip(gray,low)])
