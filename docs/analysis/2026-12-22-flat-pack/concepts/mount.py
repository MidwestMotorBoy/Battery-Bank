"""All-plastic board mount for the flat pack (2026-12-23), on top of flat2.py. No metal: T-pegs stand in the holders and pass through the
board's four slots, soft TPU caps push on from the front, and the closed cup stops the caps. Two soft dots in the cup back up the board over its
big inductors. Shims under the lower corner notches set the board's height against the lid. Run: python3 mount.py -> checks"""
from flat2 import *
FT=.9; UF,LF=.4,.7           # foot thickness (0.47 mm clear of the largest cell); travel of the upper / lower pegs along z
FY,FZ=2.0,2.2                # half size of the foot
SY,SZ=.9,.9                  # half size of the shank: 1.8 x 1.8 mm in the board's 2.6 x 2.2 mm slot, so the shoulders and guides meet the board first
BY,BZ=1.1,.9; TIP=1.8      # barb that the cap grips; the peg ends 1.8 mm out of the board, so the wall can come in 2 mm without touching it
CAPR=2.2; CY,CZ=.8,.7; CRUSH=.15     # cap radius, half size of its bore, how far its tapered tip rubs on the cup wall (no rattle)
PT=7.8; GN=.22; SHELF=3.95   # top of the shim seat; play of the guides at the notches; last-stop shelf, high enough to keep the board off the PACK wires
BACK=.3; FP=.2      # gap of the side blocks to the cup; room round a peg's foot (mountmc.py: 0.2 and 0.1 were too tight for stock print settings)
RING=.25                     # recess in the holder plates for a 0.2 mm insulating ring on every cell end
ob=lambda y,z,hy,hz,r:rrect(y-hy,y+hy,z-hz,z+hz,r)
def peg(y,z):
    return U(px_(ob(y,z,FY,FZ,.4),XB-NUTP-FT,XB-NUTP-.02),px_(ob(y,z,SY,SZ,.7),XB-NUTP-.1,XF+1.3),
        MF.batch_hull([px_(ob(y,z,SY,SZ,.8),XF+.95,XF+.96),px_(ob(y,z,BY,BZ,.8),XF+1.2,XF+1.45),px_(ob(y,z,.75,.65,.5),XF+TIP-.01,XF+TIP)]))
def cap(y,z):
    c=lambda r:CS.circle(r,48).translate((y,z))
    return U(px_(c(CAPR),XF+.01,XIN-.3),MF.batch_hull([px_(c(CAPR),XIN-.31,XIN-.3),px_(c(CAPR-.4),XIN+CRUSH-.01,XIN+CRUSH)]))-px_(ob(y,z,CY,CZ,.7),XF-1,XIN+1)
def pegs(): return U(*[peg(y,z) for y,z in S.CUP_PEGS])
def caps(): return U(*[cap(y,z) for y,z in S.CUP_PEGS])
KC=.1; KL=5.; KLEAD=1.2       # keepers: strips in the valleys between neighbouring cells, KC from each can. They stop two cans before they can touch
KX=((-2.8,-4.6),(2.8,4.25))   # where they sit, measured from the line through the cell centres (back and front valley). At +4.25 the bottom holder still clears the cup's rib
def keeper(top):
    zi=Zc1-7 if top else Zc0+7; zo=Zc1-.3 if top else Zc0+.3; sg=1 if top else -1; o=[]      # zi = the open end where the cells go in
    for y in(-PI,0,PI):
        for a,b in KX:
            if not top and y and a<0: continue                                             # the thermistor wires run here
            q=rect(*sorted((PR+a,PR+b)),y-1.7,y+1.7); full=q-cansC(KC); low=q-cansC(CLR)
            o+=[pz(full,*sorted((zi+sg*KLEAD,zo))),MF.batch_hull([pz(p,*sorted((zi+sg*(KLEAD-.01),zi+sg*KLEAD))) for p in full.decompose()]+[pz(p,*sorted((zi,zi+sg*.01))) for p in low.decompose()])]
    return U(*o)
SH=(22.65,23.45)              # shields: a thin wall between the soldered wire ends on the board's back and the cells. 1.25 mm is left for the wire ends
def shield(top):
    if top: return U(*[pz(rect(*SH,*sorted((q*11.0,q*15.4)))-cansC(CLR/2),70.6,ZT-1.3) for q in(-1,1)])
    return U(pz(rect(*SH,-15.4,15.4)-cansC(CLR/2),Zc0-LIP,7.8),*[pz(rect(*SH,*sorted((q*11.2,q*15.4)))-cansC(CLR/2),7.7,14.8) for q in(-1,1)])
def mholder(top):
    h=fholder(top)
    for y,z in S.CUP_PEGS:
        if (z>40)!=top: continue
        f=UF if top else LF
        h=U(h,px_(rect(y-2.5,y+2.5,z-3.2,z+3.2),XB-NUTP,XB))                          # close the screw hole
        h=h-px_(ob(y,z,SY+.35,SZ+.2+f,.9),20,XB+1)-(px_(rect(y-FY-FP,y+FY+FP,z-FZ-FP-f,z+FZ+FP+f),15,XB-NUTP)-U(*fcells))
    h=h-U(*[pz(circ(x,y,10.4),*((Zc1-.01,Zc1+RING) if top else (Zc0-RING,Zc0+.01))) for x,y in FC])
    h=U(h,keeper(top),shield(top))
    if top:
        w=csU(*[cup2().slice(z) for z in(71.,73.,75.,76.7)]).offset(BACK,R_)                      # the cup's wall beside the shoulders, plus BACK
        for q in(-1,1): h=U(h,pz(rect(24.4,29.4,*sorted((q*25.6,q*30.)))-w,71.2,ZT))           # the shoulder leans on that wall in a side hit
    if not top:
        h=h-box(19.4,XF,-15.7,14.9,SHELF,4.2)
        for q in(-1,1):
            h=h-box(24.0,XF+.12,*sorted((q*16.7,q*24)),PT,9.2)                       # seat for the shim under the notch edge
            h=U(h,box(24.3,XF+.1,*sorted((q*(16.6+GN),q*17.6)),4.6,9.0))              # guides the board sideways at the notch, over nearly its full height
            h=U(h,pz(rect(23.4,28.2,*sorted((q*19.5,q*24)))-ribs2(BACK),2.2,6.4),pz(rect(XF+.15,28.2,*sorted((q*19.5,q*24)))-ribs2(BACK),6.3,8.5))    # the post leans on the cup's rib after BACK, so a side hit goes into the cup
            h=h-pz(circ(25.2,q*19.2,.45),PT-.35,PT+.01)                              # dimple for the shim's bump
    return h
def shim(q,t=1.3):           # goes in from the side; the bump clicks into the dimple, the small hook is for pulling it out
    b=MF.sphere(.45,32).translate((25.2,q*19.2,PT+.15))
    return U(box(24.1,XF,*sorted((q*17.75,q*21.3)),PT,PT+t),box(24.1,XF-.1,*sorted((q*20.7,q*21.3)),PT-1.2,PT+.1),b)
def shims(t=1.3): return U(shim(-1,t),shim(1,t))
def wallpads():              # small pads that bring the stepped-out front wall back to the caps
    return U(*[MF.batch_hull([px_(rect(y-2.9,y+2.9,z-3.,z+3.),XIN,XIN+.01),px_(rect(y-4.6,y+4.6,z-4.7,z+4.7),XIN+1.65,XIN+1.75)]) for y,z in S.CUP_PEGS])
def mcup(): return U(cup2(),wallpads()^U(pz(fsh,0,99),panel()[0]))
XR=XIN+PANEL+.3; DOTX=29.6
def dots(): return U(*[U(px_(rect(y-3,y+3,46,52),XR-.6,XR),px_(circ(y,49,1.2),DOTX,XR-.5)) for y in(-11.3,11.8)])      # TPU, glued into the pockets over L501 and L401, 0.2 mm in front of them
def board(): return box(XB,XF,-21.6,21.6,4.3,78.65)-box(XB-1,XF+1,16.6,30,0,9.1)-box(XB-1,XF+1,-30,-16.6,0,9.1)-U(*[px_(hull(circ(y-.2,z,1.1),circ(y+.2,z,1.1)),XB-1,XF+1) for y,z in S.CUP_PEGS])
if __name__=='__main__':
    V=lambda a,b:round((a^b).volume(),3); G=lambda a,b,s=4.:round(a.min_gap(b,s),2)
    hb,ht=mholder(False),mholder(True); P,C,D,sh=pegs(),caps(),dots(),shims(); CA=U(*fcells); cup=mcup(); lid=lid2(); pcb=board(); H=U(hb,ht)
    hu={k:MF.hull_points(v.reshape(-1,3)) for k,v in BP.items()}; allp=U(*hu.values()); wm=U(*[U(wire(w['pts'],w['r']),wire(w['bare'],w['rb'])) for w in FW.values()])
    print('bodies hb/ht/cup/pegs/caps/dots/shims',[len(x.decompose()) for x in(hb,ht,cup,P,C,D,sh)])
    print('pegs: cells',V(P,CA),G(P,CA),'holders',V(P,H),'pcb',V(P,pcb),'cup',G(P,cup),'| caps: parts',V(C,allp),sorted((G(C,v),k) for k,v in hu.items())[:3],'pcb',V(C,pcb),'cup crush',V(C,cup),'wires',G(C,wm),'barb in cap',V(C,P))
    for n,top,f in(('upper',True,UF),('lower',False,LF)):
        p=U(*[peg(y,z) for y,z in S.CUP_PEGS if (z>40)==top]); print(n,'peg travel along z, clash',{d:V(p.translate((0,0,d)),ht if top else hb) for d in(-f,f)})
    print('side play: first to touch the board',{d:dict(shoulder_guide=V(pcb.translate((0,d,0)),H),pegs=V(pcb.translate((0,d,0)),P)) for d in(.1,.2,.25)})
    print('holders vs cells',V(H,CA),'pcb',V(H,pcb),'parts',V(H,allp),'cup',V(H,cup),'lid',V(H.translate((0,0,ZL-ZT)),lid),'strips',V(H,fstrips()),'wires',V(H,wm))
    print('shims vs hb pcb cup parts wires',[V(sh,x) for x in(hb,pcb,cup,allp,wm)],'to cup',G(sh,cup),'thick 1.0-1.6:',{t:V(shims(t),pcb.translate((0,0,t-1.3))) for t in(1.,1.6)})
    print('board down to the shelf',{d:(V(pcb.translate((0,0,-d)),hb-U(*[box(24,27,*sorted((q*16.7,q*24)),PT,9.2) for q in(-1,1)])),V(pcb.translate((0,0,-d)),wm)) for d in(.3,.4)})
    print('dots: parts',V(D,allp),G(D,allp),'cup',V(D,cup))
    core=U(H,P,CA,pcb,allp,sh,wm); cp=U(cup,D); print('slide-in (caps rub by design)',max(V(core.translate((0,0,float(d))),cp) for d in(0,2,5,10,16,20,24,28,32,36,40,45,50,54,58,62,66,70,76)))
    print('g pegs %.2f caps %.2f dots %.2f shims %.2f holders %.2f (were %.2f) cup +%.2f'%(P.volume()*1.01e-3,C.volume()*1.2e-3,D.volume()*1.2e-3,sh.volume()*1.01e-3,H.volume()*1.01e-3,(fholder(False).volume()+fholder(True).volume())*1.01e-3,(cup.volume()-cup2().volume())*1.01e-3))
