"""Quick fit tests: about an hour each, and they answer the seal questions before the 6 hour test box.
A  three slices of the real lid round the ports, with 0.40, 0.55 and 0.70 mm lip overlap (1, 2 or 3 notches in the edge), with the soft pin sockets
B  the top of the test carrier: shoulders, pins, two board screws, so the slices meet the real board where the real lid would
C  a mini box, 24 x 24 mm inside, with the real double rim lip, screw ears and a flat lid, to dunk with a tissue in it"""
import sys
from coupon import *
W0,W1,HY=16.2,33.,26.4
def gauge(i,size):
    k=pz(rrect(W0,W1,-HY,HY,2.),ZL,ZL+LIDT)-U(*[box(W0-1,W0+1.,-8+2.6*j,-8+2.6*j+1.3,ZL-1,ZL+9) for j in range(i)]); scr=pz(circ(29.04,34,9.),0,1)
    return (lid2(cv=cav,wires=False)^k), (lips2(size)^k)
def top_gauge():      # top of the carrier, cut flat at z 61.5 so it stands on its own
    c=carrier()^box(-50,60,-25.4,25.4,61.5,ZT); return max(c.decompose(),key=lambda m:m.volume())
MC=rrect(-12.,12.,-12.,12.,6.); MW=1.7; MD=12.; MS=[(sx*12.9,sy*12.9) for sx in(-1,1) for sy in(-1,1)]
MO=MC.offset(LAND,R_); MS=[(sx*(12+LAND-1.35),sy*(12+LAND-1.35)) for sx in(-1,1) for sy in(-1,1)]      # screws at the corners, outside the lips
mear=lambda z0,z1:pz(csU(*[hull(circ(x,y,ER+.2),circ(x*.86,y*.86,ER+.2)) for x,y in MS]),z0,z1)
def mbox():
    z=ZR-MD; ear=U(mear(ZL-EH,ZL),*[MF.batch_hull([pz(hull(circ(x,y,ER+.2),circ(x*.86,y*.86,ER+.2)),ZL-EH,ZL-EH+.1),pz(circ(x*.72,y*.72,1.),ZL-EH-5,ZL-EH-4.9)]) for x,y in MS])
    m=U(pz(MC.offset(MW,R_),z-1.6,ZR),rim(ZR,cv=MC,wb=MW),ear-pz(MC.offset(LAND+.05,R_),ZR,ZL+1))-pz(MC,z,ZR+2)
    return m-liproot(MC)-U(*[pz(circ(x,y,.85),ZL-PIL,ZL+1) for x,y in MS])
def mlid(): return U(pz(csU(MO,*[circ(x,y,ER+.2) for x,y in MS]),ZL,ZL+LIDT),pz(MO-MC.offset(LAND-3.2,R_),ZL+LIDT,ZL+LIDT+2.))-U(*[U(pz(circ(x,y,1.25),0,99),pz(circ(x,y,2.4),ZL+LIDT,99)) for x,y in MS])
if __name__=='__main__':
    out=sys.argv[1]; ov=lambda a,b:round((a^b).volume(),3); up=(0,0,ZL-ZT)
    G=[(f'Port slice {n}, {q:+.2f}',)+gauge(i+1,q) for i,(n,q) in enumerate((('0.40',-.15),('0.55',0.),('0.70',.15)))]
    tg=top_gauge(); mb,ml,mr,mrb=mbox(),mlid(),rimlip(False,cv=MC),rimlip(True,cv=MC)
    hu=[MF.hull_points(BP[k].reshape(-1,3)) for k in('J401','J501')]; pcb=box(XB,XF,-21.6,21.6,4.3,78.65)
    for n,a,b in G: print(n,'bodies',len(a.decompose()),len(b.decompose()),'rigid/soft',ov(a,b),'rigid vs ports',[ov(a,h.translate(up)) for h in hu],'cm3 %.2f'%(a.volume()/1e3))
    print('carrier top bodies',len(tg.decompose()),'cm3 %.2f'%(tg.volume()/1e3),'vs board',ov(tg,pcb),'screw holes left',[z for y,z in HOLES if z>61.5])
    print('mini box bodies',len(mb.decompose()),len(ml.decompose()),len(mr.decompose()),'box/lip printed',ov(mb,mr),'closed: box/lid',ov(mb,ml),'lip/lid',ov(mrb,ml),'hole to lip %.2f'%min(pz(circ(x,y,.85),ZL-PIL,ZL).min_gap(mr,9.) for x,y in MS),'hole wall %.2f'%(ER+.2-.85),'cm3 %.1f %.1f'%(mb.volume()/1e3,ml.volume()/1e3),'size',[round(v,1) for v in mb.bounding_box()])
    L0=lambda m:m.translate((-(W0+W1)/2,0,-ZL)); z=ZR-MD-1.6; T0=lambda m:m.translate((-15,0,-61.5)); pn=(pins().decompose() or [box(-1,1,-1,1,0,2)])[0]; b=pn.bounding_box()      # no hard pins any more (SNAP): a stand-in, so the mini box still gets written
    P0=U(*[pn.translate((-(b[0]+b[3])/2,-(b[1]+b[4])/2+8*i,-b[2])) for i in(-.5,.5)])
    objs=[(n,[(n+', rigid',L0(a),0),(n+', soft',L0(c),1)],(30+24*i,40)) for i,(n,a,c) in enumerate(G)]+[('Carrier top',[('Carrier top',T0(tg),0)],(115,40)),('Mini box',[('Mini box, rigid',mb.translate((0,0,-z)),0),('Mini box lips, soft',mr.translate((0,0,-z)),1)],(35,95)),('Mini lid',[('Mini lid',ml.translate((0,0,-ZL)),0)],(80,95)),('Pins',[('Pins',P0,0)],(112,95))]
    pick=lambda *k:[o for o in objs if o[0].startswith(k)]; mf3(f'{out}/1_port_fit_test.3mf',pick('Port','Carrier','Pins')); mf3(f'{out}/2_mini_dunk_box.3mf',[(n,p,(x,y-55)) for n,p,(x,y) in pick('Mini')])
    for n,ps,_ in objs:
        for pn_,m,s in ps: stl(f'{out}/fit_{pn_.lower().replace(", ","_").replace(" ","_").replace("+","p")}.stl',m)
    import pickle; pickle.dump({n:[(tm(m),s) for _,m,s in ps] for n,ps,_ in objs},open('/tmp/fp2/fit.pkl','wb'))
