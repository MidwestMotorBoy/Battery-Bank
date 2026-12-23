"""Seal test box for the Bambu H3C (PLA + soft TPU, 0.4 mm nozzles). flat2's box at full depth, 67 mm wide instead of 101:
same port openings and lips, same rim lip, same five screw posts at their real spacing. It holds a real P0 board on a printed carrier, no cells.
python3 coupon.py [outdir]  -> checks + 3MF / STL files"""
import sys, os, zipfile
from flat2 import *
FLOOR=2.0; H0=ZR-78.4+FLOOR; WALL=1.7; HALF=30.5
rnd=lambda c,r:c.offset(-r,R_).offset(r,R_)
ccav=rnd(cav^rrect(cav.bounds()[0],cav.bounds()[2],-HALF,HALF,8.),1.9); cout=ccav.offset(WALL,R_); cmouth=cout.offset(MOUTH-.3,R_); CRIM=WALL+MOUTH-.3
Z0=H0-FLOOR
def t_cup():
    m=U(pz(cout,Z0,ZR),pz(cmouth,ZR-4.5,ZR),*[pz(cout.offset((CRIM-WALL)*(i+1)/5,R_),ZR-4.5-.3*(4-i)-.3,ZR-4.5) for i in range(4)])-pz(ccav,H0,ZR+1)
    return U(m,bosses2(ZL)^pz(cout,Z0,ZL),bites())-liproot(ccav)-fpil(ZL-PIL,ZL+1,1.05)
def t_rim(bent): return rimlip(bent,cv=ccav)
def t_lid():
    return pz(cmouth,ZL,ZL+LIDT)-pz(opening2,ZL-1,ZL+9)-pz(opening_all.offset(LAP,R_),ZL-1,ZL+LIPT)-fpil(ZL-1,ZL+9,1.6)-U(*[pz(circ(x,y,2.6),ZL+LIDT-1.2,ZL+9) for x,y in FSCR])-U(*[pz(circ(x,y,2.3),ZL-1,ZL+LIPT) for x,y in FSCR])
def t_lips(bent):
    rg=U(*[pz(circ(x,y,2.3)-circ(x,y,1.55),ZL,ZL+LIPT) for x,y in FSCR]); return U(lips2_bent() if bent else lips2()[0],rg)
HOLES=[tuple(p) for p in S.CUP_PEGS]          # (y, z) of H101-H104
feet=csU(*[CS.batch_hull([circ(x,y,BOSS),circ(x+dx*3.4,y+dy*3.4,1.2)]) for x,y in FSCR for dx,dy in [(-1,0) if x<10 else (.75,np.sign(y)*.66)]])
def carrier():      # stands on the floor, follows the end walls, trapped under the lid; the board screws onto four posts at its real place
    inn=ccav.offset(-.4,R_); sec=(inn-ccav.offset(-2.4,R_))^csU(rect(-9,60,23,60),rect(-9,60,-60,-23)); PL=(15.5,18.5)
    plate=rect(*PL,-31,31)^inn; notch=feet.offset(.6,R_)
    b=pz(csU(sec,plate)-notch,H0+.05,62.); b=U(b,pz(rect(*PL,-21,21)-notch,H0+.05,ZL-.2))
    win=MF.batch_hull([box(PL[0]-1,PL[1]+1,-9,9,20,40),box(PL[0]-1,PL[1]+1,-1,1,40,48.5)]); b=b-win      # lighter; roofs at ~45 deg, no support
    for y,z in HOLES: b=U(b,MF.batch_hull([M.cylx(y,z,2.3,PL[1]-.1,XB),box(PL[0],PL[1],y-2.3,y+2.3,max(H0+.05,z-9.5),z+2.3)]))
    b=max(b.decompose(),key=lambda m:m.volume())
    return b-U(*[M.cylx(y,z,.85,PL[0]-1,XB+1) for y,z in HOLES])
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
    cup,rb,rp,lid,lb,lp,ca=t_cup(),t_rim(True),t_rim(False),t_lid(),t_lips(True),t_lips(False),carrier()
    pcb=box(XB,XF,-21.6,21.6,4.3,78.65)-box(XB-1,XF+1,16.6,30,0,9.1)-box(XB-1,XF+1,-30,-16.6,0,9.1); hu={k:MF.hull_points(v.reshape(-1,3)) for k,v in BP.items()}
    for n,m in dict(cup=cup,rim_lip=rp,lid=lid,port_lips=lp,carrier=ca).items():
        b=m.bounding_box(); print(f'{n:10s} bodies {len(m.decompose())} genus {m.genus()} size',[round(b[i+3]-b[i],1) for i in range(3)],'cm3 %.2f'%(m.volume()/1e3))
    print('holes (y,z)',HOLES); print('as printed: cup/lip',ov(cup,rp),'lid/lips',ov(lid,lp)); print('as assembled: cup/lid',ov(cup,lid),'cup/lip',ov(cup,rb),'lip/lid',ov(rb,lid))
    fl=lambda m,q:sorted((round(m.min_gap(h,3.),2),k) for k,h in hu.items() if k not in('J401','J501'))[:q]
    print('carrier: vs cup',ov(ca,cup),'gap %.2f'%ca.min_gap(cup,3.),'vs lid %.2f'%ca.min_gap(lid,3.),'vs board',ov(ca,pcb),'parts hit',{k:ov(ca,h) for k,h in hu.items() if ov(ca,h)>1e-3},'nearest parts',fl(ca,4))
    print('box: board gap %.2f'%cup.min_gap(pcb,3.),'nearest parts',fl(cup,3),'lid to board %.2f'%lid.min_gap(pcb,3.),'ports vs lid',{k:ov(lid,hu[k]) for k in('J401','J501')},'ports vs cup',{k:ov(cup,hu[k]) for k in('J401','J501')})
    hd=screws(); print('screw heads to cup %.2f'%hd.min_gap(cup,3.)); core=U(ca,pcb,hd,*hu.values()); print('slide-in clash',round(sum(ov(core.translate((0,0,dz)),cup) for dz in np.linspace(1,80,40)),3),'min gap on the way %.2f'%min(core.translate((0,0,dz)).min_gap(cup,2.) for dz in np.linspace(0,80,41)))
    flo=[round(float(z),1) for z in np.arange(H0+.3,ZL-.3,.2) if len(ca.slice(float(z)).decompose())!=1]; print('carrier slices in more than one piece (window z 20-48 only)',flo[:1],flo[-1:])
    B0=lambda m:m.translate((0,0,-Z0)); L0=lambda m:m.translate((0,0,-ZL)); C0=lambda m:m.translate((0,0,-(H0+.05)))
    stl(f'{out}/1_cup_rigid.stl',B0(cup));stl(f'{out}/1_cup_soft.stl',B0(rp));stl(f'{out}/2_lid_rigid.stl',L0(lid));stl(f'{out}/2_lid_soft.stl',L0(lp));stl(f'{out}/3_carrier.stl',C0(ca))
    mf3(f'{out}/seal_test_box.3mf',[('Test cup',[('Cup, rigid',B0(cup),0),('Rim lip, soft',B0(rp),1)],(40,60)),('Test lid',[('Lid, rigid',L0(lid),0),('Port lips, soft',L0(lp),1)],(90,60)),('Board carrier',[('Board carrier',C0(ca),0)],(140,60))])
