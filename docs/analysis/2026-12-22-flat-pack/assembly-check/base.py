import sys,os; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','concepts')); os.makedirs('/tmp/asm_cache',exist_ok=True)
import numpy as np, pickle, os, manifold3d as _m3
from flat2 import *
import mount as MT
V=lambda a,b:round((a^b).volume(),3)
def ld(name,f):
    p=f'/tmp/asm_cache/{name}.pkl'
    if os.path.exists(p):
        v,t=pickle.load(open(p,'rb')); return MF(_m3.Mesh64(v,t)) if hasattr(_m3,'Mesh64') else MF(_m3.Mesh(v.astype(np.float32),t.astype(np.uint32)))
    m=f(); q=m.to_mesh64() if hasattr(m,'to_mesh64') else m.to_mesh(); pickle.dump((np.array(q.vert_properties)[:,:3],np.array(q.tri_verts)),open(p,'wb')); return m
hb=ld('hb',lambda:MT.mholder(False)); ht=ld('ht',lambda:MT.mholder(True)); cup=ld('cup',MT.mcup); lid=ld('lid',lid2); grd=ld('guard',guard)
CA=U(*fcells); st=fstrips(); ST=st^box(-99,99,-99,99,40,99); SB=st-box(-99,99,-99,99,40,99); K=pins(); BT=MT.buttons(); pcb=MT.board()
hu={k:MF.hull_points(v.reshape(-1,3)) for k,v in BP.items()}
WM={k:U(wire(w['pts'],w['r']),wire(w['bare'],w['rb'])) for k,w in FW.items()}; WP={k:wire(w['pts'],w['r']) for k,w in FW.items()}
