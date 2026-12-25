"""Enclosure rework concepts (2026-12-22): one shared core (cells + two end holders + the real P0 board, wires folded
over the board's edges onto F.Cu) and three boxes round it. Concept geometry only: sizes, masses and clash checks.
Run: python3 concepts.py  -> /tmp/ec/data.json (viewer meshes) + a printed report"""
import sys, json, gzip, base64, numpy as np
import pathlib
_r=[p/'hardware/mechanical' for p in pathlib.Path(__file__).resolve().parents]+[pathlib.Path('/home/user/Battery-Bank/hardware/mechanical')]
sys.path.insert(0, str(next(p for p in _r if p.is_dir())))
import manifold3d as M3, monolith_shell as S, monolith_cup as M, monolith_parts as P
CS, MF, R_ = M.CS, M.MF, M.ROUND
rect, rrect, circ, pz, px_, U, hull = M.rect, M.rrect, M.circ, M.pz, M.px_, M.U, M.hull
PR, CR, CELLS = M.PR, M.CR, M.CELLS
def csU(*c): return CS.batch_boolean(list(c), M3.OpType.Add)
def box(x0,x1,y0,y1,z0,z1): return pz(rect(x0,x1,y0,y1), z0, z1)
def cyl(p,q,r,n=20):
    p,q=np.array(p,float),np.array(q,float);d=q-p;L=np.linalg.norm(d);d/=L
    a=np.array([1.,0,0]) if abs(d[0])<.9 else np.array([0,1.,0]);u=np.cross(d,a);u/=np.linalg.norm(u);v=np.cross(d,u)
    return MF.cylinder(L,r,r,n).transform(np.column_stack([u,v,d,p]))
def wire(pts,r): return U(*[cyl(a,b,r) for a,b in zip(pts,pts[1:])],*[MF.sphere(r,16).translate(tuple(map(float,p))) for p in pts])

# ------------- shared core. Frame: the repo's (z along the cells, +x toward the board) ----------------
DX = -0.6                                   # board moves this much closer to the cells (no wires behind it any more)
XB, XF = S.sb_xb0 + DX, S.sb_xb1 + DX       # B.Cu, F.Cu
Zc0, Zc1 = S.sb_z_cell0, S.sb_z_cell1
LIP, FIN = 1.2, 25.0                        # holder plate over the cell ends; fins between front and back cans
CLR = 0.3                                   # holder bore round a can (radius): FDM friendly
SIDE = [(0,20.6),(0,-20.6),(-20.6,0)]       # lid-screw boss spots in the voids between cans
outline = M.cs_cells
def holder(top, bossC=False):
    zc, s = (Zc1, 1) if top else (Zc0, -1)
    zz = lambda a,b: tuple(sorted((zc+s*a, zc+s*b)))        # distances outward (+) from the cell end
    win = csU(*[circ(x,y,7.6) for x,y in CELLS])
    if top: ch = csU(*[rect(-PR,24.0,y-5.6,y+5.6) for y in (-PR,PR)])                      # C1-C2, C3-C4 strips + tongues
    else:   ch = csU(rect(-PR-5.6,-PR+5.6,-PR,PR), *[rect(PR-2,18.4,*sorted((s*8.05,s*15.5))) for s in (-1,1)],*[rect(PR,30,*sorted((s*8.05,s*14.15))) for s in (-1,1)])
    keep = csU(*[circ(x,y,2.9) for x,y in SIDE]) if not (bossC and top) else circ(99,99,.1)
    if not top: win = win - csU(*[rect(0,30,*sorted((s*4.5,s*8.0))) for s in (-1,1)])
    plate = pz(outline - win - ch - keep - circ(0,0,2.6), *zz(0,LIP))
    cans = csU(*[circ(x,y,CR+CLR) for x,y in CELLS])
    skirt = pz(outline - cans - keep, *zz(-7.0,0))
    cross = pz((csU(rect(-2.2,2.2,-19,19), rect(-19,19,-2.2,2.2)) - cans - circ(0,0,2.6)) - keep, *zz(-FIN,0))
    cross = cross ^ box(-3,3,-17,17,0,100)
    m = [plate, skirt, cross]
    # arms that carry the board: under B.Cu at |y| 6.5-11.3, resting on the front cans
    for sy in (-1,1):
        y0,y1 = sorted((sy*6.5, sy*11.3))
        z0,z1 = (57.0, Zc1+LIP-0.2) if top else (7.6, 24.0)
        t0,t1 = sorted((sy*4.6, sy*8.0)); m.append(pz(rect(14,XB,t0,t1) - circ(PR,sy*PR,CR+CLR), Zc0, 14) if not top else pz(rect(14,22.6,*sorted((sy*4.6,sy*7.5))) - circ(PR,sy*PR,CR+CLR), 66, Zc1+LIP)); m.append(pz(rect(17,XB-1.3,t0,t1), Zc0-LIP, Zc0) if not top else box(0,.1,0,.1,Zc1,Zc1+.1)) 
        a = csU(rect(PR+4, XB, y0, y1)) - circ(PR, sy*PR, CR+CLR)
        m.append(pz(a, z0, z1))
    if bossC and top: m += [pz(circ(x,y,2.6)^outline, Zc1-9, Zc1+LIP) for x,y in C_SCR]
    h = U(*m) - pz(circ(0,0,2.4),*zz(-9,LIP+1))
    if bossC and top: h = h - U(*[pz(circ(x,y,1.05), Zc1-8, Zc1+9) for x,y in C_SCR])
    # M2 clearance hole + pressed hex nut from the can side at each peg slot
    for y,z in S.CUP_PEGS:
        f = 0.0 if top else 0.5                         # the bottom pair floats +-0.5 along the cells (cell length, print error)
        if (z>40)==top:
            h = h - px_(hull(circ(y,z-f,1.15),circ(y,z+f,1.15)),15,XB+1) - px_(hull(*[CS.circle(2.35,6).rotate(90).translate((y,z+q)) for q in (-f-.001,f)]), 15, XB-0.95)
    h = h - U(*[pz(circ(x,y,CR+0.1), Zc0, Zc1) for x,y in CELLS])
    if top:  # USB housings hang below B.Cu
        for py in (-6.5,6.5): h = h - box(XB-0.95, XB+1, py-5.6, py+5.6, 71.5, 90)
    else:    # room for the solder tails, and the wire comb under the board's bottom edge
        h = h - box(XB-1.3, XB+1, -15, 15, 4.5, 7.6)
        shelf = box(19.5, XF-0.1, -15.6, 15.6, 2.0, 4.15)
        for y,w,d in COMB: shelf = shelf - box(17, XF+2, y-w/2, y+w/2, 1.0, 4.15-0.8 if d<1 else 4.16) - box(17, 21.7, y-w/2, y+w/2, 1.0, 4.16)
        for y0,y1 in STRUT: shelf = U(shelf, box(18.2,20.8,y0,y1,2.0,Zc0+0.3)-box(0,99,-99,99,Zc0-.25,Zc0) if 0 else box(18.2,21.5,y0,y1,2.0,Zc0-.21))
        h = U(h, shelf)
    return h
# (y, slot width, 18 AWG?) of every wire that folds round the bottom edge
COMB = [(-13.025,2.1,1),(-8.725,1.0,0),(0.0,1.0,0),(3.632,1.0,0),(5.41,1.0,0),(8.725,1.0,0),(13.025,2.1,1)]
STRUT=[(-15.6,-14.3),(14.3,15.6),(-7.9,-6.4),(6.4,7.9),(-11.8,-9.4),(9.4,11.8)]
def strips():
    t=.2; o=[]
    for s in (-1,1): o.append(U(box(-15.6,15.6,s*PR-5,s*PR+5,Zc1,Zc1+t), box(15.5,23.6,s*13.9-1.5,s*13.9+1.5,Zc1,Zc1+t)))
    o.append(box(-PR-5,-PR+5,-15.6,15.6,Zc0-t,Zc0))
    o += [box(8.1,18.1,s*PR-3.5,s*PR+3.5,Zc0-t,Zc0) for s in (-1,1)]
    return U(*o)
r18,r28=.9,.37
def wires():
    W={}; zp=Zc0-.2-r18; zk=Zc0-.2-r28; zs=3.0
    XO=XF+r28+0.05
    for s,a,b in((-1,'PACK−','1N'),(1,'PACK+','4P')):
        y=s*13.025; W[a]=dict(r=r18,pts=[(14,y,zp),(19.5,y,zp),(21.5,y,zs),(XF+1.1,y,zs),(XF+1.35,y,4.2)],bare=[(XF+1.35,y,4.2),(XF+0.95,y,5.4),(XF-1.7,y,5.75)],rb=.6,hole=(y,5.75))
        y=s*8.725; W[b]=dict(r=r28,pts=[(14,y,zk),(19.0,y,zk),(21.0,y,2.9),(XO,y,2.9),(XO,y,4.5)],bare=[(XO,y,4.5),(XF+.3,y,5.7),(XF-1.7,y,6.0)],rb=.19,hole=(y,6.0))
    zz=2.9
    W['CELL2']=dict(r=r28,pts=[(-PR,0,Zc0-.2-r28),(-6.0,0,4.6),(19,0,4.6),(21,0,zz),(XO,0,zz),(XO,0,4.5)],bare=[(XO,0,4.5),(XF+.3,0,5.7),(XF-1.7,0,6.025)],rb=.19,hole=(0,6.025))
    q=(CR+.95)/2**.5; b3=(-PR+q,PR-q); b2=(-PR+q,-PR+q)
    W['TS3']=dict(r=r28,pts=[(b3[0],b3[1],41),(-.8,.9,29),(-.8,.9,4.6),(2,2.2,4.55),(19,3.632,4.55),(21,3.632,zz),(XO,3.632,zz),(XO,3.632,4.3)],bare=[(XO,3.632,4.3),(XF+.3,3.632,5.1),(XF-1.7,3.632,5.34)],rb=.19,hole=(3.632,5.34))
    W['TS return']=dict(r=r28,pts=[(.8,.9,29),(.8,.9,4.6),(3,3.6,4.55),(19,5.41,4.55),(21,5.41,zz),(XO,5.41,zz),(XO,5.41,4.3)],bare=[(XO,5.41,4.3),(XF+.3,5.41,5.1),(XF-1.7,5.41,5.34)],rb=.19,hole=(5.41,5.34))
    # TS2: round the bottom corner notch and up F.Cu to J117
    W['TS2']=dict(r=r28,pts=[(b2[0],b2[1],41),(0,-1.1,29),(0,-1.1,4.5),(3,-1.6,3.65),(15,0.5,3.65),(17.2,4,3.65),(17.2,14.8,3.65),(17.5,16.35,3.6),(XO,16.35,3.0),(XO,16.35,12.4),(XO+.1,15.3,13.2)],bare=[(XO+.1,15.3,13.2),(XF+.35,14.4,13.7),(XF-1.7,14.05,13.72)],rb=.19,hole=(14.05,13.72))
    for s,a in((-1,'CELL1'),(1,'CELL3')):
        y=s*13.9; zt=Zc1+.2+r28; ze=S.sb_zb1+r28+.06
        W[a]=dict(r=r28,pts=[(22.0,y,zt),(23.6,y,zt),(XB-.3,y,ze),(XO-.1,y,ze),(XO,y,ze-.6),(XO,y,73.6)],bare=[(XO,y,73.6),(XF+.3,y,72.4),(XF-1.7,y,72.0)],rb=.19,hole=(y,72.0))
    beads=U(*[cyl((x,y,40),(x,y,43),.9) for x,y in (b2,b3)])
    return W,beads
W,beads=wires()
B=P.real_board()
SH=np.array([DX,0,0])
refs=[k for k in B if not k.startswith('_') and k not in ('PCB','J113','J114') and not k.startswith('H10') and not (k[0]=='J' and k[1:].isdigit() and 108<=int(k[1:])<=120)]
BP={k:np.asarray(B[k],float)+SH for k in refs}
PCB=np.asarray(B['PCB'],float)+SH
cells=[MF.cylinder(Zc1-Zc0,CR,CR,96).translate((x,y,Zc0)) for x,y in CELLS]
def gel():
    k=csU(*[rect(18,XB,*sorted((s*11.5,s*16.0))) for s in (-1,1)],*[rect(18,XB,*sorted((s*8.0,s*11.6))) for s in (-1,1)])
    return pz(k-csU(*[circ(x,y,CR) for x,y in CELLS]),27,53)
def screws(): return U(*[U(M.cylx(y,z,1.0,XB-2.5,XF+.5),M.cylx(y,z,1.9,XF+.3,XF+1.7)) for y,z in S.CUP_PEGS])

# ------------- boxes ----------------
WL, WF, CL = 1.7, 2.1, 0.5                  # walls (4 lines of a 0.4 nozzle), board face, clearance round the core
YI = PR+CR+CL; XIN = XF+3.2+0.6
cs_in = hull(*[circ(x,y,CR+CL) for x,y in CELLS], rrect(-1,XIN,-YI,YI,3.0))
def shell(wl=WL,wf=WF): return hull(cs_in.offset(wl,R_), rrect(-1,XIN+wf,-YI-wl,YI+wl,3.0+wl))
FL0, FL1 = -0.3, 1.5                       # cup floor
Zrim = S.sb_zb1+0.1                         # cup rim = underside of the soft seal
SEAL, LID = 0.9, 2.4
FRONT = [(XIN+.9, s*(YI+.2)) for s in (-1,1)]
SCR = SIDE_ = [(0,YI-2.45),(0,-YI+2.45),(-YI+2.45,0)]
BOSS=2.45
def bosses(z1,L=7.0):
    o=[]
    for x,y in SCR+FRONT:
        d=np.array([np.sign(x) if x!=0 else 0, np.sign(y)],float); d/=np.linalg.norm(d)
        foot=pz(circ(x+d[0]*3.6,y+d[1]*3.6,.3),z1-L-5,z1-L-4.9)
        o.append(MF.batch_hull([pz(circ(x,y,BOSS),z1-L,z1),foot]))
    return U(*o)
def pilots(z0,z1,r): return U(*[pz(circ(x,y,r),z0,z1) for x,y in SCR+FRONT])
PORTW=(26.8,8.4)                            # opening in the lid round both ports, filled by the soft insert
PX=S.sb_port_x+DX
def port_holes(g): return csU(*[rrect(PX-(S.USB_RING_H/2+g),PX+(S.USB_RING_H/2+g),y-(S.USB_RING_W/2+g),y+(S.USB_RING_W/2+g),S.USB_RING_R+g) for y in (-6.5,6.5)])
opening=rrect(PX-PORTW[1]/2,PX+PORTW[1]/2,-PORTW[0]/2,PORTW[0]/2,2.0)
sh=shell()
lid_out=csU(sh,*[circ(x,y,BOSS) for x,y in FRONT])
def lidA():
    return pz(lid_out-opening,Zrim+SEAL,Zrim+SEAL+LID)-pilots(Zrim,Zrim+9,1.65)-U(*[pz(circ(x,y,2.6),Zrim+SEAL+LID-1.2,Zrim+9) for x,y in SCR+FRONT])
def sealA():
    wirewin=csU(*[rect(XB-2.6,XF+2.2,*sorted((s*14.2-.0,s*20.2))) for s in ()],*[rect(XB-3.2,XF+2.2,*sorted((s*13.45+0.0,s*18.5))) for s in (-1,1)])
    cellwin=csU(*[circ(x,y,8.5) for x,y in CELLS])
    sheet=pz(lid_out-port_holes(-.25)-wirewin-cellwin,Zrim,Zrim+SEAL)-pilots(Zrim-1,Zrim+3,1.55)
    plug=pz(opening.offset(-.1,R_)-port_holes(-.25),Zrim+SEAL-.01,S.SB_H-.05)
    # hard housing below the ring: open the hole up under it
    hs=U(*[pz(M.usb_housing(y,.15).translate((DX,0)),Zrim-1,S.SB_H-1.45) for y in (-6.5,6.5)])
    return U(sheet,plug)-hs
def cupA():
    b=pz(sh,FL0,Zrim)-pz(cs_in,FL1,Zrim+1)
    b=U(b,bosses(Zrim)^pz(lid_out,FL0,Zrim))
    return b-pilots(Zrim-8,Zrim+1,1.05)
def padA():
    c=outline.offset(-1.0,R_)-csU(*[circ(x,y,2.9) for x,y in SIDE])
    p=pz(c,FL1,Zc0-LIP)-U(*[box(6,40,s*PR-6 if s<0 else s*PR-4.5,s*PR+4.5 if s<0 else s*PR+6,FL1+1.2,9) for s in (-1,1)])
    return p-box(-15,40,-2.6,2.6,FL1+1.2,9)-box(0,40,-2.6,7.0,FL1+1.2,9)-box(8,40,-20,20,FL1+1.2,9)-box(17.6,40,-20,20,0,9)
def bump(cs_o,z_end,top,well=True,t=None):
    t=t or (6.0 if top else 3.0); band=7.0; o=cs_o.offset(2.0 if top else 1.5,R_)
    if top:
        b=pz(o,z_end-band,z_end)-pz(cs_o,z_end-band-1,z_end+.0); s=pz(o,z_end,z_end+t)
        if well: s=s-pz(rrect(PX-4.6,PX+4.6,-14,14,2),z_end-1,z_end+9)
    else: b=pz(o,z_end,z_end+band)-pz(cs_o,z_end-.0,z_end+band+1); s=pz(o,z_end-t,z_end)
    return U(b,s)
# B: front door. Box printed on its back; everything drops in from the board side; the port insert rides on the ports
XRIM=XIN; ZT1=Zrim+SEAL+1.9; ZT0=Zrim+.4
EAR=[(z,s*(YI+WL+1.0)) for z in (4.0,29.0,53.0,77.0) for s in (-1,1)]
def boxB():
    out=pz(sh,FL0,ZT1)-box(XRIM,60,-60,60,-9,99)
    b=out-pz(cs_in,FL1,ZT0)-box(PR,60,-YI,YI,FL1,ZT0)
    b=b-pz(rrect(PX-PORTW[1]/2-.1,60,-PORTW[0]/2-.1,PORTW[0]/2+.1,2.0),ZT0-1,ZT1+1)-U(*[box(XB-3.2,XRIM+1,*sorted((s*12.5,s*18.5)),ZT0-1,ZT0+.85) for s in (-1,1)])
    e=[]
    for z,y in EAR:
        s=np.sign(y); e.append(MF.batch_hull([px_(circ(y,z,BOSS),XRIM-9,XRIM),px_(circ(s*(YI+.8),z,.6),XRIM-14,XRIM)]))
    b=U(b,U(*e)-pz(cs_in,FL1,ZT0)-box(PR,60,-YI,YI,FL1,ZT0))
    return b-U(*[M.cylx(y,z,1.05,XRIM-8,XRIM+1) for z,y in EAR])
face=csU(CS.square((2*(YI+WL),ZT1-FL0)).translate((-YI-WL,FL0)),*[circ(y,z,BOSS) for z,y in EAR])
def lidB(): return px_(face,XRIM+SEAL,XRIM+SEAL+2.1)-U(*[M.cylx(y,z,1.4,XRIM,XRIM+9) for z,y in EAR])
def sealB():
    ring=px_(face-CS.square((2*YI-.8,ZT0-FL1-.8)).translate((-YI+.4,FL1+.4)),XRIM,XRIM+SEAL)-U(*[M.cylx(y,z,1.3,XRIM-1,XRIM+9) for z,y in EAR])
    return ring-gromB().bounding() if 0 else ring-px_(rect(-PORTW[0]/2-1.7,PORTW[0]/2+1.7,ZT0-1.2,ZT1+3),XRIM-1,XRIM+.31)
def gromB():
    op=rrect(PX-PORTW[1]/2,XRIM+.3,-PORTW[0]/2,PORTW[0]/2,2.0)
    g=U(pz(op.offset(-.05,R_),ZT0,ZT1),pz(op.offset(1.6,R_)^rect(0,XRIM,-12.6,12.6),ZT0-.05,ZT0+.02))
    return g-pz(port_holes(-.25),0,99)-U(*[pz(M.usb_housing(y,.15).translate((DX,0)),0,S.SB_H-1.45) for y in (-6.5,6.5)])-pz(rrect(PX-4,PX+4,-13,13,1.5),S.SB_H,99)
# C: soft boot. A one-piece TPU jacket with its bumpers built in; the lid screws into the core and pinches the jacket's lip
WC=2.1
XSH=XF+3.4                                  # inside of the board shield
cs_inC=hull(*[circ(x,y,CR+CL) for x,y in CELLS], rrect(-1,XSH+1.3,-YI,YI,3.0))
shC=hull(cs_inC.offset(WC,R_), rrect(-1,XSH+1.3+WC,-YI-WC,YI+WC,3.0+WC))
C_SCR=[(0,19.4),(0,-19.4),(-19.4,0)]
def bootC():
    o=pz(shC,-3.0,Zrim)-pz(cs_inC,FL1-1.0,Zrim+1)
    band=lambda z0,z1:pz(shC.offset(1.4,R_),z0,z1)-pz(cs_inC,FL1-1.0,Zrim+1)
    return U(o,band(-3.0,6),band(Zrim-7,Zrim))
def lidC(): return pz(shC-opening,Zrim+SEAL,Zrim+SEAL+LID)-U(*[pz(circ(x,y,1.4),70,99) for x,y in C_SCR])
def shieldC():
    s=px_(rrect(-20.4,20.4,6.5,70.5,2),XSH,XSH+1.1)
    return U(s,*[M.cylx(y,z,1.8,XF+1.75,XSH+.1) for y,z in S.CUP_PEGS])
def sealC():
    wirewin=csU(*[rect(XB-3.2,XF+2.2,*sorted((s*13.45,s*18.5))) for s in (-1,1)],*[circ(x,y,8.5) for x,y in CELLS])
    sheet=pz(shC-port_holes(-.25)-wirewin,Zrim,Zrim+SEAL)-U(*[pz(circ(x,y,1.55),0,99) for x,y in C_SCR])
    plug=pz(opening.offset(-.1,R_)-port_holes(-.25),Zrim+SEAL-.01,S.SB_H-.05)
    return U(sheet,plug)-U(*[pz(M.usb_housing(y,.15).translate((DX,0)),Zrim-1,S.SB_H-1.45) for y in (-6.5,6.5)])
csB=csU(sh^rect(-99,XRIM,-99,99),rect(XRIM-1,XRIM+SEAL+2.1,-YI-WL,YI+WL))
csBe=hull(csB,*[rect(XRIM-9,XRIM+SEAL+2.1,-YI-WL-1-BOSS,YI+WL+1+BOSS)])

if __name__=='__main__':
    core=dict(hold_b=holder(False),hold_t=holder(True))
    st=strips(); g=gel(); sc=screws()
    wm={k:U(wire(w['pts'],w['r']),wire(w['bare'],w['rb'])) for k,w in W.items()}
    hulls={k:MF.hull_points(v.reshape(-1,3)) for k,v in BP.items()}
    pcb=box(XB,XF,-21.6,21.6,4.3,78.65)-box(XB-1,XF+1,16.6,30,0,9.1)-box(XB-1,XF+1,-30,-16.6,0,9.1)
    def ov(a,b): return (a^b).volume()
    def gap(a,b,s=3.0): return a.min_gap(b,s)
    CA=U(*cells)
    print('--- core clashes (mm3; 0 is good)')
    for n,h in core.items():
        print(n,'bodies',len(h.decompose()),'vs cells',round(ov(h,CA),3),'strips',round(ov(h,st),2),'gel',round(ov(h,g),2),'pcb',round(ov(h,pcb),3))
        bad={k:round(ov(h,v),3) for k,v in hulls.items() if ov(h,v)>1e-3}; print('   board parts hit:',bad)
        print('   wires hit:',{k:round(ov(h,v),2) for k,v in wm.items() if ov(h,v)>1e-2})
    print('B.Cu parts to cells, min gap:',sorted((round(gap(v,CA),2),k) for k,v in hulls.items() if v.bounding_box()[0]<XB-.1)[:5])
    print('wires vs parts:',{k:sorted((round(gap(v,h),2),r) for r,h in hulls.items() if gap(v,h,1)<.25)[:4] for k,v in wm.items()})
    print('wires vs cells/strips:',{k:round(ov(v,CA),3) for k,v in wm.items() if ov(v,CA)>1e-3})
    pw=box(XB,XF,-21.6,21.6,4.3,78.65)
    for k,w in W.items():
        hs=M.cylx(w['hole'][0],w['hole'][1],1.3 if w['r']>.5 else .8,XB-2,XF+2)
        r=ov(wm[k]-hs,pcb); 
        if r>1e-3: print('  wire through FR4 outside its hole:',k,round(r,3))
    print('screw heads vs parts:',sorted((round(gap(MF.cylinder(1.4,1.9,1.9,32).transform(np.array([[0,0,1,XF],[1,0,0,y],[0,1,0,z]],float)),h),2),r) for y,z in S.CUP_PEGS for r,h in hulls.items() if gap(MF.cylinder(1.4,1.9,1.9,32).transform(np.array([[0,0,1,XF],[1,0,0,y],[0,1,0,z]],float)),h)<1.2)[:4])
    coreall=U(*core.values(),CA,st,g,pcb,sc,beads,*wm.values(),*hulls.values())
    # A
    A=dict(cup=cupA(),seal=sealA(),lid=lidA(),pad=padA(),bumpt=bump(lid_out,Zrim+SEAL+LID,True),bumpb=bump(sh,FL0,False))
    Bc=dict(cup=boxB(),seal=sealB(),lid=lidB(),grom=gromB(),bumpt=bump(csBe,ZT1,True),bumpb=bump(csBe,FL0,False))
    C_=dict(boot=bootC(),lid=lidC(),seal=sealC(),shield=shieldC())
    usb=[hulls['J401'],hulls['J501']]
    others=U(*core.values(),CA,st,pcb,sc,beads,*wm.values(),*[v for k,v in hulls.items() if k not in('J401','J501')])
    usbU=U(*usb)
    for nm,X in (('A',A),('B',Bc),('C',C_)):
        print('---',nm)
        for k,m in X.items():
            c=ov(m,others); print(f'  {k:6} bodies {len(m.decompose())}  clash with core {c:.2f} (of it wires {sum(ov(m,v) for v in wm.values()):.2f}, holders {sum(ov(m,v) for v in core.values()):.2f}, parts {sum(ov(m,v) for r,v in hulls.items() if r not in("J401","J501")):.2f}, pcb {ov(m,pcb):.2f}) usb {ov(m,usbU):.2f}')
        ks=list(X); print('  part-part',{(a,b):round(ov(X[a],X[b]),2) for i,a in enumerate(ks) for b in ks[i+1:] if ov(X[a],X[b])>.05})
    # insertion sweep for A: core minus USB slides down through the cup mouth
    ins=[round(ov(A['cup'],others.translate((0,0,float(d)))),3) for d in (2,5,10,20,30,40,50,60,70,80)]
    print('A: clash while the core slides into the cup, by lift:',ins)
    insB=[round(ov(Bc['cup'],U(others,usbU).translate((float(d),0,0))),3) for d in (.5,1,2,4,8,15,25,35)]
    print('B: clash while the core drops into the box:',insB)
    rho=dict(cup=1.01,lid=1.01,shield=1.01,seal=1.2,grom=1.2,boot=1.2,pad=1.2*.25,bumpt=None,bumpb=None)
    def mass(k,m): 
        if k in('bumpt','bumpb'):
            zs=(ZT1 if nm=='B' else Zrim+SEAL+LID) if k=='bumpt' else FL0
            slab=m^(box(-99,99,-99,99,zs,200) if k=='bumpt' else box(-99,99,-99,99,-99,zs)); return ((m.volume()-slab.volume())*1.2+slab.volume()*1.2*.3)/1000
        return m.volume()*rho[k]/1000
    base=300+19.9+st.volume()*8.9e-3+1.6+g.volume()*3.1e-3+sum(h.volume() for h in core.values())*1.01e-3+0.6
    print('core mass: holders',round(sum(h.volume() for h in core.values())*1.01e-3,1),'gel',round(g.volume()*3.1e-3,1),'core total',round(base,1))
    for nm,X,ex in (('A',A,2.9+1.0),('B',Bc,4.4),('C',C_,1.0)):
        ms={k:round(mass(k,m),1) for k,m in X.items()}
        tot=base+sum(ms.values())+ex
        bb=np.array([m.bounding_box() for m in X.values()]); d=bb[:,3:].max(0)-bb[:,:3].min(0)
        print(nm,ms,'label+screws',ex,'TOTAL',round(tot,1),'size',np.round(d,1))

    ys=np.linspace(8.2,16,400)
    for n,xb in (('today',25.3),('new',XB)):
        gp=xb-(PR+np.sqrt(CR**2-(ys-PR)**2)); G=2*np.trapezoid(3.5e-3/gp,ys)*26 if n else 0; print(n,'gel gap at the tangent',round(gp.min(),2),'conductance both zones W/K',round(G,3))
    zz=0.3
