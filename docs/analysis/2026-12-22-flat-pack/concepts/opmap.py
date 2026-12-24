import numpy as np,sys
from flat2 import cav,R_
from scipy.spatial import cKDTree
def replay(fn):
    d=np.load(fn,allow_pickle=True);P=d['pos']*float(d['scale']);T=d['tri'];tp=d['tri_part'];N=list(d['part_names'])
    v=lambda n:np.unique(T[tp==N.index(n)]); L=v('lid');C=v('cup'); L=L[abs(P[0][L,2]-78.75)<.12];C=C[abs(P[0][C,2]-77.55)<.12]
    s=cav.offset(2.4,R_).to_polygons()[0]; s=s[::max(1,len(s)//60)]
    tl=cKDTree(P[0][L,:2]);tc=cKDTree(P[0][C,:2]); out=[]
    w=lambda t,I,p,f:(lambda q:(P[f][I[q[1]],2]-P[0][I[q[1]],2]).mean())(t.query(p,3))
    O=np.array([[w(tl,L,p,f)-w(tc,C,p,f) for p in s] for f in range(len(P))]); return s,O,d['t_ms']
for fn in sys.argv[1:]:
    s,O,t=replay(fn); f=O.max(1).argmax(); print(fn,'peak at',t[f],'max',O.max().round(2))
    for p,o in zip(s,O[f]): print(np.round(p,0).astype(int).tolist(),round(float(o),2),end=' ')
    print()
