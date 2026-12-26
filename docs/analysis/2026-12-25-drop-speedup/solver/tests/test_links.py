"""Tests of links.py: python tests/test_links.py [name ...] (no name: all). Prints numbers and PASS or FAIL.

free      Rbe2 and Rbody in free flight with spin; a chain Rbody <- tie <- Rbe2; loops and double slaves raise
tie       one tied node: forces and motion are transposed to each other; a penalty tie is free of force after a turn
rbe3      force and moment split against a hand calculation
search    screw_pull_100N: tied nodes against OpenCourant's starter listing; speed on 200,000 faces
patch     two tied meshes, tension and bending, against OpenCourant (REF below, made with the same decks; "ref" makes them again)
"""
import os, re, subprocess, sys, time
import numpy as np, warp as wp
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(H))
import core, deck, links, loads, solids, shells
from types import SimpleNamespace as NS

OC = "/tmp/w/1/rel/lin/OpenCourant"; WORK = os.environ.get("LINKS_WORK", "/tmp/s/links/oc")
F4, F8 = wp.float32, wp.float64; bad = []


def check(name, value, limit, note=""):
    ok = value <= limit; print(f"  {'PASS' if ok else 'FAIL'}  {name}: {value:.3g} (limit {limit:g}) {note}")
    if not ok: bad.append(name)


def raises(name, fn, word):
    try: fn(); ok = False; msg = "nothing raised"
    except ValueError as e: msg = str(e); ok = word in msg
    print(f"  {'PASS' if ok else 'FAIL'}  {name}: {msg[:140]}")
    if not ok: bad.append(name)


def blank(X, **kw):
    """A deck without elements."""
    d = NS(X=np.asarray(X, float), nid=np.arange(1, len(X) + 1), grnod={}, rbe2=[], rbody=[], rbe3=[], type2=[], bcs=[], surf={}, parts={}, props={}, mats={}, springs=[],
           t10=np.zeros((0, 10), np.int32), t10_part=np.zeros(0, np.int32), t4=np.zeros((0, 4), np.int32), t4_part=np.zeros(0, np.int32), sh4=np.zeros((0, 4), np.int32), sh4_part=np.zeros(0, np.int32))
    d.__dict__.update(kw); return d


class Masses(core.Part):
    def __init__(s, m, j, v=None, w=None): s.m, s.j, s.v, s.w = m, j, v, w
    def mass(s, st):
        st.m_np += s.m; st.j_np += s.j
        if s.v is not None: st.v_np += s.v
    def start(s, st):
        if s.w is not None: st.w.assign(np.asarray(s.w, st.T.np))


class Fixed(core.Sim):
    """Constant step, no nodal stiffness needed."""
    def pick_dt(s): s.st.dt = s.dtmax


# ------------------------------------------------------------------------------------------------------------------------- free flight
def free():
    rng = np.random.default_rng(1)
    for real, tag, lim in ((F8, "f64", 1e-11), (F4, "f32", 2e-5)):
        # Rbody: flat, off-centre, spinning about no principal axis; 60 turns
        n = 12; X = rng.uniform(-1, 1, (n + 1, 3)) * [3, 2, .5] + [50, 20, -80]; m = np.r_[1e-9, rng.uniform(1, 3, n) * 1e-7]; M = m.sum(); c = m @ X / M; w0 = np.array([300., 500., 200.])
        V = np.array([100., -4000., 30.]) + np.cross(w0, X - c); d = blank(X, grnod={1: np.arange(1, n + 1)}, rbody=[NS(id=1, master=0, sensor=0, ispher=0, mass=0, gr=1, icog=0, J=[0, 0, 0], Jx=[0, 0, 0])])
        st = core.State(d.X, real)
        rb = links.Rbody(d, st); V[0] = m[1:] @ V[1:] / m[1:].sum()
        sim = Fixed(st, [Masses(m, np.zeros(n + 1), V), rb], dtmax=2e-6)
        c0 = st.X[0].copy(); d0 = np.linalg.norm(X[1:, None] - X[None, 1:], axis=2)
        J = sum(q * (np.dot(r, r) * np.eye(3) - np.outer(r, r)) for q, r in zip(m[1:], (X - c0)[1:])); L0 = J @ np.linalg.solve(J, np.cross((X - c0)[1:], m[1:, None] * (V[1:] - V[0])).sum(0)); w = rb.w0_np[0]; E0 = .5 * w @ L0
        for i in range(60000): sim.step()
        x = X + 0; x[0] = c0; x = x + st.u.numpy().astype(float); xx = x[1:]; dd = np.linalg.norm(xx[:, None] - xx[None], axis=2)
        T = st.t; R = rb.q.numpy()[0]; w1 = rb.wd.numpy()[0]; qv, qw = R[:3], R[3]; rot = lambda r: r + 2 * np.cross(qv, np.cross(qv, r) + qw * r); Rm = np.stack([rot(e) for e in np.eye(3)], 1)
        h = -.5 * st.dt * w1; Rm = Rm + np.cross(h, Rm.T).T + .5 * np.cross(h, np.cross(h, Rm.T)).T            # back to the middle of the step, where w is known
        L1 = Rm @ rb.J0.numpy()[0] @ Rm.T @ w1; E1 = .5 * w1 @ L1; turns = np.linalg.norm(w0) * T / 2 / np.pi
        print(f" Rbody {tag}: {st.n} steps, {turns:.1f} turns, tensor principal {np.linalg.eigvalsh(J)}")
        # double: positions are rounded like OpenCourant's (core.py, position), about 1e-13 mm per step at 480 mm
        check(f"rbody {tag} slave distances, mm", abs(dd - d0).max(), 1e-8 if real is F8 else 3e-5)
        check(f"rbody {tag} centre path, mm", np.linalg.norm(st.u.numpy()[0] - V[0] * T), 1e-8 if real is F8 else 2e-2, f"after {np.linalg.norm(V[0] * T):.0f} mm")
        check(f"rbody {tag} angular momentum (relative)", np.linalg.norm(L1 - L0) / np.linalg.norm(L0), 1e-7 if real is F8 else 1e-4)
        check(f"rbody {tag} spin energy (relative)", abs(E1 / E0 - 1), 1e-6 if real is F8 else 1e-4)
        # Rbe2: master in a corner of its slaves; OpenCourant's lumping makes the master the centre of rotation
        d = blank(X, grnod={1: np.arange(1, 5)}, rbe2=[NS(id=1, master=0, tr="111", rot="111", skew=0, gr=1)]); st = core.State(d.X, real); w = np.zeros((n + 1, 3)); w[0] = w0; v = np.zeros((n + 1, 3)); v[0] = [100, -4000, 30]
        sim = Fixed(st, [Masses(m, np.full(n + 1, 1e-9), v, w), links.Rbe2(d, st)], dtmax=2e-6)
        for i in range(60000): sim.step()
        r = (st.u.numpy()[1:5].astype(float) - st.u.numpy()[0]) + X[1:5] - X[0]; th = np.linalg.norm(w0) * st.t; e = w0 / np.linalg.norm(w0); r0 = X[1:5] - X[0]
        ex = r0 * np.cos(th) + np.cross(e, r0) * np.sin(th) + e * (r0 @ e)[:, None] * (1 - np.cos(th))
        jt = 1e-9 * 5 + 2 * (m[1:5] * (r0 ** 2).sum(1)).sum()
        check(f"rbe2 {tag} offsets against exact rotation, mm", abs(r - ex).max(), 1e-9 if real is F8 else 5e-4, f"{th / 2 / np.pi:.1f} turns")
        check(f"rbe2 {tag} mass and inertia moved (relative)", max(abs(st.m_np[0] / m[:5].sum() - 1), abs(st.j_np[0] / jt - 1), abs(st.m_np[1:5]).max()), 1e-12)
    # chain: tie slave 4 <- shell quad node 0 which is an Rbe2 slave of node 5; the force on the last slave must arrive at the master, moment included
    X = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [.3, .4, .85], [2, 2, 0], [9, 9, 9.]]); f = np.array([1., 2., 3.])
    d = blank(X, grnod={1: np.array([4]), 2: np.arange(4)}, sh4=np.array([[0, 1, 2, 3]], np.int32), sh4_part=np.array([1], np.int32), surf={1: NS(parts=[1])},
              rbe2=[NS(id=1, master=5, tr="111", rot="111", skew=0, gr=2)], type2=[NS(id=1, gr=1, surf=1, ignore=1, spotflag=0, dsearch=1., stfac=0, visc=0, istf=0)])
    st = core.State(X, F8); parts = [links.Rbe2(d, st), links.Tied(d, st, tied_mass="kept")]; sim = Fixed(st, [Masses(np.full(7, 1e-6), np.r_[np.full(4, 1e-6), 0, 1e-6, 0])] + parts, dtmax=1e-6)
    st.f.zero_(); st.mo.zero_(); a = st.f.numpy(); a[4] = f; st.f.assign(a)
    for p in sim.parts: p.gather(st, 0, 0)
    check("chain tie -> Rbe2 -> master: force and moment", max(abs(st.f.numpy()[5] - f).max(), abs(st.mo.numpy()[5] - np.cross(X[4] - X[5], f)).max(), abs(st.f.numpy()[:5]).max()), 1e-12, f"levels {st._links.levels}")
    w = st.w.numpy(); w[5] = [1, 2, 3]; st.w.assign(w); st.dt = 1e-6
    for p in sim.parts: p.scatter(st, 0, 0)
    check("chain back: velocity of the last slave, mm/s", abs(st.v.numpy()[4] - np.cross([1, 2, 3], X[4] - X[5])).max(), 2e-5, "second-order term w x (w x r) dt/2 included")
    check("chain mass", abs(st.m_np[5] - 6e-6) + abs(st.m_np[:5]).max(), 1e-18)
    d.rbe2.append(NS(id=2, master=0, tr="111", rot="111", skew=0, gr=3)); d.grnod[3] = np.array([5])
    def go(): st = core.State(X, F8); Fixed(st, [Masses(np.full(7, 1e-6), np.full(7, 1e-6)), links.Rbe2(d, st), links.Tied(d, st)], dtmax=1e-6)
    raises("loop", go, "loop"); d.grnod[3] = np.array([1]); raises("double slave", go, "slave of two"); d.rbe2.pop(); d.bcs.append(NS(tr="100", rot="000", skew=0, gr=1)); raises("held slave", go, "held")


def tie():
    """One slave over a triangle, a quad of a solid-like kind and a shell: forces and motion must be each other's transpose, turning must be free."""
    rng = np.random.default_rng(5); X0 = np.array([[0, 0, 0], [1, .1, 0], [1.1, 1, .05], [0, .9, 0], [.4, .3, .5]])
    for real, tag, lim in ((F8, "f64", 1e-9), (F4, "f32", 2e-4)):
        K = links.make(real); T = core.types(real)
        for nm, kind, mas, h, rot in (("solid triangle", 1, [0, 1, 2, -1], [.5, .2, .3, 0], 0), ("solid quad", 1, [0, 1, 2, 3], [.4, .2, .3, .1], 0), ("shell quad", 0, [0, 1, 2, 3], [.4, .2, .3, .1], 1), ("needle", 2, [0, 1, 2, -1], [.5, .2, .3, 0], 0)):
            X = X0.copy()
            if kind == 2: X[2] = [.5, .0501, 0]
            st = core.State(X, real); a = lambda x, t: st.arr(np.asarray(x), t); F = rng.normal(size=3) * 10; f = np.zeros((5, 3)); f[4] = F; v = rng.normal(size=(5, 3)) * 100; w = rng.normal(size=(5, 3)) * 50 * rot
            ar = [a([0], int), a([4], int), a([mas], wp.vec4i), a([h], T.vec4), a([kind], int), a([rot] * 4 + [0], int)]; st.f.assign(f.astype(T.np)); st.v.assign(v.astype(T.np)); st.w.assign(w.astype(T.np))
            wp.launch(K.tie_gather, 1, ar + [st.x0, st.u, st.f, st.mo, st.k, st.kr, st.zeros(1, T.vec3), 0]); wp.launch(K.tie_scatter, 1, ar + [st.x0, st.u, st.v, st.w, real(0.)])
            g, m, vs = st.f.numpy()[:4].astype(float), st.mo.numpy()[:4].astype(float), st.v.numpy()[4]; power = (g * v[:4]).sum() + (m * w[:4]).sum()
            e = [abs(power - F @ vs) / (np.linalg.norm(F) * np.linalg.norm(vs)), abs(g.sum(0) - F).max()]
            if kind != 2: e.append(abs(np.cross(X[:4], g).sum(0) + m.sum(0) - np.cross(X[4], F)).max())                                  # moment about the origin
            check(f"tie {tag} {nm}: power, force, moment", max(e), lim)
    # penalty tie: turned by 70 degrees and moved it must not pull; stretched by 0.01 it must pull with K times 0.01
        node, mas, h = a([4], int), a([[0, 1, 2, -1]], wp.vec4i), a([[.5, .2, .3, 0]], T.vec4); d0 = st.zeros(1, T.vec3); st = core.State(X0, real); wp.launch(K.pen_first, 1, [node, mas, h, st.x0, st.u, d0])
        th = np.radians(70); e = np.array([1, 2, 2]) / 3; turn = lambda r: r * np.cos(th) + np.cross(e, r) * np.sin(th) + e * (r @ e)[:, None] * (1 - np.cos(th))
        for s, want in ((0., 0.), (.01, 100.)):
            Y = X0.copy(); n = np.cross(Y[1] - Y[0], Y[2] - Y[0]); Y[4] += s * n / np.linalg.norm(n); st.u.assign((turn(Y) + [3, -2, 1] - X0).astype(T.np)); st.f.zero_(); one = a([1e4], real)
            wp.launch(K.pen_force, 1, [node, mas, h, a([1], int), one, st.zeros(1, real), st.zeros(1, real), d0, st.x0, st.u, st.v, st.f, st.k, st.zeros(1, T.vec3), st.zeros(1, real), st.zeros(1, F8), real(0.), 0]); g = st.f.numpy().astype(float)
            check(f"penalty tie {tag} after a 70 degree turn, stretch {s}: force error, N", max(abs(np.linalg.norm(g[4]) - want), abs(g.sum(0)).max(), abs(np.cross(turn(Y), g).sum(0)).max()), 1e-6 if real is F8 else 2e-2, f"force {np.linalg.norm(g[4]):.4g}")


# ------------------------------------------------------------------------------------------------------------------------------- RBE3
def rbe3():
    rng = np.random.default_rng(3); X = rng.uniform(-3, 3, (9, 3)); wt = np.r_[np.full(5, 1.), np.full(3, 2.5)]; W = wt / wt.sum(); F, M = np.array([10., -20., 5.]), np.array([3., 40., -7.])
    c = W @ X[1:]; r = X[1:] - c; J = np.eye(3) * (W * (r * r).sum(1)).sum() - np.einsum("i,ij,ik", W, r, r); Mc = M + np.cross(X[0] - c, F)
    hand = W[:, None] * (F + np.cross(np.linalg.solve(J, Mc), r)); d = blank(X, grnod={1: np.arange(1, 6), 2: np.arange(6, 9)},
        rbe3=[NS(id=1, ref=0, ref_tr="111", ref_rot="111", imod=0, sets=[NS(w=1., tr="111", rot="000", skew=0, gr=1), NS(w=2.5, tr="111", rot="000", skew=0, gr=2)])])
    for real, tag, lim in ((F8, "f64", 1e-12), (F4, "f32", 1e-5)):
        st = core.State(X, real); p = links.Rbe3(d, st); sim = Fixed(st, [Masses(np.r_[2e-7, np.full(8, 1e-6)], np.r_[1e-7, np.zeros(8)]), p], dtmax=1e-9)
        st.f.zero_(); st.mo.zero_(); a = st.f.numpy(); a[0] = F; st.f.assign(a); a = st.mo.numpy(); a[0] = M; st.mo.assign(a); p.gather(st, 0, 0); f = st.f.numpy()[1:].astype(float)
        check(f"rbe3 {tag} split against hand calculation, N", abs(f - hand).max(), lim * 50, f"largest {abs(hand).max():.2f}")
        check(f"rbe3 {tag} sum of forces and moments", max(abs(f.sum(0) - F).max(), abs(np.cross(X[1:] - X[0], f).sum(0) - M).max()), lim * 50)
        v = rng.normal(size=(8, 3)) * 100; a = st.v.numpy(); a[1:] = v; st.v.assign(a); st.dt = 1e-12; p.scatter(st, 0, 0); vr, wr = st.v.numpy()[0], st.w.numpy()[0]
        check(f"rbe3 {tag} virtual power of reference and nodes (relative)", abs((vr @ F + wr @ M) / (f * v).sum() - 1), lim * 50)
        G = W[:, None] * np.cross(np.linalg.inv(J).sum(1), r); check(f"rbe3 {tag} mass, with the inertia term of RBE3T1 (relative)", abs(st.m_np.sum() / (8.2e-6 + abs(G).sum() * 1e-7 / 3) - 1), 1e-12)


# ------------------------------------------------------------------------------------------------------------------------------ search
def search():
    p = H + "/../../decks/small/screw_pull_100N/small_0000.rad.gz"; d = deck.read(p); st = core.State(d.X, F8); t = time.time(); T = links.Tied(d, st); t = time.time() - t; tie = T.ties[0]
    print(f" screw_pull_100N: {tie.n} nodes, {len(tie.node)} tied, {tie.n - len(tie.node)} without a segment, {t:.2f} s"); print("  OpenCourant's starter: 3008 nodes, 882 deleted, 2126 tied, 1127 of them listed with |s| or |t| > 1.02")
    check("tied nodes", abs(len(tie.node) - 2126), 0); check("nodes listed outside their segment", abs(int((abs(tie.st) > 1.02).any(1).sum()) - 1127), 0)
    out = "/tmp/s/links/sp/run/small_0000.out"
    if os.path.exists(out):
        tx = open(out).read(); oc = {}
        for g in re.findall(r"SECONDARY NODE:\s+(\d+)\s+NEAREST SEGMENT :\s+\d+\s+MAIN NODES:\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+S =\s*(\S+)\s+T =\s*(\S+)\s+DIST =\s*(\S+)", tx): oc[int(g[0])] = (tuple(map(int, g[1:5])), *map(float, g[5:]))
        me = {int(d.nid[n]): (tuple(d.nid[m]), *s, x) for n, m, s, x in zip(tie.node, tie.mas, tie.st, tie.dist)}
        check("listed nodes on another segment", sum(me[k][0] != v[0] for k, v in oc.items()), 0, f"of {len(oc)}"); check("largest difference in s, t, distance", max(abs(np.subtract(me[k][1:], v[1:])).max() for k, v in oc.items()), 1e-9)
    # speed: a wavy surface with 200,000 triangles and 30,000 slave nodes
    n = 317; a = np.arange(n) * .5; x, y = np.meshgrid(a, a, indexing="ij"); P = np.stack([x, y, np.sin(x / 5) + np.cos(y / 7)], 2).reshape(-1, 3); i = np.arange((n - 1) * n).reshape(n - 1, n)[:, :-1].ravel()
    tri = np.concatenate([np.c_[i, i + n, i + n + 1], np.c_[i, i + n + 1, i + 1]]); S = np.random.default_rng(0).uniform(1, 150, (30000, 2)); S = np.c_[S, np.sin(S[:, 0] / 5) + np.cos(S[:, 1] / 7) + .05]
    for spot in (0, 27):
        t = time.time(); k = links.search(np.concatenate([P, S]), len(P) + np.arange(len(S)), np.c_[tri, np.full(len(tri), -1)], .15, spot); print(f"  {len(tri)} faces, {len(S)} slaves, Spotflag {spot}: {time.time() - t:.1f} s, {len(k[0])} tied"); check("slaves missed", len(S) - len(k[0]), 0)


# --------------------------------------------------------------------------------------------------------------------- tied meshes
class Model:
    """Writes a small deck."""
    def __init__(s, name): s.name, s.X, s.el, s.gr, s.rest, s.par, s.nn = name, [], [], {}, [], [], 0

    def block(s, part, n, lo, size, kind, prop, seed=0):
        """Box of tetrahedra, six per brick. Returns its corner and mid nodes (ids) with their positions."""
        a = [np.linspace(0, 1, k + 1) for k in n]; G = np.stack(np.meshgrid(*a, indexing="ij"), 3).reshape(-1, 3) * size + lo; ix = lambda i, j, k: (i * (n[1] + 1) + j) * (n[2] + 1) + k
        i, j, k = (q.ravel() for q in np.meshgrid(*map(np.arange, n), indexing="ij")); c = [ix(i + a, j + b, k + e) for a, b, e in ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))]
        T = np.concatenate([np.stack([c[0], c[p], c[q], c[6]], 1) for p, q in ((1, 2), (2, 3), (3, 7), (7, 4), (4, 5), (5, 1))])
        if kind == 10:
            e = np.concatenate([T[:, p] for p in ((0, 1), (1, 2), (0, 2), (0, 3), (1, 3), (2, 3))]); e.sort(1); u, inv = np.unique(e, axis=0, return_inverse=True)
            T = np.c_[T, len(G) + inv.reshape(6, -1).T]; G = np.concatenate([G, G[u].mean(1)])
        return s.add(part, G, T, "TETRA10" if kind == 10 else "TETRA4", prop, 1)

    def plate(s, part, n, lo, size, prop):
        x, y = np.meshgrid(np.linspace(0, size[0], n[0] + 1), np.linspace(0, size[1], n[1] + 1), indexing="ij"); G = np.stack([x, y, 0 * x], 2).reshape(-1, 3) + lo; i, j = (q.ravel() for q in np.meshgrid(np.arange(n[0]), np.arange(n[1]), indexing="ij")); m = n[1] + 1; a = i * m + j
        return s.add(part, G, np.c_[a, a + m, a + m + 1, a + 1], "SHELL", prop, 2)

    def add(s, part, G, T, kw, prop, mat):
        o = s.nn + 1; s.nn += len(G); s.X.append(G); s.el.append((kw, part, T + o)); s.par.append((part, prop, mat)); return NS(id=np.arange(o, o + len(G)), X=G)

    def node(s, x): s.nn += 1; s.X.append(np.array([x], float)); return s.nn
    def group(s, ids): k = len(s.gr) + 1; s.gr[k] = ids; return k

    def tie(s, i, ids, parts, spot, dsearch, ext=True):
        s.rest += [f"/SURF/PART{'/EXT' if ext else ''}/{i}", "main", "".join(f"{p:10d}" for p in parts), f"/INTER/TYPE2/{i}", f"tie {i}", f"{s.group(ids):10d}{i:10d}{1:10d}{spot:10d}{0:10d}{0:10d}{1:10d}{0:10d}{dsearch:20g}"]
        if spot == 27: s.rest += [f"{0:20d}{0.05:20g}{'':20s}{0:10d}"]

    def text(s, tip, T):
        L = ["#RADIOSS STARTER", "/BEGIN", s.name, "      2026", *["                  Mg                  mm                   s"] * 2, "/IOFLAG", f"{1:10d}"][:-2]
        L += ["/MAT/PLAS_JOHNS/1", "elastic", f"{1.2e-9:20g}", f"{2000:20d}{0.35:20g}{0:10d}{0:10d}{0:20d}", f"{1000000:20d}{0:20d}{1:20d}{0:20d}{0:20d}", f"{0:20d}{0:20d}{0:10d}{0:10d}{0:20d}{0:20d}", "".join(f"{0:20d}" for _ in range(5))]
        L += ["/MAT/PLAS_BRIT/2", "plate", f"{2.6e-9:20g}", f"{22500:20d}{0.15:20g}", f"{1000000:20d}{0:20d}{1:20d}{'':20s}{0:20d}", f"{0:20d}{0:20d}{0:10d}{0:10d}{0:20d}"] + [f"{1e20:20g}{1.1e20:20g}{0.999:20g}{1.2e20:20g}"] * 2
        L += ["/PROP/SOLID/1", "solids", "".join(f"{q:10d}" for q in (0, 0, 0, 0, 1000 if s.name.endswith('full') else 2, 0, 0, 0)) + f"{0:20d}"] + ["".join(f"{0:20d}" for _ in range(5))] * 2 + ["         0         0         0"]
        L += ["/PROP/SH_SANDW/3", "plate", f"{24:10d}{0:10d}{0:10d}{0:10d}{0:40d}", "".join(f"{0:20d}" for _ in range(5)), f"{8:10d}{1:10d}{1.6:20g}{0:20d}{'':10s}{0:10d}{0:10d}", f"{1:20d}{0:20d}{0:20d}{0:10d}{0:10d}{1:10d}{0:10d}"]
        L += [f"{0:20d}{0.2:20g}{-.7 + .2 * i:20.10g}{2:10d}{0:10d}{0:20d}" for i in range(8)]
        for p, pr, mt in s.par: L += [f"/PART/{p}", f"part {p}", f"{pr:10d}{mt:10d}{0:10d}"]
        X = np.concatenate(s.X); L += ["/NODE"] + [f"{i + 1:10d}{a:20.10g}{b:20.10g}{c:20.10g}" for i, (a, b, c) in enumerate(X)]; e = 0
        for kw, part, T_ in s.el:
            L.append(f"/{kw}/{part}")
            for r in T_:
                e += 1; f = "".join(f"{q:10d}" for q in r); L += [f"{e:10d}", f] if kw == "TETRA10" else [f"{e:10d}{f}"]
        r = s.rest
        for k, ids in s.gr.items(): L += [f"/GRNOD/NODE/{k}", "group"] + ["".join(f"{q:10d}" for q in ids[i:i + 10]) for i in range(0, len(ids), 10)]
        L += r + ["/TH/NODE/1", "tip", "DEF", f"{tip:10d}{0:10d}", "/END"]
        return "\n".join(L) + "\n", f"#RADIOSS ENGINE\n/RUN/{s.name}/1\n{T:20g}\n/PRINT/-1000\n/TFILE/0\n{T / 400:20g}\n/DT/NODA/CST/0\n{0.9:20g}{0:20d}\n/END\n"


CASES = {"s0_t4": (4, 0), "s27_t4": (4, 27), "gap0_t4": (4, 0), "gap27_t4": (4, 27), "gap27_t10": (10, 27), "pen_t4": (4, 27), "s0_t10": (10, 0), "s27_t10": (10, 27), "pen_t10": (10, 27), "s27_t10_full": (10, 27), "chain_t4": (4, 0), "chain_t10": (10, 0), "sh0_t4": (4, 0), "sh27_t4": (4, 27), "sh0_t10": (10, 0), "sh27_t10": (10, 27), "bolt_rbody": (4, 0), "bolt_rbe3": (4, 0), "edge_rbe2": (0, 0)}


def build(name):
    """A clamped foot (block or plate), a finer block tied on it, step load at the top. Lengths in mm."""
    kind, spot = CASES[name]; m = Model(name); force = (.2, .1, 20.); T = 1.5e-3
    if name == "edge_rbe2":                                                       # two plates side by side, joined by rigid links over a 0.5 mm slot
        a = m.plate(1, (12, 4), np.array([0, 0, 0.]), (12, 4), 3); b = m.plate(2, (12, 8), np.array([12.5, 0, .3]), (12, 4), 3); hold = a.id[a.X[:, 0] < 1e-9]; e = a.id[a.X[:, 0] > 12 - 1e-9]; f = b.id[b.X[:, 0] < 12.5 + 1e-9]
        for i, q in enumerate(e): m.rest += [f"/RBE2/{i + 1}", "link", f"{q:10d}   111 111{0:10d}{m.group(f[[2 * i, min(2 * i + 1, 8)]] if i < 4 else f[8:9]):10d}{0:10d}"]
        top = b.id[b.X[:, 0] > 24.5 - 1e-9]; force = (2., 0, .05); tip = top[4]; T = 6e-3; clamp = "111 111"
    else:
        rng = kind == 10; size = np.array([4., 4., 8.]); gap = .1 if name.startswith(("pen", "gap")) else 0.
        if name.startswith("sh"):
            a = m.plate(1, (12, 12), np.array([-4., -4., 0]), (12, 12), 3); hold = a.id[(abs(a.X[:, 0] + 4) < 1e-9) | (abs(a.X[:, 0] - 8) < 1e-9)]; z = .85; clamp = "111 111"
        else: a = m.block(1, (2, 2, 4) if not rng or name.startswith("chain") else (1, 1, 2), np.zeros(3), size, kind, 1); hold = a.id[a.X[:, 2] < 1e-9]; z = 8 + gap; clamp = "111 000"
        if name.startswith("bolt"): z = 8.5
        b = m.block(2, (3, 3, 5) if not rng else (2, 2, 3), np.array([0, 0, z]), size, kind, 1); foot = b.id[b.X[:, 2] < z + 1e-9]; top = b.id[b.X[:, 2] > z + 8 - 1e-9]
        tip = b.id[np.argmin(np.linalg.norm(b.X - [2, 2, z + 8], axis=1))] if rng else b.id[np.argmin(np.linalg.norm(b.X - [4 / 3, 4 / 3, z + 8], axis=1))]
        if name.startswith("bolt"):
            seat = a.id[a.X[:, 2] > 8 - 1e-9]; p, q = m.node((1.5, 2.3, 7.5) if name == "bolt_rbody" else (2, 2, 8.)), m.node((2, 2, 8.6 if name == "bolt_rbody" else 8.5))
            for i, (n, g) in enumerate(((p, seat), (q, foot))):
                if name == "bolt_rbody": m.rest += [f"/RBODY/{i + 1}", "body", "".join(f"{x:10d}" for x in (n, 0, 0, 0)) + f"{0:20d}{m.group(g):10d}{0:10d}{0:10d}{0:10d}", *["".join(f"{0:20d}" for _ in range(3))] * 2, f"{0:10d}{0:10d}{0:10d}"]
                else: m.rest += [f"/RBE3/{i + 1}", "cloud", f"{n:10d}   111 111{1:10d}{0:10d}{0:10d}", f"{1:20d}   111 000{0:10d}{m.group(g):10d}"]
            m.par.append((9, 9, 0)); z0 = "".join(f"{0:20d}" for _ in range(5)); m.rest += ["/PROP/SPR_GENE/9", "screw", f"{1e-7:20g}{1e-7:20g}" + "".join(f"{0:10d}" for _ in range(6))]
            for K in (3000, 3000, 20000, 60000, 60000, 60000): m.rest += [f"{K:20d}{0:20d}{0:20d}{0:20d}{0:20d}", "".join(f"{0:10d}" for _ in range(5)) + f"{'':10s}{0:20d}{0:20d}", f"{0:20d}{0:20d}{0:20d}{0:20d}"]
            m.rest += [f"{0:20d}{0:20d}", "/SPRING/9", f"{99999:10d}{p:10d}{q:10d}"]
        else: m.tie(1, foot, [1], spot, .85 + .15 if name.startswith("sh") else .15, not name.startswith("sh"))
        if name.startswith("pen"):                                                # a light spider on the slave nodes makes OpenCourant switch them all to penalty
            q = m.node((2, 2, z + .5)); g = m.group([q]); m.rest += [f"/ADMAS/0/1", "dot", f"{1e-10:20g}{g:10d}", "/RBE3/1", "cloud", f"{q:10d}   111 111{1:10d}{0:10d}{0:10d}", f"{1:20d}   111 000{0:10d}{m.group(foot[:9] if rng else foot):10d}"]
        if name.startswith("chain"):                                              # the main surface is itself glued to a rigid body, partly: a chain of two
            q = m.node((1.5, 2.3, 7.5)); m.rest += ["/RBODY/1", "body", "".join(f"{x:10d}" for x in (q, 0, 0, 0)) + f"{0:20d}{m.group(a.id[(a.X[:, 2] > 8 - 1e-9) & (a.X[:, 0] < 2.1)]):10d}{0:10d}{0:10d}{0:10d}", *["".join(f"{0:20d}" for _ in range(3))] * 2, f"{0:10d}{0:10d}{0:10d}"]
        if name.startswith("sh"): force = (.2, .1, 5.); T = 2.5e-3
    m.rest += ["/BCS/1", "clamp", f"   {clamp}{0:10d}{m.group(hold):10d}", "/FUNCT/1", "step", f"{0:20d}{1:20d}", f"{1:20d}{1:20d}"]; g = m.group(top)
    for i, x in enumerate("XYZ"):
        if force[i]: m.rest += [f"/CLOAD/{i + 1}", "load", f"{1:10d}{x:>10s}{0:10d}{0:10d}{g:10d}{0:10d}{1:20d}{force[i] / len(top):20.10g}"]
    return m.text(int(tip), T), int(tip) - 1


def write(name):
    os.makedirs(f"{WORK}/{name}", exist_ok=True); (a, b), tip = build(name); p = f"{WORK}/{name}/{name}_0000.rad"; open(p, "w").write(a); open(p.replace("0000", "0001"), "w").write(b); return p, tip


def fit(t, u):
    """Mean and main frequency of a step response a + b cos + c sin, with a second mode left in the rest."""
    from scipy.optimize import minimize_scalar
    def res(f, full=False):
        A = np.stack([np.ones_like(t), np.cos(2 * np.pi * f * t), np.sin(2 * np.pi * f * t)], 1); c = np.linalg.lstsq(A, u, rcond=None)[0]; e = ((A @ c - u) ** 2).sum(); return (e, c) if full else e
    fs = np.linspace(.4 / t[-1], 40 / t[-1], 1500); i = np.argmin([res(f) for f in fs]); r = minimize_scalar(res, bounds=(fs[max(i - 1, 0)], fs[min(i + 1, 1499)]), method="bounded"); return res(r.x, True)[1][0], r.x


def run_oc(name):
    p, _ = write(name); env = dict(os.environ, RAD_CFG_PATH=OC + "/hm_cfg_files", OPENRADIOSS_PATH=OC, RAD_H3D_PATH=OC + "/extlib/h3d/lib/linux64", LD_LIBRARY_PATH=f"{OC}/extlib/hm_reader/linux64:{OC}/extlib/h3d/lib/linux64", OMP_NUM_THREADS="1", OMP_STACKSIZE="400m"); w = f"{WORK}/{name}"
    r = lambda *a: subprocess.run(a, cwd=w, env=env, capture_output=True, text=True).stdout
    s = r(OC + "/exec/starter_linux64_gf", "-i", name + "_0000.rad", "-np", "1")
    if not re.search(r"\s0 ERROR\(S\)", s): raise RuntimeError(s[-3000:])
    e = r(OC + "/exec/engine_linux64_gf", "-i", name + "_0001.rad", "-nt", "1"); 
    if "NORMAL TERMINATION" not in e: raise RuntimeError(e[-2000:])
    r(OC + "/exec/th_to_csv_linux64_gf", name + "T01"); a = np.genfromtxt(f"{w}/{name}T01.csv", delimiter=",", skip_header=1); return a[:, 0], a[:, 24:27]


def run_me(name, real, mode="condensed", **kw):
    p, tip = write(name); d = deck.read(p); st = core.State(d.X, real); so = solids.Solids(d, st, mode="plain" if name.endswith("full") else mode); T = links.Tied(d, st, **kw)
    parts = [loads.AddedMass(d, st), loads.PointLoads(d, st), loads.Held(d, st), so, shells.Shells(d, st), loads.Springs(d, st), T, links.Rbe2(d, st), links.Rbe3(d, st), links.Rbody(d, st), so.late]
    sim = core.Sim(st, parts, dtmin=d.run.dtmin); n = 400; out = []; t0 = time.time()
    while st.t < d.run.tend:
        if st.t >= len(out) * d.run.tend / n: out.append(np.r_[st.t, st.u[tip:tip + 1].numpy()[0]])
        sim.step()
    out = np.array(out); return out[:, 0], out[:, 1:], T, sim, time.time() - t0


def st_levels(sim): return sim.st._links.levels if hasattr(sim.st, "_links") else 0


# OpenCourant: mean and frequency of the tip in x (bending), then in z (tension); mm, Hz
REF = {
    's0_t4': [0.00436035, 4892.49, 0.00980326, 20975.6],
    's27_t4': [0.00436035, 4892.49, 0.00980326, 20975.6],
    'pen_t4': [0.00458482, 4788.84, 0.0102964, 20352.6],
    's0_t10': [0.00583645, 3266.99, 0.00971928, 21447.0],
    's27_t10': [0.00583645, 3266.99, 0.00971928, 21447.0],
    'pen_t10': [0.00630076, 3137.81, 0.0113764, 18731.6],
    's27_t10_full': [0.0058213, 3319.06, 0.0097438, 20242.1],
    'sh0_t4': [0.000885765, 12682.0, 0.00168913, 12651.3],
    'sh27_t4': [0.000885765, 12682.0, 0.00168913, 12651.3],
    'sh0_t10': [0.000985747, 10133.8, 0.00163879, 15978.7],
    'sh27_t10': [0.000985747, 10133.8, 0.00163879, 15978.7],
    'bolt_rbody': [0.00932949, 3874.58, 0.0104786, 17494.1],
    'bolt_rbe3': [0.00480243, 4221.93, 0.0112714, 15813.9],
    'edge_rbe2': [-0.0129285, 66.8332, 0.00351609, 1271.08],
    'gap0_t4': [0.00436035, 4892.49, 0.00980326, 20975.6],
    'gap27_t4': [0.00440379, 4858.88, 0.00980012, 20977.9],
    'gap27_t10': [0.0059007, 3241.77, 0.00971765, 21445.6],
    'chain_t4': [0.00338425, 21891.9, 0.00940786, 21973.9],
    'chain_t10': [0.00248874, 3227.58, 0.00993518, 20288.1],
}


def patch(*names):
    ref = "ref" in names; names = [n for n in names if n != "ref"] or list(CASES); os.makedirs(WORK, exist_ok=True)
    for n in names:
        if ref or n not in REF:
            t, u = run_oc(n); REF[n] = [*fit(t, u[:, 0]), *fit(t, u[:, 2])]; print(f"  REF {n!r}: {[float(f'{x:.6g}') for x in REF[n]]},")
        a = REF[n]
        for real, tag in ((F8, "f64"), (F4, "f32")):
            t, u, T, sim, sec = run_me(n, real); b = [*fit(t, u[:, 0]), *fit(t, u[:, 2])]; c = f"levels {st_levels(sim)} " + " ".join(f"tie {k}: {v.tied} tied {v.penalty} penalty {v.follow} follow of {v.slaves}" for k, v in T.count.items())
            if tag == "f64": print(f" {n}: {c}; {sim.st.n} steps, {sec:.0f} s; energy {({k: float(f'{v:.3g}') for p in sim.parts for k, v in p.energy(sim.st).items()})}")
            print(f"   {tag}  bending mean {b[0]:.5g} mm, {b[1]:.5g} Hz; tension mean {b[2]:.5g} mm, {b[3]:.5g} Hz; OpenCourant {a[0]:.5g}, {a[1]:.5g}, {a[2]:.5g}, {a[3]:.5g}")
            check(f"{n} {tag} largest difference in deflection and frequency, %", 100 * max(abs(x / y - 1) for x, y in zip(b, a)), 2.0)


if __name__ == "__main__":
    a = sys.argv[1:]; pick = [x for x in a if x in ("free", "tie", "rbe3", "search", "patch")] or ["free", "tie", "rbe3", "search", "patch"]
    for n in pick:
        print(n); patch(*[x for x in a if x in CASES or x == "ref"]) if n == "patch" else globals()[n]()
    print("FAIL: " + ", ".join(bad) if bad else "PASS"); sys.exit(bool(bad))
