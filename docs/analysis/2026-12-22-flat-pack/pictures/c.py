from PIL import Image,ImageDraw,ImageFont
import glob
BG=(207,202,193)
B=[f for f in glob.glob('/usr/share/fonts/**/*.ttf',recursive=True) if 'Bold' in f and 'Sans' in f and not any(k in f for k in('Oblique','Italic','Mono','Condensed','Narrow'))]
fb=sorted(B,key=lambda f:('Inter' not in f,'Liberation' not in f))[0]; print(fb)
F=lambda s:ImageFont.truetype(fb,s)
im=[Image.open(f'n{i}.png').convert('RGB') for i in (0,1,2,3,4)]
BG=im[0].getpixel((5,5))
W,H=4080,2560; o=Image.new('RGB',(W,H),BG); d=ImageDraw.Draw(o)
d.text((70,50),'Flat pack, current design (model, nothing printed yet)',font=F(58),fill=(20,18,15))
d.text((70,128),'48.3 × 105.2 × 91.4 mm, about 411 g with the 70P cells',font=F(38),fill=(80,74,66))
def put(i,box,xy,s,t):
    c=im[i].crop(box); c=c.resize((int(c.width*s),int(c.height*s)),Image.LANCZOS); o.paste(c,(xy[0],xy[1]+70)); d.text(xy,t,font=F(46),fill=(170,48,26)); return lambda x,y:(xy[0]+(x-box[0])*s,xy[1]+70+(y-box[1])*s)
def lab(p,q,t):
    f=F(32); w=d.textlength(t,font=f); d.line([p,q],fill=(20,18,15),width=3)
    d.rectangle([q[0]-w/2-14,q[1]-26,q[0]+w/2+14,q[1]+26],fill='white'); d.text((q[0],q[1]),t,font=f,fill=(20,18,15),anchor='mm')
a=put(0,(200,90,1460,1130),(70,230),1.0,'1. Closed')
lab(a(545,740),a(330,950),'USB-C ports'); lab(a(800,380),a(800,300),'Hard cup'); lab(a(1160,700),a(1290,860),'Soft bumpers')
e=put(4,(160,250,1480,1000),(1400,230),.95,'2. The end with the ports')
lab(e(900,575),e(1010,745),'Hard port cover'); lab(e(730,560),e(560,745),'USB-C ports'); lab(e(1070,890),e(1070,1060),'Five screws, all outside the seal')
c=put(1,(380,230,1360,790),(2740,230),1.32,'3. Cut through the middle')
lab(c(980,472),c(1210,790),'Your board'); lab(c(740,478),c(560,262),'Gel to the middle cells'); lab(c(800,590),c(800,790),'Four cells in a row'); lab(c(430,560),c(480,790),'Crush strip')
put(2,(170,180,1680,1050),(70,1370),1.22,'4. How it goes together')
put(3,(0,60,1280,970),(2350,1370),1.2,'5. Cells and board')
o.save('/mnt/project-files/enclosure-rework-2026-12-22/pictures/flat-pack-current.png'); o.resize((2040,1280)).save('o.jpg')
