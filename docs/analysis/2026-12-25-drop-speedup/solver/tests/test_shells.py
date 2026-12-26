"""Checks of shells.py. Run: python tests/test_shells.py [names]. Prints numbers against theory or OpenCourant, then PASS or FAIL.

tests/shells_oc.npz holds meshes, start values and results of four extra OpenCourant runs (one thread, /DT/NODA/CST with
scale 0.9 and no added mass) with the materials and layers of the strip deck: "bend", a distorted strip bent until its copper yields; "lump", a
wavy, distorted square plate held along two edges with a 10 g lump in the middle thrown at 4 m/s; "damp", the strip at small
amplitude with 2 % frequency-range damping; "foil", a 0.1 mm one-point LAW2 plate with a lump that moves in and out of its plane.
"""
import csv, os, sys, time
from types import SimpleNamespace as NS
import numpy as np, warp as wp
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import core, deck, shells

SMALL = os.path.join(HERE, "..", "..", "decks", "small"); F32, F64 = wp.float32, wp.float64
_k = {}


def holdk(real):
    if real not in _k:
        vec3 = core.types(real).vec3

        @wp.kernel(module="unique")
        def hold(v: wp.array(dtype=vec3), a: wp.array(dtype=vec3), b: wp.array(dtype=vec3)):
            i = wp.tid(); v[i] = wp.cw_mul(v[i], a[i]) + b[i]
        _k[real] = hold
    return _k[real]


class Setup(core.Part):
    """Start velocity, held directions (deck BCS or given), prescribed velocities, added mass. Only for these tests."""
    def __init__(s, st, free=None, rfree=None, pv=None, pw=None, v0=None, w0=None, dm=None):
        one = np.ones((st.nn, 3)); s.a = [one if x is None else x for x in (free, rfree)]; s.p = [0 * one if x is None else x for x in (pv, pw)]
        s.v0, s.w0, s.dm = v0, w0, dm

    def mass(s, st):
        if s.dm is not None: st.m_np += s.dm
        if s.v0 is not None: st.v_np += s.v0 * s.a[0]

    def start(s, st):
        T = st.T; s.q = [st.arr(x.astype(T.np), T.vec3) for x in (*s.a, *s.p)]
        if s.w0 is not None: st.w.assign((s.w0 * s.a[1]).astype(T.np))
        s.scatter(st, 0, 0)

    def scatter(s, st, t, dt):
        k = holdk(st.real); wp.launch(k, st.nn, [st.v, s.q[0], s.q[2]]); wp.launch(k, st.nn, [st.w, s.q[1], s.q[3]])


def from_deck(d, st):
    free, rfree, v0, dm = np.ones((st.nn, 3)), np.ones((st.nn, 3)), np.zeros((st.nn, 3)), np.zeros(st.nn)
    for b in d.bcs:
        for a, code in ((free, b.tr), (rfree, b.rot)): a[d.grnod[b.gr]] *= [1 - int(c) for c in code]
    for q in d.inivel: v0[d.grnod[q.gr]] = q.v
    for q in d.admas: dm[d.grnod[q.gr]] += q.mass / (len(d.grnod[q.gr]) if q.type == 1 else 1)
    return Setup(st, free, rfree, v0=v0, dm=dm)


def run(d, tend, real=F64, every=None, probe=None, cfl=0.9, setup=None, **kw):
    st = core.State(d.X, real); sh = shells.Shells(d, st, **kw); sim = core.Sim(st, [sh, (setup or from_deck)(d, st)], cfl=cfl); o = []; nxt = 0
    t0 = time.time()
    while st.t < tend:
        if every and st.t >= nxt: o.append(probe(st, sh)); nxt += every
        sim.step()
    if every: o.append(probe(st, sh))
    return NS(st=st, sh=sh, sim=sim, log=np.array(o), wall=time.time() - t0)


def grid(nx, ny, a, b, distort=0.0, warp=0.0, seed=1):
    x, y = np.meshgrid(np.linspace(0, a, nx + 1), np.linspace(0, b, ny + 1), indexing="ij"); X = np.stack([x.ravel(), y.ravel(), 0 * x.ravel()], 1)
    r = np.random.default_rng(seed); inner = (X[:, 0] > 1e-9) & (X[:, 0] < a - 1e-9) & (X[:, 1] > 1e-9) & (X[:, 1] < b - 1e-9)
    X[inner, :2] += r.uniform(-1, 1, (inner.sum(), 2)) * distort * np.array([a / nx, b / ny]); X[:, 2] += r.uniform(-1, 1, len(X)) * warp * a / nx
    i, j = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij"); n = (i * (ny + 1) + j).ravel()
    return X, np.stack([n, n + ny + 1, n + ny + 2, n + 1], 1)


def fake(X, con, h=1.6, E=22500.0, nu=0.13, rho=2.6e-9, layers=9, prop=None, mats=None, damp=()):
    """A deck object with one part: a sandwich of equal layers, or a given property and materials."""
    l = [NS(phi=0.0, t=h / layers, z=h * ((i + 0.5) / layers - 0.5), mat=1) for i in range(layers)]
    prop = prop or NS(kind="SH_SANDW", ishell=24, ismstr=0, dm=0.0, dn=0.0, thick=h, ashear=0.0, ithick=0, iplas=0, layers=l)
    mats = mats or {1: NS(law="LAW27", E=E, nu=nu, rho=rho, A=1e6, B=0.0, n=1.0, epsmax=0.0, sigmax=0.0, C=0.0, tens=[])}
    return NS(X=X, sh4=con, sh4_part=np.ones(len(con), int), sh4_id=np.arange(len(con)) + 1, parts={1: NS(prop=1, mat=1)}, props={1: prop}, mats=mats,
              damp=list(damp), grpart={1: [1]})


def ok(name, cond, text):
    print(f"  {'PASS' if cond else 'FAIL'}  {name}: {text}"); FAILS.extend([] if cond else [name])


FAILS = []


def patch():
    """Impose a linear velocity and spin field on every node for a few steps, compare section forces with plate theory."""
    print("patch tests: distorted quads and collapsed quads, prescribed field")
    # Pure transverse shear needs applied moments to balance, and its hourglass term does not vanish on distorted quads (true of OpenCourant's
    # element as well), so only the section force is judged there.
    X, con = grid(4, 4, 8.0, 8.0, distort=0.18); tri = np.concatenate([con[:, [0, 1, 2, 2]], con[:, [0, 2, 3, 3]]]); E, nu, h, N = 22500.0, 0.13, 1.6, 9
    G = E / 2 / (1 + nu); C = E / (1 - nu ** 2); I = h ** 3 / 12 * (1 - 1 / N ** 2)     # midpoint layers: 1 - 1/N^2 of the full bending stiffness
    x, y = X[:, 0], X[:, 1]; e = 1e-5; k = 1e-5; o = 0 * x; s3 = lambda *a: np.stack(a, 1)
    cases = {"membrane": (s3(e * x, 0.5 * e * y, o), s3(o, o, o), [C * h * e * (1 + .5 * nu), C * h * e * (.5 + nu), 0, 0, 0, 0, 0, 0]),
             "in-plane shear": (s3(e * y, o, o), s3(o, o, o), [0, 0, G * h * e, 0, 0, 0, 0, 0]),
             "bending": (s3(o, o, -k * x ** 2 / 2), s3(o, k * x, o), [0, 0, 0, 0, 0, C * I * k, nu * C * I * k, 0]),
             "twist": (s3(o, o, -k * x * y), s3(-k * x, k * y, o), [0, 0, 0, 0, 0, 0, 0, 2 * G * I * k]),
             "transverse shear": (s3(o, o, e * x), s3(o, o, o), [0, 0, 0, 0, G * 5 / 6 * h * e, 0, 0, 0])}
    for mesh, c in (("quads", con), ("triangles", tri)):
        d = fake(X, c)
        for name, (v, w, th) in cases.items():
            dt = 1e-4; pick = lambda s: setattr(s.st, "dt", dt)
            st = core.State(X, F64); sh = shells.Shells(d, st); z = np.zeros((len(X), 3)); sim = core.Sim(st, [sh, Setup(st, z, z, v / dt / 10, w / dt / 10)]); sim.pick_dt = lambda: pick(sim)
            for _ in range(11): sim.step()
            ax = sh.axes(st)[:, :2, :2]; F = sh.fo.numpy(); M = sh.mm.numpy()                  # rotate the element results into global axes
            R = lambda a: np.einsum("eki,ekl,elj->eij", ax, np.stack([np.stack([a[:, 0], a[:, 2]], 1), np.stack([a[:, 2], a[:, 1]], 1)], 1), ax)
            n, m, q = R(F[:, :3]) * h, R(M) * h * h, np.einsum("eki,ek->ei", ax, F[:, [4, 3]]) * h
            got = np.stack([n[:, 0, 0], n[:, 1, 1], n[:, 0, 1], q[:, 1], q[:, 0], m[:, 0, 0], m[:, 1, 1], m[:, 0, 1]], 1); th = np.array(th); big = np.abs(th).max()
            f = st.f.numpy(); mo = st.mo.numpy(); inner = (x > .1) & (x < 7.9) & (y > .1) & (y < 7.9)
            res = max(np.abs(f[inner]).max(), np.abs(mo[inner]).max()) / (2.0 * big)                             # against section force x element side
            err = np.abs(got - th).max() / big; ok(f"{mesh} {name}", err < 2e-3 and (res < 2e-3 or name == "transverse shear"), f"{th[np.abs(th).argmax()]:.5g} expected, worst element off by {err:.1e}, unbalanced nodal force or moment inside {res:.1e}")


def rigid():
    print("rigid motion and free flight")
    X, con = grid(6, 6, 12.0, 12.0, distort=0.15, warp=0.06); d = fake(X, con); om = np.array([300.0, -200.0, 500.0])
    v = np.cross(om, X - X.mean(0)) + [1000.0, 2000, -500]
    for real in (F64, F32):
        r = run(d, 1e-3, real, setup=lambda d, st: Setup(st, v0=v, w0=np.tile(om, (len(X), 1)))); q = r.sh.surface_strain()
        x = r.st.X + r.st.u.numpy(); D = lambda a: np.linalg.norm(a[None] - a[:, None], axis=2)
        ok(f"tumbling {str(real.__name__)}", q.micro_abs.max() < 40, f"{np.linalg.norm(om) * 1e-3 * 57.3:.0f} deg turned in {r.st.n} steps: strain {q.micro_abs.max():.2f} microstrain "
           f"(centrifugal stretch: about {2.6e-9 * (om ** 2).sum() * 85 / 22500 * 1e6:.3f}), largest change of a distance {np.abs(D(x) - D(X)).max():.1e} mm")
    rng = np.random.default_rng(2); v = rng.normal(0, 2000, X.shape); w = rng.normal(0, 200, X.shape)
    for real in (F64, F32):
        st = core.State(X, real); sh = shells.Shells(d, st); sim = core.Sim(st, [sh, Setup(st, v0=v, w0=w)], cfl=0.2)     # small step: the balance error of the scheme goes with dt^2
        def mom():
            m, j = st.m.numpy().astype(float)[:, None], st.j.numpy().astype(float)[:, None]; V = st.v.numpy().astype(float); x = st.X + st.u.numpy() - 0.5 * st.dt * V
            return (m * V).sum(0), (np.cross(x, m * V) + j * st.w.numpy()).sum(0), 0.5 * (m * V ** 2).sum() + 0.5 * (j * st.w.numpy().astype(float) ** 2).sum()
        P0, L0, E0 = mom(); sz = np.abs(st.m.numpy()[:, None] * v).sum()
        for _ in range(2000): sim.step()
        P, L, E1 = mom(); e = sh.energy(st); bal = (E1 + sum(e.values())) / E0 - 1
        ok(f"random kick {real.__name__}", np.abs(P - P0).max() < 1e-4 * sz and np.abs(L - L0).max() < 3e-3 * 12 * sz and abs(bal) < 0.005,
           f"2000 steps: momentum change {np.abs(P - P0).max() / sz:.1e}, angular momentum {np.abs(L - L0).max() / sz / 12:.1e} of the kick, energy balance {100 * bal:+.2f} %")


def fit(t, x, f0):
    """Frequency of a (damped) sine through the points."""
    from scipy.optimize import least_squares
    g = lambda p: p[0] * np.sin(2 * np.pi * p[1] * t + p[2]) * np.exp(-p[3] * t) + p[4]
    r = least_squares(lambda p: g(p) - x, [np.abs(x).max(), f0, 0, 0, 0], x_scale=[np.abs(x).max(), 10, .1, 10, .01 * np.abs(x).max()]); return r.x[1]


def strip():
    print("board_strip_bend against OpenCourant")
    d = deck.read(os.path.join(SMALL, "board_strip_bend", "strip_0000.rad.gz")); end = np.flatnonzero(np.isclose(d.X[:, 2], d.X[:, 2].max())); L = np.ptp(d.X[:, 2])
    a = np.array([[float(q) for q in l] for l in list(csv.reader(open(os.path.join(SMALL, "board_strip_bend", "tip.csv"))))[1:]]); f0 = fit(a[:, 0], a[:, 1], 1040)
    for real in (F64, F32):
        r = run(d, 3e-3, real, every=5e-5, probe=lambda st, sh: [st.t, st.u.numpy()[end, 0].mean()]); x = np.interp(a[:, 0], r.log[:, 0], r.log[:, 1])
        # the output times differ by part of a step: compare on a smooth curve
        from scipy.interpolate import CubicSpline
        x = CubicSpline(r.log[:, 0], r.log[:, 1])(a[:, 0]); f = fit(a[:, 0], x, 1040); mu = r.sh.S[0]["rho"] * 1.6; D = (2 * np.pi * f * L ** 2 / 3.516) ** 2 * mu
        rms = np.sqrt(((x - a[:, 1]) ** 2).mean()) / np.abs(a[:, 1]).max(); e = r.sh.energy(r.st)
        ok(f"strip {real.__name__}", abs(f / f0 - 1) < 0.01 and rms < 0.01, f"{f:.1f} Hz (OpenCourant {f0:.1f}), stiffness {D:.0f} N mm (11,781), curve rms {100 * rms:.2f} % of peak, "
           f"dt {r.st.dt:.4g} s, {r.st.n} steps, {r.wall:.0f} s, hourglass {100 * e['hourglass'] / max(e['internal'], 1e-30):.2f} % of internal")


def opencourant():
    print("four small OpenCourant runs: displacement of every node, strain of both faces of every element")
    z = np.load(os.path.join(HERE, "shells_oc.npz")); d0 = deck.read(os.path.join(SMALL, "board_strip_bend", "strip_0000.rad.gz"))
    foil = dict(prop=NS(kind="SHELL", ishell=24, ismstr=0, dm=0.0, dn=0.0, thick=0.1, ashear=0.0, nip=1),
                mats={1: NS(law="LAW2", E=200000.0, nu=0.3, rho=8e-9, A=300.0, B=600.0, n=0.5, epsmax=0.0, sigmax=0.0, C=0.0)})
    for n in ("bend", "lump", "damp", "foil"):
        q = {k[len(n) + 1:]: z[k] for k in z.files if k.startswith(n + "_")}; res = {}
        for real in (F64, F32):
            d = fake(q["X"], q["con"].astype(int), **(foil if n == "foil" else dict(prop=d0.props[3], mats=d0.mats)))
            if n == "damp": d.damp = [NS(cdamp=0.02, grpart=1, tstart=0.0, tstop=1e30, flo=500.0, fhi=3000.0)]
            st = core.State(d.X, real); sh = shells.Shells(d, st); sim = core.Sim(st, [sh, Setup(st, q["free"], q["rfree"], v0=q["v0"], dm=q["dm"])]); u, e = [], []
            face = lambda: (lambda o: np.stack([o.upper, o.lower]))(sh.surface_strain()); pos = lambda: st.u.numpy().astype(float).copy()
            for t in q["t"]:
                while st.t + st.dt < t: sim.step()
                t0, u0 = st.t, pos(); sim.step(); f = (t - t0) / (st.t - t0); u.append(u0 + f * (pos() - u0))      # strains belong to the start of a step
                e0 = face(); sim.step(); e.append(e0 + f * (face() - e0))
            u, e = np.array(u), np.array(e); res[real] = e; rms = lambda a, b: np.sqrt(((a - b) ** 2).mean() / (b ** 2).mean()); en = sh.energy(st)
            ok(f"{n} {real.__name__}", rms(u, q["u"]) < 0.01 and rms(e, q["e"]) < 0.01, f"displacement rms {100 * rms(u, q['u']):.3f} %, strain rms {100 * rms(e, q['e']):.3f} %, worst "
               f"{1e6 * np.abs(e - q['e']).max():.1f} of {1e6 * np.abs(q['e']).max():.0f} microstrain, dt {st.dt:.4g} ({float(q['dt']):.4g}), plastic strain {sh.pla.numpy().max():.4f}")
        print(f"        float32 against float64: worst strain {1e6 * np.abs(res[F32] - res[F64]).max():.2f} microstrain")


TESTS = dict(patch=patch, rigid=rigid, strip=strip, opencourant=opencourant)
if __name__ == "__main__":
    for n in sys.argv[1:] or TESTS: TESTS[n]()
    print("FAILED: " + ", ".join(FAILS) if FAILS else "all passed"); sys.exit(bool(FAILS))
