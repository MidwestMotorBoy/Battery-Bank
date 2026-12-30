import sys; sys.path.insert(0,'/tmp/fp2')
import json,os
from flat2 import *
import flat2 as F, coupon as K, manifold3d as m3
R3=lambda P:[[round(float(a),3),round(float(b),3)] for a,b in P]
def sy(m,y): return [R3([(p[0],-p[1]) for p in q]) for q in m.rotate((90,0,0)).slice(y).to_polygons()]    # (x,z)
def sx(m,x): return [R3([(p[1],-p[0]) for p in q]) for q in m.rotate((0,-90,0)).slice(x).to_polygons()]   # (y,z)
v=BP['J501']; P={}
def port(k):
    u_,i_=np.unique(np.round(np.asarray(BP[k],float).reshape(-1,3),5),axis=0,return_inverse=True); s=MF(m3.Mesh(vert_properties=u_.astype(np.float32),tri_verts=i_.reshape(-1,3).astype(np.uint32)))
    is_=lambda p:6<p.volume()<8 and p.bounding_box()[2]>79
    return U(*[p for p in s.decompose() if not is_(p)]),[p for p in s.decompose() if is_(p)][0]
up=lambda m:m.translate((0,0,ZL-ZT))
hull=lambda b:up(MF.hull_points(b.to_mesh().vert_properties[:,:3]))
out={}
b,r=port('J401'); b2,r2=port('J501'); bare=up(U(MF.batch_hull([b]),MF.batch_hull([b2]))); gr=bare-pz(shellp(1.)-shellp(-.35),PGR[0],PGR[1]); red=up(U(r,r2))
lid,sl,ll=K.t_lid(),K.t_lid('silicone'),K.t_lid('lip'); g,lg=guard(K.ccav),guard(K.ccav,'lip')
out['px']={k:sx(m,PX) for k,m in dict(lid=lid,sl=sl,ll=ll,g=g,lg=lg,port=gr,portr=bare,red=red,slsoft=lips2_bent('silicone'),bead=bead(),llsoft=lips2_bent('lip'),llfree=lips2('lip')).items()}
out['y4']={k:sy(m,4.) for k,m in dict(lid=lid,cup=K.t_cup(),rim=K.t_rim(True),g=g,port=gr).items()}
out['y18']={k:sy(m,18.) for k,m in dict(lid=lid,cup=K.t_cup(),rim=K.t_rim(True),g=g).items()}
json.dump(out,open('/tmp/gd/s.json','w')); print({k:{a:len(b) for a,b in v.items()} for k,v in out.items()})
a=np.array(out['px']['port'][0]); print(a.min(0),a.max(0)); a=np.array(sum(out['px']['red'],[])); print(a.min(0),a.max(0))
b0=port('J401')[0]
for z in(78.3,78.9,80.16,80.3,80.5,80.58): print(z,[round(v,3) for v in b0.slice(z).bounds()])
