"""Checks of loads.py. python tests/test_loads.py [group ...] with groups: held refuse springs slip floor damp model f32 (all: 2 min). Prints numbers and PASS/FAIL.

The decks are written here, run with OpenCourant (if it is installed; results are cached in SCRATCH) and with our solver.
Elements are tiny local kernels: a 4-node tet (small strain, total Lagrangian) and a one-point layered shell."""
import os, sys, glob, csv, subprocess, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, warp as wp
wp.config.quiet = True
from scipy.optimize import least_squares
import core, deck as dk, loads as L

OC = os.environ.get("OC_DIR", "/tmp/w/1/rel/lin/OpenCourant"); SCRATCH = os.environ.get("SCRATCH", "/tmp/s/loads")
bad = []


def check(name, a, ref, tol, rel=True):
    a, ref = float(a), float(ref); e = abs(a - ref) / (abs(ref) if rel and ref else 1); ok = e <= tol
    print(f"  {'PASS' if ok else 'FAIL'} {name:58s} {a:14.7g}  ref {ref:14.7g}  {'rel' if rel and ref else 'abs'} {e:.1e} (<{tol:g})")
    if not ok: bad.append(name)
    return ok


# ------------------------------------------------------------------ deck writer
i10 = lambda *a: "".join("%10d" % x for x in a) + "\n"
g20 = lambda *a: "".join("%20.12g" % x for x in a) + "\n"


class Deck:
    def __init__(s): s.X, s.b, s.ne, s.ng, s.nf = [], [], 0, 0, 0; s.th = []
    def node(s, *x): s.X.append(x); return len(s.X)
    def add(s, t): s.b.append(t)
    def group(s, ids): s.ng += 1; s.add(f"/GRNOD/NODE/{s.ng}\ng\n" + "".join(i10(*ids[k:k + 10]) for k in range(0, len(ids), 10))); return s.ng
    def func(s, xy): s.nf += 1; s.add(f"/FUNCT/{s.nf}\nf\n" + "".join(g20(*p) for p in xy)); return s.nf
    def bcs(s, ids, tr, rot="000"): g = s.group(ids); s.add(f"/BCS/{g}\nb\n   {tr} {rot}" + i10(0, g))
    def admas(s, ty, m, ids): g = s.group(ids); s.add(f"/ADMAS/{ty}/{g}\nm\n" + "%20.12g%10d\n" % (m, g))
    def inivel(s, v, ids): g = s.group(ids); s.add(f"/INIVEL/TRA/{g}\nv\n" + g20(*v)[:-1] + i10(g, 0))
    def cload(s, f, d, ids, scale=1., ax=1., sens=0): g = s.group(ids); s.add(f"/CLOAD/{g}\nc\n%10d%10s" % (f, d) + i10(0, sens, g, 0)[:-1] + g20(ax, scale))
    def sensor(s, i, t0): s.add(f"/SENSOR/TIME/{i}\ns\n" + g20(t0) + g20(1e30))
    def part(s, i, prop, mat): s.add(f"/PART/{i}\np\n" + i10(prop, mat, 0))
    def law2(s, i, rho, E, nu): s.add(f"/MAT/PLAS_JOHNS/{i}\nm\n" + g20(rho) + g20(E, nu)[:-1] + i10(0, 0) + g20(1e10, 0, 1, 0, 0) + g20(0, 0)[:-1] + i10(0, 0) + g20(0, 0, 0, 0))
    def law70(s, i, rho, E, nu, f):
        s.add(f"/MAT/LAW70/{i}\nm\n" + g20(rho) + g20(E, nu, E, 0)[:-1] + i10(0) + g20(0)[:-1] + i10(0, 1, 0, 4)[:-1] + g20(1, 1) + "%10d%20.12g%20.12g\n" % (f, 0, 1))
    def law27(s, i, rho, E, nu): s.add(f"/MAT/PLAS_BRIT/{i}\nm\n" + g20(rho) + g20(E, nu) + g20(1e6, 0, 1, 0, 0) + g20(0, 0)[:-1] + i10(0, 0) + 2 * g20(1e20, 1.1e20, .999, 1.2e20))
    def solid(s, i, itet10=0): s.add(f"/PROP/SOLID/{i}\np\n" + i10(0, 0, 0, 0, itet10, 0, 0, 0) + g20(1e-20, 1e-20, 0, 0, 0) + g20(0, 0, 0, 0, 0) + i10(0, 0, 0))
    def sandwich(s, i, lay):
        t = sum(l[0] for l in lay); s.add(f"/PROP/SH_SANDW/{i}\np\n" + i10(24, 0, 0, 0) + g20(0, 0, 0, 0, 0) + i10(len(lay), 1)[:-1] + g20(t, 0) + g20(1, 0, 0)[:-1] + i10(0, 0, 1, 0)
                                          + "".join(g20(0, a, z)[:-1] + i10(m, 0) for a, z, m in lay))
    def spring(s, i, dof, mass=0., inertia=0., sens=0, isflag=0):
        """dof: {0..5: (K, C, function, A, Ascale, H)}"""
        t = f"/PROP/SPR_GENE/{i}\np\n" + g20(mass, inertia)[:-1] + i10(0, sens, isflag, 0, 0, 0)
        for j in range(6):
            K, C, f, A, q, H = (tuple(dof.get(j, ())) + (0, 0, 0, 0, 0, 0)[len(dof.get(j, ())):])
            t += g20(K, C, A, 0, 0) + i10(f, H, 0, 0, 0)[:-1] + g20(0, 0) + g20(0, 0, q, 0)
        s.add(t + "%10d%20.12g\n" % (0, 0)); s.part(i, i, 0)
    def el(s, kind, part, rows):
        t = f"/{kind}/{part}\n"
        for r in rows:
            s.ne += 1; t += i10(s.ne, *r) if kind != "TETRA10" else i10(s.ne) + i10(*r)
        s.add(t)
    def damp(s, i, z, parts, lo=500., hi=3000.): s.add(f"/GRPART/PART/{i}\ng\n" + i10(*parts) + f"/DAMP/FREQUENCY_RANGE/{i}\nd\n" + g20(z)[:-1] + " " * 20 + i10(i)[:-1] + " " * 10 + g20(0, 1e30) + g20(lo, hi))
    def wall(s, i, slide, fric, grp, p=(0, 0, 0), n=(0, 0, 1), dist=0.):
        s.add(f"/RWALL/PLANE/{i}\nw\n" + i10(0, slide, grp, 0) + g20(dist, fric, 0) + g20(*p) + g20(*(np.array(p) + n)))

    def write(s, name, tend, tout, dt=0., th=(), extra=""):
        """th: node numbers to record."""
        os.makedirs(f"{SCRATCH}/{name}", exist_ok=True); p = f"{SCRATCH}/{name}/{name}_0000.rad"
        u = "".join("%20s" % x for x in ("Mg", "mm", "s")) + "\n"
        t = f"#RADIOSS STARTER\n/BEGIN\n{name}\n      2026         0\n" + u + u + "".join(s.b)
        t += "/NODE\n" + "".join("%10d" % (i + 1) + g20(*x) for i, x in enumerate(s.X))
        if th: t += "/TH/NODE/1\nn\nVX        VY        VZ        VRX       VRY       VRZ\n" + "".join(i10(n, 0) for n in th)
        e = f"/RUN/{name}/1\n{tend:g}\n/PRINT/-1000\n/DT/NODA/CST/0\n{0.9:20g}{dt:20g}\n/TFILE/0\n{tout:g}\n/END\n"; t += extra + "/END\n"
        same = os.path.exists(p) and open(p).read() == t and open(p.replace("_0000", "_0001")).read() == e
        open(p, "w").write(t); open(p.replace("_0000", "_0001"), "w").write(e); s.path, s.name, s.same = p, name, same
        return p


def oc_run(D):
    """OpenCourant on the same deck: {column name: values}, or None if it is not here."""
    d, n = os.path.dirname(D.path), D.name; fs = glob.glob(f"{d}/{n}T01*.csv")
    if not (D.same and fs):
        if not os.path.isdir(OC): print("  (no OpenCourant here, comparison skipped)"); return None
        for f in fs + glob.glob(f"{d}/{n}T01"): os.remove(f)
        env = dict(os.environ, RAD_CFG_PATH=OC + "/hm_cfg_files", RAD_H3D_PATH=OC + "/extlib/h3d/lib/linux64", OMP_NUM_THREADS="1", KMP_STACKSIZE="400m",
                   LD_LIBRARY_PATH=OC + "/extlib/hm_reader/linux64:" + OC + "/extlib/h3d/lib/linux64")
        for a in (["starter_linux64_gf", "-i", f"{n}_0000.rad", "-np", "1"], ["engine_linux64_gf", "-i", f"{n}_0001.rad", "-nt", "1"], ["th_to_csv_linux64_gf", f"{n}T01"]):
            subprocess.run([f"{OC}/exec/{a[0]}"] + a[1:], cwd=d, env=env, capture_output=True, timeout=300)
        fs = glob.glob(f"{d}/{n}T01*.csv")
        if not fs:
            q = open(f"{d}/{n}_0000.out", errors="replace").read(); i = q.find("ERROR ID"); raise RuntimeError("OpenCourant failed: " + q[max(0, i - 200):i + 800])
    h = next(csv.reader(open(fs[0]))); a = np.genfromtxt(fs[0], delimiter=",", skip_header=1); return {k.strip(): a[:, i] for i, k in enumerate(h)}


# ------------------------------------------------------------------ test elements
_el = {}


def elements(real):
    if real in _el: return _el[real]
    T = core.types(real); R = real; vec3, mat33 = T.vec3, T.mat33; K = L.make(real); vec6, mat36 = K.vec6, K.mat36; mat43 = wp.types.matrix((4, 3), real)
    damp_solid, damp_shell, damp_sum, damp_work = K.damp_solid, K.damp_shell, K.damp_sum, K.damp_work

    @wp.kernel(module="unique")
    def tet(con: wp.array(dtype=wp.vec4i), B: wp.array(dtype=mat43), V: wp.array(dtype=real), E: wp.array(dtype=real), nu: wp.array(dtype=real), et: wp.array(dtype=real),
            slot: wp.array(dtype=int), dec: wp.array(dtype=vec3), gain: wp.array(dtype=vec3), H: wp.array(dtype=mat36),
            u: wp.array(dtype=vec3), v: wp.array(dtype=vec3), dt: real, f: wp.array(dtype=vec3), k: wp.array(dtype=real), ie: wp.array(dtype=real), loss: wp.array(dtype=real)):
        e = wp.tid(); c = con[e]; g0 = mat33(); Lv = mat33(); b = B[e]; s = R(0.0)
        for i in range(4):
            g = vec3(b[i, 0], b[i, 1], b[i, 2]); s = wp.max(s, wp.dot(g, g))
            if i > 0: g0 = g0 + wp.outer(u[c[i]] - u[c[0]], g); Lv = Lv + wp.outer(v[c[i]] - v[c[0]], g)
        F = g0 + wp.identity(3, real); e2 = (g0 + wp.transpose(g0) + wp.transpose(g0) * g0) * R(0.5)     # never F'F - 1: that loses single precision
        G = E[e] / (R(2.0) + R(2.0) * nu[e]); la = E[e] * nu[e] / ((R(1.0) + nu[e]) * (R(1.0) - R(2.0) * nu[e]))
        S = (wp.identity(3, real) * (la * wp.trace(e2)) + e2 * (R(2.0) * G)) * et[e]; ie[e] = R(0.5) * V[e] * wp.ddot(S, e2); P = F * S
        if slot[e] >= 0:
            D = vec6(Lv[0, 0], Lv[1, 1], Lv[2, 2], R(0.5) * (Lv[0, 1] + Lv[1, 0]), R(0.5) * (Lv[1, 2] + Lv[2, 1]), R(0.5) * (Lv[2, 0] + Lv[0, 2]))
            h = damp_solid(H[e], D, G, E[e], et[e], dec[slot[e]], gain[slot[e]]); q = damp_sum(h)
            loss[e] = loss[e] + damp_work(H[e], h, D) * V[e] * dt; H[e] = h; P = P + mat33(q[0], q[3], q[5], q[3], q[1], q[4], q[5], q[4], q[2])
        for i in range(4):
            g = vec3(b[i, 0], b[i, 1], b[i, 2]); f[c[i]] -= P * g * V[e]; k[c[i]] += V[e] * R(0.5) * (la + R(2.0) * G) * s          # as OpenCourant's TETRA4

    @wp.kernel(module="unique")
    def shell(con: wp.array(dtype=wp.vec4i), B: wp.array(dtype=mat43), A: wp.array(dtype=real), nl: int, lay: wp.array(dtype=T.vec4), slot: wp.array(dtype=int),
              dec: wp.array(dtype=vec3), gain: wp.array(dtype=vec3), H: wp.array(dtype=mat36), sig: wp.array(dtype=vec6),
              v: wp.array(dtype=vec3), w: wp.array(dtype=vec3), dt: real, f: wp.array(dtype=vec3), mo: wp.array(dtype=vec3)):
        # flat in the xy plane; lay = (E, nu, thickness, z); shear strains in D as tensor components
        e = wp.tid(); c = con[e]; b = B[e]; Lv = mat33(); W = mat33(); wa = vec3()
        for i in range(4):
            g = vec3(b[i, 0], b[i, 1], R(0.0)); Lv = Lv + wp.outer(v[c[i]], g); W = W + wp.outer(w[c[i]], g); wa = wa + w[c[i]] * R(0.25)
        N = vec6(); M = vec6()
        for l in range(nl):
            y = lay[l]; z = y[3]; q = y[0] / (R(1.0) - y[1] * y[1]); G = y[0] / (R(2.0) + R(2.0) * y[1]); p = e * nl + l
            D = vec6(Lv[0, 0] + z * W[1, 0], Lv[1, 1] - z * W[0, 1], R(0.0), R(0.5) * (Lv[0, 1] + Lv[1, 0] + z * (W[1, 1] - W[0, 0])),
                     R(0.5) * (Lv[2, 1] - wa[0]), R(0.5) * (Lv[2, 0] + wa[1]))
            s = sig[p]; s = s + vec6(q * (D[0] + y[1] * D[1]), q * (D[1] + y[1] * D[0]), R(0.0), R(2.0) * G * D[3], R(5.0 / 3.0) * G * D[4], R(5.0 / 3.0) * G * D[5]) * dt; sig[p] = s
            if slot[e] >= 0:
                H[p] = damp_shell(H[p], D, G, y[0], R(1.0), dec[slot[e]], gain[slot[e]]); s = s + damp_sum(H[p])
            N = N + s * (y[2] * A[e]); M = M + s * (y[2] * z * A[e])
        for i in range(4):
            x = b[i, 0]; y2 = b[i, 1]; o = R(0.25)
            f[c[i]] -= vec3(N[0] * x + N[3] * y2, N[3] * x + N[1] * y2, N[5] * x + N[4] * y2)
            mo[c[i]] -= vec3(-M[3] * x - M[1] * y2 - o * N[4], M[0] * x + M[3] * y2 + o * N[5], R(0.0))
    _el[real] = (tet, shell, mat43); return _el[real]


class Tets(core.Part):
    def __init__(s, d, st, et={}):
        s.d, s.n = d, len(d.t4); s.tet, _, m43 = elements(st.real); c = d.t4; X = d.X[c]; J = np.stack([X[:, i] - X[:, 0] for i in (1, 2, 3)], 1)
        s.V = np.linalg.det(J) / 6; G = np.linalg.inv(J).transpose(0, 2, 1); B = np.concatenate([-G.sum(1, keepdims=True), G], 1); mat = [d.mats[d.parts[p].mat] for p in d.t4_part]
        s.rho = np.array([m.rho for m in mat]); r = lambda a: st.arr(np.asarray(a, st.T.np), st.real); damp = getattr(st, "damp", None)
        slot = damp.slot(d.t4_part) if damp else np.full(s.n, -1); z = st.zeros(1, st.T.vec3)
        s.H, s.ie, s.loss = st.zeros(s.n, L.make(st.real).mat36), st.zeros(s.n, st.real), st.zeros(s.n, st.real)
        s.a = [st.arr(c, wp.vec4i), st.arr(B.astype(st.T.np), m43), r(s.V), r([m.E for m in mat]), r([m.nu for m in mat]), r([et.get(p, 1.) for p in d.t4_part]), st.arr(slot, wp.int32),
               damp.dec if damp else z, damp.gain if damp else z, s.H]
    def mass(s, st): np.add.at(st.m_np, s.d.t4, (s.rho * s.V / 4)[:, None])
    def forces(s, st, t, dt): wp.launch(s.tet, s.n, s.a + [st.u, st.v, st.real(dt), st.f, st.k, s.ie, s.loss], device=st.device)
    def energy(s, st): return {"internal": s.ie.numpy().sum(dtype=float), "damping": s.loss.numpy().sum(dtype=float)}


class Shells1(core.Part):
    def __init__(s, d, st):
        s.d, s.n = d, len(d.sh4); _, s.sh, m43 = elements(st.real); c = d.sh4; X = d.X[c]; p = d.props[d.parts[d.sh4_part[0]].prop]; s.p = p
        assert all(d.parts[q].prop == d.parts[d.sh4_part[0]].prop for q in d.sh4_part)
        a, b = X[:, 2] - X[:, 0], X[:, 3] - X[:, 1]; A = 0.5 * (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]); s.A = A
        B = np.zeros((s.n, 4, 3)); B[:, 0, 0], B[:, 1, 0] = -b[:, 1], a[:, 1]; B[:, 0, 1], B[:, 1, 1] = b[:, 0], -a[:, 0]; B[:, 2], B[:, 3] = -B[:, 0], -B[:, 1]; B /= -2 * A[:, None, None]
        lay = np.array([(d.mats[l.mat].E, d.mats[l.mat].nu, l.t, l.z) for l in p.layers]); s.mA = sum(d.mats[l.mat].rho * l.t for l in p.layers); nl = len(lay)
        slot = st.damp.slot(d.sh4_part); K = L.make(st.real)
        s.a = [st.arr(c, wp.vec4i), st.arr(B.astype(st.T.np), m43), st.arr(A.astype(st.T.np), st.real), nl, st.arr(lay.astype(st.T.np), st.T.vec4), st.arr(slot, wp.int32),
               st.damp.dec, st.damp.gain, st.zeros(s.n * nl, K.mat36), st.zeros(s.n * nl, K.vec6)]
    def mass(s, st):
        m = s.mA * s.A / 4; np.add.at(st.m_np, s.d.sh4, m[:, None]); np.add.at(st.j_np, s.d.sh4, (m * (s.A / 12 + s.p.thick ** 2 / 12))[:, None])
    def forces(s, st, t, dt): wp.launch(s.sh, s.n, s.a + [st.v, st.w, st.real(dt), st.f, st.mo], device=st.device)


KUHN = [(0, 1, 3, 7), (0, 3, 2, 7), (0, 2, 6, 7), (0, 6, 4, 7), (0, 4, 5, 7), (0, 5, 1, 7)]


def box(D, org, size, n):
    """nodes and tets of a box; returns node array [i, j, k] and tets"""
    N = np.zeros([q + 1 for q in n], int)
    for i in np.ndindex(*N.shape): N[i] = D.node(*(np.array(org) + np.array(size) * i / n))
    T = []
    for i in np.ndindex(*n):
        c = [N[i[0] + (b & 1), i[1] + (b >> 1 & 1), i[2] + (b >> 2 & 1)] for b in range(8)]
        for t in KUHN: T.append([c[t[0]], c[t[1]], c[t[2]], c[t[3]]])
    X = np.array(D.X)[np.array(T) - 1]; neg = np.einsum("ij,ij->i", np.cross(X[:, 1] - X[:, 0], X[:, 2] - X[:, 0]), X[:, 3] - X[:, 0]) < 0
    T = np.array(T); T[neg] = T[neg][:, [0, 2, 1, 3]]; return N, T.tolist()


def ours(D, parts, tend, every, nodes, real=wp.float64, dt=None, opts={}):
    """runs our solver on the deck; returns times, v, w of the nodes at every `every`-th step, the Sim and its log"""
    d = dk.read(D.path); st = core.State(d.X, real, "cpu"); P = [p(d, st, **opts.get(p, {})) for p in parts]; S = core.Sim(st, P, dtmax=dt)
    t, v, w = [], [], []; S.E = []; ix = np.array(nodes) - 1
    while st.t < tend:
        if st.n % every == 0: t.append(st.t); v.append(st.v.numpy()[ix].copy()); w.append(st.w.numpy()[ix].copy())
        log = st.n % every == 0; S.step()
        if log: S.E.append({k: x for p in P for k, x in p.energy(st).items()})     # after the forces at time t[-1]
    return np.array(t), np.array(v, float), np.array(w, float), S


def fit(t, x, f0, t0, t1):
    """damping ratio and undamped frequency of x = exp(-z W t) (a cos + b sin) + c"""
    s = (t >= t0) & (t <= t1); t = t[s] - t0; x = x[s] / abs(x[s]).max()
    def lin(p):
        W, z = p[0] * 2 * np.pi * f0, p[1]; q = W * np.sqrt(1 - z * z); e = np.exp(-z * W * t); A = np.stack([e * np.cos(q * t), e * np.sin(q * t), np.ones(len(t))], 1)
        return A @ np.linalg.lstsq(A, x, rcond=None)[0] - x
    r = min((least_squares(lin, (a, .02), x_scale=(.01, .001)) for a in (.95, 1., 1.05, 1.1, 1.2)), key=lambda q: q.cost); return r.x[1], r.x[0] * f0


# ------------------------------------------------------------------ groups
def held():
    print("held nodes, added mass, initial velocity, point loads (float64)")
    D = Deck(); n = [D.node(i, 0, 0) for i in range(6)]; m = 1e-5; J = 2e-6
    D.admas(0, m, n); D.admas(1, 6 * m, n); D.spring(1, {}, 0., 2 * J); D.el("SPRING", 1, [(n[2], n[3])])
    D.bcs([n[0]], "111", "111"); D.bcs([n[1]], "010"); D.bcs([n[2]], "111", "000"); D.inivel((10, 20, 30), n)
    f = D.func([(0, 0), (1e-3, 1), (2e-3, 1)]); D.sensor(1, 1e-3)
    D.cload(f, "X", n, .5); D.cload(f, "YY", [n[2], n[3]], .2); D.cload(f, "Z", [n[4]], 3., ax=2., sens=1); D.path = D.write("held", 4e-3, 1e-3)
    t, v, w, S = ours(D, [L.AddedMass, L.InitialVelocity, L.Springs, L.PointLoads, L.Held], 4e-3, 1, n, dt=1e-6); st = S.st; T = st.t
    M = 2 * m; I = lambda T: T - 5e-4                                                 # time integral of the ramp
    check("mass: type 0 plus type 1", st.m.numpy()[4], M, 1e-12); V = st.v.numpy(); W = st.w.numpy(); T -= .5 * st.dt
    check("111 111: speed", abs(V[0]).sum(), 0, 0, False); check("010: vy", V[1, 1], 0, 0, False); check("010: vx", V[1, 0], 10 + .5 * I(T) / M, 1e-5)
    check("111 000: speed", abs(V[2]).sum(), 0, 0, False); check("111 000 still turns under the moment", W[2, 1], .2 * I(T) / J, 1e-5)
    z = T - 1e-3; check("sensor delay, time and force scale", V[4, 2], 30 + 3 * (z * z / 4e-3 if z < 2e-3 else z - 1e-3) / M, 1e-4)
    ke = .5 * (st.m.numpy()[:, None] * V ** 2).sum() + .5 * (st.j.numpy()[:, None] * W ** 2).sum(); k0 = .5 * M * 1400 * 3 + .5 * M * 1000
    check("work of the loads = kinetic energy gained", S.parts[3].energy(st)["loads"], ke - k0, 2e-3)


def springs():
    print("springs (float64)"); m = 1e-4; K = m * (2 * np.pi * 1000) ** 2; z = .05; C = 2 * z * np.sqrt(K * m)
    D = Deck(); N = []; tend = 5e-3
    def pair(prop, dx, v=None, hold="000", mass=m):
        a, b = D.node(0, 10 * len(N), 0), D.node(dx[0], 10 * len(N) + dx[1], dx[2]); D.bcs([a], "111", "111"); D.admas(0, mass, [a, b])
        if v: D.inivel(v, [b])
        if hold != "000": D.bcs([b], hold)
        D.el("SPRING", prop, [(a, b)]); N.append(b)
    D.sensor(9, 1e-3)
    D.spring(1, {0: (K, C)}, 1e-9, 1e-9); pair(1, (0, 0, 0), (100, 0, 0))
    D.spring(7, {0: (2 * m * (.9 / 2e-6) ** 2,)}, 0, 1e-9); pair(7, (0, 0, 0), None); N.pop()                                     # only sets the time step: 2e-6
    f1 = D.func([(-1., -3 * K), (0, 0), (1., K)]); D.spring(2, {0: (0, 0, f1)}, 1e-9, 1e-9); pair(2, (3, 0, 0), (100, 0, 0))            # stiffer in compression
    f2 = D.func([(-1.04, -40), (-.04, -40), (-.03, 0), (.97, 4 * K)]); D.spring(3, {2: (4 * K, C, f2)}, 1e-9, 1e-9, sens=9); pair(3, (0, 0, 2), (0, 0, 20.))   # screw: preload from 1 ms
    D.spring(4, {1: (K, C)}, 1e-9, 1e-9, sens=9, isflag=2); pair(4, (0, 0, 0), (0, 20., 0))
    J = 1e-5; Kr = J * (2 * np.pi * 1000) ** 2; D.spring(5, {4: (Kr, 2 * z * np.sqrt(Kr * J))}, 1e-9, 2 * J); pair(5, (0, 0, 0))
    p = D.func([(0, 0), (5e-5, 1), (1e-4, 0), (1, 0)]); D.cload(p, "YY", [N[-1]], 10.)
    a, b = D.node(50, 0, 0), D.node(54, 2, -1); D.admas(0, m, [a]); D.admas(0, 2 * m, [b]); D.inivel((30, -20, 10), [b])                # two free nodes, six directions
    D.spring(6, {0: (K, C), 1: (.5 * K, .5 * C), 2: (0, 2 * C, f1, .7, 2.), 3: (Kr, 0), 4: (2 * Kr, 0), 5: (0, 1e-4)}, 1e-5, 2 * J); D.el("SPRING", 6, [(a, b)]); N += [a, b]
    D.cload(p, "XX", [b], 8.); D.cload(p, "YY", [a], -5.); D.cload(p, "ZZ", [b], 5.); D.write("springs", tend, 1e-5, th=N)
    t, v, w, S = ours(D, [L.AddedMass, L.InitialVelocity, L.Springs, L.PointLoads, L.Held], tend, 1, N); st = S.st; dt = st.dt; M = st.m.numpy()
    fz, ff = fit(t, v[:, 0, 0], 1000, 0, tend); check("K, C: damping ratio", fz, z, 1e-2); check("K, C: frequency", ff, 1000, 2e-3)
    x = v[:, 1, 0]; up = t[1:][(x[:-1] < 0) & (x[1:] >= 0)]; check("table 1:3, period", np.diff(up).mean(), np.pi * np.sqrt(m / K) * (1 + 1 / np.sqrt(3)), 2e-3)
    x = v[:, 2, 2]; i = np.searchsorted(t, 1e-3); check("sensor: free before 1 ms", x[i - 2], 20, 1e-12)
    d = 20e-3; i = np.searchsorted(t, 1.02e-3); check("sensor: preload force from start length, at 20 us", (x[i] - x[i - 2]) / (t[i] - t[i - 2]) * M[N[2] - 1], -K * 4 * (d + .03) - C * x[i], 3e-1)
    x = v[:, 3, 1]; i = np.searchsorted(t, 1e-3); q = t >= 1e-3; check("sensor, Isflag 2: swings about the length at 1 ms", x[i + 1], 20, .05)
    fz, ff = fit(t, w[:, 4, 1], 1000, 2e-4, tend); check("turning K, C: damping ratio", fz, z, 1e-2); check("turning K, C: frequency", ff, 1000, 2e-3)
    V, W, j = st.v.numpy(), st.w.numpy(), st.j.numpy(); ke = .5 * (M[:, None] * V ** 2).sum() + .5 * (j[:, None] * W ** 2).sum(); k0 = .5 * (st.m_np[:, None] * st.v_np ** 2).sum()
    a = S.parts[2].energy(st)["springs"] + ke; b_ = S.parts[3].energy(st)["loads"] + k0; check("energy: springs + kinetic = start + loads", a, b_, 2e-2)
    o = oc_run(D)
    if o:
        compare(o, t, v, w, N, 1e-4); check("time step", dt, o["TIME STEP"][-1], 1e-5)
        for a, b_ in (("springs", "SPRING ENERGY"), ("loads", "EXTERNAL WORK")):
            y = np.interp(o["time"], t, [q[a] for q in S.E]); check(f"energy '{a}' over time, worst difference / peak", abs(y - o[b_]).max() / abs(o[b_]).max(), 0, 1e-4, False)


def slip():
    print("a screw that slides: friction (H = 1) beside a spring with play (float64)")
    D = Deck(); N = []; tend = 3e-3; m = 2e-5; K = 7300.; mu, play = 30., .1
    odd = lambda *q: D.func([(-x, -y) for x, y in q[::-1]] + list(q)); fr = odd((mu / K, mu), (1, mu)); gap = D.func([(-1 - play, -K), (-play, 0), (play, 0), (1 + play, K)]); hd = odd((20 / K, 20.), (.05, 35.), (1, 60.))      # the last one: grows with the slip
    w1 = D.func([(k * 5e-5, np.sin(2 * np.pi * k * 5e-5 / 1e-3) * (.6 + 400 * k * 5e-5)) for k in range(61)]); J = 1e-5; rot = odd((8 / 12000, 8.), (1, 8.))
    D.spring(9, {0: (2 * m * (.9 / 5e-7) ** 2,)}, 0, 1e-9); a, b = D.node(0, -9, 0), D.node(0, -9, 0); D.bcs([a], "111", "111"); D.admas(0, m, [a, b]); D.el("SPRING", 9, [(a, b)])     # only sets the time step
    for k, dof in enumerate(({0: (K, 0, fr, 1, 1, 1), 1: (K, .01, fr, 1, 1, 1)}, {0: (K, .02, hd, 1, 1, 1), 1: (K, 0, hd, 1, 1, 1)}, {4: (12000., 0, rot, 1, 1, 1)})):
        a, b = D.node(0, 10 * k, 0), D.node(0, 10 * k, 0); D.bcs([a], "111", "111"); D.admas(0, m, [a, b]); N.append(b); D.spring(k + 1, dof, 1e-9, 2 * J); D.el("SPRING", k + 1, [(a, b)])
        if k == 0: D.spring(20, {0: (0, 0, gap), 1: (0, 0, gap)}, 1e-9, 1e-9); D.el("SPRING", 20, [(a, b)])
        if k < 2: D.cload(w1, "X", [b], 60.); D.cload(w1, "Y", [b], -35.)
        else: D.cload(w1, "YY", [b], 14.)
    D.write("slip", tend, 1e-5, th=N); t, v, w, S = ours(D, [L.AddedMass, L.InitialVelocity, L.Springs, L.PointLoads, L.Held], tend, 1, N); st = S.st
    sp = S.parts[2]; ep, dp = sp.a[5].numpy(), sp.a[6].numpy(); print("   slip in mm or rad:", np.round(dp[1:, [0, 1, 4]].max(0), 4)); check("friction force never above its limit", abs(ep[1, :2]).max() <= mu * (1 + 1e-12), 1, 0)
    check("every direction has slid", (dp[1:, [0, 1, 4]].max(0) > 1e-3).all(), 1, 0)
    o = oc_run(D)
    if o:
        compare(o, t, v, w, N, 1e-3); check("time step", st.dt, o["TIME STEP"][-1], 1e-5); y = np.interp(o["time"], t, [q["springs"] for q in S.E]); check("energy 'springs' over time, worst difference / peak", abs(y - o["SPRING ENERGY"]).max() / abs(o["SPRING ENERGY"]).max(), 0, 1e-3, False)


def floor():
    print("falling blocks on /RWALL/PLANE (float64)"); V0 = 10.                                      # slow, so the strain (1e-5) hides nothing about formulations
    case = [("slides", 2, .3, 15.), ("sticks", 2, .3, .6), ("no friction, nu 0", 0, 0., 4.)]; D = Deck(); D.law2(1, 1e-9, 1000, .3); D.law2(2, 1e-9, 1000, 0.); D.solid(1); tops, blocks = [], []
    for i, (nm, sl, mu, vx) in enumerate(case):
        z = 2. * i; N, T = box(D, (20 * i, 0, z + 1.95e-5), (6, 6, 6) if i < 2 else (3, 3, 12), (4, 4, 4) if i < 2 else (2, 2, 12)); q = [int(x) for x in N.ravel()]; D.part(i + 1, 1, 1 + i // 2); D.el("TETRA4", i + 1, T); D.inivel((vx, 0, -V0), q)
        D.wall(i + 1, sl, mu, D.group(q), p=(0, 0, z)) if i < 2 else D.wall(i + 1, sl, mu, 0, p=(40, 0, z), n=(0, 0, 1), dist=1e-3)
        tops.append(int(N[1, 1, -1])); blocks.append(np.array(q) - 1)
    a, b = D.node(80, 0, 0), D.node(81, 0, 0); D.admas(0, 1e-8, [a, b]); D.bcs([a], "111", "111")
    D.spring(9, {0: (2e-8 * (.9 / 1e-7) ** 2,)}, 0, 1e-12); D.el("SPRING", 9, [(a, b)])          # only sets the time step: 1e-7
    # the third wall takes its nodes by distance; the first block's lowest nodes are far from it (z = 0 against 4)
    D.write("floor", 3e-5, 2e-7, th=tops, extra="/TH/RWALL/2\nw\nDEF\n" + i10(1, 2, 3)); o = oc_run(D)
    t, v, w, S = ours(D, [Tets, L.AddedMass, L.InitialVelocity, L.Springs, L.Floor, L.Held], 3e-5, 1, tops); st = S.st; F = S.parts[4]; m = st.m.numpy(); V = st.v.numpy(); r = F.record(st, st.t)
    for i, (nm, sl, mu, vx) in enumerate(case):
        b = blocks[i]; M = m[b].sum(); Jn, Jt = r[f"floor_impulse_{i + 1}"], r[f"floor_impulse_t_{i + 1}"]; p = (m[b, None] * V[b]).sum(0)
        check(f"{nm}: momentum change = impulse on the floor, z", M * -V0 - p[2], Jn[2], 1e-9); check(f"{nm}: same, x", M * vx - p[0], Jt[0], 1e-9)
        if i == 2: check(f"{nm}: rebound speed / drop speed (elastic bar: 1)", p[2] / M / V0, 1., .08)
        if vx == 15.: check(f"{nm}: friction / normal impulse", -Jt[0] / Jn[2], mu, 1.5e-2)
        if vx == .6: print(f"       {nm}: friction / normal impulse {-Jt[0] / Jn[2]:.4f} (below 0.3)")
    tot = np.array([.5 * (m[:, None] * st.v_np ** 2).sum()]); Vb = V - st.f.numpy() * st.mi.numpy()[:, None] * st.dtv; ke = .25 * (m[:, None] * (V ** 2 + Vb ** 2)).sum(); e = F.energy(st)
    ie = S.parts[0].energy(st)["internal"]; check("energy: start = kinetic + internal + floor losses", ke + ie + e["floor_normal"] + e["floor_friction"], tot[0], 1e-3)
    print(f"       taken by the floor: normal {e['floor_normal'] / tot[0]:.4f}, friction {e['floor_friction'] / tot[0]:.4f} of the start energy")
    if o:
        compare(o, t, v, w, tops, 2e-3, [c[0] for c in case]); k = [q for q in o if q.split()[0] == "w"]; print("      ", len(k), "wall columns", k[0].split(), k[-1].split()); n = len(k) // 3
        for i, (nm, *_ ) in enumerate(case):
            Jn, Jt = r[f"floor_impulse_{i + 1}"], r[f"floor_impulse_t_{i + 1}"]; q = [o[c][-1] for c in k[i * n:(i + 1) * n]]; print("       OpenCourant", np.array(q)[:4], "ours", Jn[2], Jt[0])
            check(f"{nm}: normal impulse, OpenCourant", Jn[2], q[2], 1e-4)
            if abs(q[3]) > 0: check(f"{nm}: friction impulse, OpenCourant", Jt[0], q[3], 1e-3)


FR = (300., 500., 1000., 3000., 6000.)


def damp_deck():
    """Single oscillators whose spring is one block (6 tets, held sideways) or one layered shell, stretched or bent; each with and without damping."""
    D = Deck(); rows = []; tr = lambda E, nu: E * (1 - nu) / (1 + nu) / (1 - 2 * nu); D.rho = {1: 1e-9, 2: 1e-10, 3: 1e-12, 4: 1e-12}; half = D.func([(0, 0), (1, 2.25)]); full = D.func([(0, 0), (1, 4.5)])
    D.law2(1, 1e-9, 1700, .39); D.law2(2, 1e-10, 40, .47); D.law70(3, 1e-12, 4.5, .05, full); D.law70(4, 1e-12, 4.5, .05, half); D.law27(5, 2.6e-9, 57940, .34); D.law27(6, 2.6e-9, 22500, .13)
    D.solid(1); D.sandwich(2, [(.1, -.75, 5), (.7, -.35, 6), (.7, .35, 6), (.1, .75, 5)]); part = 0; on = {}; y = 0
    for nm, mat, E, nu, et, z in (("PA12 LAW2", 1, 1700, .39, 1, .025), ("TPU LAW2", 2, 40, .47, 1, .07), ("foam LAW70", 3, 4.5, .05, 1, .07), ("foam LAW70, half slope", 4, 4.5, .05, .5, .07)):
        k = tr(E, nu) * et * 10; g = tr(E, nu); Ex = 2 * E / (3 * (1 + nu)) + E                # 4/3 G + E: what the branches add, against K + 4/3 G
        for d in (1, 0):
            part += 1; D.part(part, 1, mat); T = []; on.setdefault(z, []).append(part) if d else None
            for f in FR:
                N, t = box(D, (20 * len(T) / 6, y, 0), (10, 10, 10), (1, 1, 1)); T += t; top = [int(n) for n in N[:, :, 1].ravel()]
                D.bcs([int(n) for n in N[:, :, 0].ravel()], "111"); D.bcs(top, "110")
                X = np.array(D.X); wt = dict.fromkeys(top, 0.); lump = dict.fromkeys(top, 0.)         # mass in proportion to each node's share of the force, so the strain stays uniform
                for e in t:
                    J = X[np.array(e[1:]) - 1] - X[e[0] - 1]; G = np.linalg.inv(J).T; vol = np.linalg.det(J) / 6
                    for n, gz in zip(e, [-G[:, 2].sum(), *G[:, 2]]):
                        if n in wt: wt[n] += vol * gz / 100; lump[n] += vol * D.rho[mat] / 4
                for n in top: D.admas(0, k / (2 * np.pi * f) ** 2 * wt[n] - lump[n], [n])
                D.inivel((0, 0, .002 * np.pi * f), top)
                rows.append((nm, d, f, top[0], 2, z, Ex / g, et))
            D.el("TETRA4", part, T); y += 20
    Q = sum(2 * t * E / (1 - n * n) for t, E, n in ((.1, 57940, .34), (.7, 22500, .13))); B = sum(2 * t * zz * zz * E / (1 - n * n) for t, zz, E, n in ((.1, .75, 57940, .34), (.7, .35, 22500, .13)))
    pulse = D.func([(0, 0), (2e-5, 1), (4e-5, 0), (1, 0)])
    for nm in ("board stretched", "board bent"):
        for d in (1, 0):
            part += 1; D.part(part, 2, 5); T = []; on.setdefault(.02, []).append(part) if d else None; spr = []
            for i, f in enumerate(FR):
                a = [D.node(20 * i + x, y + yy, 0) for x, yy in ((0, 0), (10, 0), (10, 10), (0, 10))]; T.append(a); W = (2 * np.pi * f) ** 2
                if nm == "board stretched":
                    D.bcs([a[0], a[3]], "111", "111"); D.bcs(a[1:3], "011", "111"); D.admas(1, Q / W, a[1:3]); D.inivel((.002 * np.pi * f, 0, 0), a[1:3]); rows.append((nm, d, f, a[1], 0, .02, None, 1))
                else:
                    D.bcs(a, "111", "101"); D.cload(pulse, "YY", a[1:3], B * 4e-4 * f / 300); D.cload(pulse, "YY", [a[0], a[3]], -B * 4e-4 * f / 300); spr.append((B * 2 / W, a)); rows.append((nm, d, f, a[1], 4, .02, None, 1))
            D.el("SHELL", part, T); y += 20
            for J, a in spr: part += 1; D.spring(part, {}, 0, J); D.el("SPRING", part, [(a[0], a[1]), (a[3], a[2])])
    for i, (z, ps) in enumerate(on.items()): D.damp(i + 1, z, ps)
    return D, rows


def theory(z, f, ratio=1.):
    """ratio and frequency factor of an oscillator whose branches add `ratio` x the relaxation curve to its stiffness"""
    a, tau = L.damping_range_params(z, 500., 3000.); w0 = 2 * np.pi * f; s = 1j * w0
    for _ in range(200): s = .5 * (s + 1j * w0 * np.sqrt(1 + ratio * np.sum(a * s * tau / (1 + s * tau))))
    return -s.real / abs(s), abs(s) / w0


def damp():
    print("frequency-range damping: ratio of single oscillators, ours (float64) / OpenCourant / theory")
    a, tau = L.damping_range_params(.02, 500, 3000); check("alpha 1 at 2 %, 500-3000 Hz", a[0], .0634529, 1e-5); check("tau 1", tau[0], 3.08668e-4, 1e-5)
    D, rows = damp_deck(); N = [r[3] for r in rows]; tend = 1.5e-2; D.write("damp", tend, 4e-6, th=N); o = oc_run(D); dt = o["TIME STEP"].min() if o else 1e-6
    t, v, w, S = ours(D, [L.Damping, Tets, Shells1, L.AddedMass, L.InitialVelocity, L.Springs, L.PointLoads, L.Held], tend, 2, N, dt=dt, opts={Tets: {"et": {7: .5, 8: .5}}})
    print(f"  step ours {S.st.dt:.3g}, OpenCourant {dt:.3g}"); table_(rows, t, v, w, o, 1)
    m, mi, V = S.st.m.numpy(), S.st.mi.numpy(), S.st.v.numpy(); b = np.unique(S.parts[1].d.t4); Vb = V - S.st.f.numpy() * mi[:, None] * S.st.dtv; e = S.parts[1].energy(S.st)
    k0 = .5 * (S.st.m_np[b, None] * S.st.v_np[b] ** 2).sum(); ke = .25 * (m[b, None] * (V[b] ** 2 + Vb[b] ** 2)).sum()
    check("blocks: start energy = kinetic + internal + damping", ke + e["internal"] + e["damping"], k0, 1e-3); print(f"       taken by the damping {e['damping'] / k0:.3f}"); bar()


def bar():
    """OpenCourant only: does the same theory hold for a slender TETRA10 (Itetra10 2) bar, so for uniaxial stress?"""
    D = Deck(); D.law2(1, 1e-10, 1700, .39); D.solid(1, 2); rows = []; y = 0; mids = ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))
    for d in (1, 0):
        D.part(2 - d, 1, 1); T = []
        for i, f in enumerate(FR):
            N, t = box(D, (10 * i, y, 0), (4, 4, 40), (1, 1, 10)); at = {}
            for e in t:
                r = list(e)
                for a, b in mids:
                    q = tuple(sorted((e[a], e[b])))
                    if q not in at: at[q] = D.node(*(.5 * (np.array(D.X[q[0] - 1]) + D.X[q[1] - 1])))
                    r.append(at[q])
                T.append(r)
            face = lambda k: [int(n) for n in N[:, :, k].ravel()]; mid = [m for q, m in at.items() if set(q) <= set(face(0))]
            top = face(-1); D.bcs(face(0) + mid, "111"); D.bcs(top, "110"); D.admas(1, 1700 * 16 / 40 / (2 * np.pi * f) ** 2, top); D.inivel((0, 0, .002 * np.pi * f), top); rows.append((d, f, top[0]))
        D.el("TETRA10", 2 - d, T); y += 10
    D.damp(1, .025, [1]); D.write("bar", 1.2e-2, 4e-6, th=[r[2] for r in rows]); o = oc_run(D)
    if not o: return
    print("  slender TETRA10 bar, PA12, 2.5 % asked: OpenCourant with / without damping, theory (uniaxial stress)"); wst = 0
    for i, f in enumerate(FR):
        a, b = [fit(o["time"], o[columns(o, rows[j][2])["VZ"]], f, 1.2e-3, min(1.2e-2, 1.2e-3 + 8 / f)) for j in (i, i + len(FR))]; th, fac = L.damping_range_ratio(.025, 500, 3000, b[1], .39)
        print(f"  {b[1]:7.0f} Hz  {a[0]:.5f}  {b[0]:.1e}  theory {th[0]:.5f}   f/f0 {a[1] / b[1]:.4f} theory {fac[0]:.4f}"); wst = max(wst, abs((a[0] - b[0]) / th[0] - 1))
    check("bar: worst relative error of the ratio", wst, 0, .03, False)


def model():
    """the same oscillators with the real element parts, if they are there"""
    try: import solids, shells
    except ImportError as e: print("  skipped:", e); return
    print("frequency-range damping of solids.Solids and shells.Shells on the same deck (float64)")
    D, rows = damp_deck(); N = [r[3] for r in rows]; tend = 1.5e-2; D.write("damp", tend, 4e-6, th=N); o = oc_run(D)
    if not o: return
    t, v, w, S = ours(D, [solids.Solids, shells.Shells, L.AddedMass, L.InitialVelocity, L.Springs, L.PointLoads, L.Held], tend, 2, N, dt=o["TIME STEP"].min()); table_(rows, t, v, w, o, .1)


def refuse():
    print("options that are not supported must raise")
    def spr(**k):
        D = Deck(); a, b = D.node(0, 0, 0), D.node(1, 0, 0); D.sensor(1, 1e-3); D.spring(1, {0: (1., 0.)}, 1e-6, 1e-6, sens=1); D.el("SPRING", 1, [(a, b)]); d = dk.read(D.write("refuse", 1, 1)); p = d.props[1]
        for q, x in k.items(): setattr(p.dof[0] if hasattr(p.dof[0], q) else p, q, x)
        return L.Springs(d, core.State(d.X))
    spr(); from types import SimpleNamespace as NS; st = core.State(np.zeros((1, 3))); z = np.zeros(1, np.int32); wall = dict(id=1, node=0, slide=2, gr1=1, gr2=0, dist=0., fric=.3, ifq=0, p=np.zeros(3), n=np.array([0, 0, 1.]))
    fl = lambda **k: L.Floor(NS(rwall=[NS(**{**wall, **k})], X=np.zeros((1, 3)), grnod={1: z}, t10=[]), st); fl()
    dm = lambda **k: L.Damping(NS(damp=[NS(**{**dict(id=1, cdamp=.02, grpart=0, tstart=0., tstop=1e30, flo=500., fhi=3000.), **k})], parts={1: 0}, grpart={}), st); dm()
    for nm, f in (("spring Isflag 1", lambda: spr(isflag=1)), ("spring skew", lambda: spr(skew=3)), ("spring Iequil", lambda: spr(iequil=1)), ("spring B", lambda: spr(B=1.)), ("spring function 2", lambda: spr(fct2=1)),
                  ("spring failure", lambda: spr(dmax=1.)), ("spring hardening 12", lambda: spr(H=12)), ("spring slides without stiffness", lambda: spr(H=1, fct1=1, K=0)), ("spring slides, positive function only", lambda: spr(H=1, fct1=1)), ("spring slides, Ascale", lambda: spr(H=1, fct1=1, ascale=2.)), ("moving wall", lambda: fl(node=1)), ("wall friction filter", lambda: fl(ifq=1)), ("damping start time", lambda: dm(tstart=1e-3)),
                  ("skew BCS", lambda: L.Held(NS(bcs=[NS(tr="111", rot="000", skew=1, gr=1)], grnod={1: z}), st)), ("ADMAS type 5", lambda: L.AddedMass(NS(admas=[NS(type=5, mass=1., gr=1)], grnod={1: z}), st))):
        try: f(); r = 0
        except ValueError: r = 1
        check(nm, r, 1, 0)


def f32():
    print("float32 against float64, same decks and steps")
    for k, parts, every, dt, tend in (("springs", [L.AddedMass, L.InitialVelocity, L.Springs, L.PointLoads, L.Held], 1, 2e-6, 5e-3),
                                         ("floor", [Tets, L.AddedMass, L.InitialVelocity, L.Springs, L.Floor, L.Held], 1, 1e-7, 3e-5),
                                         ("damp", [L.Damping, Tets, Shells1, L.AddedMass, L.InitialVelocity, L.Springs, L.PointLoads, L.Held], 4, 2e-6, 1.5e-2)):
        D = Deck(); D.path = f"{SCRATCH}/{k}/{k}_0000.rad"
        if not os.path.exists(D.path): print(f"  run the group {k} first"); continue
        d = dk.read(D.path); N = [r[3] for r in damp_deck()[1]] if k == "damp" else list(range(1, len(d.X) + 1))
        op = {Tets: {"et": {7: .5, 8: .5}}} if k == "damp" else {}
        A, B = [ours(D, parts, tend, every, N, real=r, dt=dt, opts=op) for r in (wp.float64, wp.float32)]; n = min(len(A[0]), len(B[0]))
        p = abs(A[1][:n]).max(0).max(-1); e = abs(A[1][:n] - B[1][:n]).max(0).max(-1); q = p > 1e-9
        check(f"{k}: worst node velocity difference / its peak", (e[q] / p[q]).max(), 0, 2e-2 if k == "floor" else 1e-3, False)
        if k == "floor":
            a, b = [x[3].parts[4].record(x[3].st, 1) for x in (A, B)]
            for i in (1, 2, 3): check(f"floor {i}: normal impulse, float32", b[f"floor_impulse_{i}"][2], a[f"floor_impulse_{i}"][2], 1e-3)
        if k == "damp":
            w = 0
            for i, r in enumerate(damp_deck()[1]):
                if r[1] and r[4] < 3: w = max(w, abs(fit(B[0], B[1][:, i, r[4]], r[2], 1.2e-3, min(1.5e-2, 1.2e-3 + 8 / r[2]))[0] / fit(A[0], A[1][:, i, r[4]], r[2], 1.2e-3, min(1.5e-2, 1.2e-3 + 8 / r[2]))[0] - 1))
            check("damp: worst relative difference of the damping ratio", w, 0, 1e-3, False)


def table_(rows, t, v, w, o, tol):
    print(f"  {'':24s}{'f Hz':>6s} {'ratio ours':>11s} {'OpenCourant':>11s} {'theory':>9s} | without damping {'ours':>9s} {'OpenC.':>9s} | f/f0 {'ours':>7s} {'OpenC.':>7s} {'theory':>7s}")
    n = len(FR); worst = {}
    for i, (nm, d, f, node, c, z, r, et) in enumerate(rows):
        if not d: continue
        q = []
        for j in (i, i + n):
            x = v[:, j, c] if c < 3 else w[:, j, c - 3]; T1 = min(t[-1], 1.2e-3 + 8 / f); q.append(fit(t, x, f, 1.2e-3, T1))
            q.append(fit(o["time"], o[columns(o, rows[j][3])[("VX", "VY", "VZ", "VRX", "VRY")[c]]], f, 1.2e-3, T1) if o else (np.nan, np.nan))
        th = theory(z, q[2][1], r) if r else (np.nan, np.nan)
        print(f"  {nm:24s}{f:6.0f} {q[0][0]:11.5f} {q[1][0]:11.5f} {th[0]:9.5f} | {'':15s} {q[2][0]:9.1e} {q[3][0]:9.1e} | {'':4s} {q[0][1] / q[2][1]:7.4f} {q[1][1] / q[3][1]:7.4f} {th[1]:7.4f}")
        if o: worst.setdefault(nm, []).append(abs((q[0][0] - q[2][0]) / (q[1][0] - q[3][0]) - 1))      # without what each has undamped (QEPH shells: Dm 1.5 %)
        if r: worst.setdefault(nm + ", theory", []).append(abs((q[0][0] - q[2][0]) / th[0] - 1))
    for k, x in worst.items(): check(f"{k}: worst relative error of the ratio", max(x), 0, .02 if "theory" in k else .02 * tol, False)          # the theory is linear, LAW70 is not quite


def columns(o, n):
    """the CSV only numbers the variables of a node; they come in the order asked for"""
    k = [q for q in o if q.split()[0] == "n" and q.split()[1:2] == [str(n)]]; assert len(k) == 6, (n, k); return dict(zip(("VX", "VY", "VZ", "VRX", "VRY", "VRZ"), k))


def compare(o, t, v, w, N, tol, names=None):
    """largest difference of each velocity component to OpenCourant, over that column's own peak"""
    keys = list(o); to = o[keys[0]]
    for i, n in enumerate(N):
        wst, pk = 0, 0
        for c, x in (("VX", v[:, i, 0]), ("VY", v[:, i, 1]), ("VZ", v[:, i, 2]), ("VRX", w[:, i, 0]), ("VRY", w[:, i, 1]), ("VRZ", w[:, i, 2])):
            y = o[columns(o, n)[c]]; s = to <= t[-1]; p = abs(y[s]).max()
            if p > 0: e = abs(np.interp(to[s], t, x) - y[s]).max() / p; wst = max(wst, e)
            elif abs(x).max() > 0: wst = max(wst, 1.)
        check(f"node {n} {names[i] if names else ''}: worst velocity difference to OpenCourant", wst, 0, tol, False)


if __name__ == "__main__":
    G = {k: v for k, v in globals().items() if k in ("held", "refuse", "springs", "slip", "floor", "damp", "model", "f32")}
    for k in sys.argv[1:] or ("held", "refuse", "springs", "slip", "floor", "damp", "model", "f32"):
        t0 = time.time(); G[k](); print(f"  ({time.time() - t0:.0f} s)")
    print("ALL PASS" if not bad else f"{len(bad)} FAIL: {bad}")
