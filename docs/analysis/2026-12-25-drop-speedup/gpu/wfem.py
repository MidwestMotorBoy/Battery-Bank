"""Prototype explicit FE core in NVIDIA Warp (CPU here, same kernels on CUDA).
TET10 (4 Gauss points, straight-sided, optional mean dilatation) and TET4 (1 point,
optional averaged nodal pressure). Units t, mm, s. Free structure, lumped mass, leapfrog.

Kinematics: total Lagrangian gradients (constant 3x3 Dm^-1 per element), stress update in
rate form (Hughes-Winget rotation + J2 radial return, Johnson-Cook hardening A+B*ep^n,
rate factor 1+C ln(rate/r0)).  F is built from DISPLACEMENT and the strain rate from
VELOCITY, so float32 never subtracts two nearly equal coordinates.
"""
import numpy as np, warp as wp
wp.config.quiet = True
wp.init()
E10 = [(0,1),(1,2),(0,2),(0,3),(1,3),(2,3)]     # mid-node order used here

def make(real):
    vec3 = wp.types.vector(3, real); mat33 = wp.types.matrix((3,3), real)
    vec7 = wp.types.vector(7, real); vec8 = wp.types.vector(8, real); vec2 = wp.types.vector(2, real)
    idx10 = wp.types.vector(10, wp.int32)
    R = real
    a_, b_ = 0.58541019662496845446, 0.13819660112501051518
    EI = wp.constant(wp.types.vector(6, wp.int32)(*[e[0] for e in E10]))
    EJ = wp.constant(wp.types.vector(6, wp.int32)(*[e[1] for e in E10]))

    @wp.func
    def update(s: vec7, D: mat33, W: mat33, trd: real, dt: real, m: vec8, sout: wp.array(dtype=vec7), k: int):
        # m = G, K, A, B, n, C, rate0, rho
        T = mat33(s[0], s[3], s[5], s[3], s[1], s[4], s[5], s[4], s[2])
        w = vec3(W[2,1], W[0,2], W[1,0]) * (R(0.5)*dt)          # half-angle axial vector (Cayley)
        c = R(2.0)/(R(1.0)+wp.dot(w,w))
        w0 = mat33(R(0.0),-w[2],w[1], w[2],R(0.0),-w[0], -w[1],w[0],R(0.0))
        Q = wp.identity(n=3, dtype=real) + (w0 + w0@w0)*c
        T = Q @ T @ wp.transpose(Q)
        p = (T[0,0]+T[1,1]+T[2,2])/R(3.0)
        dm = (D[0,0]+D[1,1]+D[2,2])/R(3.0)
        g2 = R(2.0)*m[0]*dt
        I = wp.identity(n=3, dtype=real)
        S = T - I*p + (D - I*dm)*g2
        p = p + m[1]*trd*dt
        q = wp.sqrt(R(1.5)*wp.ddot(S,S))
        ep = s[6]
        if m[2] > R(0.0):
            dep = R(0.0)
            rate = wp.sqrt(R(2.0/3.0)*wp.ddot(D - I*dm, D - I*dm))
            rf = R(1.0) + m[5]*wp.log(wp.max(rate/m[6], R(1.0)))
            sy = (m[2] + m[3]*wp.pow(wp.max(ep, R(1e-6)), m[4]))*rf
            if q > sy:
                for it in range(3):
                    e1 = wp.max(ep+dep, R(1e-6)); h = m[3]*wp.pow(e1, m[4])
                    dep = dep + (q - R(3.0)*m[0]*dep - (m[2]+h)*rf)/(R(3.0)*m[0] + rf*h*m[4]/e1)
                    dep = wp.max(dep, R(0.0))
                S = S*(R(1.0) - R(3.0)*m[0]*dep/q)
                ep = ep + dep
        T = S + I*p
        sout[k] = vec7(T[0,0],T[1,1],T[2,2],T[0,1],T[1,2],T[0,2],ep)
        return T

    @wp.kernel(module="unique")
    def force10(conn: wp.array(dtype=idx10), Gi: wp.array(dtype=mat33), V0: wp.array(dtype=real), h0: wp.array(dtype=real),
                mat: wp.array(dtype=vec8), mid: wp.array(dtype=wp.int32),
                u: wp.array(dtype=vec3), v: wp.array(dtype=vec3), st: wp.array(dtype=vec7),
                f: wp.array(dtype=vec3), en: wp.array(dtype=real), dt: real, bbar: real, b1: real, b2: real):
        e = wp.tid()
        n = conn[e]; G = Gi[e]; m = mat[mid[e]]
        U = wp.matrix(shape=(10,3), dtype=real); Ve = wp.matrix(shape=(10,3), dtype=real)
        for a in range(10):
            U[a] = u[n[a]]; Ve[a] = v[n[a]]
        F_ = wp.matrix(shape=(4,9), dtype=real); L_ = wp.matrix(shape=(4,9), dtype=real); J_ = wp.vector(length=4, dtype=real)
        I = wp.identity(n=3, dtype=real)
        sj = R(0.0); st_ = R(0.0)
        for g in range(4):
            hu = wp.matrix(shape=(4,3), dtype=real); hv = wp.matrix(shape=(4,3), dtype=real)
            for i in range(4):
                Li = R(b_)
                if i == g: Li = R(a_)
                c = R(4.0)*Li - R(1.0)
                hu[i] = U[i]*c; hv[i] = Ve[i]*c
            for k in range(6):
                i = EI[k]; j = EJ[k]
                ci = R(4.0*b_); cj = R(4.0*b_)
                if j == g: ci = R(4.0*a_)
                if i == g: cj = R(4.0*a_)
                hu[i] += U[4+k]*ci; hu[j] += U[4+k]*cj
                hv[i] += Ve[4+k]*ci; hv[j] += Ve[4+k]*cj
            H = wp.matrix_from_cols(hu[1]-hu[0], hu[2]-hu[0], hu[3]-hu[0]) @ G
            Fd = wp.matrix_from_cols(hv[1]-hv[0], hv[2]-hv[0], hv[3]-hv[0]) @ G
            F = I + H
            Lg = Fd @ wp.inverse(F - Fd*(R(0.5)*dt))
            J = wp.determinant(F)
            J_[g] = J; sj += J; st_ += J*(Lg[0,0]+Lg[1,1]+Lg[2,2])
            for i in range(3):
                for j in range(3):
                    F_[g,3*i+j] = F[i,j]; L_[g,3*i+j] = Lg[i,j]
        tbar = st_/sj
        fo = wp.matrix(shape=(10,3), dtype=real)
        w = V0[e]*R(0.25); de = R(0.0)
        cs = wp.sqrt((m[1]+R(4.0/3.0)*m[0])/m[7]); hh = h0[e]
        for g in range(4):
            Lg = mat33(L_[g,0],L_[g,1],L_[g,2],L_[g,3],L_[g,4],L_[g,5],L_[g,6],L_[g,7],L_[g,8])
            F = mat33(F_[g,0],F_[g,1],F_[g,2],F_[g,3],F_[g,4],F_[g,5],F_[g,6],F_[g,7],F_[g,8])
            D = (Lg + wp.transpose(Lg))*R(0.5); W = (Lg - wp.transpose(Lg))*R(0.5)
            trd = D[0,0]+D[1,1]+D[2,2]
            tb = trd + bbar*(tbar - trd)          # bbar: 0 plain TET10, 1 mean dilatation (P2/P0)
            so = st[4*e+g]
            T = update(so, D, W, tb, dt, m, st, 4*e+g)
            q = R(0.0)
            if tb < R(0.0): q = m[7]*hh*(b2*b2*hh*tb*tb - b1*cs*tb)
            T = T - I*q
            de += w*J_[g]*R(0.5)*(wp.ddot(T + mat33(so[0],so[3],so[5],so[3],so[1],so[4],so[5],so[4],so[2]), D) - q*trd)*dt   # trapezoid
            P = T @ wp.transpose(wp.inverse(F)) * (J_[g]*w)
            PG = P @ wp.transpose(G)                       # columns = P.g_i, i=1..3
            t = wp.matrix(shape=(4,3), dtype=real)
            for i in range(3):
                t[1,i] = PG[i,0]; t[2,i] = PG[i,1]; t[3,i] = PG[i,2]
                t[0,i] = -(PG[i,0]+PG[i,1]+PG[i,2])
            for i in range(4):
                Li = R(b_)
                if i == g: Li = R(a_)
                fo[i] -= t[i]*(R(4.0)*Li-R(1.0))
            for k in range(6):
                i = EI[k]; j = EJ[k]
                ci = R(4.0*b_); cj = R(4.0*b_)
                if j == g: ci = R(4.0*a_)
                if i == g: cj = R(4.0*a_)
                fo[4+k] -= t[i]*ci + t[j]*cj
        en[e] += de
        for a in range(10):
            f[n[a]] += fo[a]

    @wp.kernel(module="unique")
    def vol4(conn: wp.array(dtype=wp.vec4i), Gi: wp.array(dtype=mat33), V0: wp.array(dtype=real),
             u: wp.array(dtype=vec3), v: wp.array(dtype=vec3), nv: wp.array(dtype=vec2), dt: real):
        e = wp.tid(); n = conn[e]; G = Gi[e]
        F = wp.identity(n=3,dtype=real) + wp.matrix_from_cols(u[n[1]]-u[n[0]],u[n[2]]-u[n[0]],u[n[3]]-u[n[0]])@G
        Fd = wp.matrix_from_cols(v[n[1]]-v[n[0]],v[n[2]]-v[n[0]],v[n[3]]-v[n[0]])@G
        J = wp.determinant(F)*V0[e]
        a = vec2(J*wp.trace(Fd@wp.inverse(F-Fd*(R(0.5)*dt))), J)
        for i in range(4): nv[n[i]] += a

    @wp.kernel(module="unique")
    def force4(conn: wp.array(dtype=wp.vec4i), Gi: wp.array(dtype=mat33), V0: wp.array(dtype=real), h0: wp.array(dtype=real),
               mat: wp.array(dtype=vec8), mid: wp.array(dtype=wp.int32), u: wp.array(dtype=vec3), v: wp.array(dtype=vec3),
               st: wp.array(dtype=vec7), f: wp.array(dtype=vec3), en: wp.array(dtype=real),
               nv: wp.array(dtype=vec2), dt: real, anp: int, b1: real, b2: real):
        e = wp.tid(); n = conn[e]; G = Gi[e]; m = mat[mid[e]]
        I = wp.identity(n=3,dtype=real)
        F = I + wp.matrix_from_cols(u[n[1]]-u[n[0]],u[n[2]]-u[n[0]],u[n[3]]-u[n[0]])@G
        Fd = wp.matrix_from_cols(v[n[1]]-v[n[0]],v[n[2]]-v[n[0]],v[n[3]]-v[n[0]])@G
        Lg = Fd@wp.inverse(F-Fd*(R(0.5)*dt))
        D = (Lg+wp.transpose(Lg))*R(0.5); W = (Lg-wp.transpose(Lg))*R(0.5)
        tb = wp.trace(D)
        if anp == 1:
            tb = R(0.0)
            for i in range(4): tb += R(0.25)*nv[n[i]][0]/nv[n[i]][1]
        so = st[e]
        T = update(so, D, W, tb, dt, m, st, e)
        q = R(0.0); hh = h0[e]
        if tb < R(0.0): q = m[7]*hh*(b2*b2*hh*tb*tb - b1*wp.sqrt((m[1]+R(4.0/3.0)*m[0])/m[7])*tb)
        T = T - I*q
        JV = wp.determinant(F)*V0[e]
        en[e] += JV*R(0.5)*(wp.ddot(T + mat33(so[0],so[3],so[5],so[3],so[1],so[4],so[5],so[4],so[2]), D) - q*wp.trace(D))*dt
        PG = T @ wp.transpose(wp.inverse(F)) @ wp.transpose(G) * JV
        t1 = vec3(PG[0,0],PG[1,0],PG[2,0]); t2 = vec3(PG[0,1],PG[1,1],PG[2,1]); t3 = vec3(PG[0,2],PG[1,2],PG[2,2])
        f[n[0]] += t1+t2+t3; f[n[1]] -= t1; f[n[2]] -= t2; f[n[3]] -= t3

    @wp.kernel(module="unique")
    def step(u: wp.array(dtype=vec3), v: wp.array(dtype=vec3), f: wp.array(dtype=vec3), im: wp.array(dtype=real),
             uc: wp.array(dtype=vec3), fix: wp.array(dtype=vec3), z0: wp.array(dtype=real), wall: int, dt: real, kahan: int):
        i = wp.tid()
        vn = wp.cw_mul(v[i] + f[i]*(im[i]*dt), fix[i])
        if wall == 1 and z0[i]+u[i][2]+vn[2]*dt < R(0.0):      # frictionless rigid wall at z=0
            vn = vec3(vn[0], vn[1], -(z0[i]+u[i][2])/dt)
        v[i] = vn
        d = vn*dt
        if kahan == 1:
            y = d - uc[i]; t = u[i] + y; uc[i] = (t - u[i]) - y; u[i] = t
        else:
            u[i] = u[i] + d
        f[i] = vec3(R(0.0),R(0.0),R(0.0))

    @wp.func
    def shrink(F: mat33):
        # bound on 1/(smallest stretch); 1e6 if inverted
        if wp.determinant(F) <= R(0.0): return R(1e6)
        A = wp.inverse(F); C = A@wp.transpose(A); C = C@C; C = C@C
        return wp.pow(wp.trace(C), R(0.125))

    @wp.kernel(module="unique")
    def dtel(conn: wp.array(dtype=wp.int32, ndim=2), Gi: wp.array(dtype=mat33), u: wp.array(dtype=vec3), dt0: wp.array(dtype=real), out: wp.array(dtype=real), t10: int):
        # stable step scaled by the smallest stretch at the Gauss points (T10) or in the element (T4)
        e = wp.tid(); I = wp.identity(n=3,dtype=real); s = R(1.0)
        if t10 == 0:
            n0 = conn[e,0]
            s = shrink(I + wp.matrix_from_cols(u[conn[e,1]]-u[n0],u[conn[e,2]]-u[n0],u[conn[e,3]]-u[n0])@Gi[e])
        else:
            for g in range(4):
                hu = wp.matrix(shape=(4,3), dtype=real)
                for i in range(4):
                    c = R(4.0*b_-1.0)
                    if i == g: c = R(4.0*a_-1.0)
                    hu[i] = u[conn[e,i]]*c
                for k in range(6):
                    i = EI[k]; j = EJ[k]; ci = R(4.0*b_); cj = R(4.0*b_); um = u[conn[e,4+k]]
                    if j == g: ci = R(4.0*a_)
                    if i == g: cj = R(4.0*a_)
                    hu[i] += um*ci; hu[j] += um*cj
                s = wp.max(s, shrink(I + wp.matrix_from_cols(hu[1]-hu[0], hu[2]-hu[0], hu[3]-hu[0]) @ Gi[e]))
        wp.atomic_min(out, 0, dt0[e]/s)
    return dict(vec3=vec3, mat33=mat33, vec7=vec7, vec8=vec8, idx10=idx10, force10=force10, force4=force4, vol4=vol4, step=step, dtel=dtel)

_cache = {}
class Solver:
    def __init__(s, X, conn, mats, mid=None, real=wp.float32, v0=None, fix=None, wall=False, cure=True, kahan=True,
                 b1=0.06, b2=1.2, device="cpu", cfl=0.9, dt=None):
        """mats: list of dict(E,nu,rho,A,B,n,C). fix: (nn,3) with 0 where a dof is held."""
        if real not in _cache: _cache[real] = make(real)
        k = s.k = _cache[real]; s.R = real; s.dev = device; s.t10 = conn.shape[1] == 10
        nn, ne = len(X), len(conn); s.nn, s.ne = nn, ne
        Dm = np.stack([X[conn[:,i]]-X[conn[:,0]] for i in (1,2,3)], 2)
        V = np.linalg.det(Dm)/6; assert (V > 0).all(); Gi = np.linalg.inv(Dm); s.V = V
        mid = np.zeros(ne, int) if mid is None else mid
        rho = np.array([m['rho'] for m in mats])[mid]
        M = np.zeros(nn)
        if s.t10:
            for a in range(10): np.add.at(M, conn[:,a], rho*V*(1/36 if a < 4 else 4/27))       # HRZ lumping
        else:
            for a in range(4): np.add.at(M, conn[:,a], rho*V/4)
        s.M = M
        g = np.concatenate([-Gi.sum(1, keepdims=True), Gi], 1)
        alt = 1/np.linalg.norm(g, axis=2).max(1)                    # smallest height
        mm = []
        for m in mats:
            G = m['E']/2/(1+m['nu']); K = m['E']/3/(1-2*m['nu'])
            mm.append([G, K, m.get('A',0), m.get('B',0), m.get('n',1), m.get('C',0), m.get('r0',1.0), m['rho']])
        A = lambda x, t, **kw: wp.array(np.asarray(x), dtype=t, device=device, **kw)
        s.dt0 = stable_dt(conn, g, V, mats, mid) if dt is None else np.full(ne, dt)
        s.conn = A(conn.astype(np.int32), k['idx10'] if s.t10 else wp.vec4i)
        s.conn2 = A(conn.astype(np.int32), wp.int32, ndim=2)
        s.Gi = A(Gi, k['mat33']); s.V0 = A(V, real); s.h0 = A(alt*(0.5 if s.t10 else 1), real)
        s.mat = A(mm, k['vec8']); s.mid = A(mid.astype(np.int32), wp.int32)
        z = lambda n, t: wp.zeros(n, dtype=t, device=device)
        s.u = z(nn, k['vec3']); s.uc = z(nn, k['vec3']); s.f = z(nn, k['vec3'])
        s.v = A(np.zeros((nn,3)) if v0 is None else v0, k['vec3'])
        s.fix = A(np.ones((nn,3)) if fix is None else fix, k['vec3']); s.z0 = A(X[:,2], real)
        s.im = A(1/M, real); s.st = z(ne*(4 if s.t10 else 1), k['vec7']); s.en = z(ne, real)
        s.nv = z(nn, wp.types.vector(2, real)); s.dtb = z(1, real); s.dte = A(s.dt0, real)
        s.wall = int(wall); s.cure = float(cure); s.kahan = int(kahan); s.b1, s.b2 = b1, b2; s.cfl = cfl
        s.t = 0.; s.n = 0; s.fixdt = dt; s.dt = dt or cfl*s.dt0.min()
    def advance(s, nstep, adapt=10):
        k = s.k; R = s.R; L = lambda kn, n, a: wp.launch(k[kn], dim=n, inputs=a, device=s.dev)
        for _ in range(nstep):
            if not s.fixdt and s.n % adapt == 0:
                s.dtb.fill_(1e30); L('dtel', s.ne, [s.conn2, s.Gi, s.u, s.dte, s.dtb, int(s.t10)]); s.dt = s.cfl*float(s.dtb.numpy()[0])
            dt = R(s.dt)
            L('step', s.nn, [s.u, s.v, s.f, s.im, s.uc, s.fix, s.z0, s.wall, dt, s.kahan])
            if s.t10:
                L('force10', s.ne, [s.conn, s.Gi, s.V0, s.h0, s.mat, s.mid, s.u, s.v, s.st, s.f, s.en, dt, R(s.cure), R(s.b1), R(s.b2)])
            else:
                if s.cure:
                    s.nv.zero_(); L('vol4', s.ne, [s.conn, s.Gi, s.V0, s.u, s.v, s.nv, dt])
                L('force4', s.ne, [s.conn, s.Gi, s.V0, s.h0, s.mat, s.mid, s.u, s.v, s.st, s.f, s.en, s.nv, dt, int(s.cure > 0), R(s.b1), R(s.b2)])
            s.t += s.dt; s.n += 1
    def ke(s): v = s.v.numpy().astype(float); return .5*(s.M[:,None]*v*v).sum()
    def ie(s): return s.en.numpy().astype(float).sum()

def stable_dt(conn, g, V, mats, mid):
    """2/omega_max per element (upper bound on the assembled frequency), elastic."""
    ne, nn = conn.shape; out = np.zeros(ne)
    a, b = 0.58541019662496845446, 0.13819660112501051518
    for c0 in range(0, ne, 4000):
        sl = slice(c0, c0+4000); gg = g[sl]; n = len(gg); K = np.zeros((n, 3*nn, 3*nn))
        E = np.array([m['E'] for m in mats])[mid[sl]]; nu = np.array([m['nu'] for m in mats])[mid[sl]]; rho = np.array([m['rho'] for m in mats])[mid[sl]]
        mu = E/2/(1+nu); lam = E*nu/(1+nu)/(1-2*nu)
        gps = range(4) if nn == 10 else [None]
        for q in gps:
            if q is None: dN = gg
            else:
                L = np.full(4, b); L[q] = a
                dN = np.concatenate([gg*(4*L-1)[None,:,None], np.stack([4*(L[j]*gg[:,i]+L[i]*gg[:,j]) for i,j in E10], 1)], 1)
            w = V[sl]/len(gps)
            dd = np.einsum('eai,ebi->eab', dN, dN); T = np.einsum('eai,ebj->eaibj', dN, dN)
            k = lam[:,None,None,None,None]*T + mu[:,None,None,None,None]*(T.transpose(0,1,4,3,2) + np.einsum('eab,ij->eaibj', dd, np.eye(3)))
            K += (k*w[:,None,None,None,None]).reshape(n, 3*nn, 3*nn)
        ml = np.array([1/36]*4+[4/27]*6 if nn == 10 else [.25]*4)
        m = (rho*V[sl])[:,None]*np.repeat(ml, 3)[None]
        s = 1/np.sqrt(m); out[sl] = 2/np.sqrt(np.linalg.eigvalsh(K*s[:,:,None]*s[:,None,:])[:,-1])
    return out

def mesh(build, h):
    """gmsh: build(occ) makes the solid; returns linear tets."""
    import gmsh
    gmsh.initialize(interruptible=False); gmsh.option.setNumber("General.Terminal", 0)
    build(gmsh.model.occ); gmsh.model.occ.synchronize()
    gmsh.option.setNumber("Mesh.MeshSizeMax", h); gmsh.option.setNumber("Mesh.MeshSizeMin", h)
    gmsh.option.setNumber("Mesh.Optimize", 1); gmsh.option.setNumber("Mesh.OptimizeNetgen", 1)
    gmsh.model.mesh.generate(3)
    t, x, _ = gmsh.model.mesh.getNodes(); x = x.reshape(-1,3)
    et, _, en = gmsh.model.mesh.getElements(3); c = en[list(et).index(4)].reshape(-1,4)
    m = np.zeros(int(t.max())+1, int); m[t.astype(int)] = np.arange(len(t)); c = m[c.astype(int)]
    gmsh.finalize()
    u, inv = np.unique(c, return_inverse=True); X = x[u]; c = inv.reshape(-1,4)
    vol = np.linalg.det(np.stack([X[c[:,i]]-X[c[:,0]] for i in (1,2,3)], 2)); c[vol < 0] = c[vol < 0][:, [0,2,1,3]]
    return X, c

def to_t10(X, c):
    ed = np.concatenate([np.sort(c[:, list(e)], 1) for e in E10]); u, inv = np.unique(ed, axis=0, return_inverse=True)
    mid = inv.reshape(6, -1).T + len(X)
    return np.concatenate([X, X[u].mean(1)]), np.concatenate([c, mid], 1)

def reorder(X, c):
    """RCM node order, elements sorted by lowest node: cache locality, matters on CPU and GPU."""
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import reverse_cuthill_mckee as rcm
    n = c.shape[1]; i = np.repeat(c, n, 1).ravel(); j = np.tile(c, (1,n)).ravel()
    p = rcm(coo_matrix((np.ones(len(i)), (i,j)), shape=(len(X),)*2).tocsr(), True); q = np.empty_like(p); q[p] = np.arange(len(p))
    c = q[c]; return X[p], c[np.argsort(c.min(1), kind='stable')]
