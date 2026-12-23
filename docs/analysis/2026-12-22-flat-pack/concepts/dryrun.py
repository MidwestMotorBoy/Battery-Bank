"""Dry-run core: both cell holders, two pins and four light dummy cells at full size, to rehearse the wires, the soldering and the lid before any welding."""
import sys
from coupon import *
def dummy():      # same outside size as the cell in the model less 0.1 mm; + and - engraved 0.6 mm deep
    m=MF.cylinder(Zc1-Zc0,CR-.05,CR-.05,96); H=Zc1-Zc0; bar=lambda a,z0,z1:pz(rect(-4,4,-.8,.8).rotate(a),z0,z1)
    return m-U(bar(0,H-.6,H+1),bar(90,H-.6,H+1),bar(0,-1,.6))
if __name__=='__main__':
    out=sys.argv[1]; hb,ht=fholder(False),fholder(True); d=dummy(); pn=pins().decompose()[0]; b=pn.bounding_box()
    print('dummy in holders',round((U(*[d.translate((x,y,Zc0)) for x,y in FC])^U(hb,ht)).volume(),3))
    Ht=ht.rotate((180,0,0)).translate((-12,0,ZT)); bb=hb.bounding_box(); Hb=hb.translate((-12,0,-bb[2])); P0=U(*[pn.translate((-(b[0]+b[3])/2,-(b[1]+b[4])/2+8*i,-b[2])) for i in(-.5,.5)])
    objs=[('Top holder',[('Top holder',Ht,0)],(40,60)),('Bottom holder',[('Bottom holder',Hb,0)],(85,60))]+[(f'Dummy cell {i+1}',[('Dummy cell',d,0)],(125+26*(i%2),45+26*(i//2))) for i in range(4)]+[('Pins',[('Pins',P0,0)],(138,95))]
    mf3(f'{out}/dry_run_core.3mf',objs)
    for n,m in(('top_holder',Ht),('bottom_holder',Hb),('dummy_cell',d)): stl(f'{out}/dry_{n}.stl',m)
    import pickle; pickle.dump({n:[(tm(m),s) for _,m,s in ps] for n,ps,_ in objs if n!='Dummy cell 2'},open('/tmp/fp2/dry.pkl','wb'))
