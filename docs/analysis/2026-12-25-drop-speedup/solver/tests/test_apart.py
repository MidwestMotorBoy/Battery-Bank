"""A metal blade pressed into the edge of a PA12 plate until elements are crushed (see APART0 in solids.py). Run: python tests/test_apart.py [seed ...]    (1 min)
Five cases (two in TPU) in which the elements used to throw nodes away, in OpenCourant too, and three dented ones without that, whose blade must leave as in OpenCourant.
`python tests/test_apart.py many FROM TO [WEIGHT]` counts runaways over many random cases (8 s each)."""
import os, sys, time
import numpy as np, warp as wp
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, ".."), H]
import deck, run, test_contact as tc

TEND = 3e-4; EDGES = ((0, 1), (1, 2), (0, 2), (0, 3), (1, 3), (2, 3))
CASES = {6: (1, None), 105: (4, None), 303: (12, None), 9: (1, (166.7, 2384.5, 856.0)), 202: (4, (479.0, 1398.0, 1715.0))}     # seed: (weight of the blade, its speed at the end in OpenCourant, mm/s)
TPU = {123: None, 126: None, 122: (112., -5880., 27.)}


def make(seed, weight=1.0, tpu=False):
    """Writes the deck of this seed: a plate with random mesh, held at the far end, and a blade of random size, mass and speed. Returns its path."""
    r = np.random.default_rng(1000 + seed); h = r.uniform(.35, .6); th = r.choice([1.2, 1.6, 2.0]); L = (7., 5., th); X, T = tc.box(L, [max(1, round(l / h)) for l in L], (0, 0, 0), True)
    corner = np.zeros(len(X), bool); corner[np.unique(T[:, :4])] = True; on = (X < 1e-9) | (X > np.array(L) - 1e-9); X = X + r.uniform(-1, 1, X.shape) * h * r.choice([.1, .2, .28]) * ~on * corner[:, None]
    b = r.uniform(1., 3.); t2 = r.choice([.25, .4, .8]); r.uniform(); X2, T2 = tc.box((b, 3., t2), [max(1, round(l / .35)) for l in (b, 3., t2)], (0, 0, 0), bool(r.integers(2)))
    X2 = tc.tilt(*r.uniform(-15, 15, 2), np.zeros(3))(X2) + [L[0] / 2 - b / 2 + r.uniform(-1, 1), 0, 0]; X2[:, 1] += L[1] + .01 - X2[:, 1].min(); X2[:, 2] += r.uniform(0, th) - X2[:, 2].mean()
    for A, Q in ((X, T), (X2, T2)):
        if Q.shape[1] == 10:
            for j, (p, q) in enumerate(EDGES): A[Q[:, 4 + j]] = (A[Q[:, p]] + A[Q[:, q]]) / 2
    m = r.uniform(3e-7, 1.5e-6) * 4 * weight; v = (r.uniform(-1, 1) * 1500, -r.uniform(2500, 6000), r.uniform(-1, 1) * 1500); at = np.array([28., 10., 80.])
    p = tc.write(f"apart{seed}", [dict(X=X + at, T=T, E=1700., nu=.38, rho=1.01e-9, v=(0, 0, 0), held=np.flatnonzero(X[:, 1] < 1e-9)), dict(X=X2 + at, T=T2, E=1e5, nu=.3, rho=max(8e-9, m / (b * 3 * t2)), v=v)], [(1, 2, .2)], TEND, 1e-6, dtmin=1e-7)
    card = "%20.12g" * 5 + "\n"; s = open(p).read(); s = s.replace(card % (1e9, 0, 1, 0, 0), card % ((10, 30, 1, 0, 0) if tpu else (48, 20, .5, 1.5, 0)), 1)       # PA12 or TPU yields
    if tpu: a = f"{1700:20.12g}{.38:20.12g}"; assert s.count(a) == 1; s = s.replace(a, f"{40:20.12g}{.47:20.12g}")
    open(p, "w").write(s)
    q = p.replace("_0000", "_0001"); s = open(q).read().replace("/END\n", f"/DT/BRICK/DEL/0\n{.9:20g}{3e-9:20g}\n/END\n"); open(q, "w").write(s); return p


def ours(seed, weight, tpu=False, **kw):
    """Highest speed of a plate node (stops at 1,000 m/s), blade speed at the end, elements removed."""
    d = deck.read(make(seed, weight, tpu)); s = run.Drop(d, tc.DEV, wp.float64, **kw); a, b = d.part_nodes([1]), d.part_nodes([2]); top = 0.0
    while s.st.t < TEND and top < 1e6: s.sim.step(); v = s.st.v.numpy(); top = max(top, np.abs(v[a]).max())
    return top, v[b].mean(0), sum(int(g.fc.numpy()[1]) for g in s.solids.groups)


if __name__ == "__main__":
    a = sys.argv[1:]; bad = 0
    if a[:1] == ["many"]:
        for k in range(int(a[1]), int(a[2])): top, v, n = ours(k, float(a[3]) if len(a) > 3 else 1.0); bad += top > 1e5; print(f"{k}: highest speed {top / 1e3:.0f} m/s, blade {np.round(v)}, {n} elements removed", flush=True)
        print(f"{bad} of {int(a[2]) - int(a[1])} with a node above 100 m/s"); sys.exit(int(bad > 0))
    for k in [int(x) for x in a] or CASES:
        w, ref = CASES[k]; t = time.time(); top, v, n = ours(k, w); ok = top < 1e5 and (ref is None or np.linalg.norm(v - ref) < 10); bad += not ok
        print(f"  {'PASS' if ok else 'FAIL'}  seed {k}: highest speed {top / 1e3:.0f} m/s (limit 100), {n} elements removed, blade {np.round(v)}" + (f", OpenCourant {np.round(ref)} (limit 10 mm/s)" if ref else "") + f"  ({time.time() - t:.0f} s)", flush=True)
    for k, ref in TPU.items() if not a else ():                    # corners of a TETRA10 in one plane, see THIN in solids.py
        top, v, n = ours(k, 12, True); ok = top < 1e5 and (ref is None or np.linalg.norm(v - ref) < 25); bad += not ok
        print(f"  {'PASS' if ok else 'FAIL'}  TPU seed {k}: highest speed {top / 1e3:.0f} m/s (limit 100), {n} elements removed, blade {np.round(v)}" + (f", OpenCourant {np.round(ref)} (limit 25 mm/s)" if ref else ", where OpenCourant runs away"), flush=True)
    print("FAIL" if bad else "ALL PASS"); sys.exit(int(bad > 0))
