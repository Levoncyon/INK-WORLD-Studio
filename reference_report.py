"""Make a labelled evidence sheet from verify_regions outputs."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from structure_view import VIEWS

out = Path("results/structure")
sheet = Image.new("RGB",(1260,1140),"#202326")
font = ImageFont.truetype("msyh.ttc",21)
draw = ImageDraw.Draw(sheet)
for n, index in enumerate((1,2,4,3,5,6)):
    image = Image.open(out/f"reference-{index}.png")
    image.thumbnail((404,522), Image.Resampling.LANCZOS)
    x,y = (n%3)*420,(n//3)*570
    draw.text((x+14,y+5),VIEWS[index],font=font,fill="#ecc58b")
    sheet.paste(image,(x+10,y+39))
sheet.save(out/"eagle.png")
