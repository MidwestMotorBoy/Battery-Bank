import sys; sys.path.insert(0,'/tmp/fp2')
import json,numpy as np
from flat2 import *
import flat2 as F, coupon as K, manifold3d as m3, monolith_viewer as V, ringdraw as RD
blob=bytearray(); meta={}
def add(id,m,c):
    T=np.asarray(M.tris(m) if hasattr(m,'to_mesh') else m,np.float32).reshape(-1,3); meta.setdefault(id,[]).append(dict(o=len(blob),n=len(T),c=c)); blob.extend(T.tobytes())
PA,SOFT,TAN,LID,GD,SC='#dcdcd6','#d8402a','#d9c48a','#a9bccb','#4d7696','#3c4146'
scr=lambda x,y,z,L=9:U(pz(circ(x,y,1.0),z-L,z),pz(circ(x,y,1.9),z,z+1.4)); wsh=lambda x,y,z:pz(circ(x,y,3.0)-circ(x,y,1.1),z-.8,z)
add('cup',K.t_cup(),PA);add('rim',K.t_rim(True),SOFT);add('rim_free',K.t_rim(False),SOFT);add('carrier',K.carrier(),TAN);add('lid',K.t_lid(),LID);add('plugs',plugs(),SOFT);add('feet',K.feet_soft(0),SOFT);add('guard',guard(K.ccav),GD)
SZ=lambda i:ZL+LIDT+SEATH if i<3 else ZC+GH
add('scr_back',U(scr(*SBK,BST+.1+SFL+.8,5.),wsh(*SBK,BST+.1+SFL+.8)),SC)
for i,(x,y) in enumerate(K.TSCR): add('scr%d'%i,scr(x,y,SZ(i),8),SC)
add('bscrew',screws(),SC);add('board',PCB,'#1f7a4d');PT={}
for k,v in BP.items():
    if k in('J401','J501'):
        u_,i_=np.unique(np.round(np.asarray(v,float).reshape(-1,3),5),axis=0,return_inverse=True); s=MF(m3.Mesh(vert_properties=u_.astype(np.float32),tri_verts=i_.reshape(-1,3).astype(np.uint32)))
        red=[p for p in s.decompose() if 6<p.volume()<8 and p.bounding_box()[2]>79]; q=[p for p in s.decompose() if not(6<p.volume()<8 and p.bounding_box()[2]>79)]
        body=U(*q)-pz(shellp(1.)-shellp(-.35),*(z-ZL+ZT for z in PGR[:2])); nz=box(0,60,-30,30,78.06,90); add(k,body-nz,'#b9bdc3'); add(k,body^nz,'#3b3e44'); add('red_'+k,red[0],'#c8261c'); PT[k]=(body,red[0]); add('nose_'+k,body^box(0,60,-30,30,80.14,90),'#4b9be8'); print(k,body.bounding_box(),red[0].bounding_box()); continue
    add('board',v,'#%02x%02x%02x'%tuple(V.comp_color(k,str(B['_model_'+k]))))
for i,g in enumerate(K.gauge()): add('g%d'%i,g,LID)
add('sl',K.t_lid('silicone'),LID);add('sl_soft',U(lips2('silicone')),SOFT);add('bead',bead(),'#f3f3ee')
add('ll',K.t_lid('lip'),LID);add('ll_soft',lips2('lip'),SOFT);add('ll_bent',lips2_bent('lip'),SOFT);add('lguard',guard(K.ccav,'lip'),GD)
# screw-hole markers
add('holes_cup',U(*[pz(circ(x,y,.85),ZL-PIL,ZL-1) for x,y in K.TSCR]),SOFT)
# plate from the 3mf itself
import zipfile,re
import xml.etree.ElementTree as ET
for f in('seal_test_box','printed_lip_lid'):
    r=ET.fromstring(zipfile.ZipFile(f'/mnt/project-files/enclosure-rework-2026-12-22/seal-test-box/{f}.3mf').read('3D/3dmodel.model')); ns={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}; ob={o.get('id'):o for o in r.findall('.//m:object',ns)}
    for it in r.findall('.//m:item',ns):
        d=[float(a) for a in it.get('transform').split()][9:]; o=ob[it.get('objectid')]
        for c in o.findall('.//m:component',ns):
            p=ob[c.get('objectid')]; v=np.array([[float(q.get(a)) for a in'xyz'] for q in p.findall('.//m:vertex',ns)]); t=np.array([[int(q.get(a)) for a in('v1','v2','v3')] for q in p.findall('.//m:triangle',ns)]); w=v+d; add(f+'|'+o.get('name'),w[t],['#c9ccca','#e8792f'][int(p.get('pindex'))]); print(f,o.get('name'),w.min(0).round(1),w.max(0).round(1))
G=dict(PX=PX,ZL=ZL,ZC=ZC,ZT=ZT,ZR=ZR,H0=K.H0,Z0=K.Z0,XB=XB,XF=XF,XR=XR,TSCR=[list(map(float,p)) for p in K.TSCR],SBK=SBK,pegs=S.CUP_PEGS.tolist() if hasattr(S.CUP_PEGS,'tolist') else [list(p) for p in S.CUP_PEGS],ring=dict(free=RD.FREE.tolist(),sq=RD.SQ.tolist(),zl=float(RD.ZLOOSE)))
print({k:v for k,v in G.items() if k!='ring'},RD.FREE.min(0),RD.FREE.max(0),RD.SQ.min(0),RD.SQ.max(0),RD.ZLOOSE)
open('/tmp/gd/m.bin','wb').write(blob); json.dump(dict(m=meta,g=G),open('/tmp/gd/m.json','w'))
# sections: polygons
def sy(m,y): return [np.round(np.asarray(p)*[1,-1] if 0 else np.asarray(p),3).tolist() for p in m.rotate((90,0,0)).slice(-y).to_polygons()]   # y->z' ; gives (x,-z)?
def sx(m,x): return [np.round(np.asarray(p),3).tolist() for p in m.rotate((0,-90,0)).slice(-x if 0 else x).to_polygons()]
t=box(1,2,3,5,7,11); print('test',sy(t,4),t.rotate((0,-90,0)).bounding_box(),t.rotate((90,0,0)).bounding_box())
