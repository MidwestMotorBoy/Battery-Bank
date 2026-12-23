"""Concept D (2026-12-22, Logan's idea): four cells side by side, the P0 board lying on the middle two. Same frame as concepts.py:
z along the cells, +x toward the board (= up when the pack lies flat). Run: python3 flat.py -> report"""
from concepts import *
P2=2*PR; YC=(-3*PR,-PR,PR,3*PR); FC=[(PR,y) for y in YC]          # C1..C4 left to right; C1 +top, C2 +bottom, C3 +top, C4 +bottom
fcells=[MF.cylinder(Zc1-Zc0,CR,CR,96).translate((x,y,Zc0)) for x,y in FC]
fout=hull(*[circ(x,y,CR) for x,y in FC])
FSCR=[(4.0,0),(4.0,-P2),(4.0,P2),(25.7,-25.5),(25.7,25.5)]          # three in the valleys between cans, two in the shoulders beside the board
def path2(pts,w): return csU(*[hull(circ(a[0],a[1],w),circ(b[0],b[1],w)) for a,b in zip(pts,pts[1:])])
def fstrips():
    t=.2;o=[]
    for s in(-1,1): o.append(box(PR-5,PR+5,*sorted((s*(PR-4),s*(3*PR+4))),Zc1,Zc1+t))
    o.append(box(PR-5,PR+5,-PR-4,PR+4,Zc0-t,Zc0)); o+=[box(PR-3.5,PR+3.5,s*3*PR-5,s*3*PR+5,Zc0-t,Zc0) for s in(-1,1)]
    return U(*o)
XO=XF+r28+.05
def fwires():
    W={};zp=Zc0-.2-r18;zk=Zc0-.2-r28;zz=2.9;zl=3.65
    for s,a,b in((-1,'PACK−','1N'),(1,'PACK+','4P')):
        y=s*13.025;W[a]=dict(r=r18,pts=[(13.3,s*31.5,zp),(16.9,s*26,zp),(16.9,y,zp),(19.5,y,zp),(21.5,y,3.0),(XF+1.1,y,3.0),(XF+1.35,y,4.2)],bare=[(XF+1.35,y,4.2),(XF+.95,y,5.4),(XF-1.7,y,5.75)],rb=.6,hole=(y,5.75))
        y=s*8.725;W[b]=dict(r=r28,pts=[(10.0,s*31.5,zk),(14.9,s*24,zk),(14.9,y,zk),(19,y,zk),(21,y,zz),(XO,y,zz),(XO,y,4.5)],bare=[(XO,y,4.5),(XF+.3,y,5.7),(XF-1.7,y,6.0)],rb=.19,hole=(y,6.0))
    W['CELL2']=dict(r=r28,pts=[(PR,0,zk),(15,0,4.75),(19,0,4.6),(21,0,zz),(XO,0,zz),(XO,0,4.5)],bare=[(XO,0,4.5),(XF+.3,0,5.7),(XF-1.7,0,6.025)],rb=.19,hole=(0,6.025))
    # C1 bead, front valley between C1 and C2, out at the bottom, under the other wires to J119/J120
    bx=PR+(CR+.95)*.62; by=-3*PR+(CR+.95)*(1-.62**2)**.5
    for n,yy,q,zh in(('TS3',3.632,0,5.34),('TS3 return',5.41,1,5.34)):
        xl=16.3 if q else 17.15; vx=19.3-.9*q
        W[n]=dict(r=r28,pts=[(bx+.5-.7*q,by-.2+.85*q,41),(vx,-P2,34),(vx,-P2,4.9),(xl+1.0,-P2+1.2-q*.45,zl),(xl,-P2+3-q*.45,zl),(xl,yy,zl),(19,yy,zl),(21,yy,zz),(XO,yy,zz),(XO,yy,4.3)],bare=[(XO,yy,4.3),(XF+.3,yy,5.1),(XF-1.7,yy,zh)],rb=.19,hole=(yy,zh))
    # C4 bead, over the long edge of the board straight to J117 / J118
    for n,yy,q in(('TS2',14.05,0),('TS2 return',12.27,1)):
        z=TSZ[q]; W[n]=dict(r=r28,pts=[(bx+.2,-by+.2-.85*q,41),(19.6,P2+.45-q*.9,34),(19.6,P2+.45-.9*q,z+3),(21.3,P2+.3-.9*q,z),(XO,22.15,z),(XO+LFT[q],21.2,z),(XO+LFT[q],yy+1.3,z)],bare=[(XO+LFT[q],yy+1.3,z),(XF+.35,yy+.4,13.72),(XF-1.7,yy,13.72)],rb=.19,hole=(yy,13.72))
    for s,a in((-1,'CELL1'),(1,'CELL3')):
        y=s*13.9;zt=Zc1+.2+r28;ze=S.sb_zb1+r28+.06
        W[a]=dict(r=r28,pts=[(13.5,y,zt),(16.2,y,zt),(17.7,y,Zc1+.83),(23.6,y,Zc1+.83),(XB-.3,y,ze),(XO-.1,y,ze),(XO,y,ze-.6),(XO,y,73.6)],bare=[(XO,y,73.6),(XF+.3,y,72.4),(XF-1.7,y,72)],rb=.19,hole=(y,72.0))
    beads=U(*[cyl((bx,s*by,40),(bx,s*by,43),.9) for s in(1,-1)])
    return W,beads
TSZ=(13.72,14.6); LFT=(.45,.45)
FW,fbeads=fwires()
def fholder(top):
    zc,s=(Zc1,1) if top else (Zc0,-1); zz=lambda a,b:tuple(sorted((zc+s*a,zc+s*b)))
    win=csU(*[circ(x,y,7.6) for x,y in FC])
    if top: ch=csU(*[rect(PR-5.6,PR+5.6,*sorted((q*(PR-4.6),q*(3*PR+4.6)))) for q in(-1,1)])
    else:
        ch=csU(rect(PR-5.6,PR+5.6,-PR,PR),*[rect(PR-4.1,PR+4.1,*sorted((q*(3*PR-5.6),q*(3*PR+5.6)))) for q in(-1,1)])
        ch=csU(ch,*[path2(FW[k]['pts'][:4],FW[k]['r']+.35) for k in('PACK−','PACK+','1N','4P')],path2(FW['CELL2']['pts'][:3],.8),*[path2(FW[k]['pts'][1:4],.8) for k in('TS3','TS3 return')],rect(19.4,30,*sorted((-18,-30))))
    keep=csU(*[circ(x,y,2.95) for x,y in FSCR],*[rect(-3,x,y-2.95,y+2.95) for x,y in FSCR[:3]])
    front=csU(*[rect(PR+6.2,PR+9,*sorted((q*4.6,q*30))) for q in(-1,1)])
    plate=pz(csU(fout,)-win-ch-keep,*zz(0,LIP))
    cans=csU(*[circ(x,y,CR+CLR) for x,y in FC])
    skirt=pz(fout-cans-keep,*zz(-7,0))
    fin=pz(csU(*[rect(6.9,16.5,y-2.2,y+2.2) for y in(-P2,P2,0)])-cans-keep,*zz(-FIN,0))
    m=[plate,skirt,fin]
    for sy in(-1,1):
        y0,y1=sorted((sy*6.5,sy*11.3)); z0,z1=(57.0,Zc1+LIP-.2) if top else (7.6,24.0)
        t0,t1=sorted((sy*4.6,sy*8.0)); c=circ(PR,sy*PR,CR+CLR)
        if top: m.append(pz(rect(14,22.6,*sorted((sy*4.6,sy*7.5)))-c,66,Zc1+LIP))
        else: m+=[pz(rect(14,XB,t0,t1)-c,Zc0,14),pz(rect(17.9,XB-1.3,t0,t1),Zc0-LIP,Zc0)]
        m.append(pz(csU(rect(PR+4,XB,y0,y1))-c,z0,z1))
    h=U(*m)
    for y,z in S.CUP_PEGS:
        f=0. if top else .5
        if (z>40)==top: h=h-px_(hull(circ(y,z-f,1.15),circ(y,z+f,1.15)),15,XB+1)-px_(hull(*[CS.circle(2.35,6).rotate(90).translate((y,z+q)) for q in(-f-.001,f)]),15,XB-.95)
    h=h-U(*[pz(circ(x,y,CR+.1),Zc0,Zc1) for x,y in FC])
    if top:
        for q in(-1,1): h=h-box(16.5,30,q*13.9-.5,q*13.9+.5,Zc1+.42,99)
        for py in(-6.5,6.5): h=h-box(XB-.95,XB+1,py-5.6,py+5.6,71.5,90)
    else:
        h=h-box(XB-1.3,XB+1,-15,15,4.5,7.6)
        shelf=box(19.5,XF-.1,-15.6,15.6,2.0,4.15)
        for y,w,d in COMB: shelf=shelf-box(17,XF+2,y-w/2,y+w/2,1.0,4.15-.8 if d<1 else 4.16)-box(17,21.7,y-w/2,y+w/2,1.0,4.16)
        for y0,y1 in STRUT: shelf=U(shelf,box(18.2,21.5,y0,y1,2.0,Zc0-.21))
        h=U(h,shelf)-U(*[wire(FW[k]['pts'],r28+.2) for k in('TS3','TS3 return','TS2','TS2 return')])
    return h
# box: concept A's recipe (plain cup, one soft seal at the port end, screwed lid) round the flat core
YBD=22.3
fin_cs=hull(*[circ(x,y,CR+CL) for x,y in FC],rrect(12,XIN,-YBD,YBD,2.5))
fsh=hull(fin_cs.offset(WL,R_),rrect(12,XIN+WF,-YBD-WL,YBD+WL,2.5+WL))
def fbosses(z1,L=7.0):
    o=[]
    for x,y in FSCR:
        d=np.array([-1.,0]) if x<10 else np.array([.75,np.sign(y)*.66]); foot=pz(circ(x+d[0]*3.4,y+d[1]*3.4,.3),z1-L-5,z1-L-4.9)
        a=pz(circ(x,y,BOSS),z1-L,z1); o.append(U(MF.batch_hull([a,foot]),MF.batch_hull([a,pz(circ(x+d[0]*3.4,y+d[1]*3.4,1.2),z1-L,z1)])))
    return U(*o)
fpil=lambda z0,z1,r:U(*[pz(circ(x,y,r),z0,z1) for x,y in FSCR])
def cupD(): return U(pz(fsh,FL0,Zrim)-pz(fin_cs,FL1,Zrim+1),fbosses(Zrim)^pz(fsh,FL0,Zrim))-fpil(Zrim-8,Zrim+1,1.05)
def lidD(): return pz(fsh-opening,Zrim+SEAL,Zrim+SEAL+LID)-fpil(Zrim,Zrim+9,1.65)-U(*[pz(circ(x,y,2.6),Zrim+SEAL+LID-1.2,Zrim+9) for x,y in FSCR])
def sealD():
    ww=csU(*[rect(XB-3.2,XF+2.2,*sorted((s*13.45,s*18.5))) for s in(-1,1)],*[circ(x,y,8.5) for x,y in FC])
    sheet=pz(fsh-port_holes(-.25)-ww,Zrim,Zrim+SEAL)-fpil(Zrim-1,Zrim+3,1.55)
    plug=pz(opening.offset(-.1,R_)-port_holes(-.25),Zrim+SEAL-.01,S.SB_H-.05)
    return U(sheet,plug)-U(*[pz(M.usb_housing(y,.15).translate((DX,0)),Zrim-1,S.SB_H-1.45) for y in(-6.5,6.5)])
def padD():
    ch=csU(*[path2(FW[k]['pts'][:4],FW[k]['r']+.6) for k in('PACK−','PACK+','1N','4P')],*[path2(FW[k]['pts'][2:7],.9) for k in('TS3','TS3 return')],rect(9,40,-20,20))
    return pz(fout.offset(-1,R_)-rect(17.6,40,-31,31),FL1,Zc0-LIP)-pz(ch,FL1+1.2,9)
def bumpsD(): return bump(fsh,Zrim+SEAL+LID,True),bump(fsh,FL0,False)
if __name__=='__main__':
    ov=lambda a,b:(a^b).volume(); gap=lambda a,b,s=3.:a.min_gap(b,s)
    CA=U(*fcells);st=fstrips();g=gel();hb,ht=fholder(False),fholder(True)
    wm={k:U(wire(w['pts'],w['r']),wire(w['bare'],w['rb'])) for k,w in FW.items()}
    hu={k:MF.hull_points(v.reshape(-1,3)) for k,v in BP.items()}
    pcb=box(XB,XF,-21.6,21.6,4.3,78.65)-box(XB-1,XF+1,16.6,30,0,9.1)-box(XB-1,XF+1,-30,-16.6,0,9.1)
    for n,h in(('hold_b',hb),('hold_t',ht)):
        print(n,'bodies',[round(x.volume(),1) for x in h.decompose()],'cells',round(ov(h,CA),3),'strips',round(ov(h,st),3),'gel',round(ov(h,g),3),'pcb',round(ov(h,pcb),3),'parts',{k:round(ov(h,v),3) for k,v in hu.items() if ov(h,v)>1e-3},'wires',{k:round(ov(h,v),2) for k,v in wm.items() if ov(h,v)>1e-2})
    print('wires vs cells',{k:round(ov(v,CA),3) for k,v in wm.items() if ov(v,CA)>1e-3},'vs strips',{k:round(ov(v,st),3) for k,v in wm.items() if ov(v,st)>1e-3})
    ks=list(wm);print('wire-wire',{(a,b):round(ov(wm[a],wm[b]),3) for i,a in enumerate(ks) for b in ks[i+1:] if ov(wm[a],wm[b])>1e-3})
    print('wires vs parts',{k:sorted((round(gap(v,h),2),r) for r,h in hu.items() if gap(v,h,1)<.3)[:4] for k,v in wm.items() if any(gap(v,h,1)<.3 for h in hu.values())})
    for k,w in FW.items():
        r=ov(wm[k]-M.cylx(w['hole'][0],w['hole'][1],1.3 if w['r']>.5 else .8,XB-2,XF+2),pcb)
        if r>1e-3: print('  wire through FR4',k,round(r,3))
    print('gel vs wires',round(sum(ov(g,v) for v in wm.values()),3),'min part-cell',min((round(gap(v,CA),2),k) for k,v in hu.items() if v.bounding_box()[0]<XB-.1))
    bt,bb_=bumpsD();X=dict(cup=cupD(),seal=sealD(),lid=lidD(),pad=padD(),bumpt=bt,bumpb=bb_)
    others=U(hb,ht,CA,st,pcb,screws(),fbeads,*wm.values(),*[v for k,v in hu.items() if k not in('J401','J501')]);usb=U(hu['J401'],hu['J501'])
    for k,m in X.items(): print(f'  {k:6} bodies {len(m.decompose())} clash core {ov(m,others):.2f} usb {ov(m,usb):.2f} | cells {gap(m,CA):.2f} holders {min(gap(m,hb),gap(m,ht)):.2f} pcb {gap(m,pcb):.2f} wires {min(gap(m,v) for v in wm.values()):.2f} parts {min((round(gap(m,v),2),q) for q,v in hu.items() if q not in("J401","J501"))}')
    kk=list(X);print('  part-part',{(a,b):round(ov(X[a],X[b]),2) for i,a in enumerate(kk) for b in kk[i+1:] if ov(X[a],X[b])>.05})
    print('  slide-in',[round(ov(X['cup'],others.translate((0,0,float(d)))),3) for d in(1,2,3,5,8,12,20,30,40,50,55,58,60,62,64,66,68,70,75,80)])
    rho=dict(cup=1.01,lid=1.01,seal=1.2,pad=.3)
    def mass(k,m):
        if k[:4]=='bump':
            zs=Zrim+SEAL+LID if k=='bumpt' else FL0; sl=m^(box(-99,99,-99,99,zs,200) if k=='bumpt' else box(-99,99,-99,99,-99,zs));return((m.volume()-sl.volume())*1.2+sl.volume()*.36)/1000
        return m.volume()*rho[k]/1000
    hm=(hb.volume()+ht.volume())*1.01e-3;base=300+19.9+st.volume()*8.9e-3+1.6+g.volume()*3.1e-3+hm+.6;ms={k:round(mass(k,m),1) for k,m in X.items()}
    bb=np.array([m.bounding_box() for m in X.values()]);print('D',ms,'holders',round(hm,1),'core',round(base,1),'TOTAL',round(base+sum(ms.values())+4.3,1),'size x y z',np.round(bb[:,3:].max(0)-bb[:,:3].min(0),1),'cup only',np.round(np.array(X['cup'].bounding_box()[3:])-np.array(X['cup'].bounding_box()[:3]),1))
    per=lambda cs:sum(np.linalg.norm(np.asarray(p)-np.roll(p,-1,0),axis=1).sum() for p in cs.to_polygons())
    print('seal length',round(per(fin_cs)),'outside skin cm2 D',round((per(fsh)*(Zrim-FL0)+2*fsh.area())/100),'A',round((per(sh)*(Zrim-FL0)+2*sh.area())/100),'strip g',round(st.volume()*8.9e-3,1),'old',round(strips().volume()*8.9e-3,1))
    print('front parts near J117/118',sorted((np.round(v.reshape(-1,3).min(0),1).tolist(),np.round(v.reshape(-1,3).max(0),1).tolist(),k) for k,v in BP.items() if v.reshape(-1,3)[:,2].min()<15.6 and v.reshape(-1,3)[:,2].max()>10.5 and v.reshape(-1,3)[:,1].max()>11))
