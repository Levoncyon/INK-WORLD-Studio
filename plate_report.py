"""Build side-by-side proof sheets from the full-resolution test exports."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

out = Path("results/p15")
font = ImageFont.truetype("msyh.ttc",20)
modes = [("faithful","忠实版画"),("bold","强对比版画"),("art","艺术重构")]
names = [("forest","森林"),("night","暗色绘画"),("mural","战争壁画"),("moon","月光鹰图")]


def sheet(cols,rows,w,h):
    return Image.new("RGB",(cols*(w+12),rows*(h+47)),"#1e2123")


def tile(canvas,name,code,label,col,row,w,h,box=None):
    im = Image.open(out/f"{name}-{code}.png").convert("RGB")
    if box:
        im = im.crop(box)
    im.thumbnail((w,h),Image.Resampling.LANCZOS)
    x,y = col*(w+12)+6,row*(h+47)
    ImageDraw.Draw(canvas).text((x+4,y+6),label,font=font,fill="#e9c490")
    canvas.paste(im,(x+(w-im.width)//2,y+41+(h-im.height)//2))


all_cases = sheet(3,4,420,324)
for row,(name,title) in enumerate(names):
    size = (550,720) if name in ("night","moon") else (590,470)
    proof = sheet(3,1,*size)
    for col,(code,caption) in enumerate(modes):
        tile(all_cases,name,code,title+"   /   "+caption,col,row,420,324)
        tile(proof,name,code,caption,col,0,*size)
    proof.save(out/f"{name}-comparison.png")
all_cases.save(out/"comparison.png")
detail = sheet(3,2,380,305)
for row,(name,box) in enumerate([("night",(170,675,550,980)),("moon",(272,410,652,715))]):
    for col,(code,title) in enumerate([("uncut","黑面 · 负向排线关闭"),("cuts","仅显示刻线差值"),("bold","强对比 · 负向排线开启")]):
        tile(detail,name,code,title,col,row,380,305,box)
detail.save(out/"cuts.png")
