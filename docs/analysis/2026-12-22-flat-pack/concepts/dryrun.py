"""Dry-run core: both cell holders, two pins and four light dummy cells at full size, to rehearse the wires, the soldering and the lid before any welding."""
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
    objs=[('Top holder',[('Top holder',Ht,0)],(40,60)),('Bottom holder',[('Bottom holder',Hb,0)],(85,60))]+[(f'Dummy cell {i+1}',[('Dummy cell',d,0)],(125+26*(i%2),45+26*(i//2))) for i in range(4)]+[('Pins',[('Pins',P0,0)],(138,95))]
    mf3(f'{out}/dry_run_core.3mf',objs)
    for n,m in(('top_holder',Ht),('bottom_holder',Hb),('dummy_cell',d)): stl(f'{out}/dry_{n}.stl',m)
    # board mount: pegs standing on their foot, caps on their flat end, dots, and shims 1.0 to 1.6 mm (1 to 7 notches in the hook = 1.0 to 1.6)
    y,z=S.CUP_PEGS[3]; flat=lambda m:m.translate((0,0,-m.bounding_box()[2])); ctr=lambda m:m.translate(tuple(-(m.bounding_box()[i]+m.bounding_box()[i+3])/2 for i in(0,1))+(-m.bounding_box()[2],))
    pg=ctr(MT.peg(y,z).rotate((0,-90,0))); cp=ctr(MT.cap(y,z).rotate((0,-90,0))); dt=ctr(MT.dots().decompose()[0].rotate((0,90,0)))
    def sh(i):
        m=MT.shim(1,1.+.1*i); b=m.bounding_box(); return ctr((m-U(*[box(24.2+.29*k,24.35+.29*k,21.1,22,0,20) for k in range(i+1)])).rotate((0,0,0)).rotate((180,0,0)))
    row=lambda ms,dx,dy:U(*[m.translate((dx*(i%6),dy*(i//6),0)) for i,m in enumerate(ms)])
    rig=U(row([pg]*6,9,0),row([sh(i//2) for i in range(14)],9,7).translate((0,9,0))); sf=row([cp]*6,9,0); dd=row([dt]*2,9,0)
    print('mount parts',len(rig.decompose()),len(sf.decompose()),len(dd.decompose()),'heights',[round(m.bounding_box()[5],2) for m in(rig,sf,dd)],'on the plate',[round(m.slice(.05).area(),1) for m in(pg,cp,dt,sh(0))])
    mf3(f'{out}/board_mount_parts.3mf',[('Pegs and shims',[('Pegs and shims',rig,0)],(60,60)),('Soft caps',[('Soft caps',sf,1)],(60,100)),('Soft dots',[('Soft dots',dd,1)],(60,115))])
    stl(f'{out}/mount_pegs_shims.stl',rig); stl(f'{out}/mount_caps_soft.stl',sf); stl(f'{out}/mount_dots_soft.stl',dd)
    import pickle; pickle.dump({n:[(tm(m),s) for _,m,s in ps] for n,ps,_ in objs if n!='Dummy cell 2'},open('/tmp/fp2/dry.pkl','wb'))
