"""Random small decks with a shell plate in contact, on OpenCourant and here.

    python tests/fuzz_shell.py 0 40          cases 0 to 39: one line each, and how many agree
    python tests/fuzz_shell.py 17            one case, with the moments and places where the two part, and both nudged alike
    python tests/fuzz_shell.py 0 40 --plain  without contact: the plate and the body alone
    python tests/fuzz_shell.py 0 40 --replay contact.py on OpenCourant's own motion, every contact of every step compared (see fuzz_contact.py, whose build comes first)
A case is drawn from its number: a block (TETRA4 or TETRA10, hard or soft) on a plate (skewed, warped, bent, thick or thin), see KINDS;
band, bandhit: with a thin shell tube round the edge like the board's. By name only: ribbon, lip: a thin strip that shares the nodes of the plate's edge
(python tests/fuzz_shell.py 0 40 ribbon --replay).
--cap: with Gap_max_s and Gap_max_m drawn from 0, 0.01, 0.1 and 0.4 mm, as the corrected edge strip of the board has them.
OpenCourant also runs with all nodes moved by up to 1e-7 mm; what that changes is its own scatter. The figures are rms differences over the run in
per cent of OpenCourant's rms: impulse of the block (J), displacement (u) and speed (v) of all plate nodes. A case agrees when each of them is
below 0.5 % or below 3 times the scatter."""
import os, re, sys, time
from types import SimpleNamespace as NS
os.environ.setdefault("CONTACT_TMP", "/tmp/fuzz_shell")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, warp as wp
import test_contact as T, core
from shells import Shells
from solids import Solids
from links import Rbe2

KINDS = ("face", "edge", "corner", "beside", "edgehit", "rest", "band", "bandhit")
LIMIT, TIMES = 0.5, 3.0


def draw(seed, kind=None):
    """A case as a namespace; everything in it can be changed before make() to shrink it."""
    r = np.random.default_rng(seed); k = kind or KINDS[seed % len(KINDS)]; pick = lambda *a: a[r.integers(len(a))]
    return NS(seed=seed, kind=k, thick=pick(1.6, 1.6, 1.6, 0.02), n=(int(r.integers(6, 11)), int(r.integers(6, 11))), skew=pick(0.0, 0.1, 0.3), warp=pick(0.0, 0.0, 0.02, 0.08), bend=pick(0.0, 0.2, -0.2),
              quad=bool(r.integers(2)), E=pick(1700.0, 1700.0, 40.0), size=r.uniform(2, 4, 3).round(2), m=r.integers(3, 6, 3), tilt=r.uniform(-8, 8, 2).round(2) * pick(0.2, 1.0), at=r.uniform(-1, 1, 2), gap=pick(0.003, 0.02),
              v=np.r_[r.uniform(-2500, 2500, 2), -r.uniform(500, 3000)].round(0), mu=pick(0.0, 0.2, 0.5), back=bool(r.integers(2)), swap=bool(r.integers(2)), fixed=bool(r.integers(3)), noise=pick(0.0, 1e-9, 1e-5, 1e-3),
              deep=pick(0.0, 0.0, 1e-3, 5e-3), low=bool(r.integers(2)), tend=6e-5, contact=True, cap=(0.0, 0.0))


def height(X, x, y):
    """Height of the plate's middle at x, y: weighted mean of the four nearest nodes."""
    d = (X[:, 0] - x[:, None]) ** 2 + (X[:, 1] - y[:, None]) ** 2; i = np.argpartition(d, 4, 1)[:, :4]; w = 1 / (np.take_along_axis(d, i, 1) + 1e-12)
    return (X[i, 2] * w).sum(1) / w.sum(1)


def make(c, name="case", nudge=0.0, every=1e-10):          # every step is written: thin shells swing within two steps
    r = np.random.default_rng(c.seed + 10 ** 6); L = 8.0; h = 0.5 * c.thick
    X, Q = T.plate((L, L), c.n, (0, 0, 0)); a = L / np.array(c.n); q = r.uniform(-1, 1, X.shape); on = lambda k: (X[:, k] < 1e-9) | (X[:, k] > L - 1e-9)
    held = np.flatnonzero((X[:, 0] < 1e-9) | ((X[:, 0] > L - 1e-9) & (c.kind != "corner"))); P = X.copy()
    for k in (0, 1): P[~on(k), k] += c.skew * a[k] * q[~on(k), k]
    P[:, 2] += c.warp * q[:, 2] + c.bend * np.sin(np.pi * X[:, 0] / L) * np.cos(np.pi * (X[:, 1] / L - 0.3))
    s = c.size; quad = c.quad; B, C = T.box(s, c.m, (-s[0] / 2, -s[1] / 2, 0), quad); v = c.v.copy(); tl = np.zeros(2) if c.kind == "rest" else c.tilt * [c.kind != "beside" or c.low, 1]
    wall = B[:, 1] < 1e-9 - s[1] / 2; B = T.tilt(*tl, np.array([0, 0, s[2] / 2]))(B); mid = np.array([4.0, 4.0]) + c.at
    if c.kind in ("edge", "beside", "band", "lip"): mid[1] = L + 0.4 * s[1] * c.at[1]
    if c.kind == "corner": mid = L + 0.4 * s[:2] * c.at
    B[:, :2] += mid; side = B[wall]; under = lambda: (B[:, 0] > -0.1) & (B[:, 0] < L + 0.1) & (B[:, 1] > -0.1) & (B[:, 1] < L + 0.1)
    if c.kind == "beside":                                    # from beside the edge: half of them just too low (nothing may catch them), the others come down onto the plate once they are over it
        B[:, 1] += L + c.gap - B[:, 1].min(); v[1] = -abs(v[1]) - 500; i = B[:, 2].argmin(); v[2] *= 0.2 if c.low else 1
        B[:, 2] += h + height(P, B[[i], 0], np.array([L]))[0] - B[i, 2] + (-r.uniform(0.02, 0.3) * min(h, 0.5) if c.low else 0.002 + v[2] / v[1] * (c.gap + 0.02))
    elif c.kind in ("edgehit", "bandhit", "ribbon"):                    # the gap is measured where the block's side passes the plate's edge
        a = side - side.mean(0); B[:, 2] += c.at[0] - s[2] / 2; z = -c.at[0] + s[2] / 2 - side[:, 2].mean() + P[P[:, 1] > L - 1e-9, 2].mean(); k = np.linalg.lstsq(a[:, [0, 2]], a[:, 1], rcond=None)[0]
        B[:, 1] += L + c.gap - side[:, 1].mean() + (abs(k[0]) * s[0] / 2 - k[1] * z) + 0.03 * (c.kind != "edgehit"); v[1] = -abs(v[1]) - 500; v[2] *= 0.3
    elif c.kind == "rest":
        low = B[:, 2] < 1e-9; B[:, 2] += h; B[low, 2] = h + height(P, B[low, 0], B[low, 1]) * (c.warp + abs(c.bend) > 0) + c.noise * r.uniform(-1, 1, low.sum()) - c.deep; v *= 0.3
        if quad:
            for m, (i, j) in enumerate(((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))): B[C[:, 4 + m]] = 0.5 * (B[C[:, i]] + B[C[:, j]])
    else: k = under(); B[:, 2] += h + c.gap - (B[k, 2] - height(P, B[k, 0], B[k, 1])).min()
    bands = []
    if c.kind in ("band", "bandhit"):                        # thin shell tube round the plate's edge at y = L, four nodes on every edge node, held to it by /RBE2
        e = np.flatnonzero(P[:, 1] > L - 1e-9); m = len(e); k = np.arange(m - 1)[:, None] * 4; i = np.arange(4); j = (i + 1) % 4
        R_ = (P[e][:, None] + np.array([[0, 0, -h + 0.005], [0, 0, h - 0.005], [0, -0.4, h - 0.005], [0, -0.4, -h + 0.005]])).reshape(-1, 3); bands = [(R_, np.stack([k + i, k + j, k + 4 + j, k + 4 + i], 2).reshape(-1, 4), e)]
    rbe = bool(bands)
    if c.kind in ("ribbon", "lip"):                          # 0.02 mm strip whose first row of nodes ARE the plate's edge nodes: standing across the edge, or going on in the plane
        e = np.flatnonzero(P[:, 1] > L - 1e-9); m = len(e); far = [[0, 0, 0.8], [0, 0, -0.8]] if c.kind == "ribbon" else [[0, 0.5, 0]]; R_ = np.concatenate([P[e] + z for z in far]); i = np.arange(m - 1); own = e - len(P)
        bands = [(R_, np.concatenate([np.stack([own[i], own[i + 1], k * m + i + 1, k * m + i], 1)[:, :: 1 - 2 * k] for k in range(len(far))]), e)]
    if c.back:
        bands = [(R_ * [1, 1, -1], q[:, ::-1], e) for R_, q, e in bands]; P = P * [1, 1, -1]; B = B * [1, 1, -1]; v[2] *= -1; C = C[:, [0, 2, 1, 3, 6, 5, 4, 7, 9, 8] if quad else [0, 2, 1, 3]]
    if nudge: z = np.random.default_rng(99); P = P + z.uniform(-nudge, nudge, P.shape); B = B + z.uniform(-nudge, nudge, B.shape)
    k = 2 + len(bands); pair = [((k, i) if c.swap else (i, k)) + (c.mu,) for i in range(1, k)]
    p = T.write(name, [dict(X=P, T=Q, E=20000.0, nu=0.2, rho=2e-9, thick=c.thick, held=held), *(dict(X=X, T=q, E=2000.0, nu=0.3, rho=1e-10, thick=0.02) for X, q, _ in bands), dict(X=B, T=C, E=c.E, nu=0.45 if c.E < 100 else 0.39, rho=1.2e-9, v=v)], pair, c.tend, every, dtmin=3e-7 if c.fixed else 1e-9)
    t = open(p).read(); n = len(P) + sum(len(b[0]) for b in bands)
    for q, a in enumerate(bands[0][2] if rbe else ()):
        ids = "".join(f"{len(P) + 4 * q + i:10d}" for i in range(1, 5)); t = t.replace("/END\n", f"/GRNOD/NODE/{1000 + q}\ne\n{ids}\n/RBE2/{q + 1}\ne\n{a + 1:10d}   111 111{0:10d}{1000 + q:10d}\n/END\n")
    t = t.replace("/END\n", "/TH/NODE/3\nplate\nDX        DY        DZ        VX        VY        VZ\n" + "".join(f"{i:10d}{0:10d}n{i}\n" for i in range(1, n + 1)) + "/END\n")
    if any(c.cap): t = re.sub(r"(?m)^(/INTER/TYPE24/.*\n.*\n.*\n).*$", lambda m: m[1] + f"{0:10d}{0:30d}{0:20d}{c.cap[0]:20g}{c.cap[1]:20g}", t)
    if not c.contact: i = t.index("/INTER/"); j = t.index("/TH/INTER"); k = t.index("/TH/PART"); t = t[:i] + t[k:]
    open(p, "w").write(t); return p, n


@wp.kernel(module="unique")
def stop(free: wp.array(dtype=wp.float64), v: wp.array(dtype=wp.vec3d)): v[wp.tid()] *= free[wp.tid()]


class Stop(core.Part):
    """Held nodes limit the step here too, as in OpenCourant (the solver leaves them out, which is right but gives another step): they get their mass back
    and are stopped after each velocity update, before the links look at them."""
    def start(s, st):
        s.free = st.arr(~st.fixed_np, st.real)
        for a, b in ((st.mi, st.m), (st.ji, st.j)): a.assign(np.where(b.numpy() > 0, 1 / np.maximum(b.numpy(), 1e-30), 0).astype(a.numpy().dtype))
    def scatter(s, st, t, dt): wp.launch(stop, st.nn, [s.free, st.v]); wp.launch(stop, st.nn, [s.free, st.w])


class Probe(core.Part):
    """Displacement and speed of the nodes of the plate and its band, momentum of the block, in every record."""
    def __init__(s, d, st, n): s.n = n
    def start(s, st): s.m = st.m_np[s.n:, None].copy()
    def record(s, st, t): v = st.v.numpy().astype(float); return {"u": st.u.numpy()[:s.n].astype(float), "v": v[:s.n], "P": (s.m * v[s.n:]).sum(0), "steps": st.n}


def oc(p, n):
    o = T.opencourant(p); j = [i for i, h in enumerate(o.head) if h.split()[1:] == ["XMOM"]][-1]; k = o.D.shape[1] - 6 * n; D = o.D[:, k:].reshape(-1, n, 6); return NS(t=o.t, P=o.D[:, j:j + 3], u=D[..., :3], v=D[..., 3:], D=o.D, head=o.head)


def here(p, n, **opt): r = T.run(p, solid=Solids, extra=(T.Start, Shells, lambda d, st: Stop(), Rbe2, lambda d, st: Probe(d, st, n)), **opt); r.P, r.u, r.v = r.g("P"), r.g("u"), r.g("v"); return r


def at(r, k, t): a = getattr(r, k); a = a - a[0] if k == "P" else a; q = a.reshape(len(a), -1); return np.stack([np.interp(t, r.t, x) for x in q.T], 1)


def differ(a, b):
    """rms of a - b over the run in per cent of the rms of b, for J, u, v."""
    t = np.linspace(0, min(a.t[-1], b.t[-1]), 300); f = lambda x: np.sqrt((x ** 2).sum()); return np.array([100 * f(at(a, k, t) - at(b, k, t)) / max(f(at(b, k, t)), 1e-9) for k in ("P", "u", "v")])


def one(c, nudges=(1e-7, 1e-9), name="case"):
    p, n = make(c, name); a = oc(p, n); b = here(p, n); d = differ(b, a); s = np.zeros(3); more = []
    for e in nudges: q, _ = make(c, name + "_n", e); more.append(oc(q, n)); s = np.maximum(s, differ(more[-1], a))
    return NS(c=c, a=a, b=b, d=d, s=s, more=more, ok=bool((d <= np.maximum(LIMIT, TIMES * s)).all()), path=p, n=n)


def line(r):
    c = r.c; o = (f"{c.kind:8s} t {c.thick:<4g} E {c.E:<5g} {'T10' if c.quad else 'T4 '} skew {c.skew:<3g} warp {c.warp:<4g} bend {c.bend:<4g} mu {c.mu:<3g} {'back ' if c.back else 'front'} {'fixed' if c.fixed else 'free '} "
                  + (f"noise {c.noise:g} deep {c.deep:g}" if c.kind == "rest" else ""))
    f = lambda x: " ".join(f"{v:8.3g}" for v in x); return f"{c.seed:4d} {'ok  ' if r.ok else 'DIFF'} here {f(r.d)} | OpenCourant itself {f(r.s)} | {r.b.log[-1]['steps']:5d} steps | {o}"


def where(r):
    """First moments at which the two part, against the scatter."""
    t = r.a.t; print("       ms   block's impulse OpenCourant, N s          here less OpenCourant               OpenCourant nudged less OpenCourant     node  speed difference, mm/s")
    for i in np.unique(np.linspace(1, len(t) - 1, 40).astype(int)):
        q = np.array([t[i]]); A = at(r.a, "P", q)[0]; d = [at(x, "P", q)[0] - A for x in (r.b, *r.more[:1])]; w = (at(r.b, "v", q) - at(r.a, "v", q))[0].reshape(-1, 3); j = np.linalg.norm(w, axis=1).argmax()
        print(f"{t[i] * 1e3:9.5f} " + "  ".join(" ".join(f"{x:11.3e}" for x in y) for y in (A, *d)) + f"  {j:5d} {np.linalg.norm(w[j]):9.3g}")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x[0] != "-"]; seeds = [int(a[0])] if len(a) == 1 else range(int(a[0]), int(a[1])); good = []; t = time.time()
    if "--replay" not in sys.argv: print("     difference in % of   J        u        v")
    for s in seeds:
        c = draw(s, a[2] if len(a) > 2 else None); c.contact = "--plain" not in sys.argv
        if "--cap" in sys.argv: c.cap = tuple(np.random.default_rng(s + 5000).choice([0.0, 0.01, 0.1, 0.4], 2))
        if "--replay" in sys.argv:
            import fuzz_contact; k, bad = fuzz_contact.replay(make(c, f"c{os.getpid()}")[0]); good.append(not bad)
            print(f"{s:4d} {c.kind}: {k} contacts compared, {len(bad)} differ, at {len({b[1:3] for b in bad})} nodes", flush=True); continue
        try: r = one(c, name=f"c{os.getpid()}")
        except Exception as e: print(f"{s:4d} FAILED {type(e).__name__}: {str(e)[-600:]}", flush=True); good.append(False); sys.exit(1)
        good.append(r.ok); print(line(r), flush=True)
        if len(seeds) == 1:
            where(r); print("both nudged alike: difference in % of J, u, v (small here but not above: a tie that rounding decides, such as a node on the diagonal between two equally deep faces)")
            for e in (1e-8, 1e-7, 1e-6): p, n = make(c, f"c{os.getpid()}", e); print(f"  {e:g} mm:", " ".join(f"{x:.3g}" for x in differ(here(p, n), oc(p, n))))
    print(f"{sum(good)} of {len(good)} cases " + ("without any difference" if "--replay" in sys.argv else f"agree within {TIMES:g} x OpenCourant's own scatter or {LIMIT:g} %") + f" ({time.time() - t:.0f} s)")
