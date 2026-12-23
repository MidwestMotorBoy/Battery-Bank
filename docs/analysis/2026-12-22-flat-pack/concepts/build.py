import json,gzip,base64,re,numpy as np
from concepts import *
import flat as F
import monolith_viewer as V
LOOSE={}
for k,w in W.items():
    y=w['pts'][0][1]
    if k in('CELL1','CELL3'):
        a=w['pts'][:2]; n=len(w['pts'])+len(w['bare'])-1-2
        LOOSE[k]=a+[(23.8,a[0][1],Zc1+3+i*2.2) for i in range(n)]
    else:
        full=w['pts']+w['bare'][1:]; i0=next(i for i,p in enumerate(full) if p[0]>=(16.9 if k=='TS2' else 18.9))
        keep=[p for p in full[:i0+1]]; n=len(full)-len(keep); py=keep[-1][1]
        L=17 if k!='TS2' else 26
        LOOSE[k]=keep+[(keep[-1][0]+.4,py,keep[-1][2]-L*(j+1)/n) for j in range(n)]
COL={'PACK−':'#2f7bff','1N':'#9cc7ff','CELL1':'#ffcf33','CELL2':'#ff9433','CELL3':'#b5dc35','4P':'#ff9ea6','PACK+':'#f03c30','TS2':'#b678ff','TS3':'#7d78ff','TS return':'#e9e4ff'}
HOLE={'PACK−':'J108','1N':'J115','CELL2':'J110','4P':'J116','PACK+':'J112','CELL1':'J109','CELL3':'J111','TS2':'J117','TS3':'J119','TS return':'J120'}
wires={k:dict(r=w['r'],rb=w['rb'],c=COL[k],j=HOLE[k],nb=len(w['bare'])-1,h=[round(XF,2),*w['hole']],
  f=[[round(float(c),2) for c in p] for p in w['pts']+w['bare'][1:]],l=[[round(float(c),2) for c in p] for p in LOOSE[k]]) for k,w in W.items()}
for k,w in wires.items(): assert len(w['f'])==len(w['l']),k
FL={}
for k,w in F.FW.items():
    full=w['pts']+w['bare'][1:]
    if k in('CELL1','CELL3'): keep=full[:3]; n=len(full)-3; FL[k]=keep+[(24.0,keep[-1][1],Zc1+3+i*2.2) for i in range(n)]
    elif k[:3]=='TS2':
        i0=2; keep=full[:3]; n=len(full)-3; FL[k]=keep+[(20.5+.6*j,keep[-1][1]+(24*(j+1)/n),keep[-1][2]) for j in range(n)]
    else:
        i0=next(i for i,p in enumerate(full) if p[0]>=18.9 and i>(4 if k[:3]=='TS3' else 0)); keep=full[:i0+1]; n=len(full)-len(keep); FL[k]=keep+[(keep[-1][0]+.4,keep[-1][1],keep[-1][2]-17*(j+1)/n) for j in range(n)]
CD=dict(COL);CD['TS3 return']='#c9c6ff';CD['TS2 return']='#e6d2ff';HD=dict(HOLE);HD['TS3 return']='J120';HD['TS2 return']='J118'
wiresD={k:dict(r=w['r'],rb=w['rb'],c=CD[k],j=HD[k],nb=len(w['bare'])-1,h=[round(XF,2),*w['hole']],
  f=[[round(float(c),2) for c in p] for p in w['pts']+w['bare'][1:]],l=[[round(float(c),2) for c in p] for p in FL[k]]) for k,w in F.FW.items()}
for k,w in wiresD.items(): assert len(w['f'])==len(w['l']),k
tr=M.tris
caps=U(*[pz(circ(x,y,4.4),Zc1-.0,Zc1+.02) if S.SB_CELLS[c][1]=='top' else pz(circ(x,y,4.4),Zc0-.02,Zc0) for c,(x,y) in zip(S.SB_CELLS,CELLS)])
Me=[]
def add(id,m,c): Me.append((id,tr(m) if hasattr(m,'to_mesh') else m,c))
for x,y in CELLS: add('cells',MF.cylinder(Zc1-Zc0-.06,CR-.03,CR-.03,96).translate((x,y,Zc0+.03)),'#3f6fb5')
add('strips_t',strips()^box(-99,99,-99,99,40,99),'#858b91'); add('strips_b',strips()^box(-99,99,-99,99,-9,40),'#858b91'); add('hold_t',holder(True),'#d9c48a'); add('hold_b',holder(False),'#d9c48a')
add('gel',gel(),'#e58fc0'); add('beads',beads,'#111111'); add('bscrew',screws(),'#8d9297')
add('board',PCB,'#1f7a4d'); by={}
for k,v in BP.items():
    c='#b9bdc3' if k in('J401','J501') else '#%02x%02x%02x'%tuple(V.comp_color(k,str(B['_model_'+k])))
    by.setdefault(c,[]).append(v)
for c,v in by.items(): add('board',np.vstack(v),c)
ring=[ ]
PA,TPU,SOFT='#dcdcd6','#e07b39','#d8402a'
A=dict(cup=cupA(),seal=sealA(),lid=lidA(),pad=padA(),bumpt=bump(lid_out,Zrim+SEAL+LID,True),bumpb=bump(sh,FL0,False))
Bc=dict(cup=boxB(),seal=sealB(),lid=lidB(),grom=gromB(),bumpt=bump(csBe,ZT1,True),bumpb=bump(csBe,FL0,False))
C_=dict(boot=bootC(),lid=lidC(),seal=sealC(),shield=shieldC(),hold=holder(True,True))
def scr(x,y,z,L=10): return U(pz(circ(x,y,1.25),z-L,z),pz(circ(x,y,2.4),z,z+1.4))
def scrx(y,z,x,L=9): return U(M.cylx(y,z,1.25,x-L,x),M.cylx(y,z,2.4,x,x+1.4))
A['screw']=U(*[scr(x,y,Zrim+SEAL+LID-1.2) for x,y in SCR+FRONT]); Bc['screw']=U(*[scrx(y,z,XRIM+SEAL+2.1) for z,y in EAR]); C_['screw']=U(*[scr(x,y,Zrim+SEAL+LID) for x,y in C_SCR])
cc=dict(cup=PA,lid='#a9bccb',shield='#a9bccb',seal=SOFT,grom=SOFT,pad=TPU,bumpt=TPU,bumpb=TPU,boot=TPU,screw='#5b6166',hold='#d9c48a')
for n,X in (('A',A),('B',Bc),('C',C_)):
    for k,m in X.items(): add(n+'_'+k,m.translate((0,0,{'bumpt':.05,'bumpb':-.05}.get(k,0.))),cc[k])
for x,y in F.FC: add('D_cells',MF.cylinder(Zc1-Zc0-.06,CR-.03,CR-.03,96).translate((x,y,Zc0+.03)),'#3f6fb5')
fs=F.fstrips(); add('D_strips',fs,'#858b91'); add('D_hold_t',F.fholder(True),'#d9c48a'); add('D_hold_b',F.fholder(False),'#d9c48a'); add('D_beads',F.fbeads,'#111111')
bt,bb=F.bumpsD()
for k,m in dict(cup=F.cupD(),seal=F.sealD(),lid=F.lidD(),pad=F.padD(),bumpt=bt.translate((0,0,.05)),bumpb=bb.translate((0,0,-.05)),screw=U(*[scr(x,y,Zrim+SEAL+LID-1.2) for x,y in F.FSCR])).items(): add('D_'+k,m,cc[k])
blob=bytearray(); meta=[]
for id,T,c in Me:
    P_=np.asarray(T,float).reshape(-1,3); lo=P_.min(0); sc=np.maximum(P_.max(0)-lo,1e-6)
    q=np.round((P_-lo)/sc*65535).astype(np.uint16); u,inv=np.unique(q,axis=0,return_inverse=True); inv=inv.reshape(-1,3)
    inv=inv[(inv[:,0]!=inv[:,1])&(inv[:,1]!=inv[:,2])&(inv[:,0]!=inv[:,2])].reshape(-1)
    it='u16' if len(u)<65536 else 'u32'
    while len(blob)%4: blob.append(0)
    p0=len(blob); blob+=u.tobytes()
    while len(blob)%4: blob.append(0)
    i0=len(blob); blob+=inv.astype(np.uint16 if it=='u16' else np.uint32).tobytes()
    meta.append(dict(id=id,c=c,p=p0,n=len(u),i=i0,m=len(inv),t=it,lo=[round(float(x),4) for x in lo],s=[round(float(x),4) for x in sc]))
b=base64.b64encode(gzip.compress(bytes(blob),9)).decode()
per=lambda cs: sum(np.linalg.norm(np.asarray(p)-np.roll(p,-1,0),axis=1).sum() for p in cs.to_polygons())
print('blob MB',len(b)/1e6,'tris',sum(m['m'] for m in meta)//3,'seal lengths A',round(per(cs_in)),'B',round(2*(2*YI+ZT0-FL1)),'C',round(per(cs_inC)))
h=open('template.html',encoding='utf-8').read().replace('/*__META__*/null',json.dumps(dict(m=meta,w=wires,wd=wiresD),separators=(',',':'),ensure_ascii=False)).replace('__BLOB__',b)
open('index.html','w',encoding='utf-8').write(h); print(len(h)/1e6)
