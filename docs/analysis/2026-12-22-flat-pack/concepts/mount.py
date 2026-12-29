"""All-plastic board mount for the flat pack (2026-12-23), on top of flat2.py. No metal and few small parts: four soft TPU buttons push in from
the front, through the board's slots, and grip behind the holder's plate. The closed cup stops their heads. Two soft columns, printed with the floor pad,
push the board up against the lid. Two soft round dots, printed with the cup, back up the board over its big inductors. Run: python3 mount.py -> checks"""
from flat2 import *
UF,LF=.4,.7                  # travel of the upper / lower buttons along z, for cells and holders that come out longer or shorter
SHK=.85                      # half size of the shank, in the board's 2.6 x 2.2 mm slot. The shoulders and guides meet the board first
BRB,BRZ=1.5,.8               # half size of the barb behind the plate: .35 mm wider than the hole on each side
BEV=.35; HY,HZ=1.15,1.05              # half size of the hole in the holder's 0.8 mm plate (z: plus the travel)
FY,FZ=1.9,1.2                # half size of the room for the barb behind it
CAPR=2.2; CRUSH=.05          # head radius, how far its tapered end rubs on the cup wall (no rattle)
PT=7.8; GN=.22; SHELF=3.65   # top of the lower posts; play of the guides at the notches; last-stop shelf, high enough to keep the board off the PACK wires
CX0,CX1,CYA,CYB=24.0,26.35,18.9,20.8; CPRE=.75; CGAP=.2; ARM=.6      # columns of the floor pad: footprint, squeeze when closed, room in the post, height of the strip that joins them to the pad
BACK=.3; FP=.2      # gap of the side blocks to the cup; room round the barb (mountmc.py: 0.2 and 0.1 were too tight for stock print settings)
RING=.25                     # recess in the holder plates for a 0.2 mm insulating ring on every cell end. It runs out past the can: at 10.4 mm radius it left a lip 0.4 mm wide on
                             # the can's edge, and the plate cracked there first in the PETG corner drop (the lid presses it down onto that lip)
ob=lambda y,z,hy,hz,r:rrect(y-hy,y+hy,z-hz,z+hz,r)
def button(y,z):
    c=lambda r:CS.circle(r,48).translate((y,z)); xp=XB-NUTP
    return U(px_(ob(y,z,SHK,SHK,.6),xp-.1,XF+.1),MF.batch_hull([px_(ob(y,z,BRB,BRZ,.5),xp-.35,xp-.05),px_(ob(y,z,.7,.55,.4),22.85,22.86)]),
        px_(c(CAPR),XF+.01,XIN-.3),MF.batch_hull([px_(c(CAPR),XIN-.31,XIN-.3),px_(c(CAPR-.4),XIN+CRUSH-.01,XIN+CRUSH)]))
def buttons(): return U(*[button(y,z) for y,z in S.CUP_PEGS])
def columns(free=False):     # printed with the floor pad; free = as printed, before the board squeezes them
    zt=9.1+ZL-ZT+(CPRE if free else 0.); o=[]
    for q in(-1,1):
        ys=sorted((q*CYA,q*CYB)); a=sorted((q*17.8,q*19.6))
        o+=[box(CX0,CX1,*ys,FL1,zt-.5),MF.batch_hull([box(CX0,CX1,*ys,zt-.51,zt-.5),box(CX0+.35,CX1-.35,ys[0]+.35,ys[1]-.35,zt-.01,zt)]),box(14.5,CX1,*a,FL1,FL1+ARM)]
    return U(*o)
def mpad(free=False): return U(pad2(),columns(free))
def colholes():              # room for the columns in the bottom holder's posts, wider at the entry
    o=[]
    for q in(-1,1):
        ys=sorted((q*(CYA-CGAP),q*(CYB+CGAP))); o+=[box(CX0-CGAP,CX1+CGAP,*ys,1.,9.2),MF.batch_hull([box(CX0-CGAP-.5,CX1+CGAP+.3,ys[0]-.4,ys[1]+.4,1.9,2.01),box(CX0-CGAP,CX1+CGAP,*ys,2.6,2.61)])]
    return U(*o)
KC,KCL,KLEAD=.1,.28,2.0       # walls between neighbouring cells: KC from each can, KCL at the open end, over the length KLEAD
KX,KLEN=(-2.8,3.0),24.        # how deep they reach to each side of the line through the cell centres (the thermistor wires run behind), and how far up the cells
def keeper(top):              # a 0.7 mm wall right between two cans, thicker to both sides, so it can't slip out. In a narrow-side drop the cells push on it and not on each other. The middle 23 mm stays open for the gel
    zi=Zc1-KLEN if top else Zc0+KLEN; zo=Zc1-.3 if top else Zc0+.3; sg=1 if top else -1; o=[]      # zi = the open end where the cells go in
    for y in(-PI,0,PI):
        q=rect(PR+KX[0],PR+KX[1],y-1.7,y+1.7); full=q-cansC(KC)
        o.append(pz(full,*sorted((zi+sg*KLEAD,zo)))); n=8
        for k in range(n):
            c=KCL+(KC-KCL)*(k+.5)/n; o.append(pz(q-cansC(c),*sorted((zi+sg*KLEAD*k/n,zi+sg*(KLEAD*(k+1)/n+.01)))))
    return U(*o)
SPZ={True:(39.,71.5),False:(8.,28.)}; SPG=.05; SPW=.05; RDG,RDY,RDL=10.25,5.,2.; RDZ={True:(42.5,51.,63.),False:(13.,24.)}    # small sharp ridges on the foot: how close they come to the cell's axis, how far off the middle they sit, how long, and where. About 25 N each on a 21.35 mm cell, 50 N on the thickest one
def ridges(top):              # They push the two middle cells to the far side of their bores and flatten a little, so the rib always leans on the cells, whatever size they are. Trial: whether that makes the board bend less in the back drop is not shown yet
    o=[]; a=np.arcsin((PI/2-RDY)/RDG)
    for q in(-1,1):
        c=lambda R,r,z:pz(circ(PR+(R+r)*np.cos(a),q*(PI/2-(R+r)*np.sin(a)),r),z-.01,z+.01)
        for z in RDZ[top]: o.append(MF.batch_hull([c(RDG,.15,z-RDL/2),c(RDG,.15,z+RDL/2)]+[c(CR+.05,.35,z+e*(RDL/2+1.2)) for e in(-1,1)]+[c(CR+.05,.35,z)]))      # 1.2 mm ramps, so the cells slide in
    return U(*o)
def spine(top):               # a rib on the middle wall between the cells that reaches to 0.15 mm behind the board, on its centre line, where no part sits. In a drop on the back the board's middle swings toward the cells (81d8d13: worst 1 % 1,955 ue); this catches it, also between the two big capacitors where it strains most. The foot fills the valley between the two middle cells about 0.2 mm off a 21.35 mm cell, so the rib leans on the cells and not on the holder's thin end
    z0,z1=SPZ[top]; b=pz(csU(rect(14.,22.05,-7.,7.),rect(17.9,XB-SPG,-1.3,1.3))-cansC(SPW),z0,z1); e=XB-SPG
    t=lambda z,zi:MF.batch_hull([pz(rect(14.,e-1.,-9,9),z,z+.01),pz(rect(14.,e,-9,9),*sorted((zi,zi+(1 if zi>z else -1)*.01)))])      # 45 deg at the tip, so it can't dig in
    b=U(b,ridges(top)-pz(rect(22.05,40,-20,20),0,99))
    return (b^U(t(z0,z0+1.),box(0,99,-9,9,z0+1.,z1))) if top else (b^U(t(z1-.01,z1-1.),box(0,99,-9,9,z0,z1-1.)))
SH=(22.65,23.45)              # shields: a thin wall between the soldered wire ends on the board's back and the cells. 1.25 mm is left for the wire ends
def shield(top):
    if top: return U(*[pz(rect(*SH,*sorted((q*11.0,q*15.4)))-cansC(CLR/2),70.6,ZT-1.3) for q in(-1,1)])
    return U(pz(rect(*SH,-15.4,15.4)-cansC(CLR/2),Zc0-LIP,7.8),*[pz(rect(*SH,*sorted((q*11.2,q*15.4)))-cansC(CLR/2),7.7,14.8) for q in(-1,1)])
def beam(z0=KZ0,bores=True,x0=22.2,y1=24.5):      # stiffens the top holder's thin front edge, behind the board and between the two snap keys: the cells push that edge toward the board, and the ports go with it. 0.5 g, about 44 % less movement at the ports in a static check
    b=box(x0,XB-.2,-y1,y1,z0,ZT)
    b=b-U(*[pz(circ(x,y,CR+CLR),0,99) for x,y in FC])-fstrips()
    if bores: b=b-pinbore()
    if z0<KZ0: b=b-pz(ribs2(.5),z0-1,KZ0)      # the cup's ribs beside the board reach up to here
    for k,v in BP.items():
        q=v.reshape(-1,3); lo,hi=q.min(0)-.3,q.max(0)+.3
        if lo[0]<XB and hi[2]>z0 and k not in('J401','J501'): b=b-box(min(lo[0],XB-.5),XB+1,lo[1],hi[1],lo[2],hi[2])
        elif k in('J401','J501'): b=b-U(*[MF.hull_points(q).translate(d) for d in((-.3,0,0),(0,.3,0),(0,-.3,0),(0,0,.3),(0,0,-.3),(0,0,0))])      # the ports never touch it
    for k,w in FW.items(): b=b-wire(w['pts'],w['r']+.3)
    b=b-U(*[box(16.,XB+1,*sorted((q*(YW-.6),q*(YW+.65))),Zc1+.75,ZT+1) for q in(-1,1)])      # the two top wires still drop in from above
    b=b-U(*[px_(circ(*w['hole'],1.5),XB-1.6,XB+1) for w in FW.values()])      # room for the solder and the wire end that stick out behind the board
    return max((b-gel()).decompose(),key=lambda m:m.volume())
def mholder(top,z0=KZ0,x0=22.2):
    h=fholder(top)
    if top: h=U(h,beam(z0,x0=x0))
    for y,z in S.CUP_PEGS:
        if (z>40)!=top: continue
        f=UF if top else LF
        h=U(h,px_(rect(y-2.5,y+2.5,z-3.2,z+3.2),XB-NUTP,XB))                          # close the screw hole
        h=h-px_(ob(y,z,HY,HZ+f,.8),20,XB+1)-(px_(rect(y-FY-FP,y+FY+FP,z-FZ-FP-f,z+FZ+FP+f),15,XB-NUTP)-U(*fcells))
        h=h-MF.batch_hull([px_(ob(y,z,HY,HZ+f,.8),XB-BEV,XB-BEV+.01),px_(ob(y,z,HY+BEV,HZ+f+BEV,.8+BEV),XB,XB+.01)])      # bevelled front edge: a board that slides in a corner drop doesn't catch on it
    h=h-U(*[pz(circ(x,y,CR+CLR),*((Zc1-.01,Zc1+RING) if top else (Zc0-RING,Zc0+.01))) for x,y in FC])
    h=U(h,keeper(top),shield(top),spine(top))
    if top:
        w=csU(*[cup2().slice(z) for z in(71.,73.,75.,76.7)]).offset(BACK,R_)                      # the cup's wall beside the shoulders, plus BACK
        for q in(-1,1): h=U(h,pz(rect(24.4,29.4,*sorted((q*25.6,q*30.)))-w,71.2,ZT))           # the shoulder leans on that wall in a side hit
        h=h-pinbore()                                                                             # it also crosses the clips' bores
    if not top:
        h=h-box(19.4,XF,-15.7,14.9,SHELF,4.2)
        for q in(-1,1):
            h=h-box(24.0,XF+.12,*sorted((q*16.7,q*24)),PT,9.2)                       # flat top of the posts, under the notch edge
            h=U(h,box(24.3,XF+.1,*sorted((q*(16.6+GN),q*17.6)),4.6,8.65))              # guides the board sideways at the notch, up to just below the lowest place its edge can sit
            h=U(h,pz(rect(23.4,28.2,*sorted((q*19.5,q*24)))-ribs2(BACK),2.2,6.4),pz(rect(XF+.15,28.2,*sorted((q*19.5,q*24)))-ribs2(BACK),6.3,8.5))    # the post leans on the cup's rib after BACK, so a side hit goes into the cup
        h=h-colholes()-U(*[wire(FW[k]['pts'],FW[k]['r']+.15) for k in('PACK−','PACK+','1N','4P')])      # the four end wires brush past the holder's feet
    return h
NGAP=.5      # smallest gap a powder-bed print (MJF, SLS) keeps open inside one part. With the 0.05 of the loose clips' slot the legs would fuse to the holder
def legslot(g=NGAP): return U(*[pz(kr(q,KXL,KVL,g),KZR,ZT+1) for q in(-1,1)])
PLX=PR+5.6      # the top plate reaches in to here over the two middle cells, level with the opening for the nickel (10 mm wide, 0.6 mm of room)
NZ0=65.5      # lower edge of the nylon holder's bar behind the ports, 5 mm deeper than in the printed trial's holder. In the board-side drop of f5374c8 that bar bowed 0.3 mm and pushed the board along
def ends(z0,xa=14.,bores=False): b=beam(z0,bores,xa,28.5)-box(0,PLX,-60,60,Zc1,99); return U(*[b^box(0,99,*sorted((q*17.,q*28.5)),z0,ZT) for q in(-1,1)])      # solid round the clips and in the valley behind them: with the clips in one piece nothing has to pass there. The channel for the nickel, which goes on from above, stays open
def platefill(x=PLX): return U(*[pz(circ(PR,y,7.7)^rect(x,30,-30,30),Zc1+RING,ZT) for y in YC[1:3]])-U(*[box(10.,XB+1,*sorted((q*(YW-.6),q*(YW+.65))),Zc1+.75,ZT+1) for q in(-1,1)])
def slits(): return U(*[pz(circ(PR,y,CR+CLR+.2)^rect(PR+5.6,23.,-30,30),Zc1+RING,ZT) for y in YC[1:3]],*[pz(rect(24.4,26.2,*sorted((q*23.7,q*26.05))),71.2,ZT) for q in(-1,1)])-U(*[box(10.,XB+1,*sorted((q*(YW-.6),q*(YW+.65))),Zc1+.75,ZT+1) for q in(-1,1)])      # closes slits of 0.1 to 0.4 mm that would fuse anyway
def lowbevel(): return MF.batch_hull([box(XB-.2,XB+.5,-13,13,NZ0+1.5,NZ0+1.51),box(XB-.6,XB+.5,-13,13,NZ0-1,NZ0)])      # eases the bar's lower edge away from the board: in the narrow-side drop of 84753bd it bent the board at C403, just below
def neck():                  # the back link between two outer cells was only 1 mm wide behind the nickel (corner drop, 4089182): 0.35 mm wider, and the wall between the cells now reaches up to it
    if not SNAP: return MF()
    return U(*[pz(rect(6.1,6.5,*sorted((q*(PI-5.5),q*(PI+5.5)))),Zc1-.01,ZT) for q in(-1,1)],*[pz(rect(PR+KX[0],PR+KX[1],y-1.7,y+1.7)-cansC(KC),Zc1-.31,Zc1) for y in(-PI,0,PI)])-fstrips()-U(*[pz(circ(x,y,CR+CLR),Zc1-.01,Zc1+RING) for x,y in FC])
def holder_full(z0=NZ0,xa=14.,px=PLX): return U(neck(),mholder(True,z0,21.9),ends(z0,xa,True),platefill(px),slits())-pinbore()-lowbevel()-U(*[box(19.,20.3,*sorted((q*25.8,q*27.2)),z0-1,KZ0) for q in(-1,1)])      # the same holder for the H3C, with bores for two loose clips that are printed lying flat and glued in
def holder_bottom():         # the bottom holder for PETG. In the narrow-side drop of 9797f54 its plate cracked to 23 % beside the front post, and the shelf's 0.7 mm tooth next to the PACK+ wire broke off
    h=mholder(False); zp=Zc0-LIP
    h=h-box(17.,XF+2,14.02,14.95,1.,zp-.01)                                                   # that tooth goes: nothing left to come loose beside the wire
    w=U(*[wire(k['pts'],k['r']+.3) for k in FW.values()]); hu=U(*[MF.hull_points(v.reshape(-1,3)) for v in BP.values()]); h.num_tri(); w.num_tri(); hu.num_tri()
    t=U(*[box(18.2,XB-1.3,*sorted((q*14.0,q*17.2)),3.6,zp+.05) for q in(-1,1)])-w-hu; t.num_tri()      # a thicker strip under the plate, from the shelf's last strut to the post. (num_tri: worked out step by step, manifold crashed on the whole chain)
    f=U(*[box(22.6,24.5,*sorted((q*15.2,q*18.)),3.6,8.6) for q in(-1,1)])-pz(cansC(CLR+.02),0,99)-w-hu; f.num_tri()      # the foot of the front posts: in the narrow-side drop of ede8b1e only 18 % of it was left on the side that hits
    h=U(h,t,f); h.num_tri()
    c=U(*[pz(rect(PR+KX[0],PR+KX[1],y-1.7,y+1.7)-cansC(KC),Zc0-.01,Zc0+.31) for y in(-PI,0,PI)])-fstrips()      # the walls between the cells keep their full thickness down to the plate
    e=pz(rect(22.5,22.72,-15.4,15.4)-cansC(CLR),zp,7.8)^U(*[pz(rect(22.4,22.8,a,b),zp,7.8) for a,b in((-15.4,-8.),(-4.6,4.6),(8.,15.4))])      # closes a slit of under 0.1 mm behind the wire shield
    h=U(h,c,e); h.num_tri(); h=h-colholes()-U(*[wire(FW[k]['pts'],FW[k]['r']+.15) for k in('PACK−','PACK+','1N','4P')])
    return U(*[b for b in h.decompose() if b.volume()>30])
# FREE (PLUG=3): the outer cells slide up to 3 mm along their neighbours in a corner drop, whatever holds them, and no hard link follows that. So the top holder ends beside them, and each outer cell gets a soft
# ring (TPU 95A) between its top and the lid, in place of the plate. The 0.2 mm insulating ring stays under it: at a + end the nickel crosses the edge of the can. A thin tab of the ring lies in the holder's top face with the snap plug through it, so it can't get lost
OUT=[YC[0],YC[3]]; TAB=.6
def outer(r): return csU(*[circ(PR,y,r) for y in OUT],*[rect(-9,60,*sorted((np.sign(y)*31.,np.sign(y)*60))) for y in OUT])
def tabcs(q,g=0.): return (rect(17.5-g,24.35+g,*sorted((q*(18.7-g),q*(27.2+g))))+circ(PR,q*1.5*PI,CR+.05+g))^rect(17.5-g,24.35+g,*sorted((q*(18.7-g),q*(27.2+g))))
def rings(pre=0.):
    sec=csU(*[circ(PR,y,CR+.1) for y in OUT])^holder_full().slice(ZT-.2); w=U(*[wire(k['pts'],k['r']+.3) for k in FW.values()]); o=[]
    for q in(-1,1):
        m=U(pz(sec^rect(-9,60,*sorted((q*20.,q*60.))),Zc1+RING,ZT+pre),pz(tabcs(q)-plugsec(q,PLC+.05),ZT-TAB,ZT))-fstrips()-w
        o.append(max(m.decompose(),key=lambda b:b.volume()))
    return U(*o)
def holder_petg(z0=NZ0,xa=14.,px=PLX):
    h=holder_full(z0,xa,px)
    if not FREE: return h
    h=h-pz(outer(CR+CLR),Zc1-.3,ZT+1)-pz(rect(-9,60,31,60)+rect(-9,60,-60,-31),0,99)-U(*[pz(tabcs(q,.2)+rect(19.,24.4,*sorted((q*26.,q*28.6)))+rect(PLX-.1,XB,*sorted((q*18.5,q*21.65))),ZT-TAB-.05,ZT+1) for q in(-1,1)])
    return U(*[b for b in h.decompose() if b.volume()>30])
def holder_nylon(g=NGAP,z0=NZ0,xa=14.,px=PLX): return U(U(mholder(True,z0,21.9),ends(z0,xa),platefill(px),slits())-legslot(g),pins(cut=0.))      # the final top holder: clips and holder in one piece
def keyfill(): return MF() if SNAP else U(*[U(pz(kr(q,KXL,KVA,KPG+.05),KZ0,KZR),pz(kr(q,KXP,KVP,KPG+.05),KZ0,KZR if PLUG else ZT)-pz(kr(q,KXL,(KVL[0]-.45,KVL[1]+.35),.05),KZR,99)) for q in(-1,1)])-U(*fcells)      # closes the gap round their roots, and round the tongues up to the top of the holder: it has to back them, or they bend and the ports slide further
def wallpads():              # small pads that bring the stepped-out front wall back to the caps
    return U(*[MF.batch_hull([px_(rect(y-2.9,y+2.9,z-3.,z+3.),XIN,XIN+.01),px_(rect(y-4.6,y+4.6,z-4.7,z+4.7),XIN+1.65,XIN+1.75)]) for y,z in S.CUP_PEGS])-box(XIN-1,XIN+3,-14,-11.,8,20)      # cut short beside L201: in a board-side drop it came within 0.12 mm of the corner of this pad
SAIR=11.10      # radius of the cup's inside round the two outer cells, 0.18 mm less than cup2's cavity. In the narrow-side drop of fbeb37f the core ran 0.35 mm before a cell met the wall, and the ports went 0.97 mm. The largest cell in the loosest spot of its bore reaches 11.0
def endpads():
    o=[]
    for y in OUT:
        q=np.sign(y); w=CS([np.array([(PR,y)]+[(PR+20*np.sin(np.radians(a)),y+q*20*np.cos(np.radians(a))) for a in range(-45,46,15)])[::-int(q)]]); f=lambda r:(circ(PR,y,CR+CL+.4)-circ(PR,y,r))^w
        o.append(U(pz(f(SAIR),12.,69.),*[pz(f(SAIR+.18*(k+.5)/6),69.+k*.6,69.6+k*.6) for k in range(6)]))
    return U(*o)
def mcup(): return U(cup2(),wallpads()^U(pz(fsh,0,99),panel()[0]))      # endpads() left out: in the narrow-side drop of e6b01c5 they took 0.04 mm off the ports' travel, but the better rim lip had to follow 0.05 mm more, because the cell pushed the wall out just below it
XR=XIN+PANEL+.3; DOTX=29.38-.1; DOTR,DOTB=4.,2.2      # tip of the dots: 0.1 mm of light squeeze on the inductors. Ball radius and body radius
def dots():                  # TPU, printed with the cup into its pockets over L501 and L401. Round tips: soft where they first touch, so a tolerance of a few 0.1 mm only adds a few N, and stiffer the harder the board pushes. 45 deg underside, no support
    f=lambda x:max(DOTR**2-(DOTX+DOTR-x)**2,0)**.5; xe=DOTX+DOTR-(DOTR**2-DOTB**2)**.5; o=[]; X=np.append(DOTX+(xe-DOTX)*np.linspace(.02,1,9)**2,XR-.5)
    for y,ya,yb in((-13.2,-15.9,-10.3),(13.7,10.8,16.5)):      # 1.9 further out since 12-28: the heads of the two lower buttons (|y| up to 10.8) ran into them on the way in
        d=MF.batch_hull([px_(circ(y,49,min(f(x),DOTB) if x<=xe else DOTB),x,x+.01) for x in X]+[px_(rect(y-1.5,y+1.5,49-DOTB-(XR-.5-xe),49),XR-.51,XR-.5)])
        o+=[px_(rect(ya,yb,45,52),XR-.6,XR),d]
    return U(*o)
def board(): return box(XB,XF,-21.6,21.6,4.3,78.65)-box(XB-1,XF+1,16.6,30,0,9.1)-box(XB-1,XF+1,-30,-16.6,0,9.1)-U(*[px_(hull(circ(y-.2,z,1.1),circ(y+.2,z,1.1)),XB-1,XF+1) for y,z in S.CUP_PEGS])
if __name__=='__main__':
    V=lambda a,b:round((a^b).volume(),3); G=lambda a,b,s=4.:round(a.min_gap(b,s),2)
    hb,ht=mholder(False),mholder(True); B,D,pd=buttons(),dots(),mpad(); CA=U(*fcells); cup=mcup(); lid=lid2(); pcb=board(); H=U(hb,ht); up=(0,0,ZL-ZT)
    hu={k:MF.hull_points(v.reshape(-1,3)) for k,v in BP.items()}; allp=U(*hu.values()); wm=U(*[U(wire(w['pts'],w['r']),wire(w['bare'],w['rb'])) for w in FW.values()])
    print('bodies hb/ht/cup/buttons/dots/pad',[len(x.decompose()) for x in(hb,ht,cup,B,D,pd)])
    print('buttons: cells',V(B,CA),G(B,CA),'holders',V(B,H),'pcb',V(B,pcb),'parts',V(B,allp),sorted((G(B,v),k) for k,v in hu.items())[:3],'cup crush',V(B,cup),'wires',G(B,wm))
    for n,top,f in(('upper',True,UF),('lower',False,LF)):
        p=U(*[button(y,z) for y,z in S.CUP_PEGS if (z>40)==top]); print(n,'button travel along z, clash with its holder',{d:V(p.translate((0,0,d)),ht if top else hb) for d in(-f,f)})
    print('side play: first to touch the board',{d:dict(shoulder_guide=V(pcb.translate((0,d,0)),H),buttons=V(pcb.translate((0,d,0)),B)) for d in(.1,.2,.25)})
    print('holders vs cells',V(H,CA),'pcb',V(H,pcb),'parts',V(H,allp),'cup',V(H,cup),'lid',V(H.translate(up),lid),'strips',V(H,fstrips()),'wires',V(H,wm))
    core=U(H,CA,allp,wm).translate(up); print('pad with columns: core',V(pd,H.translate(up)),'cells wires parts',V(pd,U(CA,allp).translate(up)),V(pd,wm.translate(up)),'pcb',V(pd,pcb.translate(up)),'gap to board',G(columns(),pcb.translate(up)),'cup',V(pd,cup),'free tip into board',V(columns(True),pcb.translate(up)))
    print('columns slide into the posts',max(V(columns(True)-pcb.translate(up),U(H,wm).translate((0,0,ZL-ZT+float(d)))) for d in np.arange(0,9,.5)))
    print('board down to the shelf',{d:V(pcb.translate((0,0,-d)),hb) for d in(.3,.4)},'wires',{d:V(pcb.translate((0,0,-d)),wm) for d in(0.,.3)})
    print('dots: light squeeze on the inductors',V(D,allp),{n:G(D,U(*[v for k,v in hu.items() if k not in('L401','L501')])) for n in('other parts',)},'cup',V(D,cup))
    print('slide-in: run slide.py 0, 1 and 2')
    k=26*(CX1-CX0)*(CYB-CYA)/(9.2-FL1); print('columns %.0f N/mm each, %.0f N each when closed, %.0f to %.0f N with +-0.35 mm of tolerance (E 26 MPa, as for the PR 81 posts)'%(k,k*CPRE,k*(CPRE-.35),k*(CPRE+.35)))
    print('g buttons %.2f dots %.2f columns %.2f holders %.2f'%(B.volume()*1.2e-3,D.volume()*1.2e-3,columns().volume()*1.2e-3,H.volume()*1.01e-3))
