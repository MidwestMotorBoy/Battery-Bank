"""The strengthened bottom holder against everything round it, next to the old one: python3 botchk.py"""
import manifold3d as m3
from flat2 import *
import mount as MT
V=lambda a,b:round((a^b).volume(),3)
if __name__=='__main__':
    O,H=MT.mholder(False),MT.holder_bottom(); hu=U(*[MF.hull_points(v.reshape(-1,3)) for v in BP.values()]); W=U(*[U(wire(w['pts'],w['r']),wire(w['bare'],w['rb'])) for w in FW.values()]); dn=(0,0,ZL-ZT); cup=MT.mcup()
    print('bodies',[len(x.decompose()) for x in(O,H)],'mm3',round(O.volume()),round(H.volume()),'added',round((H-O).volume(),1),'removed',round((O-H).volume(),1))
    for n,b in dict(cells=U(*fcells),strips=fstrips(),board=MT.board(),parts=hu,wires=W,buttons=MT.buttons(),top=MT.holder_petg()).items(): print(n,V(O,b),V(H,b),'gap %.2f -> %.2f'%(O.min_gap(b,3),H.min_gap(b,3)),flush=True)
    for n,b in dict(cup=cup,pad=MT.mpad()).items(): print(n,V(O.translate(dn),b),V(H.translate(dn),b),flush=True)
    print('cells in from above',{d:V(H,U(*fcells).translate((0,0,d))) for d in(.2,1.,5.)},'strips from below',{d:(V(O,fstrips().translate((0,0,-d))),V(H,fstrips().translate((0,0,-d)))) for d in(.3,1.,2.)},'board from the front',{d:(V(O,U(MT.board(),hu).translate((d,0,0))),V(H,U(MT.board(),hu).translate((d,0,0)))) for d in(.5,2.,5.)})
    print('into the cup from above',{d:(V(O.translate((0,0,ZL-ZT+d)),cup),V(H.translate((0,0,ZL-ZT+d)),cup)) for d in(1.,5.,20.)})
    J=m3.JoinType.Miter
    for z in(3.8,4.5,5.0,5.3,6.2,6.4):
        s=H.slice(z).simplify(.01); so=O.slice(z); c=s.offset(.2,J).offset(-.2,J)-s.offset(.01,J); t=(s-s.offset(-.3,J).offset(.3,J))
        for k,q in(('gap',c),('wall',t)):
            for e in q.decompose():
                if e.area()>.15 and (e-so.offset(.02,J)).area()>.1: print(' new',k,z,[round(float(x),1) for x in e.bounds()],round(e.area(),2))
