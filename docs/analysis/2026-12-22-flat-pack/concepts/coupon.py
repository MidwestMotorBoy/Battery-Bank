"""Seal test piece for the Bambu H3C (PLA + soft TPU, 0.4 mm nozzles). It is the top 24 mm of flat2's box, shortened to 63 mm:
same port openings and lips, same rim lip, same five screw posts at their real spacing. Instead of a board it holds printed stand-in ports.
python3 coupon.py [outdir]  -> checks + 3MF / STL files"""
import sys, os, zipfile
from flat2 import *
H0=ZR-20.0; FLOOR=2.0; WALL=1.7; HALF=30.5
rnd=lambda c,r:c.offset(-r,R_).offset(r,R_)
ccav=rnd(cav^rrect(cav.bounds()[0],cav.bounds()[2],-HALF,HALF,8.),1.9); cout=ccav.offset(WALL,R_); cmouth=cout.offset(MOUTH-.3,R_); CRIM=WALL+MOUTH-.3
Z0=H0-FLOOR; PEGS=[(12.5,-11.),(12.5,11.),(19.,0.)]; PEGR=2.0
port1=lambda y,w,h,r:rrect(PX-h/2,PX+h/2,y-w/2,y+w/2,r)
def t_cup():
    m=U(pz(cout,Z0,ZR),pz(cmouth,ZR-4.5,ZR),*[pz(cout.offset((CRIM-WALL)*(i+1)/5,R_),ZR-4.5-.3*(4-i)-.3,ZR-4.5) for i in range(4)])-pz(ccav,H0,ZR+1)
    return U(m,bosses2(ZL)^pz(cout,Z0,ZL),bites(),*[pz(circ(x,y,PEGR),H0-.5,H0+3.) for x,y in PEGS])-liproot(ccav)-fpil(ZL-PIL,ZL+1,1.05)
def t_rim(bent): return rimlip(bent,cv=ccav)
def t_lid():
    return pz(cmouth,ZL,ZL+LIDT)-pz(opening2,ZL-1,ZL+9)-pz(opening_all.offset(LAP,R_),ZL-1,ZL+LIPT)-fpil(ZL-1,ZL+9,1.6)-U(*[pz(circ(x,y,2.6),ZL+LIDT-1.2,ZL+9) for x,y in FSCR])-U(*[pz(circ(x,y,2.3),ZL-1,ZL+LIPT) for x,y in FSCR])
def t_lips(bent):
    rg=U(*[pz(circ(x,y,2.3)-circ(x,y,1.55),ZL,ZL+LIPT) for x,y in FSCR]); return U(lips2_bent() if bent else lips2()[0],rg)
SIZES=dict(small=-.3,normal=0.,large=.3)
def t_ports(d,k=1):    # two solid stand-in connectors on a base: body, ring band, front lip. d = change in ring width and height
    F_=S.SB_H; b=pz(rrect(8.5,29.3,-15,15,2.5),H0+.05,H0+3.05)-U(*[pz(circ(x,y,PEGR+.15),H0-1,H0+9) for x,y in PEGS]); o=[b]
    W,Hh,R0,_=S.USB_HOUSING; RW,RH,RR=S.USB_RING_W+d,S.USB_RING_H+d,S.USB_RING_R
    for y in(-6.5,6.5):
        body=port1(y,W,Hh,.51); ring=port1(y,RW,RH,RR); lip=port1(y,9.655,min(3.869,RH-.3),1.6)
        o+=[pz(body,H0+3,F_-2.5),MF.batch_hull([pz(body,F_-2.5,F_-2.45),pz(port1(y,RW-.2,RH-.2,RR),F_-1.9,F_-1.85)]),pz(ring,F_-1.9,F_-.5),pz(lip,F_-.5,F_)]
    for i in range(k): o.append(pz(circ(9.9,-3+3*i,.8),H0+3,H0+3.6))   # 1 / 2 / 3 dots = small / normal / large
    return U(*o)
def tm(m): 
    q=m.to_mesh(); return np.asarray(q.vert_properties)[:,:3],np.asarray(q.tri_verts)
def stl(path,m):
    v,t=tm(m); a=np.zeros(len(t),np.dtype([('n','<f4',3),('v','<f4',(3,3)),('a','<u2')])); a['v']=v[t]; open(path,'wb').write(b'seal test piece'.ljust(80,b' ')+np.uint32(len(t)).tobytes()+a.tobytes())
def mf3(path,objs):    # objs: [(name,[(partname,manifold,colour)],(dx,dy))] ; every object is one assembly, so soft and rigid stay registered
    base=''.join(f'<base name="{n}" displaycolor="{c}"/>' for n,c in(('Rigid (PLA)','#DCDCD6FF'),('Soft (TPU)','#D8402AFF'))); res=[f'<basematerials id="1">{base}</basematerials>'];items=[];i=2
    for name,parts,(dx,dy) in objs:
        ids=[]
        for pn,m,soft in parts:
            v,t=tm(m); res.append(f'<object id="{i}" name="{pn}" type="model" pid="1" pindex="{int(soft)}"><mesh><vertices>'+''.join('<vertex x="%.5f" y="%.5f" z="%.5f"/>'%tuple(p) for p in v)+'</vertices><triangles>'+''.join('<triangle v1="%d" v2="%d" v3="%d"/>'%tuple(p) for p in t)+'</triangles></mesh></object>'); ids.append(i); i+=1
        res.append(f'<object id="{i}" name="{name}" type="model"><components>'+''.join(f'<component objectid="{j}"/>' for j in ids)+'</components></object>'); items.append(f'<item objectid="{i}" transform="1 0 0 0 1 0 0 0 1 {dx} {dy} 0"/>'); i+=1
    xml='<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources>'+''.join(res)+'</resources><build>'+''.join(items)+'</build></model>'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr('_rels/.rels','<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr('3D/3dmodel.model',xml)
if __name__=='__main__':
    out=sys.argv[1] if len(sys.argv)>1 else '/tmp/fp2/coupon'; os.makedirs(out,exist_ok=True); ov=lambda a,b:round((a^b).volume(),3)
    cup,rb,rp,lid,lb,lp=t_cup(),t_rim(True),t_rim(False),t_lid(),t_lips(True),t_lips(False); P_={k:t_ports(d,i+1) for i,(k,d) in enumerate(SIZES.items())}
    for n,m in dict(cup=cup,rim_lip=rp,lid=lid,port_lips=lp,**P_).items():
        b=m.bounding_box(); print(f'{n:10s} bodies {len(m.decompose())} genus {m.genus()} size',[round(b[i+3]-b[i],1) for i in range(3)],'cm3 %.2f'%(m.volume()/1e3))
    print('as printed: cup/lip',ov(cup,rp),'lid/lips',ov(lid,lp)); print('as assembled: cup/lid',ov(cup,lid),'cup/lip',ov(cup,rb),'lip/lid',ov(rb,lid),'cup/lips',ov(cup,lb))
    for k,m in P_.items(): print(k,'vs cup',ov(m,cup),'vs lid',ov(m,lid),'vs flat lip (squeeze)',ov(m,lp),'gap to lid %.2f'%m.min_gap(lid,3.),'to cup %.2f'%m.min_gap(cup,3.))
    # overlap of the ring over the hole, per side, for the three stand-ins (lip works from 0.1 to 1.1)
    for k,d in SIZES.items(): print(k,'ring %.2f x %.2f mm'%(S.USB_RING_W+d,S.USB_RING_H+d),'overlap per side %.2f mm'%(PORT_I+d/2))
    B0=lambda m:m.translate((0,0,-Z0)); L0=lambda m:m.translate((0,0,-ZL)); Q0=lambda m:m.translate((0,0,-(H0+.05)))
    stl(f'{out}/1_cup_rigid.stl',B0(cup));stl(f'{out}/1_cup_soft.stl',B0(rp));stl(f'{out}/2_lid_rigid.stl',L0(lid));stl(f'{out}/2_lid_soft.stl',L0(lp))
    for k,m in P_.items(): stl(f'{out}/3_ports_{k}.stl',Q0(m))
    mf3(f'{out}/seal_test_cup_and_lid.3mf',[('Test cup',[('Cup, rigid',B0(cup),0),('Rim lip, soft',B0(rp),1)],(40,60)),('Test lid',[('Lid, rigid',L0(lid),0),('Port lips, soft',L0(lp),1)],(90,60))])
    mf3(f'{out}/seal_test_ports.3mf',[(f'Ports {k}',[(f'Ports {k}',Q0(m),0)],(20+28*i,40)) for i,(k,m) in enumerate(P_.items())])
