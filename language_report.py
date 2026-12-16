"""Contact sheets from actual exported prints, no additional filtering."""
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import numpy as np
from ui import prepare_document
from languages import PRESETS,LANGUAGES,PATTERNS,preset
from hatching_engine import Settings
from dataclasses import replace
from renderer import render

out = Path("results/p16")
src = Path("results/p15")
font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc",20)
def sheet(name,items,n,width,height):
    page = Image.new("RGB",(n*(width+12)+12,((len(items)+n-1)//n)*(height+52)+12),"#1e2124")
    draw = ImageDraw.Draw(page)
    for i,(title,image) in enumerate(items):
        x,y = 12+i%n*(width+12),12+i//n*(height+52)
        draw.text((x+3,y+1),title,font=font,fill="#efcea1")
        im = image if isinstance(image,Image.Image) else Image.open(image)
        im.thumbnail((width,height),Image.Resampling.LANCZOS)
        page.paste(im,(x+(width-im.width)//2,y+35+(height-im.height)//2))
    page.save(out/(name+".png"))

for name,title,key,mix in [
        ("moon","飞鹰与光芒","dore","铜版放射线 + 曲线"),
        ("night","暗夜","mist","印象派短线 + 氛围点刻"),
        ("forest","印象派森林","impression","铜版顺形线 + 氛围直线"),
        ("mural","战争壁画","copper","多雷交叉线 + 木刻顺形线")]:
    original = src/f"{name}-source.png"
    w,h = Image.open(original).size
    sheet(name,[(title+"  /  原图",original),("全局  /  "+LANGUAGES[key],out/f"{name}-global.png"),
                ("局部  /  "+mix,out/f"{name}-local.png")],3,460,round(h*460/w))
sheet("styles",[("森林  /  原图",src/"forest-source.png")]+[
    (LANGUAGES[key],out/f"style-{key}.png") for key in PRESETS],3,410,324)
data,part = prepare_document(src/"moon-source.png")
p = replace(preset("copper",Settings()),spacing=8,origin=(.7,.16))
marks = [("原图局部",Image.fromarray(data[1][120:355,614:894]))]
for key,label in list(PATTERNS.items())[1:]:
    pixels = render(data[2],replace(p,pattern=key),partition=part)
    marks.append((label,Image.fromarray(pixels[120:355,614:894])))
assert len({im.tobytes() for _,im in marks})==8
sheet("marks",marks,4,280,235)
