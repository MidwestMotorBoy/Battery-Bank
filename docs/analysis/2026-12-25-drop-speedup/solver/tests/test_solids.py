"""Checks of solids.py. Run: python tests/test_solids.py [names]. Prints numbers against theory or OpenCourant, then PASS or FAIL.

basic      patch, plastic and foam laws at one element, rigid rotation, momentum and energy        (seconds)
squeeze    is the time step still short enough when a mid node is pushed into its element?                 (20 s)
foam       ../decks/small/foam_block_drop, float32 and float64                                       (30 s)
bars       small decks written here and run with OpenCourant: PA12 bent past yield as TETRA10 and TETRA4, with and without strain
           rate and damping, foam cubes. References in tests/solids_oc.json                          (1 min)
cantilever ../decks/small/cantilever_tet10, both modes, first swing. Works for 100 s, then saves and stops: call again until done.
decks DIR  only write the small decks (then run OpenCourant on them and `collect DIR`)
"""
import csv, gzip, json, os, pickle, shutil, subprocess, sys, time
import numpy as np, warp as wp
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import core, deck, solids

SMALL = os.path.join(HERE, "..", "..", "decks", "small"); F32, F64 = wp.float32, wp.float64
OK = []


def check(name, got, ref, tol, unit=""):
    e = abs(got / ref - 1) if ref else abs(got); OK.append(e <= tol)
    print(f"  {'PASS' if e <= tol else 'FAIL'} {name}: {got:.6g} vs {ref:.6g} {unit} ({100 * e:.3g} %, limit {100 * tol:g} %)", flush=True)


class Deck(core.Part):
    """Small stand-ins for loads.py: held nodes, added mass, start velocity, constant nodal load, sliding floor. CPU only (numpy views)."""
    def __init__(s, d, st): s.d, s.J = d, 0.0

    def mass(s, st):
        d = s.d
        for a in d.admas: g = d.grnod[a.gr]; st.m_np[g] += a.mass / (len(g) if a.type == 1 else 1)
        for q in d.inivel: st.v_np[d.grnod[q.gr]] = q.v
        for b in d.bcs: assert b.tr == "111"; st.fixed_np[d.grnod[b.gr]] = True

    def start(s, st):
        s.F = np.zeros((st.nn, 3)); s.w = [((st.X - q.p) @ q.n, np.asarray(q.n, float), ~st.is_mid & (st.m.numpy() > 0)) for q in s.d.rwall]
        for q in s.d.cload: s.F[s.d.grnod[q.gr], "XYZ".index(q.dir)] += q.fscale * s.d.funcs[q.fct][0, 1]
        s.any = s.F.any()

    def forces(s, st, t, dt):
        if s.any: f = st.f.numpy(); f += s.F.astype(f.dtype)

    def scatter(s, st, t, dt):
        for h, n, use in s.w:
            v, u, m = st.v.numpy(), st.u.numpy(), st.m.numpy(); vn = v @ n
            k = np.flatnonzero(use & (h + (u + v * st.dt) @ n <= 0) & (vn < 0)); s.J -= (m[k] * vn[k]).sum(dtype=float); v[k] -= vn[k, None] * n.astype(v.dtype)


def setup(d, real=F64, **kw):
    st = core.State(d.X, real); sol = solids.Solids(d, st, **kw); aux = Deck(d, st)
    return st, sol, aux, core.Sim(st, [sol, aux, sol.late], cfl=d.run.dtscale or 0.9, dtmin=d.run.dtmin)


def march(sim, tend, every, probe):
    o, nxt = [], 0.0
    while sim.st.t < tend:
        if sim.st.t >= nxt: o.append(probe()); nxt += every
        sim.step()
    o.append(probe()); return np.array(o)


# ---------------------------------------------------------------- small meshes and decks
def box(n, L, ten=True):
    """Box of n cells, six tetrahedra per cell, nodes shaken a little inside; returns X, elements (TETRA10 order of the deck)."""
    g = np.stack(np.meshgrid(*[np.arange(k + 1) for k in n], indexing="ij"), -1).reshape(-1, 3); X = g * np.array(L) / n
    inn = ((g > 0) & (g < np.array(n))); X = X + 0.12 * np.array(L) / n * np.random.default_rng(1).uniform(-1, 1, X.shape) * inn
    idx = lambda p: (p[..., 0] * (n[1] + 1) + p[..., 1]) * (n[2] + 1) + p[..., 2]
    c = np.stack(np.meshgrid(*[np.arange(k) for k in n], indexing="ij"), -1).reshape(-1, 3); T = []
    for p in ((0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)):
        q = [c]
        for a in p: q.append(q[-1] + np.eye(3, dtype=int)[a])
        T.append(np.stack([idx(x) for x in q], 1))
    T = np.concatenate(T); D = np.stack([X[T[:, i]] - X[T[:, 0]] for i in (1, 2, 3)], 2); neg = np.linalg.det(D) < 0; T[neg] = T[neg][:, [0, 2, 1, 3]]
    if not ten: return X, T
    e = np.sort(T[:, solids.EDGES].reshape(-1, 2), 1); u, inv = np.unique(e, axis=0, return_inverse=True)
    return np.r_[X, X[u].mean(1)], np.c_[T, len(X) + inv.reshape(-1, 6)]


PA12 = dict(rho=1.01e-9, E=1700, nu=.38, A=48, B=20, n=.5, C=0, e0=0)
CURVE = [(0, 0), (.02, .09), (.1, .45), (.3, .7), (.5, 1.1), (.65, 2.2), (.8, 7.), (.9, 25.), (.95, 60.), (.99, 89.1483)]


def write(path, name, law, ten, n, L, v, mass, tend, dt_out, C=0, damp=None):
    X, T = box(n, L, ten); end = np.flatnonzero(X[:, 0] > L[0] - 1e-9) + 1; root = np.flatnonzero(X[:, 0] < 1e-9) + 1
    f = lambda *a: "".join(f"{x:20.12g}" for x in a) + "\n"; i = lambda *a: "".join(f"{x:10d}" for x in a) + "\n"
    ids = lambda a: "".join(i(*a[k:k + 10]) for k in range(0, len(a), 10)); o = "#RADIOSS STARTER\n/BEGIN\n%s\n      2026\n" % name + ("%20s" * 3 % ("Mg", "mm", "s") + "\n") * 2
    if law == 2:
        m = PA12; o += "/MAT/PLAS_JOHNS/1\npa12\n" + f(m["rho"]) + f(m["E"], m["nu"]) + f(m["A"], m["B"], m["n"], 0, 0) + f(C, 1. if C else 0) + f(0, 0, 0, 0, 0)
    else:
        o += "/MAT/LAW70/1\nfoam\n" + f(3.6e-10) + f(4.5, .05, 728.7075) + f(0)[:-1] + i(0, 1, 0, 4)[:-1] + f(1, .3) + i(701)[:-1] + f(0, 1) + "/FUNCT/701\ncurve\n" + "".join(f(*p) for p in CURVE)
    o += "/PROP/SOLID/1\ntets\n" + i(0, 0, 0, 0, 2, 0, 1000 if not ten else 0, 0) + f(0, 0, 0) + f(0) + i(0, 0, 0) + "/PART/1\nbar\n" + i(1, 1, 0) + "/NODE\n"
    o += "".join(i(k + 1)[:-1] + f(*x) for k, x in enumerate(X))
    o += "/TETRA10/1\n" + "".join(i(k + 1) + i(*(t + 1)) for k, t in enumerate(T)) if ten else "/TETRA4/1\n" + "".join(i(k + 1, *(t + 1)) for k, t in enumerate(T))
    o += "/GRNOD/NODE/1\nroot\n" + ids(root) + "/GRNOD/NODE/2\nend\n" + ids(end) + "/GRNOD/NODE/3\nfree\n" + ids(np.setdiff1d(np.arange(len(X)) + 1, root))
    o += "/BCS/1\nroot\n   111 111" + i(0, 1) + f"/ADMAS/1/1\nend\n{mass:20.12g}" + i(2) + "/INIVEL/TRA/1\nv\n" + f(*v)[:-1] + i(3, 0)
    if damp: o += "/GRPART/PART/1\nall\n" + i(1) + "/DAMP/FREQUENCY_RANGE/1\ndamp\n" + f(damp[0])[:-1] + f"{1:30d}{0:30d}{1e30:20g}\n" + f(*damp[1:])
    o += "/TH/NODE/1\nend\nDEF\n" + "".join(i(k, 0) for k in end[:4]) + "/END\n"
    open(f"{path}/{name}_0000.rad", "w").write(o)
    open(f"{path}/{name}_0001.rad", "w").write(f"#RADIOSS ENGINE\n/RUN/{name}/1\n{tend:20.8g}\n/PRINT/-1000\n/DT/NODA/CST/0\n                 0.9               1e-09\n/TFILE/0\n{dt_out:20.8g}\n/ANIM/DT\n                   0{tend:20.8g}\n/ANIM/ELEM/EPSP\n/END\n")
    return end[:4] - 1


BEND = dict(n=(10, 2, 3), L=(20., 4., 6.), v=(0, 0, -2.2e4), mass=3e-6, tend=6e-4, dt_out=2e-6, law=2)
CUBE = dict(n=(4, 4, 4), L=(6., 6., 6.), v=(-4000., 600., 0), mass=8e-6, tend=2.5e-3, dt_out=1e-5, law=70)
BARS = {"bend10": dict(BEND, ten=True), "bend10c": dict(BEND, ten=True, C=.03), "bend10d": dict(BEND, ten=True, damp=(.05, 500., 3000.)),
        "bend4": dict(BEND, ten=False), "bend4d": dict(BEND, ten=False, damp=(.05, 500., 3000.)),
        "foam10": dict(CUBE, ten=True), "foam10d": dict(CUBE, ten=True, damp=(.07, 500., 3000.)), "foam4": dict(CUBE, ten=False)}


def bars(real=F64, only=None):
    import tempfile
    ref = json.load(open(os.path.join(HERE, "solids_oc.json")))
    for name, q in BARS.items():
        if only and name not in only: continue
        with tempfile.TemporaryDirectory() as tmp: nd = write(tmp, name, **q); d = deck.read(f"{tmp}/{name}_0000.rad")
        r = ref[name]; ax = 2 if q["law"] == 2 else 0; st, sol, aux, sim = setup(d, real); t0 = time.time()
        a = march(sim, q["tend"], q["dt_out"], lambda: (st.t, st.u.numpy()[nd, ax].mean(dtype=float), sol.energy(st)["internal"] + (sol.energy(st).get("maxwell", 0) if q["law"] == 70 else 0), sol.kinetic(st)))   # OpenCourant counts damping in LAW70
        t, uz, ei = np.array(r["t"]), np.array(r["u"]), np.array(r["ei"]); u = np.interp(t, a[:, 0], a[:, 1]); e = np.interp(t, a[:, 0], a[:, 2])
        print(f"{name}: {len(sol.t10) + len(sol.t4)} elements, {st.n} steps (OpenCourant {r['cycles']}), first dt {r['dt'][1]:.4g} s in OpenCourant, {time.time() - t0:.0f} s, bad elements {len(sol.bad_elements())}")
        check("largest end movement", np.abs(u).max(), np.abs(uz).max(), .002, "mm"); check("end movement at the end", u[-1], uz[-1], .002, "mm")
        check("rms difference of the curve / its peak", np.sqrt(np.mean((u - uz) ** 2)) / np.abs(uz).max(), 0, .002)
        check("largest internal energy", e.max(), ei.max(), .005, "N mm"); check("internal energy at the end", e[-1], ei[-1], .005, "N mm")
        check("steps", st.n, r["cycles"], .01)
        if q["law"] == 2 and "eps" in r:
            p = sol.eps_p(mean=True); o = np.array(r["eps"]); check("plastic strain, worst element difference / largest", np.abs(p - o).max() / o.max(), 0, .005)


def collect(path):
    out = {}
    for name in BARS:
        r = list(csv.reader(open(f"{path}/{name}T01.csv"))); h, a = r[0], np.array([[float(x) for x in y] for y in r[1:]]); ax = 2 if BARS[name]["law"] == 2 else 0
        k = list(range(24 + ax, len(h), 6)); log = open(f"{path}/{name}_0001.out", errors="replace").read(); cyc = int(log.split("TOTAL NUMBER OF CYCLES  :")[1].split()[0])
        eps = {}
        if BARS[name]["law"] == 2 and shutil.which("anim_to_vtk_linux64_gf"):               # element means of the last animation file
            L = subprocess.run(["anim_to_vtk_linux64_gf", f"{path}/{name}A002"], capture_output=True, text=True).stdout.split("\n"); i = next(i for i, x in enumerate(L) if "Plastic_Strain" in x)
            eps = dict(eps=[float(x) for x in L[i + 2:] if x.strip()])
        out[name] = dict(eps, t=a[:, 0].tolist(), u=a[:, k].mean(1).round(7).tolist(), ei=a[:, 1].tolist(), ek=a[:, 2].tolist(), dt=a[:3, 7].tolist(), cycles=cyc)
    json.dump(out, open(os.path.join(HERE, "solids_oc.json"), "w")); print("written", {k: v["cycles"] for k, v in out.items()})


# ---------------------------------------------------------------- basic
def one(law, ten, real=F64, n=(1, 1, 1), L=(1., 1., 1.), **kw):
    import tempfile
    with tempfile.TemporaryDirectory() as tmp: write(tmp, "one", law=law, ten=ten, n=n, L=L, v=(0, 0, 0), mass=0, tend=1, dt_out=1, **{k: v for k, v in kw.items() if k in ("C",)}); d = deck.read(f"{tmp}/one_0000.rad")
    d.bcs, d.admas = [], []; st, sol, aux, sim = setup(d, real, **{k: v for k, v in kw.items() if k == "mode"}); return d, st, sol, sim


def path(st, sol, F, steps):
    """Drives every node along x = F(s) X, s = 0..1, in `steps` equal steps of 1 s; returns the element stress at the end."""
    A = np.eye(3)
    for i in range(1, steps + 1):
        B = F(i / steps); v = st.X @ (B - A).T; A = B; st.v.assign(v.astype(st.T.np)); st.u.assign((st.X @ (B - np.eye(3)).T).astype(st.T.np)); st.f.zero_()
        sol.forces(st, 0., 1.)
    return sol.stress()


def basic():
    m = PA12; G, K = m["E"] / 2 / (1 + m["nu"]), m["E"] / 3 / (1 - 2 * m["nu"]); H = 1e-4 * np.array([[1, 2, -1], [.5, -2, 1], [3, 0, 1.5]]); e = (H + H.T) / 2
    want = 2 * G * (e - np.trace(e) / 3 * np.eye(3)) + K * np.trace(e) * np.eye(3); want = want[[0, 1, 2, 0, 1, 2], [0, 1, 2, 1, 2, 0]]
    for ten in (True, False):
        nm = "TETRA10" if ten else "TETRA4"
        for real in (F64, F32):
            print(f"{nm} {real.__name__}"); d, st, sol, sim = one(2, ten, real, (3, 3, 3), (3., 3., 3.)); s = path(st, sol, lambda x: np.eye(3) + x * H, 10)
            check("patch: worst stress error / largest stress", np.abs(s - want).max() / np.abs(want).max(), 0, 1e-3 if real is F64 else 2e-3)
            f = st.f.numpy(); X = st.X; inn = ((X > 1e-9) & (X < 3 - 1e-9)).all(1); check("patch: force on inner nodes / largest force", np.abs(f[inn]).max() / np.abs(f).max(), 0, 1e-9 if real is F64 else 2e-4)
        # volume-preserving stretch: q = A + B ep^n with e = q / 3G + ep, true strain
        ez = .15; d, st, sol, sim = one(2, ten); s = path(st, sol, lambda x: np.diag(np.exp(x * ez * np.array([1, -.5, -.5]))), 2000)
        ep = ez
        for _ in range(100): ep = ez - (m["A"] + m["B"] * ep ** m["n"]) / 3 / G
        check("LAW2 axial minus lateral stress at strain 0.15", (s[:, 0] - s[:, 1]).max(), m["A"] + m["B"] * ep ** m["n"], 2e-3, "MPa"); check("LAW2 plastic strain", sol.eps_p().max(), ep, 2e-3)
        V = st.X.max(0).prod(); W = m["A"] * ep + m["B"] * ep ** (m["n"] + 1) / (m["n"] + 1); check("LAW2 plastic work", sol.energy(st)["plastic_part_of_internal"], V * W, 5e-3, "N mm")
        # foam: sideways held compression; |stress| = curve(|engineering strain|), direction C : strain; back to 60 % of the strain
        nu = .05; a = np.array([1 - nu, nu, nu]); a /= np.linalg.norm(a); P = np.array(CURVE); e0 = .7; d, st, sol, sim = one(70, ten)
        s = path(st, sol, lambda x: np.diag([1 - x * e0, 1, 1]), 2000)
        check("LAW70 stress at strain 0.7", -s[:, 0].min(), a[0] * np.interp(e0, *P.T), 2e-3, "MPa"); s = path_on(st, sol, [np.diag([1 - e0 + .4 * e0 * x, 1, 1]) for x in np.linspace(0, 1, 1001)])
        I = lambda x: np.trapezoid(np.interp(np.linspace(0, x, 20001), *P.T), dx=x / 20000); r = I(.6 * e0) / I(e0); check("LAW70 after unloading to 0.42", -s[:, 0].min(), a[0] * np.interp(.6 * e0, *P.T) * (1 - .7 * (1 - r)), 4e-3, "MPa")
        # rigid turn by 90 degrees; OpenCourant's rate leaves a strain of theta^2 / 2 per step in a TETRA10 and next to nothing in a TETRA4
        N = 4000; th = np.pi / 2 / N; R = lambda x: np.array([[np.cos(np.pi / 2 * x), -np.sin(np.pi / 2 * x), 0], [np.sin(np.pi / 2 * x), np.cos(np.pi / 2 * x), 0], [0, 0, 1]])
        d, st, sol, sim = one(2, ten); s = path(st, sol, R, N); e = np.abs(s[:, 3:]).max() / m["E"]; e2 = np.abs(s[:, :2] - s[:, 2:3]).max() / 2 / G
        check(f"rigid turn, {N} steps: left-over strain", e2, N * th * th / 2 if ten else 0, .02 if ten else 1e-6)
    for real in (F64, F32):
        for law in (2, 70):
            for ten, mode in ((True, "condensed"), (True, "plain"), (False, "condensed")):
                d, st, sol, sim = one(law, ten, real, (3, 3, 3), (6., 6., 6.), mode=mode); sim.cfl = .45; X = st.X; v = np.random.default_rng(3).normal(0, 1, (4, 3)); v = 2e3 * (np.sin(X @ v[:3] * .5) + v[3])
                st.v.assign(v.astype(st.T.np)); sol._follow(st, 0.); sim.step(); p0 = sol.record(st, 0)["mom1"]; E0 = []; w = []
                for i in range(2000):
                    vo = st.v.numpy().copy(); ko = sol.kinetic(st); ei = sol.energy(st); sim.step()
                    if i % 100 == 0: E0.append(.5 * (ko + sol.kinetic(st)) + (en := sol.energy(st))["internal"] + en["viscous"])
                p1 = sol.record(st, 0)["mom1"]; print(f"free block, LAW{law} {'TETRA10 ' + mode if ten else 'TETRA4'} {real.__name__}: dt {st.dt:.3g} s, internal energy {en['internal']:.3g}, viscous {en['viscous']:.3g} N mm")
                check("momentum change / momentum", np.linalg.norm(p1 - p0) / np.linalg.norm(p0), 0, 1e-11 if real is F64 else 1e-4); check("total energy, spread", np.ptp(E0) / np.mean(E0), 0, .005)


def squeeze(n=150):
    """True w^2 dt^2 (limit 4) of single LAW2 TETRA10 with a mid node pushed in, every node at the mass-scaled limit. Tangent from the solver's own forces."""
    r = np.random.default_rng(1); E = solids.EDGES; X, C, U = [], [], []; a, b = .58541019662496845446, .13819660112501051518; Y = []
    for g in range(4):
        l = np.full(4, b); l[g] = a; q = np.zeros((10, 4)); q[range(4), range(4)] = 4 * l - 1
        for k, (i, j) in enumerate(E): q[4 + k, i] = 4 * l[j]; q[4 + k, j] = 4 * l[i]
        Y.append(q)
    det = lambda x: np.array([np.linalg.det((m := x.T @ q)[:, 1:] - m[:, :1]) for q in Y])
    while len(C) < n:                                              # elements of any good shape and volume 1/6
        x = r.normal(size=(4, 3)); D = np.linalg.det(x[1:] - x[0]); x = x if D > 0 else x[[0, 2, 1, 3]]; D = abs(D)
        if D / np.linalg.norm(x[:, None] - x[None], axis=2).max() ** 3 > .15: x = x / D ** (1 / 3); C.append(np.arange(10) + 10 * len(C)); X.append(np.r_[x, (x[E[:, 0]] + x[E[:, 1]]) / 2])
    P = np.eye(10); P[4:, :4] = .5 * np.array([np.isin(range(4), e) for e in E]); P = np.kron(P, np.eye(3)); C = np.array(C)
    for J in (1., .6, .3, .1):
        U = np.zeros((n, 10, 3)); ok = np.ones(n, bool)
        for e in range(n):
            k, v = 4 + r.integers(6), r.normal(size=3); v /= np.linalg.norm(v); lo, hi = 0., .7
            for _ in range(40):
                U[e, k] = .5 * (lo + hi) * v; bad = (det(X[e] + U[e]) / det(X[e])).min() < J; lo, hi = (lo, .5 * (lo + hi)) if bad else (.5 * (lo + hi), hi)
            U[e, k] = lo * v; ok[e] = J == 1 or hi < .7
        if J == 1: U[:] = 0
        d, st, sol, sim = one(2, True, n=(5, 5, 1)); d = sol.d; import copy; d = copy.copy(d); d.X = np.concatenate(X) + np.repeat(np.arange(n), 10)[:, None] * [5., 0, 0]; d.mats = {k: copy.copy(m) for k, m in d.mats.items()}
        for m in d.mats.values(): m.A = 1e9                        # stays elastic
        d.t10 = C.astype(d.t10.dtype); d.t10_part = np.full(n, d.t10_part[0]); d.t10_id = np.arange(1, n + 1); d.nid = np.arange(1, 10 * n + 1); d.grnod = {}; d.inivel = []; d.run = copy.copy(d.run); d.run.dtmin = 0; st, sol, aux, sim = setup(d)
        s0 = sol.groups[0].s8.numpy().copy()
        def force(x):
            sol.groups[0].s8.assign(s0); st.u.assign((U + x).reshape(-1, 3)); st.v.assign(x.reshape(-1, 3)); st.f.zero_(); st.k.zero_(); sol.forces(st, 0., 1.); return st.f.numpy().reshape(n, 30).copy()
        force(0 * U); kc = st.k.numpy()[C[:, 0]].copy(); K = np.zeros((n, 30, 30))
        for j in range(30): x = np.zeros((n, 30)); x[:, j] = 1e-6; x = x.reshape(U.shape); K[:, :, j] = (force(-x) - force(x)) / 2e-6
        w = np.array([2 * .9 ** 2 * np.linalg.eigvals(P.T @ K[e] @ P / (np.repeat([1.] * 4 + [solids.RM] * 6, 3) * kc[e])[:, None]).real.max() for e in np.flatnonzero(ok)])
        print(f"smallest Gauss point volume {J:g} of its start: {len(w)} elements, w^2 dt^2 median {np.median(w):.2f}, 95 % {np.quantile(w, .95):.2f}, largest {w.max():.2f}, above 4: {(w > 4).sum()}"); check("share above 4", (w > 4).mean(), 0, .02)


def flat(n=100):
    """TETRA10 of TPU whose four corners lie nearly in one plane while its Gauss points keep their shape, as in the crushed bumper of a corner drop. The stiffness
    for the time step must stay above the true one, but not go to infinity: it did, and single nodes got 1e5 times their mass."""
    r = np.random.default_rng(1); E = solids.EDGES; X, U = [], []; a, b = .58541019662496845446, .13819660112501051518; Y = []; hs = (1., .5, .2, .1, .01, 1e-5)
    for g in range(4):
        l = np.full(4, b); l[g] = a; q = np.zeros((10, 4)); q[range(4), range(4)] = 4 * l - 1
        for k, (i, j) in enumerate(E): q[4 + k, i] = 4 * l[j]; q[4 + k, j] = 4 * l[i]
        Y.append(q[:, 1:] - q[:, :1])
    det = lambda x: np.array([np.linalg.det(x.T @ q) for q in Y])
    while len(X) < n:
        x = r.normal(size=(4, 3)); D = np.linalg.det(x[1:] - x[0]); x = x if D > 0 else x[[0, 2, 1, 3]]; D = abs(D)
        if D / np.linalg.norm(x[:, None] - x[None], axis=2).max() ** 3 > .15: x = x / D ** (1 / 3); X.append(np.r_[x, (x[E[:, 0]] + x[E[:, 1]]) / 2])
    P = np.eye(10); P[4:, :4] = .5 * np.array([np.isin(range(4), e) for e in E]); P = np.kron(P, np.eye(3)); C = np.arange(10 * n).reshape(n, 10); k0 = None
    import copy
    for h in hs:
        U = np.zeros((n, 10, 3))
        for e, x in enumerate(X):
            while h < 1:                                          # one corner sinks to the plane of the others, the mid nodes follow only in part
                S = r.normal(size=(10, 3)) * .05; c = r.integers(4); o = [i for i in range(4) if i != c]; w = np.cross(x[o[1]] - x[o[0]], x[o[2]] - x[o[0]]); w /= np.linalg.norm(w); H = (x[c] - x[o[0]]) @ w; S *= abs(H); S[:4] = 0
                S[c] = -(1 - h) * H * w; t = r.uniform(-.35, .1)
                for i, q in enumerate(E): S[4 + i] -= (t if c in q else r.uniform(0, .6)) * (1 - h) * H * w
                if (det(x + S) / det(x)).min() > .35: U[e] = S; break
        d, st, sol, sim = one(2, True, n=(5, 5, 1)); d = copy.copy(sol.d); d.X = np.concatenate(X) + np.repeat(np.arange(n), 10)[:, None] * [5., 0, 0]; d.mats = {k: copy.copy(m) for k, m in d.mats.items()}
        for m in d.mats.values(): m.A = 1e9; m.E = 40.; m.nu = .47
        d.t10 = C.astype(d.t10.dtype); d.t10_part = np.full(n, d.t10_part[0]); d.t10_id = np.arange(1, n + 1); d.nid = np.arange(1, 10 * n + 1); d.grnod = {}; d.inivel = []; d.run = copy.copy(d.run); d.run.dtmin = 0; st, sol, aux, sim = setup(d)
        s0 = sol.groups[0].s8.numpy().copy()
        def force(x):
            sol.groups[0].s8.assign(s0); st.u.assign((U + x).reshape(-1, 3)); st.v.assign(x.reshape(-1, 3)); st.f.zero_(); st.k.zero_(); sol.forces(st, 0., 1.); return st.f.numpy().reshape(n, 30).copy()
        force(0 * U); kc = st.k.numpy()[C[:, 0]].copy(); K = np.zeros((n, 30, 30)); k0 = kc if k0 is None else k0
        for j in range(30): x = np.zeros((n, 30)); x[:, j] = 1e-6; x = x.reshape(U.shape); K[:, :, j] = (force(-x) - force(x)) / 2e-6
        w = np.array([2 * .9 ** 2 * np.linalg.eigvals(P.T @ K[e] @ P / (np.repeat([1.] * 4 + [solids.RM] * 6, 3) * kc[e])[:, None]).real.max() for e in range(n)])
        print(f"corners' height {h:g} of its start: w^2 dt^2 median {np.median(w):.2f}, largest {w.max():.2f}; stiffness for the step at most {(kc / k0).max():.1f} times the start"); check("share above 4", (w > 4).mean(), 0, .02); check("stiffness stays finite: share above 20 times the start", (kc > 20 * k0).mean(), 0, .01)


def path_on(st, sol, Fs):
    for A, B in zip(Fs[:-1], Fs[1:]):
        st.v.assign((st.X @ (B - A).T).astype(st.T.np)); st.u.assign((st.X @ (B - np.eye(3)).T).astype(st.T.np)); sol.forces(st, 0., 1.)
    return sol.stress()


# ---------------------------------------------------------------- reference models
def table(p):
    r = list(csv.reader(open(os.path.join(SMALL, p)))); return r[0], np.array([[float(x or 0) for x in y] for y in r[1:]])


def foam():
    d = deck.read(os.path.join(SMALL, "foam_block_drop", "blk_0000.rad.gz")); _, top = table("foam_block_drop/top_face.csv"); h, a = table("foam_block_drop/blkT01.csv")
    g = d.grnod[2]; res = {}; jz = next(j for j in range(24, len(h)) if np.abs(a[:, j]).max() == np.abs(a[:, 24:]).max())
    # OpenCourant lets the straight mid nodes still limit the step, though they no longer move; 0.74 x the limit gives its step size
    for real, mode, cfl in ((F64, "condensed", .666), (F64, "condensed", .9), (F32, "condensed", .9), (F64, "plain", .9)):
        st, sol, aux, sim = setup(d, real, mode=mode); sim.cfl = cfl; t0 = time.time()
        o = march(sim, 4e-3, 4e-6, lambda: (st.t, st.u.numpy()[g, 2].mean(dtype=float), aux.J, sol.energy(st)["internal"], st.v.numpy()[g, 2].mean(dtype=float)))
        print(f"foam block, {mode} {real.__name__}, {cfl} x limit: {st.n} steps, mean dt {st.t / st.n:.4g} s, added mass {100 * st.added / st.mass0:.3g} %, {time.time() - t0:.0f} s"); res[real, mode] = o
        u = np.interp(top[:, 0], o[:, 0], o[:, 1]); k = u.argmin(); kr = top[:, 1].argmin()
        # force: slope of the impulse over the same 20 us windows for both
        T = np.arange(0, 4e-3, 2e-5); F = np.diff(np.interp(T, o[:, 0], o[:, 2])) / 2e-5; Fr = np.diff(np.interp(T, a[:, 0], np.abs(a[:, jz]))) / 2e-5
        tol = .05 if mode == "plain" else .02 if cfl == .9 else .002
        check("crush", -u.min(), -top[:, 1].min(), tol, "mm"); check("time of it", top[k, 0], top[kr, 0], .03, "s"); check("rms difference of the top-face curve / crush", np.sqrt(np.mean((u - top[:, 1]) ** 2)) / 3.589, 0, tol)
        vb = np.polyfit(top[-60:, 0], u[-60:], 1)[0]; vr = np.polyfit(top[-60:, 0], top[-60:, 1], 1)[0]; check("bounce speed / impact speed", vb / 4430, vr / 4430, tol)
        check("peak floor force (20 us mean)", F.max(), Fr.max(), tol, "N"); check("rms difference of the force curve / peak", np.sqrt(np.mean((F - Fr) ** 2)) / Fr.max(), 0, tol)
        check("impulse on the floor", o[-1, 2], np.abs(a[-1, jz]), tol, "N s"); ie = np.interp(T, a[:, 0], a[:, 1]); check("largest internal energy", o[:, 3].max(), ie.max(), tol, "N mm")
        print(f"  steps {st.n}, OpenCourant 11910 and 12209 in two runs")
    x, y = res[F64, "condensed"], res[F32, "condensed"]; T = np.linspace(0, 4e-3, 500); check("float32 against float64: largest difference of the top-face curve / crush", np.abs(np.interp(T, x[:, 0], x[:, 1]) - np.interp(T, y[:, 0], y[:, 1])).max() / 3.589, 0, .001)


def cantilever(cases=(("condensed", F32), ("plain", F32), ("condensed", F64)), tend=5e-3, budget=100, store="/tmp/solids_cantilever.pkl"):
    d = deck.read(os.path.join(SMALL, "cantilever_tet10", "cant_0000.rad.gz")); h, a = table("cantilever_tet10/cantT01.csv"); tip = 632; t0 = time.time()
    done = pickle.load(open(store, "rb")) if os.path.exists(store) else {}; a = a[a[:, 0] <= tend]
    j = next(j for j in range(24, len(h)) if h[j].endswith("var 26"))

    def fit(t, z):
        from scipy.optimize import curve_fit
        p, _ = curve_fit(lambda t, m, A, f, q: m + A * np.cos(2 * np.pi * f * t + q), t, z, [-.3, .3, 212, 0]); return p
    pr = fit(a[:, 0], a[:, j])
    for mode, real in cases:
        key = f"{mode} {real.__name__}"; st, sol, aux, sim = setup(d, real, mode=mode); sim.dtmin = 0.0
        arrays = lambda: [x for o in (st, sol, *sol.groups) for _, x in sorted(vars(o).items()) if isinstance(x, wp.array)]
        c = done.get(key) or dict(log=[], a=None, s=(0., 0, 0.), w=0.)
        if c["a"]:
            for x, y in zip(arrays(), c["a"]): x.assign(y)
            st.t, st.n, st.dt = c["s"]
        t1 = time.time()
        while st.t < tend and time.time() - t0 < budget:
            if st.n % 100 == 0: c["log"].append((st.t, float(st.u.numpy()[tip, 2])))
            sim.step()
        c["w"] += time.time() - t1; c.update(a=[x.numpy().copy() for x in arrays()], s=(st.t, st.n, st.dt)); done[key] = c; pickle.dump(done, open(store, "wb"))
        if st.t < tend: print(f"{key}: at {1e3 * st.t:.3f} of {1e3 * tend:g} ms after {st.n} steps, {c['w']:.0f} s. Call again."); return False
        z = np.array(c["log"]); p = fit(*z.T); print(f"cantilever, {key}: {st.n} steps for {1e3 * tend:g} ms, dt {st.dt:.4g} s, whole run {1.049732584e-2 / st.dt:.0f} steps (OpenCourant 345203), {c['w']:.0f} s")
        check("frequency", p[2], pr[2], .01, "Hz"); check("mean tip movement", p[0], pr[0], .01, "mm"); check("peak tip movement", z[:, 1].min(), a[:, j].min(), .01, "mm")
        check("rms difference of the curve / peak", np.sqrt(np.mean((np.interp(a[:, 0], *z.T) - a[:, j]) ** 2)) / .597, 0, .01)
    x, y = (np.array(done[f"condensed {r}"]["log"]).T for r in ("float64", "float32")); T = np.linspace(0, tend, 500)
    if "condensed float64" in done: check("float32 against float64: largest difference / peak", np.abs(np.interp(T, *x) - np.interp(T, *y)).max() / .597, 0, .001)
    os.remove(store); return True                               # so that the next call starts afresh


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["decks"]: os.makedirs(a[1], exist_ok=True); [write(a[1], k, **q) for k, q in BARS.items()]
    elif a[:1] == ["collect"]: collect(a[1])
    else:
        for n in a or ["basic", "squeeze", "flat", "foam", "bars", "cantilever"]:
            print("==", n)
            if n in BARS: bars(only=[n])
            else: globals()[n]()
        print(f"{'PASS' if all(OK) else 'FAIL'}: {sum(OK)} of {len(OK)} checks")
