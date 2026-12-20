import re,sys,numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
lp_png,co_png,fp,out=sys.argv[1:5]
S_LP=292.7; CX,CY=1802,2969          # land pattern page (78115) at 400 dpi: 3.30 mm outline = 966 px
S_CO=181.8; OX,OY=2377,1328          # case outline page (76654) bottom view at 400 dpi: 3.30 mm outline = 600 px
lp=Image.open(lp_png).convert('RGB')
# our footprint pads, red
ov=Image.new('RGBA',lp.size,(0,0,0,0)); d=ImageDraw.Draw(ov)
pads=[(float(m.group(2)),float(m.group(3)),float(m.group(4)),float(m.group(5)))
      for m in re.finditer(r'\(pad "(\w*)" smd rect \(at ([-\d.]+) ([-\d.]+)\) \(size ([\d.]+) ([\d.]+)\) \(layers "F.Cu"',open(fp).read())]
for x,y,w,h in pads:
    d.rectangle([CX+(x-w/2)*S_LP,CY+(y-h/2)*S_LP,CX+(x+w/2)*S_LP,CY+(y+h/2)*S_LP],fill=(220,40,40,55),outline=(220,0,0,255),width=3)
# device package: Vishay bottom view, cropped to the 3.3 mm body (+0.05 mm), mirrored to top view, scaled to this page
half=int(1.70*S_CO)
co=Image.open(co_png).convert('L').crop((OX-half,OY-half,OX+half,OY+half)).transpose(Image.FLIP_LEFT_RIGHT)
n=int(round(co.size[0]*S_LP/S_CO)); co=co.resize((n,n),Image.LANCZOS)
dark=(255-np.array(co)).astype(float)/255.0
dark=np.array(Image.fromarray((dark*255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))).astype(float)/255
rgba=np.zeros((n,n,4),np.uint8); rgba[...,0]=20; rgba[...,1]=70; rgba[...,2]=230; rgba[...,3]=(dark*255).clip(0,255).astype(np.uint8)
pkg=Image.fromarray(rgba,'RGBA')
ov.alpha_composite(pkg,(CX-n//2,CY-n//2))
img=Image.alpha_composite(lp.convert('RGBA'),ov).convert('RGB')
c0=img.crop((700,1950,2850,3800)); crop=Image.new('RGB',(2150,2060),'white'); crop.paste(c0,(0,0))
dr=ImageDraw.Draw(crop)
f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',42)
dr.text((30,1860),"Black: Vishay recommended land pattern (doc 78115), page as printed",fill=(0,0,0),font=f)
dr.text((30,1915),"Red: our KiCad footprint Vishay_PowerPAIR_3x3S",fill=(200,0,0),font=f)
dr.text((30,1970),"Blue: SiZ240DT package, Vishay case outline (doc 76654) bottom view, mirrored to top view",fill=(20,70,230),font=f)
crop.save(out)
