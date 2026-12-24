import json,gzip,base64,re,numpy as np
from flat2 import *
import mount as MT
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
add('strips',fstrips(),'#858b91');add('hold_t',MT.mholder(True)-shoulders(22.6)-posts(),'#d9c48a');add('hold_b',MT.mholder(False)-posts_b(),'#d9c48a');add('beads',fbeads,'#111111')
add('gel',gel()-U(*fcells),'#e58fc0');add('bscrew',MT.caps(),'#7a4fc0');add('pegs',MT.pegs(),'#d8662a');add('shims',MT.shims(),'#2f6fd0');add('dots',MT.dots(),'#7a4fc0');add('sheet',U(*[box(PR-6.35,PR+6.35,y-.076,y+.076,13.35+i*19.02,13.35+i*19.02+18.95) for y in(-PI,0,PI) for i in range(3)]),'#c9b48a');add('board',PCB,'#1f7a4d');by={}
for k,v in BP.items():
    if k in('J401','J501'): add('board',v,'#b9bdc3'); continue
    by.setdefault('#%02x%02x%02x'%tuple(V.comp_color(k,str(B['_model_'+k]))),[]).append(v)
for c,v in by.items(): add('board',np.vstack(v),c)
rw=lambda g:csU(*[rrect(PX-(S.USB_RING_H/2+g),PX+(S.USB_RING_H/2+g),y-(S.USB_RING_W/2+g),y+(S.USB_RING_W/2+g),S.USB_RING_R+g) for y in(-6.5,6.5)])
add('board',pz(rw(.02)-rw(-.3),S.SB_H-1.5,S.SB_H-.5),'#17181a')
# gel options
gb=U(*[pz(rect(-1,PR,y-5,y+5),12,69) for y in YC])^pz(cav,12,69)
gb=gb-U(*fcells); gm=U(*[box(PR-4,PR+4,y-2,y+2,13.4,70.3) for y in(-PI,0,PI)])-U(*fcells)
add('gel_mid',gm,'#f0a93a')
# extra pieces for the build steps, split so the two ends can move apart
ring=lambda z0,z1:U(*[pz(circ(x,y,10.)-circ(x,y,5.2),z0,z1) for x,y in FC])
add('ring_t',ring(Zc1+.01,Zc1+.21),'#4f9d6b');add('ring_b',ring(Zc0-.21,Zc0-.01),'#4f9d6b')
pg=MT.pegs();stp=fstrips();top_=box(-99,99,-99,99,40,99)
add('pg_t',pg^top_,'#d8662a');add('pg_b',pg-top_,'#d8662a');add('st_t',stp^top_,'#858b91');add('st_b',stp-top_,'#858b91')
wrap=lambda s,a0,a1,z0,z1:pz((circ(PR,s*.5*PI,CR+.35)-circ(PR,s*.5*PI,CR+.03))^CS([[(PR,s*.5*PI)]+[(PR+20*np.cos(np.radians(a)),s*.5*PI+20*np.sin(np.radians(a))) for a in(a0,(a0+a1)/2,a1)]]),z0,z1)
add('bpaper',U(*[wrap(s,-46,46,6.6,13.) for s in(-1,1)],*[wrap(s,*sorted((-s*12,-s*50)),41.,50.) for s in(-1,1)]),'#c9b48a')
PA,TPU,SOFT='#dcdcd6','#e07b39','#d8402a'
st_,bt=bump2(True);sb,bb=bump2(False)
add('cup',MT.mcup(),PA);add('rimlip',rimlip(),SOFT);add('lid',lid2(),'#a9bccb');add('lips',lips2_bent(),SOFT);add('pad',pad2(),TPU)
add('bumpt',U(st_,bt,face(True),back(True)).translate((0,0,.05)),TPU);add('bumpb',U(sb,bb,face(False),back(False)).translate((0,0,-.05)),TPU);add('sides',strips_side(),TPU)
scr=lambda x,y,z,L=9:U(pz(circ(x,y,1.0),z-L,z),pz(circ(x,y,1.9),z,z+1.4)); SZ=lambda i:ZL+LIDT if i<3 else ZC+GH
add('vent',vpatch(),'#f4f4f0');add('pins',pins(),'#2f6fb0');add('shoulder',U(shoulders(22.6),posts(),posts_b()^MT.mholder(False)),'#2f9e5b');add('guard',guard(),'#4d7696');add('gpad',gpad(),TPU);add('screw',U(*[scr(x,y,SZ(i),8) for i,(x,y) in enumerate(FSCR)]),'#3c4146')
import coupon as K     # seal test piece, moved so it sits centred on the origin
kt=lambda m:m.translate((-15,0,-K.Z0))
add('k_cup',kt(K.t_cup()),PA);add('k_rim',kt(K.t_rim(True)),SOFT);add('k_carrier',kt(K.carrier()),'#d9c48a');add('k_lid',kt(K.t_lid()),'#a9bccb');add('k_lips',kt(K.t_lips(True)),SOFT);add('k_pins',kt(pins()),'#2f6fb0');add('k_feet',kt(K.feet_soft(0)),SOFT);add('k_guard',kt(guard()),'#4d7696');add('k_screw',kt(U(*[scr(x,y,SZ(i),8) for i,(x,y) in enumerate(K.TSCR)])),'#3c4146');add('k_bscrew',kt(screws()),'#8d9297')
for id,T,c in list(Me):      # the same board meshes, moved with the test box
    if id=='board': Me.append(('k_board',np.asarray(T,float).reshape(-1,3)+[-15,0,-K.Z0],c))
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
h=open('template2.html',encoding='utf-8').read().replace('/*__META__*/null',json.dumps(dict(m=meta,w=wd),separators=(',',':'),ensure_ascii=False)).replace('__BLOB__',b)
import os
for n in('sec_today','sec_flat'):
    f=n+'.png'; h=h.replace('__'+n+'__','data:image/png;base64,'+base64.b64encode(open(f,'rb').read()).decode() if os.path.exists(f) else '')
open('index.html','w',encoding='utf-8').write(h);print(len(h)/1e6,'gel back g',round(gb.volume()*3.1e-3,1),'mid',round(gm.volume()*3.1e-3,1))
