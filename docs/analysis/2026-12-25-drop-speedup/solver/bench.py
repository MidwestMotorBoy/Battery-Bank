"""Speed of the solid elements and nodal kernels on a synthetic block, for every variant of solids.py. Under two minutes on an RTX 4090.

    python bench.py [--device cuda:0] [--n 1120000] [--steps 60] [--laws 2,70]
    python bench.py --deck DECK_0000.rad [--warm 3000] [--steps 200] [--ahead 10]      what each speed-up of core.FAST is worth on a real deck

A plate of N ten-node tetrahedra (0.8 mm grid, shaken) with the materials of the small drop: LAW2 = cup plastic, LAW70 = foam slab, both with three damping
elements per Gauss point. It bends without yielding, like most of a real drop. Whole steps of core.Sim are timed first, then every kernel on the card's own
clock. Also printed: cost of one kernel launch and of one small read back, and how far the variants part after the same number of steps.
Nothing else should use the card. Compare `t10` with the counts below: a 4090 does about 630e9 double operations a second."""
import argparse, os, sys, time
from types import SimpleNamespace as NS
import numpy as np, warp as wp
import core, deck as deckmod
from solids import Solids, EDGES

HERE = os.path.dirname(os.path.abspath(__file__))
# double / single operations per TETRA10 and bytes read and written, counted by running the compiled kernels' PTX on the small drop (div = 17, sqrt = 14 operations)
COUNT = {(2, 64): (2720, 17, 2856), (2, 32): (140, 2836, 1856), (70, 64): (2815, 0, 3824), (70, 32): (530, 2205, 2660)}


def block(n):
    """Plate of 8 layers and about n TETRA10: coordinates and elements, sorted along x so that neighbours are close in memory."""
    a = max(2, round((n / 48) ** 0.5)); g = (a, a, 8); X = np.stack(np.meshgrid(*[np.arange(k + 1) for k in g], indexing="ij"), -1).reshape(-1, 3).astype(float)
    inn = ((X > 0) & (X < np.array(g))); X += 0.12 * np.random.default_rng(1).uniform(-1, 1, X.shape) * inn
    at = lambda p: (p[..., 0] * (a + 1) + p[..., 1]) * 9 + p[..., 2]; c = np.stack(np.meshgrid(*[np.arange(k) for k in g], indexing="ij"), -1).reshape(-1, 3); T = []
    for p in ((0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)):
        q = [c]
        for k in p: q.append(q[-1] + np.eye(3, dtype=int)[k])
        T.append(np.stack([at(x) for x in q], 1))
    T = np.stack(T, 1).reshape(-1, 4); D = np.stack([X[T[:, i]] - X[T[:, 0]] for i in (1, 2, 3)], 2); neg = np.linalg.det(D) < 0; T[neg] = T[neg][:, [0, 2, 1, 3]]
    e = np.sort(T[:, EDGES].reshape(-1, 2), 1); u, inv = np.unique(e[:, 0] * len(X) + e[:, 1], return_inverse=True); u = np.stack([u // len(X), u % len(X)], 1)
    Y = np.concatenate([X, 0.5 * (X[u[:, 0]] + X[u[:, 1]])]); C = np.concatenate([T, inv.reshape(-1, 6) + len(X)], 1)
    o = np.argsort(Y[:, 0] * 1e6 + Y[:, 1] * 1e2 + Y[:, 2], kind="stable"); r = np.empty(len(o), np.int64); r[o] = np.arange(len(o))       # corners and mid nodes mixed, as in a real mesh
    return Y[o] * 0.8, r[C]


def fake(X, C, law):
    d = deckmod.read(os.path.join(HERE, "tests", "mini", "full_0000.rad.gz")); pid = {2: 1, 70: 12}[law]; n = len(C); none = np.zeros(0, np.int64)
    return NS(X=X, t10=C, t10_part=np.full(n, pid), t10_id=np.arange(n) + 1, t4=np.zeros((0, 4), np.int64), t4_part=none, t4_id=none, sh4=np.zeros((0, 4), np.int64), parts=d.parts, mats=d.mats,
              props=d.props, funcs=d.funcs, damp=d.damp, grpart=d.grpart, grnod={}, bcs=[], rbody=[], rbe2=[], rwall=[], fails={}, run=d.run)


def clock(dev, step, n):
    """ms per step of every kernel over n steps, on the card's own clock (on the CPU: wall time)."""
    K = {}
    if wp.get_device(dev).is_cuda:
        wp.timing_begin(cuda_filter=wp.TIMING_ALL)
        for _ in range(n): step()
        for r in wp.timing_end(): k = r.name.split("__")[-1]; K[k] = K.get(k, 0) + r.elapsed / n
        return K
    f = wp.launch
    def timed(k, *q, **w): t = time.perf_counter(); f(k, *q, **w); k = k.key.split("__")[-1]; K[k] = K.get(k, 0) + (time.perf_counter() - t) / n * 1e3
    wp.launch = timed
    try:
        for _ in range(n): step()
    finally: wp.launch = f
    return K


def pack(o):
    """One drop, stepped to where contacts are busy; then every speed-up is switched off and on again in turn while it goes on."""
    import run
    s = run.Drop(deckmod.read(o.deck), o.device, wp.float64, elements=wp.float32 if o.elements == 32 else None, ahead=o.ahead); rest = lambda: wp.synchronize_device(o.device); T0 = time.time()
    for _ in range(o.warm): s.sim.step()
    rest(); print(f"{wp.get_device(o.device).name}: {s.st.nn} nodes, step {s.st.n}, {s.st.t * 1e3:.3f} ms, {(time.time() - T0) / max(o.warm, 1) * 1e3:.2f} ms/step with compiling\n{s.contact.tell()}", flush=True)
    def steps():
        for _ in range(25): s.sim.step()                                      # past the next look, and kernels compiled
        rest(); t = time.perf_counter()
        for _ in range(o.steps): s.sim.step()
        rest(); return (time.perf_counter() - t) / o.steps * 1e3
    def record():
        s.record(True); s.log.pop(); q = []
        for slow in (False, True) * 5: rest(); t = time.perf_counter(); s.record(slow); s.log.pop(); q.append((time.perf_counter() - t) * 1e3)
        return np.median(q[::2]), np.median(q[1::2])
    def sets(names, on): core.FAST.update(dict.fromkeys(names, on))
    print(f"\n{'ms per step':28s}{'off':>9s}{'on':>9s}{'saved':>9s}")
    for lab, names in [(k, [k]) for k in core.FAST if k != "sums"] + [("all of them", list(core.FAST))]:
        q = []
        for on in (False, True) * 3: sets(names, on); q.append(steps())
        a, b = np.median(q[::2]), np.median(q[1::2]); print(f"  {lab:26s}{a:9.3f}{b:9.3f}{a - b:9.3f}    single runs {np.round(q, 3)}", flush=True)
    sets(["sums"], False); a = record(); sets(["sums"], True); b = record(); print(f"  one record, ms            {a[0]:9.2f}{b[0]:9.2f}{a[0] - b[0]:9.2f}    every 2 us of the drop\n  one record with strains, ms{a[1]:8.2f}{b[1]:9.2f}{a[1] - b[1]:9.2f}    every 10 us", flush=True)
    sets(core.FAST, False); steps(); A = clock(o.device, s.sim.step, o.steps); sets(core.FAST, True); steps(); B = clock(o.device, s.sim.step, o.steps)
    print(f"\n{'kernel, ms per step':28s}{'all off':>9s}{'all on':>9s}")
    for k in sorted(set(A) | set(B), key=lambda k: -max(A.get(k, 0), B.get(k, 0))): print(f"  {k[-26:]:26s}{A.get(k, 0):9.3f}{B.get(k, 0):9.3f}")
    print(f"  {'sum':26s}{sum(A.values()):9.3f}{sum(B.values()):9.3f}\n{s.contact.tell()}\nall in {time.time() - T0:.0f} s", flush=True)


def main():
    p = argparse.ArgumentParser(); a = p.add_argument; a("--deck"); a("--warm", type=int, default=3000); a("--ahead", type=int, default=10); a("--elements", type=int, default=64, choices=(32, 64)); a("--device", default="cuda:0" if wp.is_cuda_available() else "cpu"); a("--n", type=int, default=1120000); a("--steps", type=int); a("--laws", default="2,70")
    o = p.parse_args(); o.steps = o.steps or (200 if o.deck else 60)
    if o.deck: return pack(o)
    dev = o.device; cuda = wp.get_device(dev).is_cuda; T0 = time.time(); X, C = block(o.n); rest = lambda: wp.synchronize_device(dev)
    print(f"{wp.get_device(dev).name}, warp {wp.config.version}: {len(C)} TETRA10, {len(X)} nodes, made in {time.time() - T0:.1f} s", flush=True); lines = []
    for law in [int(x) for x in o.laws.split(",")]:
        ref = None
        for el in (64, 32):
            t0 = time.time(); d = fake(X, C, law); st = core.State(X, wp.float64, dev); sol = Solids(d, st, elements=wp.float32 if el == 32 else wp.float64); sim = core.Sim(st, [sol, sol.late], cfl=d.run.dtscale, dtmin=d.run.dtmin, ahead=10)
            v = np.zeros_like(X); amp = 60e3 if law == 2 else 15e3; v[:, 2] = amp * np.sin(X[:, 0] / 6) * np.cos(X[:, 1] / 7); v[:, 0] = amp / 3 * np.sin(X[:, 2] / 3); st.v.assign(v); sol._follow(st, 0.0)
            sim.step(); rest(); t1 = time.time()
            for _ in range(300 if cuda else 50): sim.step()                             # over a second on the card, which idles at a low clock
            ts = []
            for _ in range(3):
                rest(); t = time.perf_counter()
                for _ in range(o.steps): sim.step()
                rest(); ts.append((time.perf_counter() - t) / o.steps * 1e3)
            K = clock(dev, sim.step, o.steps)
            u = st.u.numpy().copy(); n = st.n; t10 = next((v for k, v in K.items() if "t10" in k), float("nan"))
            dp, sp, by = COUNT[law, el]; lines.append(f"LAW{law:<3d} elements {el}: step {np.median(ts):7.3f} ms   t10 {t10:7.3f} ms = {len(C) / max(t10, 1e-9) / 1e3:7.1f} M elements/s = {dp * len(C) / max(t10, 1e-9) / 1e6:6.0f} G double/s, {by * len(C) / max(t10, 1e-9) / 1e6:6.0f} GB/s"
                                                              f"   (each {dp} double, {sp} single operations, {by} bytes)")
            print(f"LAW{law}, elements float{el}: set up and compiled in {t1 - t0:.1f} s, {n} steps, ms per step {np.round(ts, 3)}"); [print(f"    {k:28s}{v:9.3f} ms/step") for k, v in sorted(K.items(), key=lambda x: -x[1])]
            if ref is None: ref = u
            else: print(f"    displacement against float64 after {n} steps: {np.abs(u - ref).max() / np.abs(ref).max():.1e} of the largest (foam: about 1e-2 is normal this early, moving the nodes by 1e-9 mm in double does 0.7e-2)")
            sys.stdout.flush(); del sol, sim, st
    a1 = wp.zeros(1, dtype=wp.float64, device=dev); K = core._kernels(wp.float64); at = wp.zeros(1, dtype=wp.int32, device=dev); w = wp.zeros(1, dtype=wp.vec3d, device=dev)
    go = lambda: wp.launch(K.some, 1, [at, w, a1, w, wp.float64(0)], device=dev)
    go(); rest(); t = time.perf_counter(); [go() for _ in range(500)]; tl = time.perf_counter() - t; rest(); t = time.perf_counter()
    for _ in range(300): go(); a1.numpy()
    print(f"\none launch {tl / 500 * 1e6:.1f} us of host time, launch and read back {(time.perf_counter() - t) / 300 * 1e6:.1f} us\n" + "\n".join(lines) + f"\nall in {time.time() - T0:.0f} s")


if __name__ == "__main__": main()
