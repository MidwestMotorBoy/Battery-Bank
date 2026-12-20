import re,sys
from PIL import Image, ImageDraw, ImageFont
pdfpng,fp,out=sys.argv[1:4]
S=292.7; CX,CY=1802,2969          # px per mm and package centre, measured from the 3.30 x 3.30 outline (966 px)
im=Image.open(pdfpng).convert('RGB')
ov=Image.new('RGBA',im.size,(0,0,0,0)); d=ImageDraw.Draw(ov)
pads=[(m.group(1),float(m.group(2)),float(m.group(3)),float(m.group(4)),float(m.group(5)))
      for m in re.finditer(r'\(pad "(\w*)" smd rect \(at ([-\d.]+) ([-\d.]+)\) \(size ([\d.]+) ([\d.]+)\) \(layers "F.Cu"',open(fp).read())]
for n,x,y,w,h in pads:
    b=[CX+(x-w/2)*S, CY+(y-h/2)*S, CX+(x+w/2)*S, CY+(y+h/2)*S]
    d.rectangle(b,fill=(220,40,40,70),outline=(220,0,0,255),width=4)
im=Image.alpha_composite(im.convert('RGBA'),ov).convert('RGB')
c0=im.crop((700,1950,2850,3800)); crop=Image.new('RGB',(2150,2000),'white'); crop.paste(c0,(0,0))
dr=ImageDraw.Draw(crop)
try: f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',44)
except Exception: f=ImageFont.load_default()
dr.text((30,1860),"Black: Vishay recommended land pattern (doc 78115, page as printed)",fill=(0,0,0),font=f)
dr.text((30,1920),"Red: our KiCad footprint Vishay_PowerPAIR_3x3S, same scale (3.30 mm outline = 966 px)",fill=(200,0,0),font=f)
crop.save(out)
