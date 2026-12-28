"""PLUG=2 python3 snapchk.py : one soft plug that locates and snaps: clashes, way in, walls, squeeze of the beads"""
from flat2 import *; import mount as MT
V=lambda a,b:round((a^b).volume(),3)
if __name__=='__main__':
    assert SNAP; up=(0,0,ZL-ZT); H=MT.holder_petg(); L=lid2(); P=plugs(); C=U(*fcells); cup=MT.mcup(); hu=U(*[MF.hull_points(v.reshape(-1,3)) for v in BP.values()]); W=U(*[U(wire(w['pts'],w['r']),wire(w['bare'],w['rb'])) for w in FW.values()])
    print('bodies holder/lid/plugs',[len(x.decompose()) for x in(H,L,P)],'g holder %.2f (PETG 1.27)'%(H.volume()*1.27e-3),'plug mm3',round(P.volume()/2,1),'section',round(plugsec(1).area(),1))
    for n,b in dict(holder=H,cells=C,strips=fstrips(),board=MT.board(),parts=hu,wires=W).items(): print('plug vs',n,V(P,b),'gap %.2f'%P.min_gap(b,3),flush=True)
    for n,b in dict(cells=C,strips=fstrips(),board=MT.board(),parts=hu,wires=W,buttons=MT.buttons()).items(): print('holder vs',n,V(H,b),flush=True)
    print('plug/lid',V(P.translate(up),L),'%.3f'%P.translate(up).min_gap(L,3),'holder/lid',V(H.translate(up),L),'holder/cup',V(H.translate(up),cup),'lid/cup',V(L,cup))
    print('push in, squeezed mm3: holder',{d:V(P.translate((0,0,d)),H) for d in(1.,2.,3.5,5.5)},'lid',{d:V(L.translate((0,0,d)),P.translate(up)) for d in(.3,.8,1.4,2.,3.)})
    print('strips from above',{d:V(fstrips().translate((0,0,d)),H) for d in(.1,.4,.8,2.)},'cells from below',{d:V(C.translate((0,0,-d)),H) for d in(1.,5.,20.)})
    import flat2 as F
    for n in('cover2','guard','bump2'):
        f=getattr(F,n,None)
        if f is None: continue
        try: b=f(True) if n=='bump2' else f()
        except Exception as e: print(n,e); continue
        print(n,'vs lid',V(b[0] if isinstance(b,tuple) else b,L))
    for n,b,zz in(('holder',H,(73.5,75.8,77.,78.2)),('lid',L,(ZL+.5,80.5,81.5))):
        for z in zz:
            s=b.slice(z)^plugsec(1,2.4); t=.8; w=s-s.offset(-t/2,R_).offset(t/2+.02,R_); print(n,z,'under 0.8 mm:',[([round(float(x),1) for x in e.bounds()],round(e.area(),2)) for e in w.decompose() if e.area()>.1])
