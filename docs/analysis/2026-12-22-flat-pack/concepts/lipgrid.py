"""Lip results on a fine grid of overlap and port height, saved for lipmc.py. Run: lipgrid.py thickness,free,cover ..."""
import numpy as np, sys
from lipend import lip
DZ=np.array([-.5,-.35,-.2,-.1,0.,.1,.2,.35]); O=np.round(np.arange(-.3,1.26,.075),3)
def f(c):
    t,fr,cov,rc,dz,o=c; best=None
    for N in(14,18):
        try: x,z,F,G,C,H,D,Q=lip(t,fr,o,rc,cover=cov,dz=dz,N=N)
        except Exception: continue
        if best is None or Q<best[-1]: best=(F,C,H,D,Q)
        if best[1]<2: break
    return best[:4] if best else (0,99,0,-9)
if __name__=='__main__':
    from multiprocessing import Pool
    for a in sys.argv[1:]:
        v=tuple(map(float,a.split(',')))
        with Pool(2) as p: R=np.array(p.map(f,[v+(rc,dz,o) for rc in(None,2.0) for dz in DZ for o in O],chunksize=4),float).reshape(2,len(DZ),len(O),4)
        np.savez('/tmp/fp2/grid_'+a.replace(',','_')+'.npz',R=R,DZ=DZ,O=O); print(a,'done',flush=True)
