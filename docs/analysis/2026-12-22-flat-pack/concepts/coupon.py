"""Seal test box for the Bambu H3C (PLA + soft TPU, 0.4 mm nozzles). flat2's box at full depth, 67 mm wide instead of 101:
same port openings and lips, same rim lip, same five screw posts at their real spacing. It holds a real P0 board on a printed carrier, no cells.
python3 coupon.py [outdir]  -> checks + 3MF / STL files"""
import sys, os, zipfile
from flat2 import *
FLOOR=2.0; H0=ZR-78.4+FLOOR; WALL=1.7; HALF=30.5
rnd=lambda c,r:c.offset(-r,R_).offset(r,R_)
ccav=rnd(cav^rrect(cav.bounds()[0],cav.bounds()[2],-HALF,HALF,8.),1.9); cout=ccav.offset(WALL,R_)
Z0=H0-FLOOR
TSCR=FSCR
def t_cup():
    m=U(pz(cout,Z0,ZR),rim(ZR,cv=ccav,wb=WALL),ears(ZL,scr=TSCR,cv=ccav,wb=WALL)-pz(ccav.offset(LAND+.05,R_),ZR,ZL+1))-pz(ccav,H0,ZR+2)
    return m-liproot(ccav)-fpil(ZL-PIL,ZL+1,.85,TSCR)-notch()
def t_rim(bent): return rimlip(bent,cv=ccav)
def t_lid(seal=None): return lid2(cv=ccav,scr=TSCR,wires=False,seal=seal)
def t_lips(bent,seal=None): return lips2_bent(seal) if bent else lips2(seal)
GAUGE=(1.7,1.85,2.)
def gauge():        # three small plates with the ports' openings in three sizes (1, 2, 3 notches): slip one over the bare board's ports and drop the O-rings in: they should lie about 1 mm proud, level all round
    return [pz(rrect(PX-6,PX+6,-15.5,15.5,2.),ZL,ZC)-ohole(g)-U(*[box(PX-6.1,PX-5.2,14-3*k-.5,14-3*k+.5,ZL-1,ZC+1) for k in range(i+1)]) for i,g in enumerate(GAUGE)]
HOLES=[tuple(p) for p in S.CUP_PEGS]          # (y, z) of H101-H104
feet=CS()
FT=2.0                    # soft feet push the carrier up, so the board's top edge rests on the lid and the ports sit at the right height
FEET=[(PR,s*(HALF-1.4)) for s in(-1,1)]
def carrier():      # stands on the floor, follows the end walls, trapped under the lid; the board screws onto four posts at its real place
    inn=ccav.offset(-.4,R_); sec=(inn-ccav.offset(-2.4,R_))^csU(rect(-9,60,23,60),rect(-9,60,-60,-23)); PL=(15.5,18.5)
    plate=rect(*PL,-31,31)^inn; notch=feet.offset(.6,R_)
    b=pz(csU(sec,plate)-notch,H0+FT,62.); b=U(b,pz(rect(*PL,-21,21)-notch,H0+FT,ZT)); b=U(b,pz(sec,61.,ZT),*[MF.batch_hull([pz(csU(kr(q,KXL,KVA,1.35),kr(q,(KXP[0],KXP[1]-.6),KVP,1.35)),KZ0,ZT),pz(rect(PL[1]-1.,PL[1],*sorted((q*(PI-3.4),q*(PI+3.4)))),KZ0-9,ZT)])-pz(rect(XB-.2,60,-21.75,21.75),0,99) for q in(-1,1)])
    win=MF.batch_hull([box(PL[0]-1,PL[1]+1,-9,9,20,40),box(PL[0]-1,PL[1]+1,-1,1,40,48.5)]); b=b-win      # lighter; roofs at ~45 deg, no support
    for y,z in HOLES: b=U(b,MF.batch_hull([M.cylx(y,z,2.3,PL[1]-.1,XB),box(PL[0],PL[1],y-2.3,y+2.3,max(H0+FT,z-9.5),z+2.3)]))
    b=max(b.decompose(),key=lambda m:m.volume())
    b=U(b,shoulders(PL[0]),*[MF.batch_hull([pz(rect(PL[0],XF+.2,*sorted((t*(BHW+.15),t*23.2))),70.6,70.7),pz(rect(PL[0],PL[1],*sorted((t*(BHW-1.5),t*23.2))),61.5,61.6)])-box(PL[1]+.1,60,-BHW-.15,BHW+.15,50,72) for t in(-1,1)])      # shoulders for the board's edges, on 45 deg brackets
    return b-U(*[M.cylx(y,z,.85,PL[0]-1,XB+1) for y,z in HOLES])-pinbore()
def feet_soft(free=.4):     # four soft pads on a thin sheet; drawn free, 0.4 mm taller than the gap (about 20 N)
    inn=ccav.offset(-.6,R_); ring=(ccav.offset(-.6,R_)-ccav.offset(-2.6,R_)); y=lambda s,x:0
    pads=csU(*[rect(x-1,x+1,*sorted((s*20,s*60)))^(ccav.offset(-.6,R_)-ccav.offset(-2.2,R_)) for x in(8.,16.) for s in(-1,1)])
    return U(pz(ring,H0,H0+.4),pz(pads,H0,H0+FT+free))
def tm(m): 
    q=m.to_mesh(); return np.asarray(q.vert_properties)[:,:3],np.asarray(q.tri_verts)
def stl(path,m):
    v,t=tm(tidy(m)); a=np.zeros(len(t),np.dtype([('n','<f4',3),('v','<f4',(3,3)),('a','<u2')])); a['v']=v[t]; open(path,'wb').write(b'seal test piece'.ljust(80,b' ')+np.uint32(len(t)).tobytes()+a.tobytes())
def tidy(m,tiny=1e-3):    # drops specks: bodies under 0.001 mm3 left over from the boolean operations. A slicer may stumble over them
    d=m.decompose(); k=[b for b in d if abs(b.volume())>tiny]; return m if len(k)==len(d) else MF.compose(k)
BBL=int(os.environ.get('BBL','2'))      # 2: the 3MF also carries Bambu Studio's own part list, so soft parts load on filament 2 (tested in 02.08.02.61). 1 adds the application name, which crashes it. 0: plain
SUPP=('Top holder','Bottom holder','Port cover','Printed-lip port cover','Top bumper')      # these need supports, all from the plate; the setting is stored per object
def mf3(path,objs):    # objs: [(name,[(partname,manifold,colour)],(dx,dy))] ; every object is one assembly, so soft and rigid stay registered
    base=''.join(f'<base name="{n}" displaycolor="{c}"/>' for n,c in(('Rigid (PETG)','#DCDCD6FF'),('Soft (TPU)','#D8402AFF'))); res=[f'<basematerials id="1">{base}</basematerials>'];items=[];i=2;cfg=[];esc=lambda s:s.replace('&','&amp;').replace('"','&quot;')
    for name,parts,(dx,dy) in objs:
        ids=[];pc=[]
        for pn,m,soft,*opt in parts:      # opt: settings for this part alone, such as {'sparse_infill_density':'30%'}
            v,t=tm(tidy(m)); pc.append(f'<part id="{i}" subtype="normal_part"><metadata key="name" value="{esc(pn)}"/><metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/><metadata key="extruder" value="{int(soft)+1}"/>'+''.join(f'<metadata key="{k}" value="{w}"/>' for k,w in(opt[0] if opt else {}).items())+'</part>'); res.append(f'<object id="{i}" name="{pn}" type="model" pid="1" pindex="{int(soft)}"><mesh><vertices>'+''.join('<vertex x="%.5f" y="%.5f" z="%.5f"/>'%tuple(p) for p in v)+'</vertices><triangles>'+''.join('<triangle v1="%d" v2="%d" v3="%d"/>'%tuple(p) for p in t)+'</triangles></mesh></object>'); ids.append(i); i+=1
        res.append(f'<object id="{i}" name="{name}" type="model"><components>'+''.join(f'<component objectid="{j}"/>' for j in ids)+'</components></object>'); items.append(f'<item objectid="{i}" transform="1 0 0 0 1 0 0 0 1 {dx} {dy} 0"/>'); cfg.append(f'<object id="{i}"><metadata key="name" value="{esc(name)}"/><metadata key="extruder" value="{int(parts[0][2])+1}"/>'+(('<metadata key="enable_support" value="1"/><metadata key="support_on_build_plate_only" value="1"/>'+('<metadata key="support_type" value="normal(auto)"/><metadata key="bridge_no_support" value="1"/>' if 'bumper' in name else '')) if name in SUPP else '')+''.join(pc)+'</object>'); i+=1
    xml='<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021">'+('<metadata name="Application">BambuStudio-02.00.00.00</metadata><metadata name="BambuStudio:3mfVersion">1</metadata>' if BBL==1 else '')+'<resources>'+''.join(res)+'</resources><build>'+''.join(items)+'</build></model>'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr('_rels/.rels','<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr('3D/3dmodel.model',xml)
        if BBL: z.writestr('Metadata/model_settings.config','<?xml version="1.0" encoding="UTF-8"?>\n<config>'+''.join(cfg)+'</config>')
if __name__=='__main__':
    out=sys.argv[1] if len(sys.argv)>1 else '/tmp/fp2/coupon'; os.makedirs(out,exist_ok=True); ov=lambda a,b:round((a^b).volume(),3)
    cup,rb,rp,lid,lb,lp,ca,gd=t_cup(),t_rim(True),t_rim(False),t_lid(),t_lips(True),t_lips(False),carrier(),guard(ccav); ft=feet_soft()
    pcb=box(XB,XF,-21.6,21.6,4.3,78.65)-box(XB-1,XF+1,16.6,30,0,9.1)-box(XB-1,XF+1,-30,-16.6,0,9.1); hu={k:MF.hull_points(v.reshape(-1,3)) for k,v in BP.items()}
    for n,m in dict(cup=cup,rim_lip=rp,lid=lid,carrier=ca,port_guard=gd,feet=ft).items():
        b=m.bounding_box(); print(f'{n:10s} bodies {len(m.decompose())} genus {m.genus()} size',[round(b[i+3]-b[i],1) for i in range(3)],'cm3 %.2f'%(m.volume()/1e3))
    print('holes (y,z)',HOLES); print('as printed: cup/lip',ov(cup,rp)); print('as assembled: cup/lid',ov(cup,lid),'cup/lip',ov(cup,rb),'lip/lid',ov(rb,lid),'guard/lid',ov(gd,lid),'guard/cup',ov(gd,cup),'guard/bent lip',ov(gd,lb),'guard/ports',ov(gd,U(hu['J401'],hu['J501'])))
    print('screws',[tuple(round(v,2) for v in p) for p in TSCR],'hole to rim lips %.2f'%min(pz(circ(x,y,.85),ZL-PIL,ZL).min_gap(rp,9.) for x,y in TSCR),'hole to outside %.2f'%(ER-.85))
    fl=lambda m,q:sorted((round(m.min_gap(h,3.),2),k) for k,h in hu.items() if k not in('J401','J501'))[:q]
    print('carrier: vs cup',ov(ca,cup),'gap %.2f'%ca.min_gap(cup,3.),'vs lid %.2f'%ca.min_gap(lid,3.),'vs board',ov(ca,pcb),'parts hit',{k:ov(ca,h) for k,h in hu.items() if ov(ca,h)>1e-3},'nearest parts',fl(ca,4))
    print('box: board gap %.2f'%cup.min_gap(pcb,3.),'nearest parts',fl(cup,3),'lid to board %.2f'%lid.min_gap(pcb,3.),'ports vs lid',{k:ov(lid,hu[k]) for k in('J401','J501')},'ports vs cup',{k:ov(cup,hu[k]) for k in('J401','J501')})
    hd=screws(); print('screw heads to cup %.2f'%hd.min_gap(cup,3.)); core=U(ca,pcb,hd,*hu.values()); print('slide-in clash',round(sum(ov(core.translate((0,0,dz)),cup) for dz in np.linspace(1,80,40)),3),'min gap on the way %.2f'%min(core.translate((0,0,dz)).min_gap(cup,2.) for dz in np.linspace(0,80,41)))
    flo=[round(float(z),1) for z in np.arange(H0+.3,ZL-.3,.2) if len(ca.slice(float(z)).decompose())!=1]; print('carrier slices in more than one piece (window z 20-48 only)',flo[:1],flo[-1:])
    gp=gpad(ccav); T0=lambda m:m.translate((0,0,-gp.bounding_box()[5])).rotate((180,0,0))
    B0=lambda m:m.translate((0,0,-Z0)); L0=lambda m:m.translate((0,0,-ZL)); C0=lambda m:m.translate((0,0,-(H0+FT)))
    stl(f'{out}/1_cup_rigid.stl',B0(cup));stl(f'{out}/1_cup_soft.stl',B0(rp));stl(f'{out}/2_lid_rigid.stl',L0(lid));stl(f'{out}/3_carrier.stl',C0(ca));stl(f'{out}/5_feet_soft.stl',B0(ft).translate((0,0,-FLOOR)));stl(f'{out}/4_port_cover_rigid.stl',T0(gd));stl(f'{out}/4_port_cover_soft.stl',T0(gp))
    sl,sp=t_lid('silicone'),t_lips(False,'silicone'); print('silicone lid bodies',len(sl.decompose()),'lid/lips',ov(sl,sp)); stl(f'{out}/2b_silicone_lid_rigid.stl',L0(sl)); stl(f'{out}/2b_silicone_lid_soft.stl',L0(sp))
    pl,pp,pg=t_lid('lip'),t_lips(False,'lip'),guard(ccav,'lip'); pb=t_lips(True,'lip'); gp=gpad(ccav)
    print('lip lid bodies',len(pl.decompose()),'lid/lips',ov(pl,pp),'cover bodies',len(pg.decompose()),'cover/lid',ov(pg,pl),'cover/lip',ov(pg,pb),'cover/ports',ov(pg,U(hu['J401'],hu['J501']).translate((0,0,ZL-ZT))),'cover/cup',ov(pg,cup),'lip bodies',len(pp.decompose()))
    for f,m in(('2c_lip_lid_rigid',L0(pl)),('2c_lip_lid_soft',L0(pp)),('4c_lip_port_cover_rigid',T0(pg)),('4c_lip_port_cover_soft',T0(gp))): stl(f'{out}/{f}.stl',m)
    mf3(f'{out}/printed_lip_lid.3mf',[('Printed-lip lid',[('Printed-lip lid, rigid',L0(pl),0),('Printed-lip lid, soft',L0(pp),1)],(60,60)),('Printed-lip port cover',[('Printed-lip port cover, rigid',T0(pg),0),('Printed-lip port cover pad, soft',T0(gp),1)],(110,60))])
    gs=[L0(g).translate((14.*i-14-PX,0,0)) for i,g in enumerate(gauge())]; GA_=U(*gs); print('gauge bodies',len(GA_.decompose()),GA_.genus()); stl(f'{out}/0_port_gauge.stl',GA_); mf3(f'{out}/port_gauge.3mf',[('Port gauge',[('Port gauge',GA_,0)],(60,60))])
    pn=plugs(); up=(0,0,ZL-ZT); print('plugs in carrier',ov(pn,ca),'| raised core: plugs vs lid',ov(pn.translate(up),lid),'carrier vs lid',ov(ca.translate(up),lid),'board vs lid',ov(pcb.translate(up),lid),'carrier shoulder on board edge (crush ribs)',ov(ca,pcb))
    P0=plugs_flat(4); stl(f'{out}/6_snap_plugs_soft.stl',P0)      # two are spares
    mf3(f'{out}/seal_test_box.3mf',[('Test cup',[('Cup, rigid',B0(cup),0),('Rim lip, soft',B0(rp),1)],(40,60)),('O-ring lid',[('Lid, rigid',L0(lid),0)],(90,60)),('Board carrier',[('Board carrier',C0(ca),0)],(140,60)),('Port cover',[('Port cover, rigid',T0(gd),0),('Port cover pad, soft',T0(gp),1)],(190,60)),('Silicone lid',[('Silicone lid, rigid',L0(sl),0),('Silicone lid, soft',L0(sp),1)],(90,150)),('Snap plugs, soft',[('Snap plugs',P0,1)],(185,150)),('Soft feet',[('Soft feet',B0(ft).translate((0,0,-FLOOR)),1)],(140,150))])
    print('feet pad area',round(ft.slice(H0+1.).area(),1),'feet vs cup',ov(ft,cup),'touch carrier',ov(ft,ca))
