"""Explicit TET4 + node-to-surface penalty contact with Coulomb friction, in NVIDIA Warp (runs on CPU or CUDA).
Units t, mm, s, N, MPa. float32 only in the BVH broad phase, float64 everywhere else.
Force assembly: 'float' = atomic f64 add (order dependent on a GPU), 'fixed' = int64 fixed point (order independent)."""
import numpy as np, warp as wp, time
wp.config.quiet = True
wp.init()
v3 = wp.vec3d; m3 = wp.mat33d; f8 = wp.float64
import os; MAXC = int(os.environ.get("MAXC", 12))   # candidate faces kept per node; check "over" for lost ones
EDGE = 0.02                     # mm a face is extended sideways, so a node on a shared rim does not flicker in and out
SCALE = 2.0**40                 # fixed point: 9e-13 N resolution, +-8.4e6 N range

@wp.func
def closest_bary(p: v3, a: v3, b: v3, c: v3):
    """Ericson closest point on a triangle, as barycentric weights (f64)."""
    ab = b-a; ac = c-a; ap = p-a; z = f8(0.0); o = f8(1.0)
    d1 = wp.dot(ab, ap); d2 = wp.dot(ac, ap)
    if d1 <= z and d2 <= z: return v3(o, z, z)
    bp = p-b; d3 = wp.dot(ab, bp); d4 = wp.dot(ac, bp)
    if d3 >= z and d4 <= d3: return v3(z, o, z)
    vc = d1*d4-d3*d2
    if vc <= z and d1 >= z and d3 <= z:
        t = d1/(d1-d3); return v3(o-t, t, z)
    cp = p-c; d5 = wp.dot(ab, cp); d6 = wp.dot(ac, cp)
    if d6 >= z and d5 <= d6: return v3(z, z, o)
    vb = d5*d2-d1*d6
    if vb <= z and d2 >= z and d6 <= z:
        t = d2/(d2-d6); return v3(o-t, z, t)
    va = d3*d6-d5*d4
    if va <= z and (d4-d3) >= z and (d5-d6) >= z:
        t = (d4-d3)/((d4-d3)+(d5-d6)); return v3(z, o-t, t)
    dn = o/(va+vb+vc)
    return v3(va*dn, vb*dn, vc*dn)

@wp.func
def to_fix(f: v3, i: wp.int32, F: wp.array(dtype=wp.int64)):
    s = f8(SCALE)
    wp.atomic_add(F, 3*i, wp.int64(wp.round(f[0]*s)))
    wp.atomic_add(F, 3*i+1, wp.int64(wp.round(f[1]*s)))
    wp.atomic_add(F, 3*i+2, wp.int64(wp.round(f[2]*s)))

@wp.func
def put(f: v3, i: wp.int32, fixed: wp.int32, F: wp.array(dtype=v3), FI: wp.array(dtype=wp.int64)):
    if fixed == 1: to_fix(f, i, FI)
    else: wp.atomic_add(F, i, f)

@wp.kernel
def k_tet(x: wp.array(dtype=v3), tet: wp.array(dtype=wp.vec4i), Di: wp.array(dtype=m3), V: wp.array(dtype=f8),
          lam: wp.array(dtype=f8), mu: wp.array(dtype=f8), fixed: wp.int32,
          F: wp.array(dtype=v3), FI: wp.array(dtype=wp.int64), W: wp.array(dtype=f8)):
    e = wp.tid(); t = tet[e]; x0 = x[t[0]]
    Fg = wp.matrix_from_cols(x[t[1]]-x0, x[t[2]]-x0, x[t[3]]-x0)*Di[e]
    I = wp.identity(n=3, dtype=f8)
    E = (wp.transpose(Fg)*Fg-I)*f8(0.5)                       # St Venant-Kirchhoff
    S = E*(f8(2.0)*mu[e])+I*(lam[e]*wp.trace(E))
    H = Fg*S*wp.transpose(Di[e])*(-V[e])
    f1 = v3(H[0,0],H[1,0],H[2,0]); f2 = v3(H[0,1],H[1,1],H[2,1]); f3 = v3(H[0,2],H[1,2],H[2,2])
    put(f1, t[1], fixed, F, FI); put(f2, t[2], fixed, F, FI); put(f3, t[3], fixed, F, FI)
    put(-(f1+f2+f3), t[0], fixed, F, FI)
    W[e] = f8(0.5)*wp.ddot(S, E)*V[e]

@wp.kernel
def k_x32(x: wp.array(dtype=v3), sn: wp.array(dtype=wp.int32), p: wp.array(dtype=wp.vec3)):
    i = wp.tid(); a = x[sn[i]]; p[i] = wp.vec3(wp.float32(a[0]), wp.float32(a[1]), wp.float32(a[2]))

@wp.kernel
def k_facen(x: wp.array(dtype=v3), face: wp.array(dtype=wp.vec3i), slot: wp.array(dtype=wp.int32), nn: wp.array(dtype=v3)):
    f = face[wp.tid()]; n = wp.cross(x[f[1]]-x[f[0]], x[f[2]]-x[f[0]])
    for k in range(3): wp.atomic_add(nn, slot[f[k]], n)

@wp.kernel
def k_broad(mesh: wp.uint64, x: wp.array(dtype=v3), sn: wp.array(dtype=wp.int32), nbody: wp.array(dtype=wp.int32),
            face: wp.array(dtype=wp.vec3i), fbody: wp.array(dtype=wp.int32), nn: wp.array(dtype=v3), rad: wp.float32,
            normfilter: wp.int32, cand: wp.array2d(dtype=wp.int32), nc: wp.array(dtype=wp.int32), over: wp.array(dtype=wp.int32)):
    i = wp.tid(); p = x[sn[i]]; q = wp.vec3(wp.float32(p[0]), wp.float32(p[1]), wp.float32(p[2]))
    r = wp.vec3(rad, rad, rad); n = wp.int32(0); b = nbody[i]; f = wp.int32(0)
    it = wp.mesh_query_aabb(mesh, q-r, q+r)
    while wp.mesh_query_aabb_next(it, f):
        if fbody[f] == b: continue
        t = face[f]; A = x[t[0]]; B = x[t[1]]; C = x[t[2]]
        if normfilter == 1 and wp.dot(nn[i], wp.cross(B-A, C-A)) >= f8(0.0): continue   # wrong side of a thin wall
        w = closest_bary(p, A, B, C)
        if wp.length(p-(A*w[0]+B*w[1]+C*w[2])) > f8(rad): continue
        if n < MAXC: cand[i, n] = f; n = n+1
        else: wp.atomic_add(over, 0, 1)
    nc[i] = n

@wp.kernel
def k_narrow(x: wp.array(dtype=v3), v: wp.array(dtype=v3), sn: wp.array(dtype=wp.int32), order: wp.array(dtype=wp.int32),
             face: wp.array(dtype=wp.vec3i), off: wp.array(dtype=f8), cand: wp.array2d(dtype=wp.int32), nc: wp.array(dtype=wp.int32),
             ks: wp.array(dtype=f8), pmax: f8, mu: f8, dt: f8, ft: wp.array(dtype=v3), fixed: wp.int32,
             F: wp.array(dtype=v3), FI: wp.array(dtype=wp.int64), Ec: wp.array(dtype=f8), Df: wp.array(dtype=f8),
             fnout: wp.array(dtype=v3), gap: wp.array(dtype=f8)):
    i = order[wp.tid()]; Ec[i] = f8(0.0); fnout[i] = v3(); gap[i] = f8(1.0e9)
    if nc[i] == 0: ft[i] = v3(); return
    a = sn[i]; p = x[a]; best = f8(1.0e30); bf = wp.int32(-1); bw = v3(); bn = v3(); bg = f8(0.0)
    for k in range(nc[i]):
        f = cand[i, k]; t = face[f]; A = x[t[0]]; B = x[t[1]]; C = x[t[2]]
        w = closest_bary(p, A, B, C); d = p-(A*w[0]+B*w[1]+C*w[2]); L = wp.length(d)
        n = wp.normalize(wp.cross(B-A, C-A)); g = wp.dot(d, n)
        # a node whose closest point is a face edge, and which is off to the side, is not over this face
        if wp.length(d-n*g) > f8(EDGE): continue
        if g < -pmax: continue
        if L < best: best = L; bf = f; bw = w; bn = n; bg = g-off[f]
    if bf < 0: ft[i] = v3(); return
    gap[i] = bg
    if bg >= f8(0.0): ft[i] = v3(); return
    t = face[bf]; kn = ks[i]; fn = -kn*bg
    vr = v[a]-(v[t[0]]*bw[0]+v[t[1]]*bw[1]+v[t[2]]*bw[2]); vt = vr-bn*wp.dot(vr, bn)
    fo = ft[i]; fo = fo-bn*wp.dot(fo, bn)                       # stick-slip spring, history kept in ft
    tr = fo-vt*(kn*dt); m = wp.length(tr); lim = mu*fn
    if m > lim and m > f8(0.0):
        tr2 = tr*(lim/m); Df[i] = Df[i]+wp.length(tr-tr2)/kn*lim; tr = tr2
    ft[i] = tr; Ec[i] = f8(0.5)*(fn*fn+wp.dot(tr, tr))/kn
    f3 = bn*fn+tr; fnout[i] = f3
    put(f3, a, fixed, F, FI)
    for j in range(3): put(f3*(-bw[j]), t[j], fixed, F, FI)     # exact action = reaction, race-free by atomics

@wp.kernel
def k_step(x: wp.array(dtype=v3), v: wp.array(dtype=v3), F: wp.array(dtype=v3), FI: wp.array(dtype=wp.int64), fixed: wp.int32,
           mi: wp.array(dtype=f8), body: wp.array(dtype=wp.int32), acc: wp.array(dtype=v3), dt: f8):
    i = wp.tid(); f = F[i]
    if fixed == 1: f = v3(f8(FI[3*i]), f8(FI[3*i+1]), f8(FI[3*i+2]))/f8(SCALE)
    if mi[i] > f8(0.0):
        v[i] = v[i]+(f*mi[i]+acc[body[i]])*dt; x[i] = x[i]+v[i]*dt

def box(nx, ny, nz, size, origin):
    """Structured box, 6 tets per cell (Kuhn, conforming)."""
    g = [np.linspace(0, s, n+1)+o for s, n, o in zip(size, (nx, ny, nz), origin)]
    X = np.stack(np.meshgrid(*g, indexing='ij'), -1).reshape(-1, 3)
    I, J, K = [a.ravel() for a in np.meshgrid(np.arange(nx), np.arange(ny), np.arange(nz), indexing='ij')]
    idx = lambda i, j, k: (i*(ny+1)+j)*(nz+1)+k
    T = []
    import itertools
    for p in itertools.permutations(range(3)):
        c = np.zeros((4, 3), int)
        for s in range(3): c[s+1] = c[s]; c[s+1, p[s]] += 1
        t = np.stack([idx(I+a, J+b, K+d) for a, b, d in c], 1); T.append(t)
    T = np.concatenate(T); P = X[T]
    neg = np.einsum('ij,ij->i', np.cross(P[:,1]-P[:,0], P[:,2]-P[:,0]), P[:,3]-P[:,0]) < 0
    T[neg] = T[neg][:, [0, 2, 1, 3]]
    return X, T

def surface(T):
    f = np.concatenate([T[:, [0,2,1]], T[:, [0,1,3]], T[:, [1,2,3]], T[:, [0,3,2]]])
    _, first, cnt = np.unique(np.sort(f, 1), axis=0, return_index=True, return_counts=True)
    return f[first[cnt == 1]]

class Model:
    def __init__(s, bodies, mu=0.3, dt=5e-8, margin=0.12, fixed=False, normfilter=True, kfac=0.5, pmax=0.4, device='cpu', leaf=4):
        """bodies: dicts X,T,E,nu,rho,v,[acc],[fix]=node mask,[off]=surface offset for shells"""
        s.d = device; X=[];T=[];B=[];S=[];SB=[];Vv=[];fix=[];Off=[];lam=[];G=[];n0=0;acc=[];ks=[];rho=[]
        for b, o in enumerate(bodies):
            X.append(o['X']); T.append(o['T']+n0); B.append(np.full(len(o['X']), b)); f = surface(o['T'])
            S.append(f+n0); SB.append(np.full(len(f), b)); Off.append(np.full(len(f), o.get('off', 0.)))
            Vv.append(np.broadcast_to(np.array(o['v'], float), o['X'].shape)); fix.append(o.get('fix', np.zeros(len(o['X']), bool)))
            E, nu = o['E'], o['nu']; lam.append(np.full(len(o['T']), E*nu/((1+nu)*(1-2*nu)))); G.append(np.full(len(o['T']), E/2/(1+nu)))
            rho.append(np.full(len(o['T']), o['rho'])); acc.append(o.get('acc', (0,0,0))); n0 += len(o['X'])
        X, T, B, S, SB, Vv, fix, Off, lam, G, rho = map(np.concatenate, (X,T,B,S,SB,Vv,fix,Off,lam,G,rho))
        P = X[T]; Dm = np.stack([P[:,1]-P[:,0], P[:,2]-P[:,0], P[:,3]-P[:,0]], -1); Vol = np.linalg.det(Dm)/6
        m = np.zeros(len(X)); np.add.at(m, T.ravel(), np.repeat(rho*Vol/4, 4)); s.m = m
        sn = np.unique(S); slot = np.full(len(X), -1); slot[sn] = np.arange(len(sn))
        ar = np.linalg.norm(np.cross(X[S[:,1]]-X[S[:,0]], X[S[:,2]]-X[S[:,0]]), axis=1)/2
        an = np.zeros(len(X)); np.add.at(an, S.ravel(), np.repeat(ar/3, 3))
        En = np.array([o['E'] for o in bodies])[B[sn]]
        k = kfac*En*np.sqrt(an[sn])*1.0
        s.k = k; s.sn_np = sn; s.S = S; s.B = B
        A = lambda a, t: wp.array(a, dtype=t, device=device)
        s.x=A(X,v3); s.v=A(Vv.copy(),v3); s.F=wp.zeros(len(X),dtype=v3,device=device); s.FI=wp.zeros(3*len(X),dtype=wp.int64,device=device)
        s.tet=A(T.astype(np.int32),wp.vec4i); s.Di=A(np.linalg.inv(Dm),m3); s.V=A(Vol,f8); s.lam=A(lam,f8); s.G=A(G,f8)
        s.mi=A(np.where(fix,0,1/m),f8); s.body=A(B.astype(np.int32),wp.int32); s.acc=A(np.array(acc,float),v3)
        s.sn=A(sn.astype(np.int32),wp.int32); s.slot=A(slot.astype(np.int32),wp.int32); s.face=A(S.astype(np.int32),wp.vec3i)
        s.nb=A(B[sn].astype(np.int32),wp.int32); s.fb=A(SB.astype(np.int32),wp.int32); s.off=A(Off,f8); s.ks=A(k,f8)
        ns=len(sn); s.ns=ns; z=lambda n,t: wp.zeros(n,dtype=t,device=device)
        s.p32=z(ns,wp.vec3); wp.launch(k_x32,ns,[s.x,s.sn,s.p32],device=device)
        s.leaf=leaf; s.idx32=A(slot[S].ravel().astype(np.int32),wp.int32); s.mesh=wp.Mesh(s.p32,s.idx32,bvh_leaf_size=leaf)
        s.nn=z(ns,v3); s.cand=z((ns,MAXC),wp.int32); s.nc=z(ns,wp.int32); s.over=z(1,wp.int32); s.ft=z(ns,v3); s.Ec=z(ns,f8); s.Df=z(ns,f8)
        s.fn=z(ns,v3); s.gap=z(ns,f8); s.W=z(len(T),f8); s.order=A(np.arange(ns,dtype=np.int32),wp.int32)
        s.mu=mu; s.dt=dt; s.margin=margin; s.fixed=int(fixed); s.nf=int(normfilter); s.pmax=pmax; s.t=0.; s.n=0; s.budget=0.; s.nre=0
        s.T={'refit':0.,'broad':0.,'narrow':0.,'tet':0.,'step':0.}; s.kmax=k.max(); s.hist=[]
    def tic(s, key, t0): s.T[key]+=time.thread_time()-t0; return time.thread_time()
    def search(s):
        t=time.thread_time(); d=s.d
        wp.launch(k_x32,s.ns,[s.x,s.sn,s.p32],device=d); s.mesh.refit(); t=s.tic('refit',t)
        s.nn.zero_(); wp.launch(k_facen,len(s.S),[s.x,s.face,s.slot,s.nn],device=d)
        wp.launch(k_broad,s.ns,[s.mesh.id,s.x,s.sn,s.nb,s.face,s.fb,s.nn,s.margin,s.nf,s.cand,s.nc,s.over],device=d)
        s.tic('broad',t); s.nre+=1
    def forces(s, contact=True):
        t=time.thread_time(); d=s.d
        s.F.zero_()
        if s.fixed: s.FI.zero_()
        wp.launch(k_tet,len(s.tet),[s.x,s.tet,s.Di,s.V,s.lam,s.G,s.fixed,s.F,s.FI,s.W],device=d); t=s.tic('tet',t)
        if contact:
            wp.launch(k_narrow,s.ns,[s.x,s.v,s.sn,s.order,s.face,s.off,s.cand,s.nc,s.ks,s.pmax,s.mu,s.dt,s.ft,s.fixed,s.F,s.FI,s.Ec,s.Df,s.fn,s.gap],device=d)
            s.tic('narrow',t)
    def step(s, vmax=None):
        # Verlet-list rule: re-search once any pair could have closed by half the margin
        if s.n==0 or s.budget<=0:
            s.search(); vm=vmax or float(np.linalg.norm(s.v.numpy(),axis=1).max()); s.budget=0.5*s.margin/(2*vm+1e-30)/s.dt
        s.forces(); t=time.thread_time()
        wp.launch(k_step,len(s.x),[s.x,s.v,s.F,s.FI,s.fixed,s.mi,s.body,s.acc,s.dt],device=s.d); s.tic('step',t)
        s.budget-=1; s.n+=1; s.t+=s.dt
    def energies(s, vold=None):
        v=s.v.numpy(); vm=v if vold is None else (v+vold)/2
        return dict(ke=.5*(s.m[:,None]*vm**2).sum(), ie=float(s.W.numpy().sum()), ce=float(s.Ec.numpy().sum()), fr=float(s.Df.numpy().sum()),
                    p=(s.m[:,None]*v).sum(0))
