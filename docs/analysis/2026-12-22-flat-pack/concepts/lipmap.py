"""Window of overlaps the port lip accepts, on the straight side and at the round ends, for a port that sits high or low, and for the cover height and free length.
o = good: presses on the ring (>= 0.15 N/mm) and touches its side at least 0.1 mm below the front edge; e = only on the ring's edge; . = too loose; X = jammed (cover force >= 2 N/mm)."""
import numpy as np, sys
from lipend import lip
DZ=(-.3,-.15,0.,.15,.3); O=np.round(np.arange(-.05,.96,.1),2)
def f(c):
    t,fr,cov,rc,dz,o=c; best=None
    for N in(16,20):
        x,z,F,G,C,H,D,Q=lip(t,fr,o,rc,cover=cov,dz=dz,N=N)
        if best is None or Q<best[-1]: best=(F,C,H,D,Q)
    F,C,H,D,Q=best; return c,'X' if C>=2 else '.' if F<.15 else 'e' if D<.1 else 'o'
if __name__=='__main__':
    from multiprocessing import Pool
    V=[tuple(map(float,a.split(','))) for a in sys.argv[1:]]; J=[v+(rc,dz,o) for v in V for rc in(None,2.0) for dz in DZ for o in O]
    with Pool(4) as p: R=dict(p.map(f,J,chunksize=4))
    for v in V:
        print('lip %.1f free %.1f cover %.2f   overlap'%v,O[0],'to',O[-1],'in 0.1')
        for rc in(None,2.0): print('   ','straight' if rc is None else 'end     ','  '.join(f'{dz:+.2f} '+''.join(R[v+(rc,dz,o)] for o in O) for dz in DZ))
