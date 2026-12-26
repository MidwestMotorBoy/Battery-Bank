"""TETRA4 with averaged volume (Itetra4 = 3) against OpenCourant: PA12 bars bent past yield. Run: python tests/test_nodal.py [case ...] (1 min). References in tests/nodal_oc.json.
`python tests/test_nodal.py decks DIR` only writes the small decks; run OpenCourant and th_to_csv on them, then `python tests/test_nodal.py collect DIR`."""
import csv, json, os, re, sys, tempfile, time
import numpy as np, warp as wp
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(HERE), HERE]
import core, deck, erosion, solids, test_solids as ts

N, L, V, MASS, TEND, EVERY = (10, 2, 3), (20., 4., 6.), (0, 0, -2.2e4), 3e-6, 6e-4, 2e-6
# share: part of the elements that is TETRA4 (picked at random), the others are TETRA10 with the averaged volume of Icpre 2; fail: /FAIL/JOHNSON
CASES = {"all": dict(share=1), "all_damped": dict(share=1, damp=(.05, 500., 3000.)), "all_rate": dict(share=1, C=.03), "all_squash": dict(share=1, v=(-4.5e4, 0, -8e3)), "mix": dict(share=.4), "mix_damped": dict(share=.4, damp=(.05, 500., 3000.)),
         "all_break": dict(share=1, fail=.08), "mix_break": dict(share=.4, fail=.08)}
REF = os.path.join(HERE, "nodal_oc.json")


def write(path, name, share, v=V, C=0, damp=None, fail=None):
    X, T = ts.box(N, L); four = np.random.default_rng(3).permutation(len(T)) < share * len(T)
    used = np.zeros(len(X), bool); used[T[:, :4]] = True; used[T[~four]] = True; new = np.cumsum(used) - 1; X, T = X[used], new[T]
    end = np.flatnonzero(X[:, 0] > L[0] - 1e-9) + 1; root = np.flatnonzero(X[:, 0] < 1e-9) + 1; corner = np.zeros(len(X) + 1, bool); corner[T[:, :4] + 1] = True
    f = lambda *a: "".join(f"{x:20.12g}" for x in a) + "\n"; i = lambda *a: "".join(f"{x:10d}" for x in a) + "\n"; ids = lambda a: "".join(i(*a[k:k + 10]) for k in range(0, len(a), 10))
    o = f"#RADIOSS STARTER\n/BEGIN\n{name}\n      2026\n" + ("%20s" * 3 % ("Mg", "mm", "s") + "\n") * 2
    m = ts.PA12; o += "/MAT/PLAS_JOHNS/1\npa12\n" + f(m["rho"]) + f(m["E"], m["nu"]) + f(m["A"], m["B"], m["n"], 0, 0) + f(C, 1. if C else 0) + f(0, 0, 0, 0, 0)
    if fail: o += "/FAIL/JOHNSON/1\n" + f(fail, 0, 0, 0, 0) + f(1)[:-1] + i(0, 1) + "\n"
    o += "/PROP/SOLID/1\nten\n" + i(0, 0, 0, 0, 2, 0, 0, 0) + f(0, 0, 0) + f(0) + i(0, 0, 0) + "/PROP/SOLID/2\nfour\n" + i(0, 0, 0, 0, 0, 0, 3, 0) + f(0, 0, 0) + f(0) + i(0, 0, 0)
    P = [q for q in (0, 1) if (four == q).any()]              # part 1: TETRA10, part 2: TETRA4
    for q in P: o += f"/PART/{q + 1}\nbar\n" + i(q + 1, 1, 0)
    o += "/NODE\n" + "".join(i(k + 1)[:-1] + f(*x) for k, x in enumerate(X))
    for q in P: o += f"/TETRA4/2\n" + "".join(i(k + 1, *(T[k, :4] + 1)) for k in np.flatnonzero(four)) if q else "/TETRA10/1\n" + "".join(i(k + 1) + i(*(T[k] + 1)) for k in np.flatnonzero(~four))
    o += "/GRNOD/NODE/1\nroot\n" + ids(root) + "/GRNOD/NODE/2\nend\n" + ids(end[corner[end]]) + "/GRNOD/NODE/3\nfree\n" + ids(np.setdiff1d(np.arange(len(X)) + 1, root))
    o += "/BCS/1\nroot\n   111 111" + i(0, 1) + f"/ADMAS/1/1\nend\n{MASS:20.12g}" + i(2) + "/INIVEL/TRA/1\nv\n" + f(*map(float, v))[:-1] + i(3, 0)
    if damp: o += "/GRPART/PART/1\nall\n" + i(*[q + 1 for q in P]) + "/DAMP/FREQUENCY_RANGE/1\ndamp\n" + f(damp[0])[:-1] + f"{1:30d}{0:30d}{1e30:20g}\n" + f(*damp[1:])
    end = end[corner[end]][:4]; o += "/TH/NODE/1\nend\nDEF\n" + "".join(i(k, 0) for k in end) + "/END\n"
    open(f"{path}/{name}_0000.rad", "w").write(o)
    open(f"{path}/{name}_0001.rad", "w").write(f"#RADIOSS ENGINE\n/RUN/{name}/1\n{TEND:20.8g}\n/PRINT/-1000\n/DT/NODA/CST/0\n{.9:20g}{1e-9:20g}\n/DT/BRICK/DEL/0\n{.9:20g}{3e-9:20g}\n/TFILE/0\n{EVERY:20g}\n/END\n")
    return end - 1


def ours(name, real=wp.float64):
    with tempfile.TemporaryDirectory() as tmp: nd = write(tmp, name, **CASES[name]); d = deck.read(f"{tmp}/{name}_0000.rad")
    st = core.State(d.X, real); sol = solids.Solids(d, st); sim = core.Sim(st, [sol, ts.Deck(d, st), erosion.Erosion(d, st, sol), sol.late], cfl=d.run.dtscale, dtmin=d.run.dtmin)
    a = ts.march(sim, TEND, EVERY, lambda: (st.t, *st.u.numpy()[nd].mean(0, dtype=float), sol.energy(st)["internal"])); return a, st.n, sum(int(g.fc.numpy()[1]) for g in sol.groups), len(sol.bad_elements())


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["decks"]:
        os.makedirs(a[1], exist_ok=True)
        for k in CASES: write(a[1], k, **CASES[k])
        sys.exit()
    if a[:1] == ["collect"]:
        out = {}
        for k in CASES:
            r = list(csv.reader(open(f"{a[1]}/{k}T01.csv"))); x = np.array([[float(q) for q in y] for y in r[1:]]); s = open(f"{a[1]}/{k}_0001.out", errors="replace").read(); j = np.array([[q, q + 1, q + 2] for q in range(24, x.shape[1] - 2, 6)][:4])
            out[k] = dict(t=x[:, 0].tolist(), u=x[:, j].mean(1).round(7).tolist(), ei=x[:, 1].tolist(), cycles=int(s.split("TOTAL NUMBER OF CYCLES  :")[1].split()[0]), gone=len(set(re.findall(r"DELETE SOLID ELEMENT\w*(?: NUMBER)?\s+(\d+)", s))))
        json.dump(out, open(REF, "w")); print({k: (v["cycles"], v["gone"], v["u"][-1]) for k, v in out.items()}); sys.exit()
    ref = json.load(open(REF))
    for k in a or CASES:
        r = ref[k]; w = time.time(); x, n, gone, small = ours(k); t, u, e = np.array(r["t"]), np.array(r["u"]), np.array(r["ei"]); y = np.stack([np.interp(t, x[:, 0], x[:, j]) for j in range(1, 5)], 1); top = np.linalg.norm(u, axis=1).max()
        print(f"{k}: {n} steps (OpenCourant {r['cycles']}), {gone} elements removed ({r['gone']}), {small} at small strain, end {np.round(y[-1, :3], 4)} mm ({np.round(u[-1], 4)}), {time.time() - w:.0f} s", flush=True)
        brk = "fail" in CASES[k]; ts.check("largest difference of the end's path / its length", np.linalg.norm(y[:, :3] - u, axis=1).max() / top, 0, .005 if brk else .002)
        if brk: ts.check("elements removed", gone, r["gone"], .05)              # the energy of removed elements is booked differently
        else: ts.check("largest internal energy", y[:, 3].max(), e.max(), .004, "N mm")
    print("ALL PASS" if all(ts.OK) else "FAIL"); sys.exit(int(not all(ts.OK)))
