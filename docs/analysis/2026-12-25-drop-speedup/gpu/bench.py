"""Element-update rates. Warp CPU kernel (1 thread) and core_simd.cpp; checks that both give the same motion."""
import sys, time, ctypes, numpy as np, warp as wp
from wfem import *
from numpy.ctypeslib import ndpointer
def box(nx,ny,nz,h):       # Kuhn 6-tet split of a brick grid, jittered
    I = lambda i,j,k: (i*(ny+1)+j)*(nz+1)+k
    g = np.stack(np.meshgrid(np.arange(nx+1),np.arange(ny+1),np.arange(nz+1),indexing='ij'),-1).reshape(-1,3).astype(float)
    rng = np.random.default_rng(0); inside = ((g>0)&(g<[nx,ny,nz])); g += inside*rng.uniform(-.12,.12,g.shape)
    i,j,k = [a.ravel() for a in np.meshgrid(np.arange(nx),np.arange(ny),np.arange(nz),indexing='ij')]
    import itertools; T = []
    for p in itertools.permutations(range(3)):
        o = np.zeros(3,int); q = [I(i,j,k)]
        for a in p: o[a] += 1; q.append(I(i+o[0],j+o[1],k+o[2]))
        T.append(np.stack(q,1))
    c = np.concatenate(T); X = g*h; vol = np.linalg.det(np.stack([X[c[:,a]]-X[c[:,0]] for a in (1,2,3)],2)); c[vol<0] = c[vol<0][:,[0,2,1,3]]
    return X, c
class Simd:
    def __init__(s, X, conn, m, v0, tp, dt, so):
        s.R = R = np.float32 if tp == 'f' else np.float64; L = ctypes.CDLL(f"{so}/core_{tp}.so"); s.L = L; N = L.width(); s.dt = dt
        w = Solver(X, conn, [m], real=wp.float64); s.M = w.M
        pad = (-len(conn))%N; c = np.concatenate([conn, np.repeat(conn[-1:],pad,0)]).astype(np.int32); s.nb = len(c)//N; s.nn = len(X); s.ne = len(conn)
        P = lambda a: np.concatenate([a, np.repeat(a[-1:],pad,0)])
        V = P(w.V); V[s.ne:] = 0; f = lambda a: np.ascontiguousarray(a, dtype=R)
        s.Gi = f(P(w.Gi.numpy()).reshape(s.nb,N,9).transpose(0,2,1)); s.V = f(V.reshape(s.nb,N)); s.h = f(P(w.h0.numpy()).reshape(s.nb,N)); s.c = c
        s.u = np.zeros((s.nn,3),R); s.uc = s.u.copy(); s.v = f(v0).copy(); s.im = f(1/w.M); s.st = np.zeros((s.nb,4,7,N),R); s.fe = np.zeros((s.nb,30,N),R)
        n = c[:s.ne].ravel(); e = np.repeat(np.arange(s.ne),10); a = np.tile(np.arange(10),s.ne); pos = (e//N)*30*N + a*3*N + e%N
        o = np.argsort(n, kind='stable'); s.pos = pos[o].astype(np.int32); s.ptr = np.concatenate([[0],np.cumsum(np.bincount(n,minlength=s.nn))]).astype(np.int32)
        s.mat = w.mat.numpy()[0].astype(float)
    def run(s, n, bbar=0., b1=.06, b2=1.2):
        p = lambda a: a.ctypes.data_as(ctypes.c_void_p); d = ctypes.c_double
        s.L.run(n, s.nb, s.nn, p(s.c),p(s.Gi),p(s.V),p(s.h),p(s.mat),p(s.u),p(s.v),p(s.uc),p(s.im),p(s.st),p(s.fe),p(s.ptr),p(s.pos),d(s.dt),d(bbar),d(b1),d(b2))
if __name__ == "__main__":
    so = sys.argv[1]; n = int(sys.argv[2]); X4,c4 = box(n,n,8,0.8)
    X,c = to_t10(X4,c4); X,c = reorder(X,c); m = dict(E=1700.,nu=.4,rho=1.01e-9,A=48.,B=30.,n=.5)
    r = np.random.default_rng(1); v0 = np.zeros_like(X); v0[:,2] = 60e3*np.sin(X[:,0]/6)*np.cos(X[:,1]/7); v0[:,0] = 20e3*np.sin(X[:,2]/3)
    print(f"{len(c)} TET10, {len(X)} nodes ({len(c)/len(X):.3f} el/node)")
    res = {}
    for real,tp in ((wp.float32,'f'),(wp.float64,'d')):
        s = Solver(X,c,[m],real=real,v0=v0,cure=0); s.fixdt = s.dt; s.advance(2); a = time.process_time(); s.advance(20); a = time.process_time()-a; s.advance(178)
        ep = s.st.numpy()[:,6]; print(f"warp cpu 1 thread {tp}: {s.ne*20/a/1e6:.2f} M el/s   yielded GP {100*(ep>0).mean():.0f} %", flush=True); res['w'+tp] = s.u.numpy().astype(float)
        q = Simd(X,c,m,v0,tp,s.dt,so); 
        for nt in (1,3):
            ctypes.CDLL("libgomp.so.1").omp_set_num_threads(nt); w0,t0 = time.time(),time.process_time(); q.run(100); w,t = time.time()-w0,time.process_time()-t0
            print(f"C++ AVX-512 {tp} {nt} thr: wall {q.ne*100/w/1e6:.1f} M el/s, per cpu-second {q.ne*100/t/1e6:.1f} M el/s", flush=True)
        res['c'+tp] = q.u.astype(float)
    ref = res['cd']; 
    for k,x in res.items(): print(k, "rel. displacement difference from C++ double", f"{np.linalg.norm(x-ref)/np.linalg.norm(ref):.2e}")
