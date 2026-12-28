"""The one-piece nylon top holder: clashes, slide-in path along the cells, and gaps too narrow for a powder-bed print (they fuse). python3 nylonchk.py [petg]"""
import sys, mount as MT, manifold3d as m3
from flat2 import *
V=lambda a,b:round((a^b).volume(),3)
if __name__=='__main__':
    PET=len(sys.argv)>1 and sys.argv[1]=='petg'; H=MT.holder_petg() if PET else MT.holder_nylon(); T=MT.mholder(True); up=(0,0,ZL-ZT); hu={k:MF.hull_points(v.reshape(-1,3)) for k,v in BP.items()}; P=U(*hu.values()); W=U(*[U(wire(w['pts'],w['r']),wire(w['bare'],w['rb'])) for w in FW.values()]); B=MT.buttons()
    for n,b in dict(cells=U(*fcells),strips=fstrips(),board=MT.board(),parts=P,wires=W,buttons=B,gel=gel(),bottom=MT.mholder(False)).items(): print(n,V(H,b),'(printed trial',V(T,b),')',flush=True)
    for n,b in dict(lid=lid2(),cup=MT.mcup(),ports=P).items(): print(n,'pushed up',V(H.translate(up),b if n!='ports' else b.translate(up)),flush=True)
    print('bodies',len(H.decompose()),'%.2f g, printed trial %.2f g and two clips %.2f g'%(H.volume()*1.01e-3,T.volume()*1.01e-3,pins().volume()*1.01e-3))
    print('on to the cells from above',{d:V(H.translate((0,0,d)),U(*fcells)) for d in(1.,4.,10.)})
    S_=fstrips(); print('strips on from above',{d:(V(S_.translate((0,0,d)),H),V(S_.translate((0,0,d)),T)) for d in(.1,.4,.8,1.2,2.)},flush=True)
    c=MT.mcup(); print('into the cup from above',{d:V(H.translate((0,0,ZL-ZT+d)),c) for d in(.5,2.,5.,9.,20.,40.)},'(printed trial',{d:V(T.translate((0,0,ZL-ZT+d)),c) for d in(.5,2.,5.)},')',flush=True)
    J=m3.JoinType.Miter; o=[]
    for z in(58.,62.,66.,67.,68.,69.,70.,70.4,71.,72.,73.9,74.2,76.,77.2,77.5,78.,78.6,79.):
        s=H.slice(z).simplify(.01); c=s.offset(.22,J).offset(-.22,J)-s.offset(.01,J); t=s-s.offset(-.3,J).offset(.3,J)
        for k,q,a in(('gap',c,.08),('wall',t,.15)): o+=[(k,z,[round(float(x),1) for x in e.bounds()],round(e.area(),2)) for e in q.decompose() if e.area()>a and e.bounds()[1]>-1]
    print('narrow, y >= 0 (gaps under 0.44, walls under 0.6):'); [print(' ',*x) for x in o]
