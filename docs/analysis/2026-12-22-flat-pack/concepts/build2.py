import json,gzip,base64,re,numpy as np
from flat2 import *
import mount as MT, manifold3d as m3, ringdraw as RD
import flat2 as F, monolith_viewer as V
FL={}
for k,w in FW.items():
    full=w['pts']+w['bare'][1:]
    if k in('CELL1','CELL3'): keep=full[:3]; n=len(full)-3; FL[k]=keep+[(24.0,keep[-1][1],Zc1+3+i*2.2) for i in range(n)]
    else:
        i0=next(i for i,p in enumerate(full) if p[0]>=(17.3 if k[:3]=='TS2' else 18.9)); keep=full[:i0+1]; n=len(full)-len(keep); FL[k]=keep+[(keep[-1][0]+.4,keep[-1][1]+(2.5*(j+1)/n if k[:3]=='TS2' else 0),keep[-1][2]-(20 if k[:3]=='TS2' else 17)*(j+1)/n) for j in range(n)]
CD={'PACK−':'#2f7bff','1N':'#9cc7ff','CELL1':'#ffcf33','CELL2':'#ff9433','CELL3':'#b5dc35','4P':'#ff9ea6','PACK+':'#f03c30','TS2':'#b678ff','TS2 return':'#e6d2ff','TS3':'#7d78ff','TS3 return':'#c9c6ff'}
HD={'PACK−':'J108','1N':'J115','CELL2':'J110','4P':'J116','PACK+':'J112','CELL1':'J109','CELL3':'J111','TS2':'J117','TS2 return':'J118','TS3':'J119','TS3 return':'J120'}
rd=lambda L:[[round(float(c),2) for c in p] for p in L]
wd={k:dict(r=w['r'],rb=w['rb'],c=CD[k],j=HD[k],nb=len(w['bare'])-1,h=[round(XF,2),*w['hole']],f=rd(w['pts']+w['bare'][1:]),l=rd(FL[k])) for k,w in FW.items()}
for k,w in wd.items(): assert len(w['f'])==len(w['l']),k
Me=[]
def add(id,m,c): Me.append((id,M.tris(m) if hasattr(m,'to_mesh') else m,c))
for x,y in FC: add('cells',MF.cylinder(Zc1-Zc0-.06,CR-.03,CR-.03,96).translate((x,y,Zc0+.03)),'#3f6fb5')
add('strips',fstrips(),'#858b91');add('hold_t',MT.holder_nylon()-pins(cut=0.)-shoulders(22.6)-posts(),'#d9c48a');add('hold_b',MT.mholder(False)-posts_b(),'#d9c48a');add('beads',fbeads,'#111111')
add('gel',gel()-U(*fcells),'#e58fc0');add('bscrew',MT.buttons(),'#7a4fc0');add('dots',MT.dots(),'#7a4fc0');add('board',PCB,'#1f7a4d');by={}
for k,v in BP.items():
    if k in('J401','J501'):      # the maker's model still wears its own red ring: drop that body, and cut the groove it sat in (measured from his photos)
        u_,i_=np.unique(np.round(np.asarray(v,float).reshape(-1,3),5),axis=0,return_inverse=True); s=MF(m3.Mesh(vert_properties=u_.astype(np.float32),tri_verts=i_.reshape(-1,3).astype(np.uint32))); assert s.volume()>100
        n0=len(s.decompose()); q=[p for p in s.decompose() if not(6<p.volume()<8 and p.bounding_box()[2]>79)]; assert len(q)==n0-1
        body=U(*q)-pz(shellp(1.)-shellp(-.35),*(z-ZL+ZT for z in PGR[:2])); nz=box(0,60,-30,30,78.06,90); add('port',body-nz,'#b9bdc3'); add('port',body^nz,'#33363b'); PT=globals().setdefault('PT',[]); PT.append((body-nz,'#b9bdc3')); PT.append((body^nz,'#33363b')); continue      # the nose is black plastic
    by.setdefault('#%02x%02x%02x'%tuple(V.comp_color(k,str(B['_model_'+k]))),[]).append(v)
for c,v in by.items(): add('board',np.vstack(v),c)
# gel options
gb=U(*[pz(rect(-1,PR,y-5,y+5),12,69) for y in YC])^pz(cav,12,69)
gb=gb-U(*fcells); gm=U(*[box(PR-4,PR+4,y-2,y+2,31.,53.) for y in(-PI,0,PI)])-U(*fcells)
add('gel_mid',gm,'#f0a93a')
# extra pieces for the build steps, split so the two ends can move apart
ring=lambda z0,z1:U(*[pz(circ(x,y,10.)-circ(x,y,5.2),z0,z1) for x,y in FC])
add('ring_t',ring(Zc1+.01,Zc1+.21),'#4f9d6b');add('ring_b',ring(Zc0-.21,Zc0-.01),'#4f9d6b')
stp=fstrips();top_=box(-99,99,-99,99,40,99)
add('st_t',stp^top_,'#858b91');add('st_b',stp-top_,'#858b91')
wrap=lambda s,a0,a1,z0,z1:pz((circ(PR,s*.5*PI,CR+.35)-circ(PR,s*.5*PI,CR+.03))^CS([[(PR,s*.5*PI)]+[(PR+20*np.cos(np.radians(a)),s*.5*PI+20*np.sin(np.radians(a))) for a in(a0,(a0+a1)/2,a1)]]),z0,z1)
add('bpaper',U(*[wrap(s,*sorted((-s*12,-s*50)),41.,50.) for s in(-1,1)]),'#c9b48a')
PA,TPU,SOFT='#dcdcd6','#e07b39','#d8402a'
st_,bt=bump2(True);sb,bb=bump2(False)
add('cup',MT.mcup(),PA);add('rimlip',rimlip(),SOFT);add('lid',lid2(),'#a9bccb');add('lips',lips2_bent(),SOFT);add('pad',MT.mpad(),TPU)
add('bumpt',U(st_,bt,face(True),back(True)).translate((0,0,.05)),TPU);add('bumpb',U(sb,bb,face(False),back(False)).translate((0,0,-.05)),TPU);add('sides',strips_side(),TPU)
scr=lambda x,y,z,L=9:U(pz(circ(x,y,1.0),z-L,z),pz(circ(x,y,1.9),z,z+1.4)); SZ=lambda i:ZL+LIDT+SEATH if i<3 else ZC+GH
add('vent',vpatch(),'#f4f4f0');add('pins',pins(cut=0.),'#2f9e5b');add('shoulder',U(shoulders(22.6),posts(),posts_b()^MT.mholder(False)),'#2f9e5b');add('guard',guard(),'#4d7696');add('gpad',gpad(),TPU);add('screw',U(scr(*SBK,BST+.1+SFL+.8,5.),*[scr(x,y,SZ(i),11.2) for i,(x,y) in enumerate(FSCR)]),'#3c4146')
import coupon as K     # seal test piece, moved so it sits centred on the origin
kt=lambda m:m.translate((-15,0,-K.Z0))
add('k_cup',kt(K.t_cup()),PA);add('k_rim',kt(K.t_rim(True)),SOFT);add('k_carrier',kt(K.carrier()),'#d9c48a');add('k_lid',kt(K.t_lid()),'#a9bccb');add('k_lips',kt(K.t_lips(True)),SOFT);add('k_pins',kt(pins()),'#2f9e5b');add('k_feet',kt(K.feet_soft(0)),SOFT);add('k_guard',kt(guard()),'#4d7696');add('k_screw',kt(U(scr(*SBK,BST+.1+SFL+.8,5.),*[scr(x,y,SZ(i),11.2) for i,(x,y) in enumerate(K.TSCR)])),'#3c4146');add('k_bscrew',kt(screws()),'#8d9297')
for id,T,c in list(Me):      # the same board meshes, moved with the test box
    if id in('board','port'): Me.append(('k_'+id,np.asarray(T,float).reshape(-1,3)+[-15,0,-K.Z0],c))
# seal view: solids really cut through the middle of one port, with the cut faces in a darker shade
YS=6.495; hs=box(-99,99,-99,YS,60,99); dk=lambda c:'#%02x%02x%02x'%tuple(int(int(c[i:i+2],16)*.72) for i in(1,3,5))
def cutadd(id,m,c):
    T=np.asarray(M.tris(m^hs),float).reshape(-1,3,3); f=(abs(T[:,:,1]-YS)<2e-3).all(1); add(id,T[~f],c)
    if f.any(): add(id,T[f],dk(c))
for id,m,c in(('s_cup',MT.mcup(),PA),('s_rimlip',rimlip(),SOFT),('s_lid',lid2(),'#a9bccb'),('s_lips',lips2_bent(),SOFT),('s_guard',guard(),'#4d7696')): cutadd(id,m,c)
for m,c in PT: cutadd('s_port',m,c if c!='#33363b' else '#4a4e55')
blob=bytearray();meta=[]
for id,T,c in Me:
    P_=np.asarray(T,float).reshape(-1,3);lo=P_.min(0);sc=np.maximum(P_.max(0)-lo,1e-6);q=np.round((P_-lo)/sc*65535).astype(np.uint16);u,inv=np.unique(q,axis=0,return_inverse=True);inv=inv.reshape(-1,3)
    inv=inv[(inv[:,0]!=inv[:,1])&(inv[:,1]!=inv[:,2])&(inv[:,0]!=inv[:,2])].reshape(-1);it='u16' if len(u)<65536 else 'u32'
    while len(blob)%4: blob.append(0)
    p0=len(blob);blob+=u.tobytes()
    while len(blob)%4: blob.append(0)
    i0=len(blob);blob+=inv.astype(np.uint16 if it=='u16' else np.uint32).tobytes()
    meta.append(dict(id=id,c=c,p=p0,n=len(u),i=i0,m=len(inv),t=it,lo=[round(float(x),4) for x in lo],s=[round(float(x),4) for x in sc]))
b=base64.b64encode(gzip.compress(bytes(blob),9)).decode()
h=open('template2.html',encoding='utf-8').read().replace('/*__META__*/null',json.dumps(dict(m=meta,w=wd,ring=dict(free=np.round(RD.FREE[::2],3).tolist(),sq=np.round(RD.SQ[::2],3).tolist(),zc=round(80.35+RD.ZLOOSE,3),z0=80.35,px=PX,kz=float(K.Z0))),separators=(',',':'),ensure_ascii=False)).replace('__BLOB__',b)
import os
for n in('sec_today','sec_flat'):
    f=n+'.png'; h=h.replace('__'+n+'__','data:image/png;base64,'+base64.b64encode(open(f,'rb').read()).decode() if os.path.exists(f) else '')
open('index.html','w',encoding='utf-8').write(h);print(len(h)/1e6,'gel back g',round(gb.volume()*3.1e-3,1),'mid',round(gm.volume()*3.1e-3,1))
