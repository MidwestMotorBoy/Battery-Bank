"""Checks of contact.py. Plain script: prints numbers and PASS or FAIL.

    python tests/test_contact.py                 all checks that need only this solver
    python tests/test_contact.py block hertz     some of them (names: see CHECKS at the end)
    python tests/test_contact.py oc              the three small decks on OpenCourant too (starter and engine at /tmp/w/1/rel), compared
The bodies are boxes of tetrahedra written as real OpenCourant decks and read back with deck.read, so the whole set-up path is used."""
import os, subprocess, sys, time
from types import SimpleNamespace as NS
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, warp as wp
import core, deck
from contact import Contact

TMP = os.environ.get("CONTACT_TMP", "/tmp/s/contact/run"); DEV = os.environ.get("CONTACT_DEVICE", "cpu"); bad = []


def check(what, val, ref, tol, unit="", absolute=False):
    e = abs(val - ref) if absolute else abs(val / ref - 1); ok = bool(e <= tol)
    print(f"  {'PASS' if ok else 'FAIL'}  {what}: {val:.5g} {unit} (reference {ref:.5g}, " + (f"off {e:.2g}, allowed {tol:g})" if absolute else f"{100 * (val / ref - 1):+.2f} %, allowed {100 * tol:g} %)"), flush=True)
    if not ok: bad.append(what)


# ------------------------------------------------------------------------------------------------ meshes and decks
KUHN = np.array([(0, 1, 3, 7), (0, 3, 2, 7), (0, 2, 6, 7), (0, 6, 4, 7), (0, 4, 5, 7), (0, 5, 1, 7)])


def box(size, n, org=(0, 0, 0), quad=False, warpf=None):
    """Box of tetrahedra: n hexahedra per side, six tetrahedra each. quad: TETRA10. warpf: moves the corner nodes."""
    n = np.array(n); I = np.argwhere(np.ones(n, bool)); c = np.array([[(b >> k) & 1 for k in range(3)] for b in range(8)])
    key = lambda p: (p[..., 0] * (2 * n[1] + 1) + p[..., 1]) * (2 * n[2] + 1) + p[..., 2]
    T = np.concatenate([np.stack([2 * (I + c[k]) for k in t], 1) for t in KUHN]); a = T.astype(float)
    neg = np.einsum("ij,ij->i", np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), a[:, 3] - a[:, 0]) < 0; T[neg] = T[neg][:, [0, 2, 1, 3]]
    if quad: T = np.concatenate([T] + [((T[:, i] + T[:, j]) // 2)[:, None] for i, j in ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))], 1)
    u, inv = np.unique(key(T), return_inverse=True); inv = inv.reshape(T.shape[:2]); m2 = 2 * n[2] + 1; m1 = 2 * n[1] + 1
    X = np.stack([u // m2 // m1, u // m2 % m1, u % m2], 1) / (2 * n) * np.array(size, float) + np.array(org, float)
    if warpf is not None:
        X = warpf(X)
        if quad:
            for k, (i, j) in enumerate(((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))): X[inv[:, 4 + k]] = 0.5 * (X[inv[:, i]] + X[inv[:, j]])
    return X, inv


def plate(size, n, org):
    x, y = np.meshgrid(np.linspace(0, size[0], n[0] + 1), np.linspace(0, size[1], n[1] + 1), indexing="ij"); X = np.stack([x.ravel(), y.ravel(), 0 * x.ravel()], 1) + np.array(org, float)
    i, j = (a.ravel() for a in np.meshgrid(np.arange(n[0]), np.arange(n[1]), indexing="ij")); g = lambda i, j: i * (n[1] + 1) + j
    return X, np.stack([g(i, j), g(i + 1, j), g(i + 1, j + 1), g(i, j + 1)], 1)


def write(name, bodies, pairs, tend, every, held=(), rig=(), loads=(), dtmin=1e-9, viss=0.0):
    """bodies: dict(X, T, E, nu, rho, v, [thick]); parts and surfaces 1..n. pairs: (surface 1, surface 2, friction). Returns the starter path."""
    os.makedirs(f"{TMP}/{name}", exist_ok=True); p = f"{TMP}/{name}/{name}_0000.rad"; g = lambda *a: "".join(f"{x:20.12g}" if isinstance(x, (float, np.floating)) else f"{x:10d}" for x in a) + "\n"; o = 0.0
    with open(p, "w") as F:
        w = F.write; u = f"{'Mg':>20s}{'mm':>20s}{'s':>20s}\n"; w(f"#RADIOSS STARTER\n/BEGIN\n{name}\n      2026\n{u}{u}")
        for k, b in enumerate(bodies, 1):
            if b.get("thick"): w(f"/MAT/PLAS_BRIT/{k}\nm{k}\n" + g(float(b["rho"])) + g(float(b["E"]), float(b["nu"])) + g(1e6, o, 1.0, o, o) + g(o, o, 0, 0, o) + g(1e6, 1e7, 0.999, 1e7) * 2)
            else: w(f"/MAT/PLAS_JOHNS/{k}\nm{k}\n" + g(float(b["rho"])) + g(float(b["E"]), float(b["nu"]), 0, 0, o) + g(1e9, o, 1.0, o, o) + g(o, o, 0, 0, o, o) + g(o, o, o, o))
            if b.get("thick"):
                h = float(b["thick"]); w(f"/PROP/SH_SANDW/{k}\np{k}\n" + g(24, 0, 0, 0) + g(o, o, o, o, o) + g(5, 1, h, o, o).rstrip("\n")[:70] + g(0, 0) + g(1.0, o, o, 0, 0, 1, 0))
                for q in range(5): w(g(o, h / 5, h * (q - 2) / 5, k, 0, o))
            else: w(f"/PROP/SOLID/{k}\np{k}\n" + g(0, 0, 0, 0, 2 if b["T"].shape[1] == 10 else 0, 0, 0, 0, o) + g(o, o, o, o, o) + g(o, o, o, o, o) + g(0, 0, 0))
            w(f"/PART/{k}\nb{k}\n" + g(k, k, 0))
        n0 = 1; N0 = []; w("/NODE\n")
        for b in bodies:
            N0.append(n0); np.savetxt(F, np.column_stack([np.arange(n0, n0 + len(b["X"])), b["X"]]), fmt="%10d%20.12g%20.12g%20.12g"); n0 += len(b["X"])
        e = 1
        for k, b in enumerate(bodies, 1):
            t = b["T"] + N0[k - 1]; ids = np.arange(e, e + len(t)); e += len(t); w(f"/{ {10: 'TETRA10', 4: 'SHELL' if b.get('thick') else 'TETRA4'}[t.shape[1]]}/{k}\n")
            if t.shape[1] == 10: np.savetxt(F, np.column_stack([ids, t]), fmt="%10d\n" + "%10d" * 10)
            else: np.savetxt(F, np.column_stack([ids, t]), fmt="%10d" * 5)
            nd = np.arange(N0[k - 1], N0[k - 1] + len(b["X"])); grp = lambda i, a: w(f"/GRNOD/NODE/{i}\ng{i}\n" + "".join("".join(f"{x:10d}" for x in a[q:q + 10]) + "\n" for q in range(0, len(a), 10)))
            grp(k, nd)
            if np.any(b.get("v", 0)): w(f"/INIVEL/TRA/{k}\nv{k}\n" + g(*map(float, b["v"]), k, 0) + g(o, 0))
            if "held" in b: grp(100 + k, nd[b["held"]]); w(f"/BCS/{k}\nh{k}\n   {b.get('dof', '111')} 111" + g(0, 100 + k))
            w(f"/SURF/PART/{'' if b.get('thick') else 'EXT/'}{k}\ns{k}\n{k:10d}\n")
        for q, (a, b, mu) in enumerate(pairs, 1):
            w(f"/INTER/TYPE24/{q}\nc{q}\n" + g(a, b, 0) + g(0) + g(o, o, 1, 0, o, o) + g(1.0, float(mu), ) + "       000" + " " * 20 + g(0, float(viss)) + g(0, 0, o, 0, o, 0))
        for i, (k, nodes, f) in enumerate(loads, 1):                    # constant force per node on nodes of body k
            grp(200 + i, nodes + N0[k - 1])
            for j, d in enumerate("XYZ"):
                if f[j]: w(f"/FUNCT/{10 * i + j}\nf\n" + g(o, 1.0) + g(1.0, 1.0) + f"/CLOAD/{10 * i + j}\nl\n" + f"{10 * i + j:10d}{d:>10s}" + g(0, 0, 200 + i) [:30] + " " * 10 + g(1.0, float(f[j])))
        w("/TH/INTER/1\nc\nDEF\n" + g(*range(1, len(pairs) + 1)) + "/TH/PART/2\np\nDEF\n" + g(*range(1, len(bodies) + 1)) + "/END\n")
    with open(p.replace("_0000", "_0001"), "w") as F:
        F.write(f"/RUN/{name}/1\n{tend:20g}\n/PRINT/-1000\n/DT/NODA/CST/0\n{0.9:20g}{dtmin:20g}\n/TFILE/0\n{every:20g}\n/END\n")
    return p


# ------------------------------------------------------------------------------------------------ elastic bodies for the checks
_bk = {}


def _blocks(real):
    if real in _bk: return _bk[real]
    T = core.types(real); R = real; vec3, mat33 = T.vec3, T.mat33

    @wp.kernel(module="unique")
    def force(con: wp.array2d(dtype=wp.int32), Dg: wp.array2d(dtype=vec3), V: wp.array(dtype=real), lam: wp.array(dtype=real), mu: wp.array(dtype=real), npe: wp.int32,
              ke: wp.array(dtype=real), wt: wp.array(dtype=real), u: wp.array(dtype=vec3), f: wp.array(dtype=vec3), k: wp.array(dtype=real), en: wp.array(dtype=wp.float64)):
        g = wp.tid(); e = g
        if npe == 10: e = g // 4
        H = mat33()
        for a in range(1, npe): H += wp.outer(u[con[e, a]] - u[con[e, 0]], Dg[g, a])
        I = wp.identity(n=3, dtype=real); E = (H + wp.transpose(H) + wp.transpose(H) @ H) * R(0.5); S = E * (R(2.0) * mu[e]) + I * (lam[e] * wp.trace(E)); P = (I + H) @ S * V[g]
        for a in range(npe): f[con[e, a]] -= P @ Dg[g, a]
        en[0] += wp.float64(R(0.5) * wp.ddot(S, E) * V[g])
        if npe == 4 or g % 4 == 0:
            for a in range(npe): k[con[e, a]] += ke[e] * wt[a]
    _bk[real] = force; return force


class Blocks(core.Part):
    """Elastic (St Venant-Kirchhoff) TETRA4 and TETRA10 of a deck, with /INIVEL, /BCS (all directions of the named dofs held: only 111) and /CLOAD."""
    name = "blocks"

    def __init__(s, d, st):
        s.d = d; s.g = []; b = 0.1381966011250105; a = 1 - 3 * b
        for c, part in ((d.t10, d.t10_part), (d.t4, d.t4_part)):
            if not len(c): continue
            X = d.X[c[:, :4]]; D = np.stack([X[:, i] - X[:, 0] for i in (1, 2, 3)], 2); V = np.linalg.det(D) / 6; Gi = np.linalg.inv(D); L = np.concatenate([-Gi.sum(1, keepdims=True), Gi], 1)
            m = [d.mats[d.parts[int(p)].mat] for p in part]; E, nu, rho = (np.array([getattr(x, k) for x in m]) for k in ("E", "nu", "rho")); lam, mu = E * nu / (1 + nu) / (1 - 2 * nu), E / 2 / (1 + nu)
            if c.shape[1] == 10:
                Dg = np.zeros((len(c), 4, 10, 3))
                for g in range(4):
                    l = np.full(4, b); l[g] = a
                    for i in range(4): Dg[:, g, i] = L[:, i] * (4 * l[i] - 1)
                    for k, (i, j) in enumerate(((0, 1), (1, 2), (0, 2), (0, 3), (1, 3), (2, 3))): Dg[:, g, 4 + k] = 4 * (l[i] * L[:, j] + l[j] * L[:, i])
                Dg = Dg.reshape(-1, 10, 3); Vg = np.repeat(V / 4, 4); w = np.r_[np.full(4, 1 / 32), np.full(6, 7 / 48)]
            else: Dg = L; Vg = V; w = np.full(4, 0.25)
            B = np.zeros((len(Vg), 6, 3 * c.shape[1]))
            for i, (p, q) in enumerate(((0, 0), (1, 1), (2, 2), (0, 1), (1, 2), (0, 2))):
                B[:, i, p::3] += Dg[:, :, q]
                if p != q: B[:, i, q::3] += Dg[:, :, p]
            C = np.zeros((len(c), 6, 6)); C[:, :3, :3] = lam[:, None, None]; C[:, range(6), range(6)] += np.stack([2 * mu] * 3 + [mu] * 3, 1); r = len(Vg) // len(c)
            Ke = (np.einsum("nki,nkl,nlj->nij", B, np.repeat(C, r, 0), B, optimize=True) * Vg[:, None, None]).reshape(len(c), r, 3 * c.shape[1], -1).sum(1)
            mi = 1 / np.sqrt(np.repeat(w, 3)); w2 = np.linalg.eigvalsh(Ke * mi * mi[:, None])[:, -1] / (rho * V)
            s.g.append(NS(c=c, Dg=Dg, Vg=Vg, lam=lam, mu=mu, ke=0.5 * w2 * rho * V, w=w, m=rho * V))

    def mass(s, st):
        for g in s.g: np.add.at(st.m_np, g.c, g.m[:, None] * g.w)
        for q in s.d.inivel: st.v_np[s.d.grnod[q.gr]] = q.v
        for q in s.d.bcs: st.fixed_np[s.d.grnod[q.gr]] |= q.tr == "111"
        s.load = np.zeros((st.nn, 3))
        for q in s.d.cload: np.add.at(s.load, (s.d.grnod[q.gr], "XYZ".index(q.dir)), q.fscale)

    def start(s, st):
        r = st.T.np; f = lambda a, t: st.arr(np.asarray(a).astype(r), t); s.kn = _blocks(st.real); s.en = st.zeros(1, wp.float64); s.m0 = st.m_np.copy(); s.vo = st.v_np.copy()
        s.w = [(len(g.Vg), [st.arr(g.c.astype(np.int32), wp.int32), f(g.Dg, st.T.vec3), f(g.Vg, st.real), f(g.lam, st.real), f(g.mu, st.real), g.c.shape[1], f(g.ke, st.real), f(g.w, st.real)]) for g in s.g]
        s.lw = f(s.load, st.T.vec3) if s.load.any() else None

    def forces(s, st, t, dt):
        s.en.zero_()
        for n, a in s.w: wp.launch(s.kn, n, a + [st.u, st.f, st.k, s.en], device=st.device)
        if s.lw is not None: wp.launch(_add, st.nn, [st.f, s.lw], device=st.device) if st.real is wp.float32 else wp.launch(_add64, st.nn, [st.f, s.lw], device=st.device)

    def energy(s, st): return {"strain": float(s.en.numpy()[0])}

    def record(s, st, t):
        v = st.v.numpy().astype(float); u = st.u.numpy().astype(float); r = {"load_work": float((s.load * u).sum()), "K": 0.5 * float((s.m0[:, None] * v * v).sum()), "Pz": (s.m0[:, None] * v).sum(0)}
        for p in s.d.parts:
            n = s.d.part_nodes([p]); m = s.m0[n]
            if m.sum(): r[f"v{p}"] = (m[:, None] * v[n]).sum(0) / m.sum(); r[f"u{p}"] = (m[:, None] * u[n]).sum(0) / m.sum()
        return r


class Start(core.Part):
    """/INIVEL and fully held /BCS for the runs that use solids.py and shells.py."""
    def __init__(s, d, st): s.d = d
    mass = lambda s, st: ([st.v_np.__setitem__(s.d.grnod[q.gr], q.v) for q in s.d.inivel], [st.fixed_np.__setitem__(s.d.grnod[q.gr], True) for q in s.d.bcs if q.tr == "111"])


@wp.kernel
def _add(f: wp.array(dtype=core.types(wp.float32).vec3), a: wp.array(dtype=core.types(wp.float32).vec3)): f[wp.tid()] += a[wp.tid()]
@wp.kernel
def _add64(f: wp.array(dtype=core.types(wp.float64).vec3), a: wp.array(dtype=core.types(wp.float64).vec3)): f[wp.tid()] += a[wp.tid()]


def run(path, real=wp.float64, every=None, solid=Blocks, tend=None, extra=(), dtmax=None, **opt):
    d = deck.read(path); st = core.State(d.X, real, DEV); c = Contact(d, st, **opt); b = solid(d, st); parts = [c, b] + [x(d, st) for x in extra]
    if hasattr(b, "late"): parts.append(b.late)
    sim = core.Sim(st, parts, dtmin=d.run.dtmin if solid is not Blocks else 0.0, dtmax=dtmax); t = time.thread_time(); log = sim.run(tend or d.run.tend, every or d.run.tfile)
    g = lambda k: np.array([r[k] for r in log]); return NS(d=d, st=st, c=c, b=b, log=log, g=g, t=g("t"), cpu=time.thread_time() - t, sim=sim)


def tilt(ax, ay, about):
    """Moves a mesh: rotation about x, then y (degrees)."""
    a, b = np.radians([ax, ay]); R = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]]) @ np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    return lambda X: (X - about) @ R.T + about


OC = "/tmp/w/1/rel/lin/OpenCourant"


def opencourant(path):
    """Runs the deck on OpenCourant, returns its time history: t and one (n, 3) array per interface for the normal and friction impulse."""
    n = os.path.basename(path)[:-9]; dr = os.path.dirname(path)
    env = dict(os.environ, RAD_CFG_PATH=f"{OC}/hm_cfg_files", RAD_H3D_PATH=f"{OC}/extlib/h3d/lib/linux64", LD_LIBRARY_PATH=f"{OC}/extlib/hm_reader/linux64:{OC}/extlib/h3d/lib/linux64", OMP_STACKSIZE="400m", OMP_NUM_THREADS="1")
    sh = lambda c: subprocess.run(f"ulimit -s unlimited; cd {dr} && {c}", shell=True, env=env, capture_output=True, text=True, timeout=300).stdout
    for f in os.listdir(dr):
        if "T01" in f or f.endswith(".out") or f.endswith(".rst"): os.remove(f"{dr}/{f}")
    a = sh(f"{OC}/exec/starter_linux64_gf -i {n}_0000.rad -np 1"); b = sh(f"{OC}/exec/engine_linux64_gf -i {n}_0001.rad -nt 1")
    if "NORMAL TERMINATION" not in b: raise RuntimeError("OpenCourant failed\n" + a[-1500:] + b[-1500:])
    sh(f"{OC}/exec/th_to_csv_linux64_gf {n}T01")
    with open(f"{dr}/{n}T01.csv") as fh: head = fh.readline().strip().split('","'); D = np.loadtxt(fh, delimiter=",")
    return NS(t=D[:, 0], D=D, head=[h.strip('"') for h in head])


def compare(name, path, k=0, axis=2, slide="x", body=1, tol=(0.03, 0.03), real=wp.float64, solid=None, extra=(), show=True, **opt):
    """Same deck on OpenCourant and here: contact force on surface 1 of interface number k, smoothed over 1/50 of the run, its peak and impulse."""
    from solids import Solids
    o = opencourant(path); r = run(path, real, solid=solid or Solids, extra=(Start, *extra), **opt); i = r.c.ids[k]; c0 = [j for j, h in enumerate(o.head) if " var " in h][0] + 6 * k
    T = min(o.t[-1], r.t[-1]); t = np.linspace(0, T, 400); h = T / 50; out = NS(o=o, r=r, t=t)
    for lab, col, key in (("normal", c0, "PN"), ("friction", c0 + 3, "PT")):
        for a, ax in enumerate("xyz"):
            A = np.interp(t, o.t, o.D[:, col + a]); B = np.interp(t, r.t, r.g(f"{key}{i}")[:, a])
            f = lambda P: (np.interp(t + h / 2, t, P) - np.interp(t - h / 2, t, P)) / h
            fa, fb = f(A), f(B); setattr(out, key + ax, (A, B, fa, fb))
            if show: print(f"    {lab:8s} {ax}: impulse {A[-1]:.5g} / {B[-1]:.5g} N s, peak {np.abs(fa).max():.5g} / {np.abs(fb).max():.5g} N, largest gap between the curves {np.abs(fa - fb).max():.3g} N   (OpenCourant / here)")
    A, B, fa, fb = getattr(out, "PN" + "xyz"[axis])
    check(f"{name}: peak normal force", np.abs(fb).max(), np.abs(fa).max(), tol[0], "N"); check(f"{name}: normal impulse", abs(B[-1]), abs(A[-1]), tol[1], "N s")
    # OpenCourant's own friction impulse adds the force on all nodes of both surfaces without a sign, so the momentum of a free body is the reference
    j = [i for i, h in enumerate(o.head) if h.split() == [f"b{body}", slide.upper() + "MOM"]][0]; p = o.D[:, j] * (1 if body == 1 else -1); b = getattr(out, "PN" + slide)[1][-1] + getattr(out, "PT" + slide)[1][-1]
    check(f"{name}: impulse along {slide} (friction)", b, p[-1] - p[0], tol[1], "N s")
    return out



# ------------------------------------------------------------------------------------------------ the checks
E1, NU, RHO = 1700.0, 0.39, 1.2e-9


def t_block():
    """Two bars of one material (nu 0), one flying into the other: one-dimensional waves, everything known."""
    E, rho, L, v0 = 1000.0, 1e-9, 10.0, 2000.0; c = np.sqrt(E / rho); F = 0.5 * rho * c * 9 * v0; m = rho * 9 * L
    for lab, q, real in (("TETRA4, double", False, wp.float64), ("TETRA10, double", True, wp.float64), ("TETRA10, single", True, wp.float32)):
        print(f" bar on bar, {lab}"); n = 24 if not q else 14
        X1, T1 = box((3, 3, L), (3, 3, n), (200, 100, 50), q); X2, T2 = box((3, 3, L), (4, 4, n), (200, 100, 60.0), q)
        r = run(write("bar", [dict(X=X1, T=T1, E=E, nu=0.0, rho=rho), dict(X=X2, T=T2, E=E, nu=0.0, rho=rho, v=(0, 0, -v0))], [(2, 1, 0.0)], 2.6 * L / c, 1e-7), real, every=1e-7)
        P = r.g("PN1")[:, 2]; k = (r.t > 0.4 * L / c) & (r.t < 1.5 * L / c); z = r.log[-1]; E0 = 0.5 * m * v0 ** 2
        check("contact force (rho c A v / 2)", np.polyfit(r.t[k], P[k], 1)[0], F, 0.03, "N"); check("impulse (m v)", P[-1], m * v0, 0.03, "N s")
        check("speed of the struck bar", -z["v1"][2], v0, 0.03, "mm/s"); check("restitution", (z["v1"][2] - z["v2"][2]) / -v0, 1.0, 0.05)
        check("momentum drift", z["Pz"][2] / (-m * v0), 1.0, 1e-9 if real is wp.float64 else 2e-6)
        check("energy at the end", (z["K"] + z["E_strain"] + z["E_contact"] + z["E_contact_friction"] + z["E_contact_damping"]) / E0, 1.0, 0.02); check("contact spring energy left / start energy", z["E_contact"] / E0, 0.0, 0.01, absolute=True)


class Push(core.Part):
    """The same acceleration on every node of one part."""
    def __init__(s, part, a): s.p, s.a = part, a
    def __call__(s, d, st): s.d = d; return s
    def mass(s, st): s.a_ = np.zeros((st.nn, 3)); s.a_[s.d.part_nodes([s.p])] = s.a
    def start(s, st): s.w = st.arr((s.a_ * st.m_np[:, None]).astype(st.T.np), st.T.vec3)
    def forces(s, st, t, dt): wp.launch(_add if st.real is wp.float32 else _add64, st.nn, [st.f, s.w], device=st.device)


def t_slide():
    """A block thrown along a held one and pressed on it by a constant acceleration g: it slides v^2 / (2 mu g) and then stays. Then a push below and above mu g.
    The lower face is slightly curved. With sharp lower edges, pressed in a little, the front face runs against the next nodes of the lower block and
    the block is thrown back, on OpenCourant too (checked: both stop it after 0.57 mm)."""
    g, mu, v0 = 1e7, 0.3, 4000.0; X1, T1 = box((9, 4, 1), (11, 5, 1)); X2, T2 = box((2, 2, 1.5), (6, 3, 2), (0.6, 0.9, 1.0)); held = np.flatnonzero(X1[:, 2] < 1e-9)
    X2[:, 2] += 0.03 * (X2[:, 2] < 1.01) * (X2[:, 0] - 1.6) ** 4
    b = lambda v: [dict(X=X1, T=T1, E=E1, nu=0.3, rho=RHO, held=held), dict(X=X2, T=T2, E=E1, nu=0.3, rho=RHO, v=v)]
    t = v0 / mu / g; ref = v0 * v0 / (2 * mu * g)
    for real in (wp.float64, wp.float32):
        r = run(write("slide", b((v0, 0, 0)), [(1, 2, mu)], 1.25 * t, 5e-6), real, extra=(Push(2, (0, 0, -g)),)); u, v = r.g("u2")[:, 0], r.g("v2")[:, 0]; k = r.t > 1.05 * t
        print(f" sliding to rest over {ref:.2f} mm, {r.sim.st.n} steps, {r.c.searches} searches, {real.__name__}"); check("distance", u[-1], ref, 0.02, "mm"); check("creep after the stop", np.ptp(u[k]), 0.0, 6e-3, "mm", True)
        z = r.log[-1]; W = abs(r.g("PT1")[k][0, 0]) * v0 / 2; check("friction work / kinetic energy", z["E_contact_friction"] / W, 1.0, 0.03)
    X2[:, 2] = np.where(X2[:, 2] < 1.2, 1.0, X2[:, 2])                      # flat again
    for f, lab in ((0.8, "stays"), (1.5, "slides")):
        r = run(write("push", b((0, 0, 0)), [(1, 2, mu)], 6e-4, 5e-6), extra=(Push(2, (f * mu * g, 0, -g)),)); u = r.g("u2")[-1, 0]
        if f < 1: check("pushed with 0.8 mu g: moves", u, 0.0, 0.02, "mm", True)
        else: check("pushed with 1.5 mu g: distance", u, 0.5 * 0.5 * mu * g * r.t[-1] ** 2, 0.04, "mm")


def t_hertz():
    """Stiff sphere (R 20 mm) pressed slowly into a bonded layer: Hertz with the layer correction of Dimitriadis (2002)."""
    R, H, E, nu, v = 20.0, 8.0, 1000.0, 0.3, 400.0; hw = 7.0
    def grade(X): q = X / hw; return np.sign(q) * hw * (0.22 * np.abs(q) + 0.78 * np.abs(q) ** 3)
    def base(X): Z = X.copy(); Z[:, :2] = grade(X[:, :2]); q = -X[:, 2] / H; Z[:, 2] = -H * (0.25 * q + 0.75 * q ** 2); return Z
    def cap(X): Z = X.copy(); Z[:, :2] = grade(X[:, :2] * 1.0); r2 = (Z[:, :2] ** 2).sum(1); Z[:, 2] = X[:, 2] + (R - np.sqrt(R * R - r2)) * (1 - X[:, 2] / 2); return Z
    X1, T1 = box((2 * hw, 2 * hw, H), (14, 14, 7), (-hw, -hw, -H), True, base); X2, T2 = box((2 * hw * 0.55, 2 * hw * 0.55, 2), (11, 11, 1), (-hw * 0.55, -hw * 0.55, 0), False, cap)
    held = np.flatnonzero(X1[:, 2] < -H + 1e-9); m = 1e-3; V = 4 * (hw * 0.55) ** 2 * 2
    p = write("hertz", [dict(X=X1, T=T1, E=E, nu=nu, rho=1e-9, held=held), dict(X=X2, T=T2, E=2e5, nu=0.3, rho=2e-6, v=(0, 0, -v))], [(1, 2, 0.0)], 1.75e-4, 1e-6)
    r = run(p, every=1e-6, closest=(1,)); P = r.g("PN1")[:, 2]; pen = -np.minimum(r.g("gap1"), 0); d = -r.g("u2")[:, 2] - pen; F = -np.gradient(P, r.t); a0 = -(1.2876 - 1.4678 * nu + 1.3442 * nu ** 2) / (1 - nu)
    es = 1 / ((1 - nu ** 2) / E + (1 - 0.09) / 2e5); x = np.sqrt(R * d) / H; ref = 4 / 3 * es * np.sqrt(R) * d ** 1.5 * (1 - 2 * a0 / np.pi * x + 4 * a0 ** 2 / np.pi ** 2 * x ** 2)
    print(f" sphere on a layer, {r.sim.st.n} steps, {r.cpu:.0f} s; the depth of the penalty contact (up to {pen.max():.4f} mm) is taken off the way")
    for dd in (0.03, 0.045, 0.06):
        k = (d > dd - 0.004) & (d < dd + 0.004); check(f"force at {dd} mm (contact radius {np.sqrt(R * dd):.2f} mm)", F[k].mean(), ref[k].mean(), 0.06, "N")


def t_plate():
    """A block lands on a held-at-the-rim shell plate, face down and from below: the shell acts half its thickness away from its middle on both sides.
    The step is held small: a block that lands flat is thrown back within a few steps, and a step that shrinks at the hit blurs the impulse."""
    DT = 1e-8
    from shells import Shells
    from solids import Solids
    X1, T1 = plate((10, 10), (12, 12), (0, 0, 0)); rim = np.flatnonzero((X1[:, 0] < 1e-9) | (X1[:, 0] > 10 - 1e-9)); out = []
    for s in (1, -1):
        X2, T2 = box((4, 4, 5), (5, 5, 6), (3.52, 3.07, 0.85), True)
        if s < 0: X2 = X2 * [1, 1, -1]; T2 = T2[:, [0, 2, 1, 3, 6, 5, 4, 7, 9, 8]]
        r = run(write("land", [dict(X=X1, T=T1, E=20000.0, nu=0.2, rho=2e-9, thick=1.6, held=rim), dict(X=X2, T=T2, E=E1, nu=NU, rho=RHO, v=(0, 0, -3000.0 * s))], [(1, 2, 0.2)], 5e-5, 2e-7), solid=Solids, extra=(Start, Shells), dtmax=DT)
        P = r.g("PN1")[:, 2]; out.append(abs(P[-1])); k = np.flatnonzero(P != 0)[0]; gap = 3000 * r.t[k - 1]; print(f" plate hit from {'above' if s > 0 else 'below'}")
        check("way to the first force", gap, 0.05, 6e-4, "mm", True); check("impulse against momentum change of the block", abs(P[-1]), abs(r.g("mom2")[-1, 2] - r.g("mom2")[0, 2]), 0.02, "N s")
    check("same impulse from both sides", out[1], out[0], 0.01, "N s")


def t_wall():
    """Wall 0.3 mm thick (one layer of TETRA4) hit from both sides at once: each block may only push, and only from its own side."""
    W, Tw = box((8, 8, 0.3), (13, 13, 1), (0, 0, 0)); A, Ta = box((3, 3, 2), (4, 4, 3), (2.4, 2.6, 0.32)); B, Tb = box((3, 3, 2), (3, 3, 2), (2.7, 2.2, -2.02)); rim = np.flatnonzero((W[:, 0] < 1e-9) | (W[:, 0] > 8 - 1e-9))
    body = lambda X, T, v, **k: dict(X=X, T=T, E=E1, nu=0.3, rho=RHO, v=(0, 0, v), **k)
    for real in (wp.float64, wp.float32):
        r = run(write("wall", [body(W, Tw, 0, held=rim), body(A, Ta, -2500.0), body(B, Tb, 2500.0)], [(1, 2, 0.2), (1, 3, 0.2), (2, 3, 0.2)], 6e-5, 5e-7), real, closest=(1, 2))
        fa, fb = r.g("FN1")[:, 2], r.g("FN2")[:, 2]; print(f" wall between two blocks, {real.__name__}: peaks {-fa.min():.1f} and {fb.max():.1f} N, deepest contact {r.g('gap1').min():.4f} and {r.g('gap2').min():.4f} mm")
        check("pull from above / peak", max(fa.max(), 0) / -fa.min(), 0.0, 0.02, "", True); check("pull from below / peak", max(-fb.min(), 0) / fb.max(), 0.0, 0.02, "", True)
        check("blocks never touch each other", np.abs(r.g("PN3")).max(), 0.0, 0.0, "N s", True); z = r.log[-1]; check("both thrown back: speeds", min(z["v2"][2], -z["v3"][2]) / 2500, 0.7, 0.35, "", True)
        g0 = r.g("gap1")[0]; check("gap in the drawing", g0, 0.02, 1e-5, "mm", True)


def t_precision():
    """A tilted block slides over many faces, single against double precision, far from the origin."""
    X1, T1 = box((8, 8, 4), (7, 7, 4), (150, 80, 60), True); X2, T2 = box((5, 4, 5), (6, 5, 6), (151.52, 81.47, 64.05), True, tilt(12, 33, np.array([154, 83.5, 66.0]))); X2[:, 2] += 64.02 - X2[:, 2].min()
    p = write("prec", [dict(X=X1, T=T1, E=E1, nu=NU, rho=RHO), dict(X=X2, T=T2, E=E1, nu=NU, rho=RHO, v=(1500.0, 300, -3000.0))], [(1, 2, 0.5)], 6e-5, 5e-7)
    a, b = run(p, wp.float64), run(p, wp.float32); fa, fb = (np.gradient(x.g("PN1")[:, 2], x.t) for x in (a, b)); print(" single against double precision")
    check("peak force", np.abs(fb).max(), np.abs(fa).max(), 0.005, "N"); check("normal impulse", b.g("PN1")[-1, 2], a.g("PN1")[-1, 2], 0.002, "N s"); check("friction impulse", b.g("PT1")[-1, 0], a.g("PT1")[-1, 0], 0.005, "N s")


def t_speed(n=160):
    """412,000 surface nodes in contact range: set-up, search and force time on one processor thread, memory."""
    X1, T1 = box((n / 2, n / 2, 0.5), (n, n, 1), (0, 0, 0), True); X2, T2 = box((n / 2, n / 2, 0.5), (n, n, 1), (0.13, 0.17, 0.50005), True); b = 0.1; nb = len(X1); tm = []
    d = NS(X=np.concatenate([X1, X2]), t10=np.concatenate([T1, T2 + nb])[:, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]].astype(np.int32), t10_part=np.repeat([1, 2], [len(T1), len(T2)]), t4=np.zeros((0, 4), np.int32), t4_part=np.zeros(0, int),
           sh4=np.zeros((0, 4), np.int32), sh4_part=np.zeros(0, int), mats={1: NS(E=E1, nu=NU)}, props={}, parts={1: NS(mat=1, prop=1), 2: NS(mat=1, prop=1)}, surf={1: NS(parts=[1]), 2: NS(parts=[2])}, type2=[], grnod={},
           type24=[NS(id=1, surf1=1, surf2=2, istf=0, grnd=0, iedge=0, gapmax_s=0, gapmax_m=0, stmin=0, stmax=0, igap0=1, ipen0=0, ipenmax=0, stfac=1.0, fric=0.2, inacti=0, viss=0, ifric=0, ifiltr=0)])
    st = core.State(d.X, wp.float32, DEV); t = time.thread_time(); c = Contact(d, st); t0 = time.thread_time() - t; st.m_np[:] = 1e-10; st.v_np[nb:, 2] = -1000.0; c.link(st); st.freeze(); c.start(st); c.forces(st, 0.0, 0.0)
    sync = lambda: wp.synchronize() if DEV != "cpu" else None
    for k in range(3): sync(); t = time.perf_counter(); c.search(st); sync(); tm.append(time.perf_counter() - t)
    st.u.assign(np.r_[np.zeros((nb, 3)), np.tile([0, 0, -1e-4], (len(X2), 1))].astype(np.float32)); c.wait = 10 ** 6; c.left = 1e9; tf = []
    for k in range(5): st.f.zero_(); sync(); t = time.perf_counter(); c.forces(st, 0.0, 1e-7); sync(); tf.append(time.perf_counter() - t)
    on = int((c.face.numpy() >= 0).sum())
    print(f" {c.nu} surface nodes, {c.nt} triangles on {c.npr} element faces: set-up {t0:.1f} s; search {min(tm) * 1e3:.0f} ms = {min(tm) / c.nu * 1e9:.0f} ns per node, {c.most} candidates")
    print(f" forces with {c.nact} nodes near a face, {on} touching: {min(tf[1:]) * 1e3:.0f} ms = {min(tf[1:]) / max(c.nact, 1) * 1e9:.0f} ns per near node; memory {c.memory() / 1e6:.0f} MB ({c.memory() / c.ns:.0f} bytes per node-interface pair)")
    check("touching nodes found (all of both facing sides, less the rim)", on / (2 * (2 * n + 1) ** 2), 1.0, 0.02); return c


def rough_pair(d):
    """Two blocks pressed together whose faces touch in the drawing, the nodes off the common plane by up to d: many start a little inside the other block."""
    def off(seed):
        r = np.random.default_rng(seed)
        def f(X): X = X.copy(); k = np.abs(X[:, 2] - 4) < 1e-9; X[k, 2] += r.uniform(-d, d, k.sum()); return X
        return f
    m = dict(E=E1, nu=NU, rho=RHO); X1, T1 = box((8, 8, 4), (7, 7, 4), quad=True, warpf=off(1)); X2, T2 = box((6, 6, 4), (6, 5, 4), (1.03, .97, 4.0), True, off(2))
    return write("rough", [dict(X=X1, T=T1, held=np.flatnonzero(X1[:, 2] < 1e-9), **m), dict(X=X2, T=T2, v=(0, 0, -300.0), **m)], [(1, 2, 0.2)], 3e-5, 1e-7)


def t_rough():
    """Faces that touch from the start: nodes that begin inside are ignored until they have come out. Reference: OpenCourant."""
    from solids import Solids
    for d, J, F in ((1e-4, 9.1796e-5, 9.8997), (5e-3, 9.8572e-5, 8.2306)):
        r = run(rough_pair(d), wp.float64, solid=Solids, extra=(Start,)); P = r.g("PN1")[:, 2]; T = r.t[-1]; t = np.linspace(0, T, 400); h = T / 50
        f = (np.interp(t + h / 2, r.t, P) - np.interp(t - h / 2, r.t, P)) / h
        check(f"off by {d:g} mm: normal impulse", abs(P[-1]), J, 0.02, "N s"); check(f"off by {d:g} mm: peak force", np.abs(f).max(), F, 0.02, "N")


def t_flush():
    """Faces that touch exactly, in a tilted plane, coordinates with 10 digits as in the decks: the nodes are about 1e-9 mm off and push from the first step. Reference: OpenCourant."""
    from solids import Solids
    m = dict(E=E1, nu=NU, rho=RHO); q = tilt(12, 33, np.zeros(3)); f = lambda X: np.array([[float(f"{x:.10g}") for x in r] for r in q(X) + [31.0, 42.0, 53.0]])
    X1, T1 = box((8, 8, 4), (7, 7, 4), quad=True); X2, T2 = box((6, 6, 4), (6, 5, 4), (1.03, .97, 4.0), True); v = tuple(-300.0 * q(np.eye(3))[2])
    p = write("flush", [dict(X=f(X1), T=T1, held=np.flatnonzero(X1[:, 2] < 1e-9), **m), dict(X=f(X2), T=T2, v=v, **m)], [(1, 2, 0.2)], 3e-5, 1e-7)
    for lab, real in (("double", wp.float64), ("single", wp.float32)):
        r = run(p, real, solid=Solids, extra=(Start,)); P = r.g("PN1")[:, 2]; t = np.linspace(0, r.t[-1], 400); h = r.t[-1] / 50; F = (np.interp(t + h / 2, r.t, P) - np.interp(t - h / 2, r.t, P)) / h
        check(f"{lab}: normal impulse", abs(P[-1]), 7.2467e-5, 0.03, "N s"); check(f"{lab}: peak force", np.abs(F).max(), 10.404, 0.03, "N")


def t_glued():
    """Two touching blocks, part of the upper one's nodes also tied to the lower (TYPE2, Spotflag 27), moving apart: the tied mid nodes keep their contact. Reference: OpenCourant."""
    from solids import Solids
    from links import Tied
    m = dict(E=E1, nu=NU, rho=RHO); X1, T1 = box((8, 8, 4), (7, 7, 4), quad=True); X2, T2 = box((6, 6, 4), (6, 5, 4), (1.03, .97, 4.0), True)
    p = write("glued", [dict(X=X1, T=T1, held=np.flatnonzero(X1[:, 2] < 1e-9), **m), dict(X=X2, T=T2, v=(0, 0, 300.0), **m)], [(1, 2, 0.2)], 3e-5, 1e-7)
    g = np.flatnonzero((X2[:, 2] < 4.02) & (X2[:, 0] < 3.1)) + len(X1) + 1; s = open(p).read()
    tie = "/GRNOD/NODE/900\ntied\n" + "".join("".join(f"{x:10d}" for x in g[q:q + 10]) + "\n" for q in range(0, len(g), 10)) + "/INTER/TYPE2/9\ntie\n"
    tie += f"{900:10d}{1:10d}{1:10d}{27:10d}{0:10d}{0:10d}{1:10d}{0:10d}{.25:20g}\n{0:20d}{0.05:20g}{'':20s}{0:10d}\n"; open(p, "w").write(s.replace("/TH/INTER/1", tie + "/TH/INTER/1", 1))
    r = run(p, wp.float64, solid=Solids, extra=(Start, Tied)); P = r.g("PN1")[:, 2]; t = np.linspace(0, r.t[-1], 400); h = r.t[-1] / 50; q = r.c.np_; xs, xn = r.c.xs.numpy(), r.c.xn.numpy()
    f = (np.interp(t + h / 2, r.t, P) - np.interp(t - h / 2, r.t, P)) / h
    n = sum(np.isin(q.tri, xn[xs[j]:xs[j + 1]]).any(1).sum() for j in range(len(q.un)) if xs[j + 1] > xs[j])
    check("node and face pairs left out", n, 552, 0); check("normal impulse", abs(P[-1]), 2.1331e-5, 0.03, "N s"); check("peak force", np.abs(f).max(), 1.8520, 0.03, "N")


class Kick(core.Part):
    """Throws all nodes with x0 above 0 to a speed at one moment, as a hard blow does to a light part."""
    at, v = 3e-7, (0.0, 0.0, -40e3)
    def __init__(s, d, st): s.up = st.X[:, 2] > 4.0 + 1e-9; s.done = False
    def scatter(s, st, t, dt):
        if s.done or t < s.at: return
        v = st.v.numpy(); v[s.up] = s.v; st.v.assign(v); s.done = True


def t_blow():
    """A resting block 0.125 mm above another, just outside the search margin, is thrown at it with 40 m/s between two looks: it must not get in unseen."""
    m = dict(E=E1, nu=NU, rho=RHO); X1, T1 = box((8, 8, 4), (7, 7, 4)); X2, T2 = box((4, 4, 2), (4, 4, 2), (2.03, 1.97, 4.125))
    p = write("blow", [dict(X=X1, T=T1, held=np.flatnonzero(X1[:, 2] < 1e-9), **m), dict(X=X2, T=T2, **m)], [(1, 2, 0.2)], 6e-6, 1e-7)
    r = run(p, wp.float64, extra=(Kick,), dtmax=1e-7)
    check("normal impulse (reference: a look every step)", abs(r.g("PN1")[-1, 2]), 1.43655e-3, 0.02, "N s"); check("late looks", r.c.late, 0, 0, absolute=True)


def t_flood():
    """The faces of a runaway node cover the model: more pairs than 32 bits can count must end in a clear message, not in a write out of bounds."""
    m = dict(E=E1, nu=NU, rho=RHO); X1, T1 = box((2, 2, 1), (2, 2, 1)); X2, T2 = box((2, 2, 1), (2, 2, 1), (0, 0, 1.01))
    d = deck.read(write("flood", [dict(X=X1, T=T1, **m), dict(X=X2, T=T2, **m)], [(1, 2, 0.2)], 1e-6, 1e-7)); st = core.State(d.X, wp.float64, DEV); c = Contact(d, st); core.Sim(st, [c, Blocks(d, st)]); c.search(st)
    scan = wp.utils.array_scan; said = ""
    def many(a, b, inclusive=True):                                         # as if every slot had found 2^32 / slots faces
        if a is c.ncand: a.fill_(2**32 // c.ns + 1)
        scan(a, b, inclusive=inclusive)
    fill = []; k = c.k; launch = wp.launch
    def watch(f, *a, **b):
        if f is k.search and a[1][-2] == 1: fill.append(1); return          # the pass that would write; not run here
        launch(f, *a, **b)
    wp.utils.array_scan, wp.launch = many, watch
    try: c.search(st)
    except RuntimeError as e: said = str(e)
    finally: wp.utils.array_scan, wp.launch = scan, launch
    print("  message:", said or "none", "| list written:", bool(fill), "| room in it:", len(c.cand)); check("stopped with a message before writing", float("too many" in said and not fill), 1, 0)


def t_oc():
    """The same decks on OpenCourant."""
    from shells import Shells
    X1, T1 = box((8, 8, 4), (7, 7, 4), quad=True); steel = dict(E=E1, nu=NU, rho=RHO)
    print(" A TETRA4 block hits a TETRA10 block flat and slides"); X2, T2 = box((4, 4, 5), (5, 5, 6), (1.52, 1.47, 4.05))
    compare("flat", write("oc_flat", [dict(X=X1, T=T1, **steel), dict(X=X2, T=T2, v=(1000.0, 0, -3000.0), **steel)], [(1, 2, 0.2)], 5e-5, 1e-7))
    for q, mu in ((False, 0.5), (True, 0.2)):
        print(f" A tilted TETRA{10 if q else 4} block hits with an edge and slides, friction {mu}"); X2, T2 = box((5, 4, 5), (6, 5, 6), (1.52, 1.47, 4.05), q, tilt(12, 33, np.array([4, 3.5, 6.0]))); X2[:, 2] += 4.02 - X2[:, 2].min()
        compare("edge", write("oc_edge", [dict(X=X1, T=T1, **steel), dict(X=X2, T=T2, v=(1500.0, 300, -3000.0), **steel)], [(1, 2, mu)], 8e-5, 1e-7), real=wp.float32 if q else wp.float64)
    print(" A tilted TETRA10 block lands on a shell plate 1.6 mm thick"); X1, T1 = plate((10, 10), (12, 12), (0, 0, 0)); rim = np.flatnonzero((X1[:, 0] < 1e-9) | (X1[:, 0] > 10 - 1e-9))
    X2, T2 = box((4, 4, 5), (5, 5, 6), (3.52, 3.07, 0.85), True, tilt(4, 7, np.array([5.5, 5, 3.0]))); X2[:, 2] += 0.82 - X2[:, 2].min()
    compare("plate", write("oc_plate", [dict(X=X1, T=T1, E=20000.0, nu=0.2, rho=2e-9, thick=1.6, held=rim), dict(X=X2, T=T2, v=(500.0, 0, -3000.0), **steel)], [(1, 2, 0.2)], 8e-5, 1e-7), body=2, extra=(Shells,))
    print(" The same plate, the block slides off its free edge"); X2, T2 = box((4, 4, 5), (5, 5, 6), (3.52, 7.07, 0.85), True, tilt(-2, 7, np.array([5.5, 9, 3.0]))); X2[:, 2] += 0.81 - X2[:, 2].min()
    compare("free edge", write("oc_free", [dict(X=X1, T=T1, E=20000.0, nu=0.2, rho=2e-9, thick=1.6, held=rim), dict(X=X2, T=T2, v=(0, 3000.0, -1500.0), **steel)], [(1, 2, 0.2)], 1.5e-4, 1e-7), body=2, slide="y", tol=(0.005, 0.005), extra=(Shells,))


CHECKS = dict(block=t_block, slide=t_slide, hertz=t_hertz, plate=t_plate, wall=t_wall, precision=t_precision, rough=t_rough, flush=t_flush, glued=t_glued, blow=t_blow, flood=t_flood, speed=t_speed, oc=t_oc)

if __name__ == "__main__":
    for n in sys.argv[1:] or [k for k in CHECKS if k != "oc"]:
        t = time.time(); print(f"{n}: {CHECKS[n].__doc__.splitlines()[0]}", flush=True); CHECKS[n](); print(f"  ({time.time() - t:.0f} s)", flush=True)
    print("ALL PASS" if not bad else f"FAIL: {bad}")
