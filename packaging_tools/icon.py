"""Draw the studio's brass engraving nib in a dark square."""
from pathlib import Path
from PIL import Image, ImageDraw
out = Path("assets")
out.mkdir(exist_ok=True)
im = Image.new("RGBA",(1024,1024))
d = ImageDraw.Draw(im)
dark, gold, light = "#192127","#ebbc79","#fff1cd"
d.rounded_rectangle((0,0,1023,1023),208,fill=dark)
d.rounded_rectangle((50,50,973,973),166,outline=gold,width=16)
d.polygon([(512,120),(781,551),(657,760),(367,760),(243,551)],fill=light)
d.polygon([(512,120),(781,551),(657,760),(512,760)],fill=gold)
for i in range(5):
    d.line((566+i*39,707,686+i*16,515+i*12),fill=dark,width=14)
d.ellipse((445,443,579,577),fill=dark)
d.line((512,108,512,489),fill=dark,width=29)
d.rounded_rectangle((343,790,681,862),28,fill=gold)
im.save(out/"studio.ico",sizes=[(n,n) for n in (16,24,32,48,64,128,256)])
im.resize((256,256),Image.Resampling.LANCZOS).save(out/"studio.png")
