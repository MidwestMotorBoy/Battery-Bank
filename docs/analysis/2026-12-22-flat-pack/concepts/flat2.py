"""Flat pack, second pass (2026-12-22). Changes from flat.py: cells 22.35 apart (were 23.25), cup ribs that carry all four cans beside
the board, flexible printed lips in place of the flat seal and rigid port bores, thermistors in the back valleys, thinner cup over the
cells, crush strips on the narrow sides, bumpers / pad / lips printable in one go with the cup and lid. Run: python3 flat2.py -> report"""
from concepts import *
PI=22.35; YC=(-1.5*PI,-.5*PI,.5*PI,1.5*PI); FC=[(PR,y) for y in YC]
fcells=[MF.cylinder(Zc1-Zc0,CR,CR,96).translate((x,y,Zc0)) for x,y in FC]
fout=hull(*[circ(x,y,CR) for x,y in FC]); cansC=lambda g:csU(*[circ(x,y,CR+g) for x,y in FC])
BK=3.45; FSCR=[(BK,0),(BK,-PI),(BK,PI),(25.7,-25.6),(25.7,25.6)]; BOSS=2.45
WB,WFR=1.3,1.7; YBD,RF=28.0,2.0; XIN=XF+3.8
cav=hull(*[circ(x,y,CR+CL) for x,y in FC],rrect(12,XIN,-YBD,YBD,RF))
fsh=hull(cav.offset(WB,R_),rrect(12,XIN+WFR,-YBD-WB,YBD+WB,RF+WB))
FL0,FL1=-.3,1.2; ZR=77.55; ZL=78.75; LIDT=2.4; MOUTH=1.5
mouth=fsh.offset(MOUTH,R_)
def path2(pts,w): return csU(*[hull(circ(a[0],a[1],w),circ(b[0],b[1],w)) for a,b in zip(pts,pts[1:])])
def fstrips():
    t=.2;o=[box(PR-5,PR+5,*sorted((s*(.5*PI-4),s*(1.5*PI+4))),Zc1,Zc1+t) for s in(-1,1)]
    o.append(box(PR-5,PR+5,-.5*PI-4,.5*PI+4,Zc0-t,Zc0)); o+=[box(PR-3.5,PR+3.5,s*1.5*PI-5,s*1.5*PI+5,Zc0-t,Zc0) for s in(-1,1)]
    return U(*o)
XO=XF+r28+.05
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
        y=s*15.0;yh=s*13.9;zt=Zc1+.2+r28;ze=S.sb_zb1+r28+.06-.02
        W[a_]=dict(r=r28,pts=[(13.5,y,zt),(16.2,y,zt),(17.7,y,Zc1+.83),(23.6,y,Zc1+.83),(XB-.3,y,ze),(XO-.1,y,ze),(XO,y,ze-.6),(XO,y,76.2),(XO,yh,73.6)],bare=[(XO,yh,73.6),(XF+.3,yh,72.4),(XF-1.7,yh,72)],rb=.19,hole=(yh,72.0))
    return W,U(*[cyl((bx,s*by,40),(bx,s*by,43),.9) for s in(1,-1)])
FW,fbeads=fwires()
# ribs: a web beside each long edge of the board, with a foot that cradles the two cans under it. Constant section, so the core slides past
RIB_Z=(14.0,69.4)
W2=(20.2,24.2,30.6,27.6); WEBY=24.4
def ribs2(g=0.):
    o=[]
    for s in(-1,1):
        foot=rect(16.4-g,21.4+g,*sorted((s*(19.9-g),s*(25.0+g))))-cansC(.4-g)
        web=rect(18,XIN+.5,*sorted((s*(22.2-g),s*(WEBY+g))))-cansC(.4-g)
        w2=hull(circ(W2[0],s*W2[1],.8+g),circ(W2[2],s*W2[3],.8+g))-cansC(.4-g)
        gus=CS([[(21.2-g,s*(20.3-g)),(21.4,s*(20.3-g)),(24.2+g,s*(22.2-g)),(24.2+g,s*23),(21.2-g,s*23)][::s]])
        gtop=CS([[(27.2-g,s*(22.4-g)),(XIN+.5,s*(20.6-g)),(XIN+.5,s*23),(27.2-g,s*23)][::s]])
        o+=[foot,web,w2,gus,gtop]
    return csU(*o)
def ribs(): return pz(ribs2()^fsh,*RIB_Z)
def fholder(top):
    zc,s=(Zc1,1) if top else (Zc0,-1); zz=lambda a,b:tuple(sorted((zc+s*a,zc+s*b)))
    win=csU(*[circ(x,y,7.6) for x,y in FC])
    if top: ch=csU(*[rect(PR-5.6,PR+5.6,*sorted((q*(.5*PI-4.6),q*(1.5*PI+4.6)))) for q in(-1,1)])
    else:
        ch=csU(rect(PR-5.6,PR+5.6,-.5*PI,.5*PI),*[rect(PR-4.1,PR+4.1,*sorted((q*(1.5*PI-5.6),q*(1.5*PI+5.6)))) for q in(-1,1)])
        pass
    keep=csU(*[hull(circ(x,y,2.95),circ(x-3,y,2.6)) for x,y in FSCR[:3]],*([circ(x,y,2.95) for x,y in FSCR[3:]] if top else [ribs2(.5)]))
    if not top: keep=csU(keep,*[circ(x,y,2.95) for x,y in FSCR[3:]])
    plate=pz(fout-win-ch-keep,*zz(0,LIP)); skirt=pz(fout-cansC(CLR)-keep,*zz(-7,0)); m=[plate,skirt]
    for sy in(-1,1):
        y0,y1=sorted((sy*6.5,sy*11.3)); z0,z1=(57.0,Zc1+LIP-.2) if top else (7.6,24.0)
        t0,t1=sorted((sy*4.6,sy*8.0)); c=circ(PR,sy*.5*PI,CR+CLR)
        if top: m.append(pz(rect(14,22.6,*sorted((sy*4.6,sy*7.5)))-c,66,Zc1+LIP))
        else: m+=[pz(rect(14,XB,t0,t1)-c,Zc0,14),pz(rect(17.9,XB-1.3,t0,t1),Zc0-LIP,Zc0)]
        m.append(pz(rect(PR+4,XB,y0,y1)-c,z0,z1))
    h=U(*m)
    for y,z in S.CUP_PEGS:
        f=0. if top else .5
        if (z>40)==top: h=h-px_(hull(circ(y,z-f,1.15),circ(y,z+f,1.15)),15,XB+1)-px_(hull(*[CS.circle(2.35,6).rotate(90).translate((y,z+q)) for q in(-f-.001,f)]),15,XB-.95)
    h=h-U(*[pz(circ(x,y,CR+.1),Zc0,Zc1) for x,y in FC])
    h=U(*[b for b in h.decompose() if b.volume()>60])
    if top:
        for q in(-1,1): h=h-box(16.5,30,q*15.0-.5,q*15.0+.5,Zc1+.42,99)
        for py in(-6.5,6.5): h=h-box(XB-.95,XB+1,py-5.6,py+5.6,71.5,90)
    else:
        h=h-box(XB-1.3,XB+1,-15,15,4.5,7.6)
        shelf=box(19.5,XF-.1,-15.6,15.6,2.0,4.15)
        for y,w,d in COMB: shelf=shelf-box(17,XF+2,y-w/2,y+w/2,1.0,4.15-.8 if d<1 else 4.16)-box(17,21.7,y-w/2,y+w/2,1.0,4.16)
        for y0,y1 in STRUT: shelf=U(shelf,box(18.2,21.5,y0,y1,2.0,Zc0-.21))
        h=U(h,shelf)-U(*[wire(FW[k]['pts'],r28+.2) for k in('TS3','TS3 return','TS2','TS2 return')])
    return h
# ---- cup: ribs, screw bosses that stand 1.2 over the rim (hard stop for the lid), rim land widened outward under the bumper
fpil=lambda z0,z1,r:U(*[pz(circ(x,y,r),z0,z1) for x,y in FSCR])
PIL=7.2                  # blind screw holes (M2.5 x 8), so a leaking screw can't reach the inside through the post
def bosses2(z1,L=8.6):
    o=[]
    for x,y in FSCR:
        d=np.array([-1.,0]) if x<10 else np.array([.75,np.sign(y)*.66]); foot=pz(circ(x+d[0]*3.4,y+d[1]*3.4,.3),z1-L-6,z1-L-5.9)
        a=pz(circ(x,y,BOSS),z1-L,z1); b=pz(circ(x,y,BOSS),z1-L,ZR); o+=[a,MF.batch_hull([b,foot,pz(circ(x+d[0]*3.4,y+d[1]*3.4,1.2),z1-L,ZR)])]   # one gusset: no slot behind the post
    return U(*o)
bites=lambda:fpil(ZL-.01,ZL+.25,2.1)-fpil(ZL-1,ZL+1,1.6)      # 0.25 mm ring on each post that bites into the lid's soft pad round the screw
def cup2():
    m=U(pz(fsh,FL0,ZR),pz(mouth,ZR-4.5,ZR),*[pz(fsh.offset(MOUTH*(i+1)/5,R_),ZR-4.5-.3*(5-i),ZR-4.5) for i in range(4)])-pz(cav,FL1,ZR+1)
    return U(m,bosses2(ZL)^pz(fsh,FL0,ZL),bites(),ribs())-liproot(cav)-fpil(ZL-PIL,ZL+1,1.05)
# ---- lid: rigid plate, soft port membrane flush with its inner face, soft rings round the screw holes. Ports through a 0.8 mm lip
LAP=1.2; LIPT,PORT_I,OPX=.8,.55,(S.USB_RING_W/2+1.4,S.USB_RING_H/2+1.4)
opening2=csU(rrect(PX-OPX[1],PX+OPX[1],-6.5-OPX[0],6.5+OPX[0],2.6))-rect(PX-9,PX+9,-.5,.5)
opening_all=rrect(PX-OPX[1],PX+OPX[1],-6.5-OPX[0],6.5+OPX[0],2.6)
def lid2(): return pz(mouth,ZL,ZL+LIDT)-U(*[box(XB-1.2,XF+1.6,*sorted((q*14.4,q*15.7)),ZL-1,ZL+1.0) for q in(-1,1)])-pz(opening2,ZL-1,ZL+9)-pz(opening_all.offset(LAP,R_),ZL-1,ZL+LIPT)-fpil(ZL-1,ZL+9,1.6)-U(*[pz(circ(x,y,2.6),ZL+LIDT-1.2,ZL+9) for x,y in FSCR])-U(*[pz(circ(x,y,2.3),ZL-1,ZL+LIPT) for x,y in FSCR])
def lips2():      # drawn as printed (flat); it bends 0.55 mm outward over the rings
    m=pz(opening_all.offset(LAP,R_)-port_holes(-PORT_I),ZL,ZL+LIPT); r=U(*[pz(circ(x,y,2.3)-circ(x,y,1.55),ZL,ZL+LIPT) for x,y in FSCR]); return m,r
def lips2_bent():
    o=[]; n=8
    for i in range(n):    # flap follows the ring: rises toward the tip
        a=1.4+PORT_I-(1.4+PORT_I)*i/n; b=max(0,1.4+PORT_I-(1.4+PORT_I)*(i+1)/n); up=1.0*((i+.5)/n)**2
        o.append(pz(port_holes(a*1.4/(1.4+PORT_I))-port_holes(b*1.4/(1.4+PORT_I)),ZL+up,ZL+LIPT+up))
    flat=pz(opening_all.offset(LAP,R_)-port_holes(1.4),ZL,ZL+LIPT); return U(flat,*o)
LIPH=1.85; FOOT=.25
def liproot(cv,g=0.):   # keyed root in the rim: 0.85 wide at the top, 1.25 at the bottom, so the soft lip is held even if the bond is poor
    return U(pz(cv.offset(1.7+g,R_)-cv.offset(.85-g,R_),ZR-.6,ZR+.01),pz(cv.offset(1.9+g,R_)-cv.offset(.65-g,R_),ZR-1.2-g,ZR-.6))
def rimlip(bent=True,cv=None,scr=None,n=18):   # leans outward from the rim; free height 1.85, squeezed to 1.2 by the bosses
    cv=cav if cv is None else cv; H=ZL-ZR if bent else LIPH; run=1.5 if bent else 1.25; o=[pz(cv.offset(1.7,R_)-cv.offset(.45,R_),ZR,ZR+FOOT)]
    for i in range(n): a=.45+run*i/n; o.append(pz(cv.offset(a+.85,R_)-cv.offset(a,R_),ZR+H*i/n,ZR+H*(i+1)/n))
    return U(U(*o)-U(*[pz(circ(x,y,BOSS+.15),ZR,99) for x,y in (scr or FSCR)]),liproot(cv))
def pad2():
    ch=csU(*[path2(FW[k]['pts'][:6],FW[k]['r']+.6) for k in('PACK−','PACK+','1N','4P')],*[path2(FW[k]['pts'][2:7],.9) for k in('TS3','TS3 return','TS2','TS2 return')],rect(9,40,-20,20))
    return pz(fout.offset(-1,R_)-rect(16.0,40,-31,31),FL1,Zc0-LIP)-pz(ch,FL1+.3,9)
# ---- bumpers: end slabs + bands, and crush strips down both narrow sides (they hold the label's edges too)
SIDE=4.0; YS=1.5*PI+4.5
side_cs=lambda t:(fsh.offset(t,R_)-fsh)^csU(rect(-20,60,YS,99),rect(-20,60,-99,-YS))
def bump2(top):
    sl,bd=bump2_(top); return sl,bd-FC_(top)          # the cushions replace the solid band on the board face
def bump2_(top):
    if top:
        zt=ZL+LIDT; o=csU(mouth.offset(1.5,R_),fsh.offset(SIDE,R_)^csU(rect(-20,60,YS,99),rect(-20,60,-99,-YS)))
        slab=pz(o,zt,zt+6)-pz(rrect(PX-4.6,PX+4.6,-14,14,2),zt-1,zt+9); band=pz(o,ZL-5.5,zt)-U(pz(mouth.offset(.05,R_),ZR-4.5,zt+1),pz(fsh.offset(MOUTH,R_),ZR-6,zt),pz(fsh,0,zt)); return slab,band
    o=csU(fsh.offset(1.5,R_),fsh.offset(SIDE,R_)^csU(rect(-20,60,YS,99),rect(-20,60,-99,-YS))); return pz(o,FL0-3,FL0),pz(o-fsh,FL0,FL0+5)
FACE=4.6; XO=XIN+WFR; HC=.26           # board-face cushions: TPU honeycomb bands, 4.6 mm on the wall and 3.4 mm on the wider rim (walls stand along x), sized in bump1d.py
FC_=lambda top:pz(rrect(XO-4,XO+FACE,-26.5,26.5,2.5),*((ZL-5.5,ZL+LIDT) if top else (FL0,FL0+7)))
def face(top):
    return FC_(top)-pz(fsh,FL0-1,ZR)-(U(pz(mouth.offset(.05,R_),ZR-4.5,ZL+LIDT+1),pz(fsh.offset(MOUTH,R_),ZR-6,ZL)) if top else MF())
def strips_side(): return pz(side_cs(SIDE)-mouth.offset(.05,R_),FL0+5,ZL-5.5)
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
    mem,rg=lips2(); st_,bt_=bump2(True); sb_,bb_=bump2(False)
    X=dict(cup=cup2(),lid=lid2(),rimlip=rimlip(),portlip=lips2_bent(),rings=rg,pad=pad2(),slab_t=st_,band_t=bt_,slab_b=sb_,band_b=bb_,sides=strips_side(),face_t=face(True),face_b=face(False))
    others=U(hb,ht,CA,st,pcb,screws(),fbeads,*wm.values(),*[v for k,v in hu.items() if k not in('J401','J501')]);usb=U(hu['J401'],hu['J501'])
    for k,m in X.items(): print(f'  {k:7} bodies {len(m.decompose())} clash core {ov(m,others):.2f} usb {ov(m,usb):.2f} | cells {gap(m,CA):.2f} holders {min(gap(m,hb),gap(m,ht)):.2f} pcb {gap(m,pcb):.2f} wires {min(gap(m,v) for v in wm.values()):.2f} parts {min((round(gap(m,v),2),q) for q,v in hu.items() if q not in("J401","J501"))}')
    kk=list(X);print('  part-part',{(a,b):round(ov(X[a],X[b]),2) for i,a in enumerate(kk) for b in kk[i+1:] if ov(X[a],X[b])>.05})
    sl=[round(ov(U(X['cup'],X['rimlip']),others.translate((0,0,float(d)))),3) for d in(1,2,3,5,8,12,16,20,25,30,35,40,45,50,54,57,60,62,64,66,68,70,72,75,78,80)]; print('  slide-in',max(sl),sl)
    rho=dict(cup=1.01,lid=1.01,rimlip=1.2,portlip=1.2,rings=1.2,pad=.3,slab_t=.36,band_t=1.2,slab_b=.36,band_b=1.2,sides=.36,face_t=1.2*HC,face_b=1.2*HC)
    hm=(hb.volume()+ht.volume())*1.01e-3;base=300+19.9+st.volume()*8.9e-3+1.6+g.volume()*3.1e-3+hm+.6;ms={k:round(m.volume()*rho[k]/1000,2) for k,m in X.items()}
    bb=np.array([m.bounding_box() for m in X.values()]);print('mass',ms,'holders',round(hm,1),'gel',round(g.volume()*3.1e-3,1),'core',round(base,1),'TOTAL',round(base+sum(ms.values())+4.0,1),'size x y z',np.round(bb[:,3:].max(0)-bb[:,:3].min(0),1))
    print('rib volume g',round(ribs().volume()*1.01e-3,2),'rib web area per side mm2',round(2.2*(RIB_Z[1]-RIB_Z[0])))

    P_=dict(hb=hb,ht=ht,pcb=pcb,sc=screws(),beads=fbeads,cells=CA,st=st,**wm,**hu); cr=U(X['cup'],X['rimlip'])
    print([np.round(b.bounding_box(),1).tolist() for b in hb.decompose()])
    for d in(30,35,45,60,68,72): print(d,{k:round(ov(cr,v.translate((0,0,float(d)))),2) for k,v in P_.items() if ov(cr,v.translate((0,0,float(d))))>1e-2})
