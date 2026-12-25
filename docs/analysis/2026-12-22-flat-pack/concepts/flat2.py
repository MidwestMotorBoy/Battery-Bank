"""Flat pack, second pass (2026-12-22). Changes from flat.py: cells 22.35 apart (were 23.25), cup ribs that carry all four cans beside
the board, flexible printed lips in place of the flat seal and rigid port bores, thermistors in the back valleys, thinner cup over the
cells, crush strips on the narrow sides, bumpers / pad / lips printable in one go with the cup and lid. Run: python3 flat2.py -> report"""
from concepts import *
# Cell: Linkdata INR21700S-70P (Logan, 2026-12-24), 21.35 +-0.15 x 70.80 +-0.2 mm, 70.8 +-1.5 g with its sleeve (datasheet as quoted in Mooch's
# bench test; his largest two were 21.37 x 70.79). CR = room for a 21.6 mm can. The front of the cans stays where it was for the BAK 65E
# (CR 10.925, PR 11.625), so the gel gap to the board and the room for its back parts don't change.
CR,PR=10.80,11.75; CMIN,CNOM,CMAX=10.60,10.675,10.75; CMASS=70.8
CLR=.2       # holder bore round a 21.6 mm can (was .3 for the BAK cells): 0.5 to 0.8 mm of play in all for this cell. The gel and the nickel take up the rest
PI=22.75; YC=(-1.5*PI,-.5*PI,.5*PI,1.5*PI); FC=[(PR,y) for y in YC]
fcells=[MF.cylinder(Zc1-Zc0,CR,CR,96).translate((x,y,Zc0)) for x,y in FC]
fout=hull(*[circ(x,y,CR) for x,y in FC]); cansC=lambda g:csU(*[circ(x,y,CR+g) for x,y in FC])
LAND=4.2                 # rim width outside the cavity: two parallel soft lips
EOFF=5.8; ER=2.2         # lid screws stand OUTSIDE the lips, in ears on the cup (M2 x 12 with a wide 6 mm washer: 7.6 mm of thread in the plastic)
WB,WFR=1.3,1.7; YBD,RF=28.0,2.0; XIN=XF+3.8
RV=6.0                   # the wall follows the valleys between the cells and beside the board (inside radius RV), so the screw ears sit in them and don't stick out at the corners
cav=csU(*[circ(x,y,CR+CL) for x,y in FC],rrect(12,XIN,-YBD,YBD,RF)).offset(RV,R_).offset(-RV,R_)
fsh=csU(cav.offset(WB,R_),rrect(12,XIN+WFR,-YBD-WB,YBD+WB,RF+WB))
def outl(y,off,front):    # x of the cavity outline grown by off, at this y
    xs=[]
    for p in cav.offset(off,R_).to_polygons():
        P=np.asarray(p); xs+=[a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1]) for a,b in zip(P,np.roll(P,-1,0)) if (a[1]-y)*(b[1]-y)<=0 and a[1]!=b[1]]
    return float(max(xs) if front else min(xs))
_d=CR+CL+RV; _yf=YBD+RV; BSCR=lambda y:(PR-(_d**2-(PI/2)**2)**.5,y); _f=(PR+(_d**2-(_yf-1.5*PI)**2)**.5,_yf)
FSCR=[BSCR(0.),BSCR(-PI),BSCR(PI),(_f[0],-_f[1]),_f]          # each at the centre of its valley, 6 mm from the cavity
FL0,FL1=-.3,1.2; ZR=77.55; ZL=78.75; LIDT=2.4
mouth=cav.offset(LAND,R_)
def path2(pts,w): return csU(*[hull(circ(a[0],a[1],w),circ(b[0],b[1],w)) for a,b in zip(pts,pts[1:])])
def fstrips():
    t=.2;o=[box(PR-5,PR+5,*sorted((s*(.5*PI-4),s*(1.5*PI+4))),Zc1,Zc1+t) for s in(-1,1)]
    o.append(box(PR-5,PR+5,-.5*PI-4,.5*PI+4,Zc0-t,Zc0)); o+=[box(PR-3.5,PR+3.5,s*1.5*PI-5,s*1.5*PI+5,Zc0-t,Zc0) for s in(-1,1)]
    return U(*o)
XO=XF+r28+.05
WZ=Zc1+1.18              # height at which they cross the holder's plate: half in the plate, half in a groove in the lid, so 0.5 mm of plate is left under them (0.17 before; it cracked there in the PETG corner drop)
YW=15.35                 # where CELL1 and CELL3 cross the board's top edge; leaves the lid a printable wall beside the port lips
def fwires():
    W={};zp=Zc0-.2-r18;zk=Zc0-.2-r28;zz=2.9;zl=3.65
    for s,a,b in((-1,'PACK−','1N'),(1,'PACK+','4P')):
        y=s*13.025;W[a]=dict(r=r18,pts=[(13.0,s*33,zp),(13.4,s*30.3,zp),(14.9,s*26.2,4.12),(14.9,s*18.6,4.12),(16.9,s*15.6,4.12),(16.9,y,4.12),(19.5,y,4.05),(21.5,y,3.0),(XF+1.1,y,3.0),(XF+1.35,y,4.2)],bare=[(XF+1.35,y,4.2),(XF+.95,y,5.4),(XF-1.7,y,5.75)],rb=.6,hole=(y,5.75))
        y=s*8.725;W[b]=dict(r=r28,pts=[(9.7,s*32,zk),(10.2,s*30,zk),(12.4,s*25.8,4.66),(12.4,s*12,4.66),(14.9,y,4.66),(19,y,4.6),(21,y,zz),(XO,y,zz),(XO,y,4.5)],bare=[(XO,y,4.5),(XF+.3,y,5.7),(XF-1.7,y,6.0)],rb=.19,hole=(y,6.0))
    W['CELL2']=dict(r=r28,pts=[(PR,0,zk),(15,0,4.75),(19,0,4.6),(21,0,zz),(XO,0,zz),(XO,0,4.5)],bare=[(XO,0,4.5),(XF+.3,0,5.7),(XF-1.7,0,6.025)],rb=.19,hole=(0,6.025))
    # thermistors: beads on the outer cans in the back valleys, wires straight down the valley and under the holder to the front
    bx=7.45; by=1.5*PI-((CR+.93)**2-(PR-bx)**2)**.5
    for n,yy,q,zh in(('TS3',3.632,0,5.34),('TS3 return',5.41,1,5.34)):
        vx=8.0-.85*q; xl=17.15-.85*q
        W[n]=dict(r=r28,pts=[(vx,-by+.1,40),(vx,-PI,34),(vx,-PI,4.9),(vx+1.0,-PI+1.2+.9*q,zl),(xl-3.2,yy-4.6,zl),(xl,yy,zl),(19,yy,zl),(21,yy,zz),(XO,yy,zz),(XO,yy,4.3)],bare=[(XO,yy,4.3),(XF+.3,yy,5.1),(XF-1.7,yy,zh)],rb=.19,hole=(yy,zh))
    vx=7.15; W['TS2']=dict(r=r28,pts=[(vx,by-.1,40),(vx,PI,34),(vx,PI,4.9),(vx+1.2,PI-1.0,2.35),(16.4,17.6,2.35),(17.6,16.35,2.6),(XO,16.35,3.0),(XO,16.35,12.4),(XO+.1,15.3,13.2)],bare=[(XO+.1,15.3,13.2),(XF+.35,14.4,13.7),(XF-1.7,14.05,13.72)],rb=.19,hole=(14.05,13.72))
    vx=8.0; W['TS2 return']=dict(r=r28,pts=[(vx,by-.1,40),(vx,PI,34),(vx,PI,4.9),(vx+1.0,PI-2.5,2.35),(16.0,16.6,2.35),(17.4,15.25,2.6),(XO,15.25,2.95),(XF+.6,15.25,6.6),(XF+1.5,15.0,8.0),(XF+1.5,14.0,11.4),(XF+.8,13.1,12.9)],bare=[(XF+.8,13.1,12.9),(XF+.35,12.5,13.6),(XF-1.7,12.27,13.72)],rb=.19,hole=(12.27,13.72))
    for s,a_ in((-1,'CELL1'),(1,'CELL3')):
        y=s*YW;yh=s*13.9;zt=Zc1+.2+r28;ze=S.sb_zb1+r28+.06-.02
        W[a_]=dict(r=r28,pts=[(13.5,y,zt),(15.4,y,zt),(17.1,y,WZ),(23.6,y,WZ),(XB-.3,y,ze),(XO-.1,y,ze),(XO,y,ze-.6),(XO,y,76.2),(XO,yh,73.6)],bare=[(XO,yh,73.6),(XF+.3,yh,72.4),(XF-1.7,yh,72)],rb=.19,hole=(yh,72.0))
    return W,U(*[cyl((bx,s*by,40),(bx,s*by,43),.9) for s in(1,-1)])
FW,fbeads=fwires()
# ribs: a web beside each long edge of the board, with a foot that cradles the two cans under it. Constant section, so the core slides past
RIB_Z=(1.15,69.4)        # from the cup's floor, so they print without support; the wires that cross under the core pass 0.6 mm behind them
W2=(20.2,24.2,30.6,27.6); WEBY=25.6; W2R=1.4; FIL=2.5
PANEL=1.6                 # the wall in front of the board steps out by this much between the two board-face cushions, so nothing on the board reaches it on the rebound
def ribs2(g=0.,c=.4):
    o=[]
    for s in(-1,1):
        foot=rect(16.4-g,21.4+g,*sorted((s*(19.9-g),s*(25.0+g))))-cansC(c-g)
        web=rect(18,XIN+PANEL+.05,*sorted((s*(22.2-g),s*(WEBY+g))))-cansC(c-g)
        w2=hull(circ(W2[0],s*W2[1],W2R+g),circ(W2[2],s*W2[3],W2R+g))-cansC(c-g)
        gus=CS([[(21.2-g,s*(20.3-g)),(21.4,s*(20.3-g)),(24.2+g,s*(22.2-g)),(24.2+g,s*23),(21.2-g,s*23)][::s]])
        gtop=CS([[(27.2-g,s*(22.4-g)),(XIN+PANEL+.05,s*(20.6-g)),(XIN+PANEL+.05,s*23),(27.2-g,s*23)][::s]])
        o+=[foot,web,w2,gus,gtop]
    m=csU(*o); return (csU(m,(m.offset(FIL,R_).offset(-FIL,R_))-cansC(c-g)))      # rounded inside corners
# channel for the board's long edges: last-resort stops behind and in front of it. In the ede752e drop run the lands sat 0.6 mm away and bent
# the board: the whole core moves up to 2 mm in the cup, and the lands held the board's edges back. So they now start just before the first
# board part would touch: BG behind (C421 / C556 have 1.9 mm), BGF in front (L201 has 1.6 mm). CAPZ: gap in the back lands (and the feet cut
# back) beside the two tall capacitors C421 / C556, which reach |y| 20.7 and 2.1 mm behind the board.
BG,BGF=1.6,2.3; CAPZ=(40.4,50.6)
def lands():
    q=lambda s,x0,x1,a,b:rect(x0,x1,*sorted((s*a,s*b))); o=[]
    for s in(-1,1):
        o+=[pz(q(s,20.9,XB-BG,20.6,22.6),RIB_Z[0],CAPZ[0]),pz(q(s,20.9,XB-BG,21.2,22.6),CAPZ[1],RIB_Z[1]-1),
            MF.batch_hull([pz(q(s,20.9,XB-BG,21.2,22.6),RIB_Z[1]-1.01,RIB_Z[1]-1),pz(q(s,20.9,XB-BG-.4,21.2,22.6),RIB_Z[1]-.01,RIB_Z[1])])]
        zt=13.4 if s>0 else 15.2; d=XIN+.5-(XF+BGF)       # low front lands, 45 deg underneath
        o.append(MF.batch_hull([pz(q(s,XF+BGF,XIN+.5,20.6,23.),9.6,zt),pz(q(s,XIN+.4,XIN+.5,20.6,23.),9.6-d,9.6)]))
    o+=[pz(q(-1,XF+BGF,XIN+.5,20.65,23.),9.6,RIB_Z[1]-1),MF.batch_hull([pz(q(-1,XF+BGF,XIN+.5,20.65,23.),RIB_Z[1]-1.01,RIB_Z[1]-1),pz(q(-1,XF+BGF+.6,XIN+.5,20.65,23.),RIB_Z[1]-.01,RIB_Z[1])])]      # full-length front land on this side only: the radio module fills the other edge
    return U(*o)
def capcut():
    o=[]
    for s in(-1,1):
        f=lambda x0,y1,z0,z1:pz(rect(x0,XB+.1,*sorted((s*18,s*y1))),z0,z1); o.append(MF.batch_hull([f(20.7,21.4,*CAPZ),f(XB,18.1,CAPZ[1]+3.9,CAPZ[1]+4.)]))
    return U(*o)
def panel():             # (outer bump, inner recess), 45 deg slopes all round
    f=lambda y,z0,z1,x0,x1:MF.batch_hull([box(x0,x0+.01,-y-PANEL,y+PANEL,z0-PANEL,z1+PANEL),box(x1-.01,x1,-y,y,z0,z1)]); return f(22.3,8.6,69.2,XIN+WFR-.05,XIN+WFR+PANEL),f(20.7,10.2,67.6,XIN-.01,XIN+PANEL)
SEAT,SEATZ=.25,(13.,16.)      # the last few mm of the cradle, where only the cans' bottom ends arrive, sit .25 from the cans (the rest .4; .15 jammed too easily with print scatter): cells stop on the cup there, not on the board
def seat():
    a=ribs2(0.,SEAT)^rect(14,24.5,-30,30); o=[pz(a,RIB_Z[0],SEATZ[0])]; n=6; h=(SEATZ[1]-SEATZ[0])/n
    return U(*o,*[pz(ribs2(0.,SEAT+(.4-SEAT)*(i+.5)/n)^rect(14,24.5,-30,30),SEATZ[0]+i*h-.01,SEATZ[0]+(i+1)*h) for i in range(n)])
def ribs():
    o=panel()[0]; return (U(pz(ribs2(),*RIB_Z)^U(pz(fsh,0,99),o),lands()^U(pz(fsh,0,99),o),seat())-capcut())
TALL=[(-15.4,-11.4,11.2,15.2),(-15.1,-7.4,45.,52.8),(8.,15.7,45.,52.8)]      # L201, L501, L401 are the tallest: another 0.3 mm there
def pockets(): return U(*[MF.batch_hull([box(XIN-.1,XIN+PANEL+.3,a-.9,b+.9,z0-.9,z1+.9),box(XIN-.1,XIN,a-.9,b+.9,z0-.9,z1+1.7)]) for a,b,z0,z1 in TALL])
# locating pins: two loose 4 mm pins in the top holder, right behind the ports. The lid's soft sockets sit on them, so the lid lines up
# with the board and not with the cup. Two shoulders on the same holder take the board's long edges, so the ports sit central to the pins.
PINS=[(20.4,s*PI) for s in(-1,1)]; ZT=78.65      # ZT: top of the holder and of the board, both rest flat on the lid
# Two snap keys tie the lid to the top holder, so lid, board and cells go in and out of the cup as one module and nobody lifts the cells by the ports.
# They go into the holder from below, before the cells (a head stops them), and their two legs click behind a ledge inside the lid. 45 deg both ways: about 30 N each
# to pull off (hand estimate, nylon or PETG), so the lid still comes off for a repair. Printed lying flat, so the layers run along the legs.
KW,KB,KT_,KG=1.5,2.0,1.4,.75         # half width (x), half breadth of the shank (y), leg thickness, reach of the barb
KZ0,KZR,KZB,KZT=70.65,74.0,79.75,81.7      # underside of the holder's boss, root of the legs, start of the barb, tip (core as drawn, 0.1 below the lid)
KL0,KL1,KLR=79.35,80.15,82.1         # hard ledge in the lid the barbs catch behind, roof of the blind pocket
def key2():                          # outline in (y, z)
    leg=lambda q:csU(CS([np.array([(q*(KB-KT_),KZR-.5),(q*KB,KZR-.5),(q*KB,KZB),(q*(KB+KG),KZB+KG),(q*(KB+KG),KZB+KG+.2),(q*(KB-.3),KZT),(q*(KB-KT_),KZT)][::q])]))
    return csU(rect(-KB,KB,KZ0-.01,KZR),rect(-KB-.6,KB+.6,KZ0-1.,KZ0),leg(1),leg(-1))-circ(0,KZR,KB-KT_)
def pins(up=0.): return U(*[px_(key2(),x-KW,x+KW).translate((0,y,up)) for x,y in PINS])
def keys_flat(n,dy=7.):  # as printed: lying on their side
    q=pins().decompose()[0].rotate((0,90,0)); b=q.bounding_box(); return U(*[q.translate((-(b[0]+b[3])/2,-(b[1]+b[4])/2+dy*(i-(n-1)/2),-b[2])) for i in range(n)])
krect=lambda x,y,b,w:rect(x-KW-w,x+KW+w,y-KB-b,y+KB+b)
pinbore=lambda:U(*[U(pz(krect(x,y,.05,.05),KZ0-.01,ZT+1),pz(krect(x,y,.8,.2),KZ0-6,KZ0)) for x,y in PINS])
keyposts=lambda:U(*[pz(krect(x,y,1.4,1.35)-cansC(.15),KZ0,ZT) for x,y in PINS])
def keyboss(g=0.): return U(*[pz(krect(x,y,KG+1.6+g,1.35+g),ZL,KLR+1.0+g) for x,y in PINS])      # on the lid: roof 1 mm, walls 1 mm
def keypocket(): return U(*[U(pz(krect(x,y,.35,.35),ZL-1,KL1+.01),pz(krect(x,y,KG+.6,.35),KL1,KLR)) for x,y in PINS])
BHW=21.6                 # half the board's width
def shoulders(x0=20.):   # one beside each long edge of the board, 8 mm tall; two crush ribs each, 0.05 mm tight, that shave to fit the real board
    o=[]
    for s in(-1,1):
        o.append(pz(rect(x0,XF+.2,*sorted((s*(BHW+.15),s*23.2))),70.65,ZT)-MF.batch_hull([pz(rect(XF-.5,XF+.21,*sorted((s*(BHW+.14),s*(BHW+.15)))),70,ZT+1),pz(rect(XF+.2,XF+.21,*sorted((s*(BHW+.1),s*(BHW+.65)))),70,ZT+1)]))
        o+=[pz(circ(XB+.7,s*(BHW-.05+.4),.4),z,z+1.2) for z in(71.6,76.2)]
    return U(*o)
POSTG,POSTY,POSTZ=.15,(22.2,26.2),71.2      # posts on the top holder's shoulders that reach the front wall behind the rim: in a board-side drop the holder pushes on the cup there and not on the board
def posts():
    o=[]; x1=XIN-POSTG
    for s in(-1,1):
        q=lambda y0,y1,xa,xb:rect(xa,xb,*sorted((s*y0,s*y1))); web=hull(circ(21.2,s*23.3,.8),circ(x1-.6,s*(POSTY[0]+.6),.6),circ(x1-1.6,s*(POSTY[1]-1.6),1.6),circ(24.,s*25.2,1.))-cansC(.15)
        web=csU(web,hull(circ(20.6,s*(PI-1.),1.2),circ(20.6,s*(PI+1.),1.2),circ(26,s*24.,1.2)))-cansC(.15)-q(0,22.15,XB-.5,40)
        o.append(pz(web,POSTZ+1.,ZT)); o.append(MF.batch_hull([pz(hull(web),POSTZ+.99,POSTZ+1.),pz(hull(web).offset(-.9,R_),POSTZ,POSTZ+.01)])-pz(cansC(.15),0,99)-pz(q(0,22.15,XB-.5,40),0,99))
    return U(*o)
def posts_b():      # the bottom holder's own posts: they reach the front wall through the notches in the board's lower corners
    o=[]; x1=XIN-POSTG
    for s in(-1,1):
        ya=17.05 if s>0 else 16.95; b=hull(circ(21.4,s*(ya+1.),1.),circ(x1-.6,s*(ya+.6),.6),circ(x1-.6,s*19.7,.6),circ(26.6,s*19.7,.6),circ(23.,s*18.7,.6),circ(21.2,s*18.4,.5))-cansC(.15)-ribs2(.35,SEAT)
        o.append(pz(b,2.0,8.5))
    return U(*o)
thick=lambda c,t=.8:c.offset(-t/2,R_).offset(t/2,R_)^c      # drop every sliver thinner than t: the cell holes (22.45) overlap at the 22.35 pitch, so the wall between them runs out to nothing
NUTP=.8        # holder plastic under each board nut. The nut must be a THIN M2 (4 mm wide, 1.2 mm high, DIN 562 square or DIN 439 hex): a standard 1.6 mm nut would press on the cell behind it
def nuts(): return U(*[px_(rect(y-2,y+2,z-2,z+2)-circ(y,z,.95),XB-NUTP-1.2,XB-NUTP) for y,z in S.CUP_PEGS])
def screws():   # M2 x 4 with a small 0.3 mm washer (DIN 433, 4.5 mm wide) under the head: the tip ends level with the back of the nut. Anything longer reaches the cell
    return U(*[U(M.cylx(y,z,1.0,XF+.3-4,XF+.31),M.cylx(y,z,2.25,XF,XF+.3),M.cylx(y,z,1.9,XF+.3,XF+1.7)) for y,z in S.CUP_PEGS])
LANDC=.05       # the middle cells rest on these lands above and below each nut after 0.05 mm, so a can never reaches the nut (0.17 mm away). The back of the hole keeps the full clearance, so the cells still slide in
def nutlands(top):
    o=[]
    for sy in(-1,1):
        y0=sy*.5*PI
        for z0,z1 in(((57.0,64.6),(71.4,76.6)) if top else ((7.6,10.4),(17.6,24.0))):
            cut=MF.cylinder(z1-z0,CR+LANDC,CR+LANDC,256).translate((PR,y0,z0))
            if top and z0<60: cut=U(cut,MF.cylinder(1.2,CR+CLR+.05,CR+LANDC,256).translate((PR,y0,z0)))
            if not top and z1>20: cut=U(cut,MF.cylinder(1.2,CR+LANDC,CR+CLR+.05,256).translate((PR,y0,z1-1.2)))
            o.append(pz(circ(PR,y0,CR+CLR+.1)^rect(18,23.2,*sorted((sy*7.6,sy*11.28))),z0,z1)-cut)
    return o
def webs_b():                    # sloped webs under the bottom plate where the front posts stand on it: beside each post and behind it. That corner cracked in the PETG corner drop
    zp=Zc0-LIP; o=[]
    for q in(-1,1):
        Y=lambda a,b:tuple(sorted((q*a,q*b)))
        o+=[MF.batch_hull([box(18.6,XB-1.4,*Y(15.8,17.4),zp-.02,zp+.1),box(18.6,XB-1.4,*Y(17.2,17.4),zp-1.5,zp)]),
            MF.batch_hull([box(18.6,21.4,*Y(17.2,19.),zp-.02,zp+.1),box(21.2,21.4,*Y(17.2,19.),zp-2.2,zp)])]
    return U(*o)
def fholder(top):
    zc,s=(Zc1,1) if top else (Zc0,-1); zz=lambda a,b:tuple(sorted((zc+s*a,zc+s*b)))
    win=csU(*[circ(x,y,7.6) for x,y in FC])
    if top: ch=csU(*[rect(PR-5.6,PR+5.6,*sorted((q*(.5*PI-4.6),q*(1.5*PI+4.6)))) for q in(-1,1)])
    else:
        ch=csU(rect(PR-5.6,PR+5.6,-.5*PI,.5*PI),*[rect(PR-4.1,PR+4.1,*sorted((q*(1.5*PI-5.6),q*(1.5*PI+5.6)))) for q in(-1,1)])
        pass
    keep=csU(rect(-9,60,-60,60)-cav.offset(-.4,R_),*([] if top else [ribs2(.5),*[rect(20.4,XB-BG+.5,*sorted((q*20.1,q*23))) for q in(-1,1)],*[hull(circ(3.45,s*PI,2.95),circ(.45,s*PI,2.6)) for s in(-1,1)],*[circ(25.7,s*25.6,2.95) for s in(-1,1)],*[rect(3,9.4,s*PI-1.5,s*PI+1.5) for s in(-1,1)]]))      # valley dent; at the bottom also the ribs and room for the thermistor wires
    op=csU(win,ch); op=op.offset(1.2,R_).offset(-1.2,R_) if top else op      # no sharp corners where the round and the straight openings meet
    plate=pz(thick(fout-op-keep),*zz(0,LIP+.05 if top else LIP)); skirt=pz(thick(fout-cansC(CLR)-keep),*zz(-7,0)); m=[plate,skirt]
    for sy in(-1,1):
        y0,y1=sorted((sy*6.5,sy*11.3)); z0,z1=(57.0,Zc1+LIP-.2) if top else (7.6,24.0)
        t0,t1=sorted((sy*4.6,sy*8.0)); c=circ(PR,sy*.5*PI,CR+CLR)
        if top: m.append(pz(rect(14,22.6,*sorted((sy*4.6,sy*7.5)))-c,66,Zc1+LIP))
        else: m+=[pz(rect(14,XB,t0,t1)-c,Zc0,14),pz(rect(17.9,XB-1.3,t0,t1),Zc0-LIP,Zc0)]
        m.append(pz(rect(PR+4,XB,y0,y1)-c,z0,z1))
    h=U(*m)
    for y,z in S.CUP_PEGS:
        f=0. if top else .5
        if (z>40)==top: h=h-px_(hull(circ(y,z-f,1.15),circ(y,z+f,1.15)),15,XB+1)-px_(rect(y-2.06,y+2.06,z-f-2.35,z+f+2.35),15,XB-NUTP)
        if (z>40)==top: h=h-box(15,XB-NUTP,*sorted((np.sign(y)*6.3,np.sign(y)*7.0)),z-2.35-f,z+2.35+f)      # open the nut pocket where only a sliver would be left
    h=h-U(*[pz(circ(x,y,CR+.1),Zc0,Zc1) for x,y in FC])
    h=U(*[b for b in h.decompose() if b.volume()>60])
    h=U(h,*nutlands(top))
    if top:
        h=U(h,keyposts(),shoulders(),posts())-pinbore()
        for q in(-1,1): h=h-box(16.5,30,q*YW-.5,q*YW+.5,Zc1+.75,99)
        for py in(-6.5,6.5): h=h-box(XB-.95,XB+1,py-5.6,py+5.6,71.5,90)
    else:
        h=h-box(XB-1.3,XB+1,-15,15,4.5,7.6)
        shelf=box(19.5,XF-.1,-15.6,14.85,2.0,4.15)
        for y,w,d in COMB: shelf=shelf-box(17,XF+2,y-w/2,y+w/2,1.0,4.15-.8 if d<1 else 4.16)-box(17,21.7,y-w/2,y+w/2,1.0,4.16)
        for y0,y1 in STRUT: shelf=U(shelf,box(18.2,21.5,y0,min(y1,14.85),2.0,Zc0-.21)) if y0<14.4 else shelf
        h=U(h,shelf,posts_b(),webs_b())-U(*[wire(FW[k]['pts'],r28+.2) for k in('TS3','TS3 return','TS2','TS2 return')])
    return h
# ---- cup: ribs, rim that flares at 45 deg to carry two lips, five ears with blind screw holes outside the lips (hard stop for the lid)
PIL=9.0; EH=10.2; RIMT=2.8        # screw hole depth, ear height, rim thickness
fpil=lambda z0,z1,r,scr=None:U(*[pz(circ(x,y,r),z0,z1) for x,y in scr or FSCR])
def inward(x,y,d):               # point d closer to the cavity
    c=np.array([(PR,np.clip(y,-1.5*PI,1.5*PI)) if x<10 else (PR+6,.75*y)][0]); v=c-(x,y); return np.array([x,y])+v/np.hypot(*v)*d
def ears2(g=0.,scr=None): return csU(*[hull(circ(x,y,ER+g),circ(*inward(x,y,3.2),ER+g)) for x,y in scr or FSCR])
EAR_D,EAR_F=7.3,2.0      # the ear leans back at 37 deg until it is wholly inside the wall (no flat stub under it); radius of the fillet between ear and wall
import math, functools, manifold3d as _m3
@functools.lru_cache(None)
def _ears(z1,g,scr,test,wb):
    c0=TESTCAV[0] if test else cav; o=[]; zb=ZL-EH; L=EAR_D*7/(EOFF-.6); h=LAND-wb; zf=ZR-RIMT-h
    U_=np.unique(np.round(np.r_[np.linspace(0,ER-.25,6),ER-np.array([.12,.05,.01]),ER+np.array([.01,.04,.1,.2,.35,.55,.8,1.1,1.5,1.9,2.4,2.9,3.4,3.9])],3)); U_=np.r_[-U_[:0:-1],U_]; Z_=np.unique(np.round(np.r_[np.arange(zb-L,ZR-.01,.35),zf,ZR-RIMT,zb,ZR],3))
    for x,y in scr:
        (ix,iy)=inward(x,y,1.)-np.array([x,y]); near=circ(*inward(x,y,3.6),11.); base=(fsh if not test else c0.offset(wb,R_))^near
        o+=[pz(hull(circ(x,y,ER+g),circ(*inward(x,y,3.2),ER+g)),zb-g,z1)]; o.append(MF.batch_hull([pz(hull(circ(x,y,ER+g),circ(*inward(x,y,3.2),ER+g)),zb-g,zb-g+.1),pz(circ(*inward(x,y,EAR_D),ER+g),zb-L-g,zb-L-g+.1)]))
        def top(cs):          # how far out the outline reaches at each U_, measured from the screw
            r=np.full(len(U_),-9.)
            for p in cs.to_polygons():
                P=np.asarray(p)-(x,y); u=-P[:,0]*iy+P[:,1]*ix; v=-(P[:,0]*ix+P[:,1]*iy); u2,v2=np.roll(u,-1),np.roll(v,-1)
                for k,q in enumerate(U_):
                    m=((u-q)*(u2-q)<=0)&(np.abs(u2-u)>1e-9)
                    if m.any(): r[k]=max(r[k],float((v+(q-u)/np.where(m,u2-u,1)*(v2-v))[m].max()))
            return r
        H=[]
        for z in Z_:          # fillet between ear and wall as a height map over (u, z), so it is smooth and easy to mesh
            d=max(0.,(zb-z)/L); e=hull(circ(*inward(x,y,EAR_D*d),ER),circ(*inward(x,y,3.2+(EAR_D-3.2)*d),ER)); k=min(1.,(z-zf)/h); w=base if k<=0 else csU(base,c0.offset(wb+h*k,R_)^near)
            m=csU(w,e); f=m.offset(EAR_F,R_).offset(-EAR_F,R_); t1=top(f.offset(g,R_) if g else f); H.append(t1-(0 if g else .03))
        H=np.array(H); DBG.append((U_,Z_,H)); nz,nu=H.shape; B=-9.5; pt=lambda u,v,z:(x-u*iy-v*ix,y+u*ix-v*iy,z)
        V=[pt(U_[j],H[i,j],Z_[i]) for i in range(nz) for j in range(nu)]+[pt(U_[j],B,Z_[i]) for i in range(nz) for j in range(nu)]; n=nz*nu; T=[]
        q=lambda a,b,c,d:T.extend([(a,b,c),(a,c,d)]); I=lambda i,j,k=0:i*nu+j+k*n
        for i in range(nz-1):
            for j in range(nu-1): q(I(i,j),I(i,j+1),I(i+1,j+1),I(i+1,j)); q(I(i,j,1),I(i+1,j,1),I(i+1,j+1,1),I(i,j+1,1))
            q(I(i,0,1),I(i,0),I(i+1,0),I(i+1,0,1)); q(I(i,nu-1),I(i,nu-1,1),I(i+1,nu-1,1),I(i+1,nu-1))
        for j in range(nu-1): q(I(0,j,1),I(0,j+1,1),I(0,j+1),I(0,j)); q(I(nz-1,j),I(nz-1,j+1),I(nz-1,j+1,1),I(nz-1,j,1))
        mk=lambda t:MF(_m3.Mesh(np.asarray(V,np.float32),np.asarray(t,np.uint32))); m=mk(T)
        if m.volume()<0: m=mk([(a,c,b) for a,b,c in T])
        assert not m.is_empty(),m.status(); o.append(m)
    o=U(*o); o.num_tri(); return o      # evaluated here: manifold crashed on the unevaluated tree
TESTCAV=[None]; DBG=[]
def ears(z1,g=0.,scr=None,cv=None,wb=WB):
    if cv is not None: TESTCAV[0]=cv
    return _ears(z1,g,tuple(map(tuple,scr or FSCR)),cv is not None,wb)
RIMR=4.          # the corner where the rim's side turns into its 45 deg underside is rounded: that corner dented in the narrow-side drop. It stays square at the port cover's hook
def rim(z1,g=0.,cv=None,wb=WB):
    cv=cav if cv is None else cv; h=LAND-wb; zc=ZR-RIMT; t=RIMR*math.tan(math.pi/8)
    def out(z):      # how far the rim reaches past the cavity at height z
        if z>=zc+t: return LAND
        if z<=zc-t*.5**.5: return wb+h-(zc-z)
        return LAND-RIMR+(RIMR**2-(zc+t-z)**2)**.5
    Z=np.unique(np.r_[np.linspace(zc-h,zc-t*.5**.5,9),np.linspace(zc-t*.5**.5,zc+t,13)])
    r=U(pz(cv.offset(LAND+g,R_),zc+t-g*.4,z1),*[pz(cv.offset(out(b)+g,R_),a-g,b) for a,b in zip(Z[:-1],Z[1:])])
    n=14; sq=U(pz(cv.offset(LAND+g,R_),zc-g,z1),*[pz(cv.offset(wb+h*(i+1)/n+g,R_),zc-h*(n-i)/n-g,zc) for i in range(n)])
    return U(r,sq^box(27,60,-JY-1.,JY+1.,0,99))
VENT=(22.,0.); VENTR=1.5; VPR=6.35      # pressure vent, as on today's cap: 3 mm hole in the floor between cells and board, 12 mm ePTFE patch outside, grille in the bumper over it
vhole=lambda:pz(circ(*VENT,VENTR),FL0-1,FL1+1)
def vpatch(): return pz(circ(*VENT,6.),FL0-1.,FL0)
def vgrille(t=1.,bw=.8,p=2.4):
    b=csU(*[rect(-20,20,i*p-bw/2,i*p+bw/2).rotate(a) for i in range(-4,5) for a in(45,-45)]).translate(VENT); return pz(b^circ(*VENT,VPR+.2),FL0-3,FL0-3+t)
def cup2():
    m=U(pz(fsh,FL0,ZR),rim(ZR),ears(ZL)-pz(cav.offset(LAND+.05,R_),ZR,ZL+1))-pz(cav,FL1,ZR+2)
    return U(U(m,panel()[0])-panel()[1]-pockets(),ribs())-liproot(cav)-fpil(ZL-PIL,ZL+1,.85)-vhole()-notch()
PADP=.8                  # print the pad under the cells this much taller than drawn, so it always holds the core (and the ports) up against the lid
# ---- lid: rigid plate with a stiff edge, soft port lip flush with its inner face, seat for the port guard
LAP=1.45; LIPT,PORT_I,OPX=.6,.10,(S.USB_RING_W/2+1.4,S.USB_RING_H/2+1.4)
# PORT SEAL. 'oring' (chosen 12-25): a bought soft silicone O-ring, 8 x 1.5 mm, pushed from outside into the gap round each port after the box is closed;
# the port cover keeps it in. lipmc.py / oringmc.py: both ports seal in ~99 % of boxes as built and 71-94 % with the ports 0.25 mm off (soft lip 55-66 %).
# 'silicone' (backup lid): the gap is filled with soft silicone on the bench, over a soft lip that keeps it out of the pack.
# 'lip' (third lid to test): the improved printed lip, nothing to buy. 1.1 mm of free lip, 0.45 mm overlap, and its own port cover whose underside reaches 0.25 mm down
# round the ports, so the bent lip has room but can't fold over. 99 % as built, 98-99 % and 55-66 % with the ports 0.15 and 0.25 mm off (lipmc.py, ports seated 0.10 mm above the drawn core).
PSEAL='oring'; OG=1.0; OLED,OLEAD,ORLF=.3,.25,.2      # gap round the port's ring, 45 deg stop at the bottom, lead-in at the top, room for the squeezed ring in the cover's underside
def ohole(OG=OG): return U(pz(port_holes(OG),ZL+OLED-.001,ZC+9),pz(port_holes(OG-OLED),ZL-1,ZL+.01),*[pz(port_holes(OG-OLED+OLED*(i+.5)/5),ZL+OLED*i/5-.003,ZL+OLED*(i+1)/5+.003) for i in range(5)],*[pz(port_holes(OG+OLEAD*(i+.5)/5),ZC-OLEAD+OLEAD*i/5-.003,ZC-OLEAD+OLEAD*(i+1)/5+.003) for i in range(5)])
def oring():                         # as squeezed: same volume as the free ring, drawn 1.0 wide
    h=1.84; z0=ZL-.06; k=8; f=lambda t:OG/2*np.sqrt(max(1e-3,1-t*t)); o=[pz(port_holes(OG)-port_holes(0.),z0+OG/2,z0+h-OG/2)]
    for i in range(k):
        w=f((i+.5)/k); q=port_holes(OG/2+w)-port_holes(OG/2-w); a,b=OG/2*i/k,OG/2*(i+1)/k
        o+=[pz(q,z0+h-OG/2+a-.002,z0+h-OG/2+b),pz(q,z0+OG/2-b,z0+OG/2-a+.002)]
    return U(*o)-ledge()
LFREE,LOV,LDOWN=1.1,.45,.25
lipo=lambda:rrect(PX-(S.USB_RING_H/2+LFREE),PX+(S.USB_RING_H/2+LFREE),-6.5-S.USB_RING_W/2-LFREE,6.5+S.USB_RING_W/2+LFREE,S.USB_RING_R+LFREE)
def lipcut(): return U(pz(lipo()-rect(PX-9,PX+9,-.35,.35),ZL-1,ZL+9),pz(lipo().offset(LAP,R_),ZL-1,ZL+LIPT),lipkey(1.2))
def lipkey(z): return pz(lipo().offset(1.25,R_)-lipo().offset(.6,R_),ZL+LIPT-.01,ZL+z)
def lipsoft(bent): return U(pz(lipo().offset(LAP,R_)-port_holes(0. if bent else -LOV),ZL,ZL+LIPT),lipkey(1.2))
def lipweb(): return pz(port_holes(LFREE-.2)-port_holes(.1),ZC-LDOWN,ZC+.1)
def ledge(): return pz(port_holes(OG+.5),ZL,ZL+OLED)-ohole()
opening_all=rrect(PX-OPX[1],PX+OPX[1],-6.5-OPX[0],6.5+OPX[0],2.6); opening2=opening_all-rect(PX-9,PX+9,-.5,.5)
# The ports are sealed with soft silicone, laid from outside before the module goes into the cup. The soft lip under it only touches the port's ring (0.10 mm)
# and keeps the silicone out of the pack; it doesn't have to seal, so it no longer matters much where the port sits or how big the opening prints.
GRV=.4                   # V groove in the opening's wall, so the bead also holds by shape if it doesn't stick well to PETG
def groove(): zm=(ZL+LIPT+ZC)/2; h=(ZC-ZL-LIPT)/2; return U(*[pz(opening_all.offset(GRV*(1-abs(k+.5)/5),R_),zm+h*k/5-.005,zm+h*(k+1)/5+.005) for k in range(-5,5)])-box(PX-9,PX+9,-.5,.5,ZL,ZC)
def bead(): return U(pz(opening2-port_holes(0.),ZL+LIPT,ZC-.05),groove()-pz(port_holes(0.),ZL,ZC))
keyring=lambda z,g=0.:pz(opening_all.offset(1.45+g,R_)-opening_all.offset(.8-g,R_),ZL+LIPT-.01,ZL+z)      # rib of the soft lip that runs up into the lid: water has to go up, over and down, not straight along the bond
sockets=lambda g=0.:U(*[pz(krect(x,y,1.4+g,1.3+g),ZL,KL0) for x,y in PINS])      # soft collars in the lid, 0.05 mm tight on the keys, so they centre the lid
def socklips(): return sockets()-U(*[U(pz(krect(x,y,-.05,-.05),ZL-1,ZL+9),MF.batch_hull([pz(krect(x,y,.35,.35),ZL-.01,ZL),pz(krect(x,y,-.05,-.05),ZL+.4,ZL+.41)])) for x,y in PINS])
HP=3.35                  # room for a wide washer (DIN 9021, 6 mm across, 0.8 thick): a bare M2 head only has about 6 mm2 of plastic under it, because the hole is wide on purpose; a 5 mm washer has 13, this one 21.
                         # The b5a0ab8 corner drop pulls the middle rear screw with 426 N: 33 MPa under a 5 mm washer, 20 MPa under this one
LFLOAT=1.45              # lid and cover screw holes, 0.45 mm larger than the screw all round, so the lid can follow the pins before it is tightened
ZC=80.35; GW,GH=.6,2.0; GA=.35      # port guard: underside, web thickness round the ports, frame height, clearance round the metal shell
GX0,GX1=PX-5.3,PX+5.3; GY=14.7; HK=1.1
def gplan(g=0.):    # guard outline: frame round both ports + two arms that run out to the two front lid screws
    (xe,ye)=FSCR[4]; o=[rrect(GX0-g,GX1+g,-GY-g,GY+g,1.5)]
    for s in(-1,1): o.append(hull(circ(GX1-1.8,s*(GY-1.8),1.8+g),circ(xe,s*ye,2.6+g)))
    return csU(*o)
# The port cover is also the clamp for the lid's front edge. In the 2aacb42 corner drop the lid opened 2.7 mm by the ports: the two front
# screws are 68 mm apart and nothing held it between them. So the cover takes over the lid's front edge (WY) and carries a skirt with a
# lip (tooth) that hooks under the cup's rim. It rolls in: lip under the rim first, then the back edge down (hookin.py checks the way in).
WY=36.6; JY,JT,JD,JC,JG=22.,1.5,1.2,.15,.10     # half widths of the bar and the skirt, skirt thickness, depth of the lip under the rim, its vertical play, gap to the rim's face
XR=XIN+LAND; ZLG=ZR-RIMT; TOPZ=ZL+LIDT+2.0      # rim's face, rim's underside, top of the lid's stiff edge
def wide(g=0.,cv=None):
    o=(cav if cv is None else cv).offset(LAND,R_); return csU(gplan(g),fronts(csU(o,ears2()),cv).offset(9 if g else 0,R_)^rect(GX1-3.,60,-WY-g,WY+g))
def clamp(g=0.):
    b=box(GX1-3,XR+JG+JT+g,-JY-g,JY+g,ZC-g,TOPZ+g); s=box(XR+JG-g,XR+JG+JT+g,-JY-g,JY+g,ZLG-JC-2.6-g,TOPZ)
    t=MF.batch_hull([box(XR+JG-.01,XR+JG+.3,-JY-g,JY+g,ZLG-JC-2.6-g,ZLG-JC+g),box(XR-JD-g,XR-JD+.01,-JY-g,JY+g,ZLG-JC-.75-g,ZLG-JC-.15+g)]); return U(b,s,t)
def notch(): return box(XR-JD-.12,XR+5,-JY-.4,JY+.4,ZLG-4.2,ZLG)     # flat ledge under the rim for the lip; the rest of the rim keeps its 45 deg flare
shellp=lambda g:csU(*[rrect(PX-3.869/2-g,PX+3.869/2+g,q*6.5-9.655/2-g,q*6.5+9.655/2+g,3.869/2+g-.01) for q in(-1,1)])
def guard(cv=None,seal=None):
    e=(cav if cv is None else cv); e=(e.offset(LAND,R_)-e.offset(LAND-3.2,R_))^rect(GX1-3.,60,-WY,WY)
    m=U(pz(wide(cv=cv),ZC,ZC+GH),pz(e,ZC,TOPZ),clamp())-pz(rrect(PX-4.0,PX+4.0,-13.4,13.4,1.2),ZC+GW,ZC+9)-pz(shellp(GA),ZC-1,ZC+9)
    m=U(m,lipweb()) if (seal or PSEAL)=='lip' else m-pz(port_holes(OG+.1),ZC-1,ZC+ORLF)
    return m-U(*[U(pz(circ(x,y,LFLOAT),ZC-1,ZC+9),pz(circ(x,y,HP),ZC+GH,ZC+9)) for x,y in FSCR[3:]])
import os
CW2,CH2=[float(v) for v in os.environ.get('CORNER','5.5,2.8').split(',')]      # stiff edge at the lid's two ends (|y| > 24): width and height. The cover now owns the front edge, so the ends need more of their own
CHAM=1.2                 # the top outer edge of the lid's two ends is bevelled: that sharp edge is what lands first in a corner drop
def stiff(cv=None,g=0.,z0=None):
    cv=cav if cv is None else cv; zt=ZL+LIDT; z0=zt if z0 is None else z0; end=csU(rect(-20,60,24-g,99),rect(-20,60,-99,-24+g))
    return U(pz((cv.offset(LAND+g,R_)-cv.offset(LAND-3.2-g,R_))-end,z0,zt+2.0),pz((cv.offset(LAND+g,R_)-cv.offset(LAND-CW2-g,R_))^end,z0,zt+CH2-CHAM),
             *[pz((cv.offset(LAND+g-CHAM*(i+1)/6,R_)-cv.offset(LAND-CW2-g,R_))^end,zt+CH2-CHAM*(1-i/6)-.01,zt+CH2-CHAM*(1-(i+1)/6)) for i in range(6)])
# The three rear screws. In the 529af6c corner drop the lid tipped up round them (0.18 mm per mm just in front of the screw): the washer pockets
# cut its stiff edge right there and only the 2.4 mm plate was left. So the plate fills the valley beside each screw, the washer sits SEATH higher
# (level with the two front ones, so all five screws are the same), and two ribs run past each pocket from the lid's rear edge over the cells.
SEATH=float(os.environ.get('SEATH','1.2')); RIBL=float(os.environ.get('RIBL','26')); RIBW=float(os.environ.get('RIBW','2.4')); FILLR=float(os.environ.get('FILLR','12')); RIBH=float(os.environ.get('RIBH','2.0')); REARH=float(os.environ.get('REARH','0'))
rears=lambda scr=None:[(x,y) for x,y in (scr or FSCR) if x<10]
EARF,FILLF=2.9,8.          # the two front screws, lid and port cover: ear radius (1.45 mm of plastic round the hole, was 0.75) and the fillet that fills the sharp notches beside the ear. In the 6e23db3 corner drop that spot was pulled furthest (26 %)
def fronts(o,cv,scr=None,g=0.):
    f=[(x,y) for x,y in (scr or FSCR) if x>=10]; b=csU(o,*[circ(x,y,EARF) for x,y in f]); return csU(o,*[((b.offset(FILLF,R_).offset(-FILLF,R_))^circ(x,y,6.5)).offset(g,R_) for x,y in f])
def lidplan(cv,scr=None):
    o=csU(cv.offset(LAND,R_),ears2(0,scr)); o=fronts(o,cv,scr); return csU(o,*[(o.offset(FILLR,R_).offset(-FILLR,R_))^circ(x,y,7.5) for x,y in rears(scr)]) if FILLR else o
def seats(cv=None,scr=None,g=0.,z0=None):
    cv=cav if cv is None else cv; p=lidplan(cv,scr).offset(g,R_) if g else lidplan(cv,scr); zt=ZL+LIDT; z0=zt-.05 if z0 is None else z0; o=[]
    for x,y in rears(scr):
        if SEATH: o.append(pz(csU(circ(x,y,5.0+g),rect(x,x+7.5+g,y-5.0-g,y+5.0+g))^p,z0,zt+SEATH+g))
        if RIBL: o+=[pz(rect(-20,x+RIBL+g,*sorted((y+q*(HP+.05-g),y+q*(HP+.05+RIBW+g))))^p,z0,ZL+LIDT+RIBH) for q in(-1,1)]
    if REARH: o.append(pz((cv.offset(LAND+g,R_)-cv.offset(LAND-3.2-g,R_))^rect(-20,9,-34-g,34+g),z0,zt+REARH))
    return U(*o) if o else MF()
def lid2(cv=None,scr=None,wires=True,seal=None):
    zt=ZL+LIDT; cv=cav if cv is None else cv; m=pz(lidplan(cv,scr),ZL,zt)
    m=U(m,stiff(cv),seats(cv,scr),keyboss())      # stiff edge, so the lid presses both lips between the screws
    m=U(m,box(GX0-3.0,GX0-.2,-10.5,10.5,zt-.1,ZC+HK+1.2))
    m=m-pz(wide(.15,cv),ZC,zt+9)-box(GX0-.2,GX0+1,-10.6,10.6,zt,zt+9)
    if wires: m=m-U(*[box(XB-1.2,XF+1.6,*sorted((q*(YW-.6),q*(YW+.65))),ZL-1,ZL+1.0) for q in(-1,1)],*[box(16.,XB,*sorted((q*(YW-.6),q*(YW+.65))),ZL-1,ZL+.5) for q in(-1,1)])
    m=m-ohole() if (seal or PSEAL)=='oring' else m-lipcut() if (seal or PSEAL)=='lip' else m-pz(opening2,ZL-1,ZL+9)-pz(opening_all.offset(LAP,R_),ZL-1,ZL+LIPT)-groove()-keyring(1.2)
    return m-sockets()-keypocket()-fpil(ZL-1,ZL+9,LFLOAT,scr)-fpil(zt+SEATH,zt+9,HP,rears(scr))-fpil(zt,zt+9,HP,[p for p in(scr or FSCR) if p[0]>=10])
def lips2(seal=None):    # soft parts printed in the lid: the collars for the snap keys, and on the silicone lid also the lip under the bead
    return socklips() if (seal or PSEAL)=='oring' else U(lipsoft(False),socklips()) if (seal or PSEAL)=='lip' else U(pz(opening_all.offset(LAP,R_)-port_holes(-PORT_I),ZL,ZL+LIPT),keyring(1.2),socklips())
def lips2_bent(seal=None): return socklips() if (seal or PSEAL)=='oring' else U(lipsoft(True),socklips()) if (seal or PSEAL)=='lip' else U(pz(opening_all.offset(LAP,R_)-port_holes(0.),ZL,ZL+LIPT),keyring(1.2),socklips())      # its edge gives way 0.1 mm round the ring
LIPH=2.1; FOOT=.25       # free height. The lid sits 1.2 above the rim, so the lips can follow it 0.9 mm up (was 0.65 at 1.85). They bend instead of squashing, so the force hardly changes (rimbend.py: 0.061 N/mm, was 0.053)
LIP0,LPIT=.25,1.4                       # first lip's foot, pitch of the two lips
def liproot(cv,g=0.):   # one keyed root for both lips, wider at the bottom, so the soft part is held even if the bond is poor
    b=LIP0+LPIT+.4; return U(pz(cv.offset(b+.95+g,R_)-cv.offset(.85-g,R_),ZR-.6,ZR+.01),pz(cv.offset(b+1.15+g,R_)-cv.offset(.65-g,R_),ZR-1.2-g,ZR-.6))
def rimlip(bent=True,cv=None,n=18):     # two parallel lips that lean outward; free height LIPH, squeezed to 1.2 by the ears
    cv=cav if cv is None else cv; H=ZL-ZR if bent else LIPH; run=1.5 if bent else 1.25; o=[pz(cv.offset(LIP0+LPIT+.4+.95,R_)-cv.offset(LIP0,R_),ZR,ZR+FOOT)]
    for k in(0,1):
        for i in range(n): a=LIP0+LPIT*k+run*i/n; o.append(pz(cv.offset(a+.85,R_)-cv.offset(a,R_),ZR+H*i/n,ZR+H*(i+1)/n))
    return U(U(*o),liproot(cv))
def pad2():
    ch=csU(*[path2(FW[k]['pts'][:6],FW[k]['r']+.6) for k in('PACK−','PACK+','1N','4P')],*[path2(FW[k]['pts'][2:7],.9) for k in('TS3','TS3 return','TS2','TS2 return')],rect(9,40,-20,20))
    return pz((fout.offset(-1,R_)^cav.offset(-.15,R_))-rect(16.0,40,-31,31),FL1,Zc0-LIP)-pz(ch,FL1+.3,9)
# ---- bumpers: end slabs + bands, and crush strips down both narrow sides (they hold the label's edges too)
# EDGE: soft cover over the rim at the port end, sized in eardrop.py
# FBT / FBB: fill of the honeycomb bands at the port end and the bottom end, sized in tilt.py so both ends sink about the same and the
# pack doesn't tip; BB: height of the bottom band, same as the port end's. SREC: the end slabs sit this far back from the bands' faces, so
# on a flat drop the bands take the hit alone and the slabs only join in near the end.
FBT,FBB,BB,SREC=.21,.21,9.9,1.5; CW=38.; BEX=2.0      # BEX: the back cushions stand this much further out than the solid bands (the 85e31c7 drop used up its 3 mm at the port end and stopped too hard)
#       # honeycomb only on the flat of the back, |y| < CW; the corners and narrow sides stay solid, because an edge or corner drop needs them
SIDE=4.0; BZ=7.5; EDGE=3.0; YS=1.5*PI+4.5
side_cs=lambda t:(fsh.offset(t,R_)-fsh)^csU(rect(-20,60,YS,99),rect(-20,60,-99,-YS))
backz=box(-20,3,-CW,CW,-9,99)
def bex(o): return csU(o,*[o.translate((-BEX*k/4,0))^rect(-30,3,-CW+BEX*k/4,CW-BEX*k/4) for k in(1,2,3,4)])
def bump2(top):
    sl,bd=bump2_(top); return sl,bd-FC_(top)-backz
def back(top): return (bump2_(top)[1]-FC_(top))^backz      # honeycomb cushion on the flat of the back; walls stand along x, like the board-face ones
          # the cushions replace the solid band on the board face
@functools.lru_cache(None)
def cupo(g): o=U(pz(fsh,FL0-1,ZR),rim(ZL,g),ears(ZL,g)); o.num_tri(); return o      # everything of the cup a band must clear
def bump2_(top):
    if top:
        zt=ZL+LIDT; lo=csU(mouth,ears2()).offset(.05,R_); o=csU(csU(mouth,ears2()).offset(EDGE+25,R_).offset(-25,R_),fsh.offset(SIDE,R_)^csU(rect(-20,60,YS,99),rect(-20,60,-99,-YS))); so=o-((o-o.offset(-SREC,R_))^rect(-20,3,-CW,CW))
        slab=pz(so,zt,zt+SLAB)-stiff(None,.05,zt-1)-seats(None,None,.05,zt-1)-keyboss(.05)-pz(csU(wide(.4),rect(GX0-3.2,GX0+1,-10.8,10.8),rect(PX,60,-33,33)),zt-1,zt+20)-fpil(zt-1,zt+20,HP+.1); slab=max(slab.decompose(),key=lambda b:b.volume())
        band=pz(bex(o),ZL-BZ,zt)-cupo(.05)-pz(lo,ZR-.1,zt+1)-pz(lidplan(cav).offset(.05,R_),ZL-.05,zt+1)-pz(wide(.2)^csU(gplan(.2),lo),ZC-.1,zt+1)-clamp(.15); return slab,band
    o=csU(csU(mouth,ears2()).offset(EDGE+25,R_).offset(-25,R_),fsh.offset(SIDE,R_)^csU(rect(-20,60,YS,99),rect(-20,60,-99,-YS)))      # same outline as the port end, so the pack lands flat on its back or its narrow side; both bands are honeycomb
    so=o-((o-o.offset(-SREC,R_))^rect(-20,3,-CW,CW)); return U(pz(so,FL0-3,FL0)-pz(circ(*VENT,VPR),FL0-4,FL0+1),vgrille()),U(pz(bex(o)-fsh,FL0,FL0+5),pz((bex(o)-fsh)^rect(-20,22,-99,99),FL0,FL0+BB))
def gpad(cv=None):          # soft pad printed on the guard's frame; carries the slab's face across it, with windows for the plugs. It covers the whole cover, so both print upside down in one job
    return pz(csU(wide(cv=cv),rect(GX1-3,XR+JG+JT,-JY,JY)),ZC+GH,ZL+LIDT+SLAB)-guard(cv)-box(30.5,40,30.6,40,70,99)-box(30.5,40,-40,-30.6,70,99)-pz(rrect(PX-4.1,PX+4.1,-13.5,13.5,1.2),ZC,99)-U(*[pz(circ(x,y,HP+.1),ZC,99) for x,y in FSCR[3:]])
FACE=7.8; XO=XIN+WFR; HC=.22; SLAB=7.0      # board-face cushions: TPU honeycomb bands, 7.1 mm on the wall and 4.6 mm on the rim (walls stand along x), sized in bump1d.py
FC_=lambda top:pz(rrect(XO-4,XO+FACE,-26.5,26.5,2.5),*((ZL-BZ,ZL+LIDT) if top else (FL0,FL0+7)))
def face(top):
    return FC_(top)-pz(fsh,FL0-1,ZR)-(U(cupo(.05),pz(csU(mouth,ears2()).offset(.05,R_),ZR-.1,ZL+LIDT+1),clamp(.15)) if top else MF())
def strips_side(): return pz(side_cs(SIDE),FL0+BB,ZL-BZ)-cupo(.05)
if __name__=='__main__':
    ov=lambda a,b:(a^b).volume(); gap=lambda a,b,s=3.:a.min_gap(b,s)
    CA=U(*fcells);st=fstrips();g=gel()-CA;hb,ht=fholder(False),fholder(True)
    wm={k:U(wire(w['pts'],w['r']),wire(w['bare'],w['rb'])) for k,w in FW.items()}
    hu={k:MF.hull_points(v.reshape(-1,3)) for k,v in BP.items()}
    pcb=box(XB,XF,-21.6,21.6,4.3,78.65)-box(XB-1,XF+1,16.6,30,0,9.1)-box(XB-1,XF+1,-30,-16.6,0,9.1)
    for n,h in(('hold_b',hb),('hold_t',ht)):
        print(n,'bodies',[round(x.volume(),1) for x in h.decompose()],'cells',round(ov(h,CA),3),'strips',round(ov(h,st),3),'gel',round(ov(h,g),3),'pcb',round(ov(h,pcb),3),'parts',{k:round(ov(h,v),3) for k,v in hu.items() if ov(h,v)>1e-3},'wires',{k:round(ov(h,v),2) for k,v in wm.items() if ov(h,v)>1e-2})
    print('wires vs cells',{k:round(ov(v,CA),3) for k,v in wm.items() if ov(v,CA)>1e-3},'vs strips',{k:round(ov(v,st),3) for k,v in wm.items() if ov(v,st)>1e-3},'beads vs cells',round(ov(fbeads,CA),3))
    ks=list(wm);print('wire-wire',{(a,b):round(ov(wm[a],wm[b]),3) for i,a in enumerate(ks) for b in ks[i+1:] if ov(wm[a],wm[b])>1e-3})
    print('wires vs parts',{k:sorted((round(gap(v,h),2),r) for r,h in hu.items() if gap(v,h,1)<.3)[:4] for k,v in wm.items() if any(gap(v,h,1)<.3 for h in hu.values())})
    for k,w in FW.items():
        r=ov(wm[k]-M.cylx(w['hole'][0],w['hole'][1],1.3 if w['r']>.5 else .8,XB-2,XF+2),pcb)
        if r>1e-3: print('  wire through FR4',k,round(r,3))
    print('min part-cell',min((round(gap(v,CA),2),k) for k,v in hu.items() if v.bounding_box()[0]<XB-.1))
    st_,bt_=bump2(True); sb_,bb_=bump2(False)
    X=dict(cup=cup2(),lid=lid2(),rimlip=rimlip(),portlip=lips2_bent(),guard=guard(),gpad=gpad(),pad=pad2(),slab_t=st_,band_t=bt_,slab_b=sb_,band_b=bb_,sides=strips_side(),back_t=back(True),back_b=back(False),face_t=face(True),face_b=face(False),pins=pins(.1).translate((0,0,-.1)),vent=vpatch(),portseal=oring() if PSEAL=='oring' else bead())
    others=U(hb,ht,CA,st,pcb,screws(),nuts(),fbeads,*wm.values(),*[v for k,v in hu.items() if k not in('J401','J501')]);usb=U(hu['J401'],hu['J501'])
    for k,m in X.items(): print(f'  {k:7} bodies {len(m.decompose())} clash core {ov(m,others):.2f} usb {ov(m,usb):.2f} | cells {gap(m,CA):.2f} holders {min(gap(m,hb),gap(m,ht)):.2f} pcb {gap(m,pcb):.2f} wires {min(gap(m,v) for v in wm.values()):.2f} parts {min((round(gap(m,v),2),q) for q,v in hu.items() if q not in("J401","J501"))}')
    kk=list(X);print('  part-part',{(a,b):round(ov(X[a],X[b]),2) for i,a in enumerate(kk) for b in kk[i+1:] if ov(X[a],X[b])>.05})
    sl=[round(ov(U(X['cup'],X['rimlip']),others.translate((0,0,float(d)))),3) for d in(1,2,3,5,8,12,16,20,25,30,35,40,45,50,54,57,60,62,64,66,68,70,72,75,78,80)]; print('  slide-in',max(sl),sl)
    rho=dict(cup=1.01,lid=1.01,rimlip=1.2,portlip=1.2,guard=1.01,gpad=.36,pad=.3,slab_t=.36,band_t=1.2,back_t=1.2*FBT,back_b=1.2*FBB,slab_b=.36,band_b=1.2,sides=.36,face_t=1.2*HC,face_b=1.2*HC,pins=1.05,vent=.5,portseal=1.15)
    hm=(hb.volume()+ht.volume())*1.01e-3;base=4*CMASS+19.9+st.volume()*8.9e-3+1.6+g.volume()*3.1e-3+hm+.6;ms={k:round(m.volume()*rho[k]/1000,2) for k,m in X.items()}
    bb=np.array([m.bounding_box() for m in X.values()]);print('mass',ms,'holders',round(hm,1),'gel',round(g.volume()*3.1e-3,1),'core',round(base,1),'TOTAL',round(base+sum(ms.values())+4.0,1),'size x y z',np.round(bb[:,3:].max(0)-bb[:,:3].min(0),1))
    up=(0,0,ZL-ZT); print('seated (core up against the lid): holder/lid',round(ov(ht.translate(up),X['lid']),3),'pins/lid rigid',round(ov(pins().translate(up),X['lid']),3),'pins squeeze in soft sockets',round(ov(pins().translate(up),X['portlip']),2),'crush ribs into board edge',round(ov(ht,pcb),3),'lid roof over key %.2f'%(1.0))
    print('rib volume g',round(ribs().volume()*1.01e-3,2),'rib web area per side mm2',round(2.2*(RIB_Z[1]-RIB_Z[0])))

    P_=dict(hb=hb,ht=ht,pcb=pcb,sc=U(screws(),nuts()),beads=fbeads,cells=CA,st=st,**wm,**hu); cr=U(X['cup'],X['rimlip'])
    print([np.round(b.bounding_box(),1).tolist() for b in hb.decompose()])
    for d in(30,35,45,60,68,72): print(d,{k:round(ov(cr,v.translate((0,0,float(d)))),2) for k,v in P_.items() if ov(cr,v.translate((0,0,float(d))))>1e-2})
