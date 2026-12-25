import sys;sys.path.insert(0,'.')
from flat2 import *
import flat2 as F
up=(0,0,ZL-ZT)
BPp={n:BP[n].reshape(-1,3) for n in('J401','J501')}
v=BPp['J401']; print('J401',v.min(0),v.max(0))
Jh=[]
import collections
for n in BPp:
    p=BPp[n]; 
    # real shape in thin slabs: convex hull of triangles' slab-clipped points
    T=p.reshape(-1,3,3); zs=np.arange(77.6,80.75,.05); 
    for a in zs:
        q=[]
        for t in T[(T[:,:,2].min(1)<a+.05)&(T[:,:,2].max(1)>a)]:
            for i in range(3):
                A,B=t[i],t[(i+1)%3]; ts=[0,1]
                for z in(a,a+.05):
                    if (A[2]-z)*(B[2]-z)<0: ts.append((z-A[2])/(B[2]-A[2]))
                for k in ts:
                    r=A+(B-A)*k
                    if a-1e-6<=r[2]<=a+.05+1e-6: q.append(r)
        q=np.array(q)
        if len(q)<4: continue
        c=np.round(q[:,:2],4); h=CS.hull_points(c); Jh.append((n,a+.1,h))
def lim(M,ex,z0=0,z1=99,first=None):
    # largest shift before touching, sideways y, x
    out={}
    for d in((0,1),(0,-1),(1,0),(-1,0),(.7,.7),(-.7,-.7)):
        best=(9,None)
        for n,z,h in Jh:
            if not z0<=z<=z1: continue
            s=M.slice(z+.025)
            if s.is_empty(): continue
            lo,hi=0,2.
            if (h.translate((d[0]*2.,d[1]*2.))^s).area()<1e-3: continue
            for _ in range(9):
                m=(lo+hi)/2
                if (h.translate((d[0]*m,d[1]*m))^s).area()<1e-3: lo=m
                else: hi=m
            if lo<best[0]: best=(lo,n,round(z,2))
        out[d]=best
    return out
if __name__=='__main__':
    for z in(78.7,78.9,79.0,79.1,79.15,79.2,79.25,79.3,79.6,80.2,80.3,80.4,80.6,80.75):
        for n,zz,h in Jh:
            if n=='J401' and abs(zz-z)<.026: b=h.bounds(); print(round(zz,2),np.round(b,2),'area',round(h.area(),2),'full',round((b[2]-b[0])*(b[3]-b[1]),2))
    L=lid2(); G=guard()
    print('lid',lim(L,0)); print('cover',lim(G,0))
