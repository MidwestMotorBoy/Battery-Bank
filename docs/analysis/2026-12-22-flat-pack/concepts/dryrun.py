"""Dry-run core: both cell holders, two pins, six soft buttons (two spare) and four light dummy cells at full size, to rehearse the wires, the soldering and the lid before any welding."""
import sys
from coupon import *
import mount as MT
def dummy():      # same outside size as the cell in the model less 0.1 mm; + and - engraved 0.6 mm deep
    m=MF.cylinder(Zc1-Zc0,CR-.05,CR-.05,96); H=Zc1-Zc0; bar=lambda a,z0,z1:pz(rect(-4,4,-.8,.8).rotate(a),z0,z1)
    return m-U(bar(0,H-.6,H+1),bar(90,H-.6,H+1),bar(0,-1,.6))
if __name__=='__main__':
    out=sys.argv[1]; hb,ht=MT.mholder(False),MT.mholder(True); d=dummy(); pn=pins().decompose()[0]; b=pn.bounding_box()
    print('dummy in holders',round((U(*[d.translate((x,y,Zc0)) for x,y in FC])^U(hb,ht)).volume(),3))
    Ht=ht.rotate((180,0,0)).translate((-12,0,ZT)); bb=hb.bounding_box(); Hb=hb.translate((-12,0,-bb[2])); P0=U(*[pn.translate((-(b[0]+b[3])/2,-(b[1]+b[4])/2+8*i,-b[2])) for i in(-.5,.5)])
    y,z=S.CUP_PEGS[3]; q=MT.button(y,z).rotate((0,-90,0)) if MT.button(y,z).rotate((0,-90,0)).slice(MT.button(y,z).rotate((0,-90,0)).bounding_box()[2]+.05).area()>5 else MT.button(y,z).rotate((0,90,0)); c=q.bounding_box(); bt=U(*[q.translate((-(c[0]+c[3])/2+9*i,-(c[1]+c[4])/2,-c[2])) for i in range(6)])      # head down
    print('buttons: height',round(bt.bounding_box()[5],2),'first layer',round(bt.slice(.05).area()/6,1))
    objs=[('Top holder',[('Top holder',Ht,0)],(40,60)),('Bottom holder',[('Bottom holder',Hb,0)],(85,60))]+[(f'Dummy cell {i+1}',[('Dummy cell',d,0)],(125+26*(i%2),45+26*(i//2))) for i in range(4)]+[('Pins',[('Pins',P0,0)],(138,95)),('Buttons, soft',[('Buttons',bt,1)],(60,100))]
    mf3(f'{out}/dry_run_core.3mf',objs)
    for n,m in(('top_holder',Ht),('bottom_holder',Hb),('dummy_cell',d),('buttons_soft',bt)): stl(f'{out}/dry_{n}.stl',m)
    import pickle; pickle.dump({n:[(tm(m),s) for _,m,s in ps] for n,ps,_ in objs if n!='Dummy cell 2'},open('/tmp/fp2/dry.pkl','wb'))
