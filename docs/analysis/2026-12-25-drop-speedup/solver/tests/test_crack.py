"""Checks of breaking: /FAIL/JOHNSON (solids.py), vanishing contact faces and torn ties (erosion.py). Plain script: prints numbers and PASS or FAIL.

    python tests/test_crack.py                   all decks against the stored results of OpenCourant (crack_oc.json)
    python tests/test_crack.py bar punch         some of them (names: see DECKS)
    python tests/test_crack.py oc [names]        runs them on OpenCourant again and stores the results"""
import contextlib, io, json, os, re, subprocess, sys, time
from types import SimpleNamespace as NS
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..")]
import numpy as np, warp as wp
import deck, run, solids
from test_contact import box, tilt, OC

TMP = os.environ.get("CRACK_TMP", "/tmp/s/crack/run"); REF = os.path.join(HERE, "crack_oc.json"); bad = []
PETG = dict(rho=1.27e-9, E=1810.0, nu=.38, A=34.0, B=5.0, n=1.0, fail=(0.03115662922, 0.009296629745, -15.18773582, 0, 0), so=1)   # the real cup of the flat pack
SOFT = {k: v for k, v in PETG.items() if k not in ("fail", "so")}                                                                          # does not break
HARD = dict(rho=7.8e-9, E=20000.0, nu=.3, A=1e9)


def check(what, val, ref, tol, unit="", absolute=False):
    e = abs(val - ref) if absolute else abs(val / ref - 1) if ref else abs(val); ok = bool(e <= tol)
    print(f"  {'PASS' if ok else 'FAIL'}  {what}: {val:.5g} {unit} (OpenCourant {ref:.5g}, " + (f"off {e:.3g}, allowed {tol:g})" if absolute else f"{100 * (val / ref - 1) if ref else 0:+.2f} %, allowed {100 * tol:g} %)"), flush=True)
    if not ok: bad.append(what)


def write(name, bodies, tend, contacts=(), ties=(), every=2e-7, dtmin=1e-9, dtdel=0.0, idel=1):
    """bodies: dict(X, T, mat, [v], [held]); contacts: (body, body, friction); ties: (body, its nodes, main body, Spotflag, search distance)."""
    os.makedirs(f"{TMP}/{name}", exist_ok=True); p = f"{TMP}/{name}/{name}_0000.rad"; o = 0.0
    g = lambda *a: "".join(f"{x:20.12g}" if isinstance(x, (float, np.floating)) else f"{x:10d}" for x in a) + "\n"
    grp = lambda i, a: f"/GRNOD/NODE/{i}\ng{i}\n" + "".join("".join(f"{x:10d}" for x in a[q:q + 10]) + "\n" for q in range(0, len(a), 10))
    u = f"{'Mg':>20s}{'mm':>20s}{'s':>20s}\n"; w = f"#RADIOSS STARTER\n/BEGIN\n{name}\n      2026\n{u}{u}"; n0, N0 = 1, []
    for k, b in enumerate(bodies, 1):
        m = b["mat"]; w += f"/MAT/PLAS_JOHNS/{k}\nm{k}\n" + g(m["rho"]) + g(m["E"], m["nu"]) + g(m["A"], m.get("B", o), m.get("n", 1.0), o, o) + g(m.get("C", o), 1.0 if m.get("C") else o, 0, 0, o, o) + g(o, o, o, o)
        if "fail" in m: w += f"/FAIL/JOHNSON/{k}\n" + g(*map(float, m["fail"])) + g(m.get("e0", 1.0), 0, m["so"], m.get("emin", o), o) + "\n"
        w += f"/PROP/SOLID/{k}\np{k}\n" + g(0, 0, 0, 0, 2 if b["T"].shape[1] == 10 else 0, 0, 0, 0, o) + g(o, o, o, o, o) + g(o, o, o, o, o) + g(0, 0, 0) + f"/PART/{k}\nb{k}\n" + g(k, k, 0)
    w += "/NODE\n"
    for b in bodies: N0.append(n0); w += "".join(f"{n0 + i:10d}{x[0]:20.12g}{x[1]:20.12g}{x[2]:20.12g}\n" for i, x in enumerate(b["X"])); n0 += len(b["X"])
    e = 1
    for k, b in enumerate(bodies, 1):
        t = b["T"] + N0[k - 1]; ten = t.shape[1] == 10; w += f"/TETRA{10 if ten else 4}/{k}\n" + "".join(f"{e + i:10d}" + "\n" * ten + "".join(f"{x:10d}" for x in r) + "\n" for i, r in enumerate(t)); e += len(t)
        nd = np.arange(N0[k - 1], N0[k - 1] + len(b["X"])); w += grp(k, nd) + f"/SURF/PART/EXT/{k}\ns{k}\n{k:10d}\n"
        if "v" in b:
            for j, (sel, v) in enumerate(b["v"]): w += grp(300 + 10 * k + j, nd[sel]) + f"/INIVEL/TRA/{10 * k + j}\nv\n" + g(*map(float, v), 300 + 10 * k + j, 0) + g(o, 0)
        if "held" in b: w += grp(100 + k, nd[b["held"]]) + f"/BCS/{k}\nh\n   111 111" + g(0, 100 + k)
    for q, (a, b, mu) in enumerate(contacts, 1): w += f"/INTER/TYPE24/{q}\nc{q}\n{a:10d}{b:10d}{0:10d}{'':40s}{idel:10d}\n" + g(0) + g(o, o, 1, 0, o, o) + g(1.0, float(mu)) + "       000" + " " * 20 + g(0, o) + g(0, 0, o, 0, o, 0)
    for q, (a, sel, b, spot, ds) in enumerate(ties, 1):
        w += grp(500 + q, N0[a - 1] + sel) + f"/INTER/TYPE2/{50 + q}\nt{q}\n" + g(500 + q, b, 1, spot, 0, 0, 1, 0, ds) + (f"{0:20d}{0.05:20g}{'':20s}{0:10d}\n" if spot == 27 else "")
    if contacts: w += "/TH/INTER/1\nc\nDEF\n" + g(*range(1, len(contacts) + 1))
    open(p, "w").write(w + "/TH/PART/2\np\nDEF\n" + g(*range(1, len(bodies) + 1)) + "/END\n")
    open(p.replace("_0000", "_0001"), "w").write(f"/RUN/{name}/1\n{tend:20g}\n/PRINT/-100\n/DT/NODA/CST/0\n{0.9:20g}{dtmin:20g}\n" + (f"/DT/BRICK/DEL/0\n{0.9:20g}{dtdel:20g}\n" if dtdel else "") + f"/TFILE/0\n{every:20g}\n/END\n")
    return p


# ------------------------------------------------------------------------------------------------ the decks
def cut(X, T, keep):
    """Only the elements whose centre passes `keep`, and the nodes they use."""
    T = T[keep(X[T[:, :4]].mean(1))]; u, i = np.unique(T, return_inverse=True); return X[u], i.reshape(T.shape)


def bar(name, quad=True, tend=2e-4, **m):
    """A bar held at one end, thrown sideways: it breaks at the root."""
    X, T = box((20, 4, 3), (16, 3, 3), quad=quad); r = X[:, 0] < 1e-9
    return write(name, [dict(X=X, T=T, mat=dict(PETG, **m), held=np.flatnonzero(r), v=[(np.flatnonzero(~r), (0, 0, -2.5e4))])], tend)


def plate(name):
    """A plate with a notch on one side, its ends pulled apart: the crack runs from the notch across it."""
    X, T = box((20, 10, 1.2), (24, 12, 1), quad=True); X, T = cut(X, T, lambda c: ~((abs(c[:, 0] - 10) < .84) & (c[:, 1] < 2.5))); L, R = X[:, 0] < 4, X[:, 0] > 16
    return write(name, [dict(X=X, T=T, mat=PETG, v=[(np.flatnonzero(s), (q * 1.5e4, 0, 0)) for s, q in ((L, -1), (R, 1))])], 1e-4)


def punch(name, quad=True, mat=PETG, **kw):
    """A hard block shot through a plate that is held at its rim: contact faces vanish with the elements, the hole lets the block through."""
    X, T = box((16, 16, 1.6), (12, 12, 2), quad=quad); r = np.minimum(X[:, :2], 16 - X[:, :2]).min(1) < 1e-9
    Y, U = box((4, 4, 4), (3, 3, 3), quad=False); Y = tilt(6, 9, np.array([2, 2, 2.]))(Y) + [5.93, 6.11, 0]; Y[:, 2] += 1.62 - Y[:, 2].min()
    return write(name, [dict(X=X, T=T, mat=mat, held=np.flatnonzero(r)), dict(X=Y, T=U, mat=HARD, v=[(np.arange(len(Y)), (0, 0, -4e4))])], 1.2e-4, contacts=[(1, 2, .2)], **kw)


def tie(name, spot=27, quad=True):
    """A heavy block glued on a thin plate that breaks under it: ties let go when the plate's elements are gone."""
    X, T = box((16, 10, 1.2), (12, 8, 1), quad=quad); r = (X[:, 0] < 1e-9) | (X[:, 0] > 16 - 1e-9)
    Y, U = box((5, 5, 4), (4, 4, 3), (5.4, 2.6, 1.2), False)
    return write(name, [dict(X=X, T=T, mat=PETG, held=np.flatnonzero(r)), dict(X=Y, T=U, mat=HARD, v=[(np.flatnonzero(Y[:, 2] > 1.21), (0, 0, 3e4))])], 1.2e-4, ties=[(2, np.flatnonzero(Y[:, 2] < 1.2 + 1e-6), 1, spot, .1)])


def tiep(name):
    """The plate of `tie` thrown away from the block, whose tied nodes are held: with Spotflag 27 these ties are springs (penalty)."""
    X, T = box((16, 10, 1.2), (12, 8, 1), quad=False); Y, U = box((5, 5, 4), (4, 4, 3), (5.4, 2.6, 1.2), False); k = np.flatnonzero(Y[:, 2] < 1.2 + 1e-6)
    return write(name, [dict(X=X, T=T, mat=PETG, v=[(np.arange(len(X)), (0, 0, -3e4))]), dict(X=Y, T=U, mat=HARD, held=k)], 1.2e-4, ties=[(2, k, 1, 27, .1)])


DECKS = dict(bar=lambda n: bar(n), bar4=lambda n: bar(n, False), rate=lambda n: bar(n, C=.03, fail=(.02, .02, -5., .05, 0), e0=10.0, emin=.03), so2=lambda n: bar(n, so=2), so3=lambda n: bar(n, so=3, tend=1e-4), so4=lambda n: bar(n, so=4, tend=1e-4),    # later both solvers blow up with 3 and 4
             plate=plate, punch=punch, punch4=lambda n: punch(n, False), punch0=lambda n: punch(n, False, idel=0), crush=lambda n: punch(n, False, SOFT, dtdel=3.4e-7), crush10=lambda n: punch(n, True, SOFT, dtdel=2.2e-7), tie=tie, tie0=lambda n: tie(n, 0), tie4=lambda n: tie(n, 27, False), tiep=tiep)


# ------------------------------------------------------------------------------------------------ both solvers
def opencourant(name, threads=1, shift=0.0):
    p = DECKS[name](name); dr = os.path.dirname(p)
    if shift:                                                  # moves every node by up to `shift` mm: how far does OpenCourant drift from itself?
        w = open(p).read().split("/NODE\n"); l = w[1].split("\n"); g = np.random.default_rng(1); n = next(i for i, x in enumerate(l) if x.startswith("/"))
        l[:n] = [x[:10] + "".join(f"{float(x[10 + 20 * k:30 + 20 * k]) + g.uniform(-shift, shift):20.13g}" for k in range(3)) for x in l[:n]]; open(p, "w").write(w[0] + "/NODE\n" + "\n".join(l))
    env = dict(os.environ, RAD_CFG_PATH=f"{OC}/hm_cfg_files", RAD_H3D_PATH=f"{OC}/extlib/h3d/lib/linux64", LD_LIBRARY_PATH=f"{OC}/extlib/hm_reader/linux64:{OC}/extlib/h3d/lib/linux64", OMP_STACKSIZE="400m", OMP_NUM_THREADS=str(threads))
    sh = lambda c: subprocess.run(f"ulimit -s unlimited; cd {dr} && nice {c}", shell=True, env=env, capture_output=True, text=True, timeout=500).stdout
    for f in os.listdir(dr):
        if "T01" in f or f.endswith((".out", ".rst")): os.remove(f"{dr}/{f}")
    a = sh(f"{OC}/exec/starter_linux64_gf -i {name}_0000.rad -np 1"); b = sh(f"{OC}/exec/engine_linux64_gf -i {name}_0001.rad -nt {threads}")
    if "NORMAL TERMINATION" not in b: raise RuntimeError("OpenCourant failed\n" + a[-1500:] + b[-1500:])
    d = deck.read(p); w = open(f"{dr}/{name}_0000.out").read(); read = lambda x: {int(q) for q in re.findall(x, w)}         # both programs must read the same cards
    for what, x, y in (("Idel", {q.idel for q in d.type24}, read(r"MAIN ELEMENT \(1:YES-ALL/2:YES-ANY\) :\s+(\d+)")), ("Idel2", {q.idel for q in d.type2}, read(r"FAILURE OF MAIN ELEMENT SET TO\s+(\d+)"))):
        if x != y: raise RuntimeError(f"{name}: {what} is {x} here, but OpenCourant has read {y}")
    sh(f"{OC}/exec/th_to_csv_linux64_gf {name}T01")
    with open(f"{dr}/{name}T01.csv") as fh: h = [" ".join(x.strip().strip('"').split()) for x in fh.readline().split('","')]; A = np.loadtxt(fh, delimiter=",")
    f = lambda w: [(int(x), float(t)) for x, t in re.findall(w + r"\s+(\d+)\s+AT TIME :\s*(\S+)", b)]
    gone = f("DELETE SOLID ELEMENT NUMBER") + [(int(x), 0.0) for x in dict.fromkeys(re.findall(r"-- DELETE SOLID ELEMENTS\s+(\d+)", b))]          # /DT/BRICK/DEL gives no time
    return h, A, gone, f("VANISHED")                                              # elements removed; Gauss points that lost their stress (Ifail_so 2 to 4)


TIMES = (.25, .5, .75, 1.0)                                   # parts of the run at which the histories are compared


def reference(name):
    """What crack_oc.json keeps of a run of OpenCourant."""
    h, A, gone, van = opencourant(name); f = lambda j: [float(f"{np.interp(q * A[-1, 0], A[:, 0], A[:, j]):.6g}") for q in TIMES]; nb = sum(x.endswith(" IE") for x in h)
    r = dict(tend=float(A[-1, 0]), points=len(van), hurt=len({i for i, _ in van}), id=[i for i, _ in gone], t=[t for _, t in gone], IE=f(1), KE=f(2), pz=[f(h.index(f"b{k} ZMOM")) for k in range(1, nb + 1)], dm=float(f"{A[-1, 6] - A[0, 6]:.6g}"))
    j = [j for j, x in enumerate(h) if " var " in x]
    if j: r["PN"] = [f(j[0] + a) for a in range(3)]
    return r


def ours(name, real=wp.float64, squeeze=0.0, **kw):
    d = deck.read(DECKS[name](name)); D = run.Drop(d, "cpu", real, squeeze=squeeze, **kw); L, w = [], time.time()
    while D.st.t < d.run.tend:
        t = D.st.t; D.sim.step()
        if D.st.n % 5 == 1 or D.st.t >= d.run.tend:                                   # forces and energy belong to the time before the step
            e, m = D.solids.energy(D.st), D.solids.record(D.st, t); L.append([t, e["internal"], e["viscous"], sum(D.kinetic())] + [float(m[f"mom{p}"][2]) for p in D.solids.pids] + ([float(x) for x in D.contact.record(D.st, t)["PN1"]] if d.type24 else []))
    return D, np.array(L), time.time() - w


# n = difference of the number of elements gone, both = share of OpenCourant's that stay here, late = the first elements: median time after the message
# of OpenCourant (which comes when an element starts to fade; it is gone 3 or 11 steps later), us; IE, KE, pz (last body), PN (contact impulse) = largest
# difference at the four TIMES over the largest value of OpenCourant; dm = mass gained by ties.
# punch, punch4: near ties at the damage limit decide. OpenCourant itself, with its nodes moved by up to 1e-6 to 1e-3 mm (opencourant(shift=...)), changes by KE 1.0 %,
# impulse 0.7 % and 13 of 495 elements (punch); by IE 2.3 %, KE 3.4 %, pz 3.0 %, impulse 2.8 % and 4 of 229 elements (punch4).
# crush, crush10: no failure law, /DT/BRICK/DEL alone removes them. OpenCourant itself gives 104 to 108 with moved nodes in crush.
# tie: KE and IE differ that much already before the first crack (a shock at t = 0), the momentum of both parts agrees to 1e-4 there.
B = dict(n=0, both=0, late=1, IE=.01, KE=.005, pz=.01); P = dict(n=.03, both=.08, late=1, IE=.02, KE=.03, pz=.03, PN=.04); G = dict(n=0, both=0, late=1, IE=.02, KE=.07, pz=.01, dm=.001)
LIMITS = dict(bar=B, bar4=dict(B, late=6), rate=B, so2=B, so3=dict(B, n=.02), so4=B, plate=dict(B, KE=.015), punch=dict(P, both=.05, KE=.02, pz=.01, PN=.02), punch4=dict(P, both=.04, late=4, IE=.035, KE=.05, pz=.04), punch0=dict(P, both=.03, late=4, KE=.015, PN=.01), crush=dict(P, n=.03, both=.04, KE=.04, IE=.03), crush10=dict(P, n=.05, both=.05, KE=.015, pz=.015, PN=.015),
              tie=G, tie0=G, tie4=dict(G, n=.02, both=.02, late=6, pz=.02), tiep=dict(G, n=.05, both=.05, late=6))


def compare(name, ref, lim, real=wp.float64, squeeze=0.0):
    """squeeze=0: the step length exactly as OpenCourant takes it."""
    D, L, w = ours(name, real, squeeze); i, p, t, m = D.erosion.removed(); a, b = dict(zip(ref["id"], ref["t"])), dict(zip(i.tolist(), t)); both = [k for k in a if k in b]
    print(f"== {name}, {real.__name__}: {D.st.n} steps in {w:.1f} s; gone {len(i)} elements of {len(D.erosion.eid)}, OpenCourant {len(a)}, the same ones {len(both)}")
    f = lambda j: np.array([np.interp(x * ref["tend"], L[:, 0], L[:, j]) for x in TIMES]); nb = len(D.solids.pids)
    def off(what, x, y, key): x, y = np.array(x), np.array(y); check(f"{what}, largest difference / largest value", np.abs(x - y).max() / np.abs(y).max(), 0, lim[key], absolute=True)
    if a:
        check("elements gone", len(i), len(a), lim["n"]); check("share of OpenCourant's elements that go here too", len(both) / len(a), 1, lim["both"], absolute=True)
        n = min(10, len(both)) if ref["t"][0] else 0
        if ref["t"][0]: check("first elements: median delay behind the message of OpenCourant", np.median([b[k] - a[k] for k in both[:n]]) * 1e6 if n else np.inf, 0, lim["late"], "us", True)
    else:
        q = np.concatenate([g.fs.numpy()[:, 1:] >= 1 for g in D.solids.groups if g.fail]); check("elements gone", len(i), 0, 0, absolute=True)
        if ref["points"]: check("Gauss points without stress", q.sum(), ref["points"], lim["n"]); check("elements with such a point", q.any(1).sum(), ref["hurt"], lim["n"])      # no message with Ifail_so 4
    e = np.array(ref["IE"]); off("IE (ours: the nearest value between without and with the viscous work)", np.clip(e, f(1), f(1) + f(2)), e, "IE"); off("KE", f(3), ref["KE"], "KE")
    if np.abs(ref["pz"][-1]).max() > 1e-6: off("z momentum of the last body", f(3 + nb), ref["pz"][-1], "pz")
    if "PN" in ref: off("contact impulse", [f(4 + nb + k) for k in range(3)], ref["PN"], "PN")
    if D.d.type2: D.erosion.record(D.st, 0); check("mass gained by ties that let go", D.erosion.tie_mass, ref["dm"], lim["dm"], "t")
    return D


def raises(what, word, fn):
    try: fn(); got = "nothing"
    except Exception as e: got = str(e)
    ok = word in got; print(f"  {'PASS' if ok else 'FAIL'}  refuses {what}: {got[:110]}", flush=True)
    if not ok: bad.append(what)


def other():
    """Single precision, failure left out, the records of run.py, and cards that must be refused."""
    print("== single precision"); R = json.load(open(REF))
    for n in ("bar", "tie4"): compare(n, R[n], dict(LIMITS[n], n=.05, both=.05, KE=.07, pz=.03, dm=.01), wp.float32)
    print("== with the safer step length for squeezed elements, the default of a run")
    for n in ("so2", "punch", "crush10"): compare(n, R[n], dict(P, n=.06, both=.08), squeeze=solids.SQUEEZE)
    print("== failure=False is a deck without /FAIL"); X = []
    for k in (0, 1):
        p = DECKS["bar"]("bar"); t = open(p).read(); i = t.index("/FAIL"); j = t.index("/PROP")
        if k: open(p, "w").write(t[:i] + t[j:])
        D = run.Drop(deck.read(p), "cpu", wp.float64, failure=bool(k)); X.append((D, [D.sim.step() for _ in range(200)] and D.st.u.numpy().copy()))
    check("largest difference of the movement after 200 steps", np.abs(X[0][1] - X[1][1]).max(), 0, 0, "mm", True); check("Solids.ignored_failure", X[0][0].solids.ignored_failure, True, 0, absolute=True)
    print("== records of run.py"); D = run.Drop(deck.read(DECKS["punch4"]("punch4")), "cpu", wp.float64); out = f"{TMP}/punch4.npz"; q = io.StringIO()
    with contextlib.redirect_stdout(q): D.run(5e-5, out=out, say=1e-3)
    import report; h = report.load_log(out); i, p, t, m = D.erosion.removed()
    check("elements gone at the end of the record", h["gone"][-1].sum(), len(i), 0); check("list of elements in the file", len(h["gone_element"]), len(i), 0); check("lines about them in the log", q.getvalue().count("removed\n"), 40, 0); check("their mass", h["gone_mass"][-1].sum(), m.sum(), 1e-6, "t")
    alive = np.concatenate([g.of.numpy() >= 0 for g in D.solids.groups]); check("elements left", alive.sum(), len(D.erosion.eid) - len(i), 0)
    f = lambda **k: (lambda q: run.Drop(q, "cpu", wp.float64))(deck.read(bar("bad", **k)))
    raises("D5", "D5", lambda: f(fail=(.02, .02, -5., 0, .1))); raises("Ifail_so 7", "Ifail_so", lambda: f(so=7))
    def edit(a, b, n="punch4"):
        p = DECKS[n](n); t = open(p).read(); assert a in t; open(p, "w").write(t.replace(a, b, 1)); return run.Drop(deck.read(p), "cpu", wp.float64)
    raises("another failure law", "/FAIL/BIQUAD", lambda: edit("/FAIL/JOHNSON", "/FAIL/BIQUAD")); raises("Idel 2", "Idel", lambda: edit(f"{'':40s}{1:10d}\n", f"{'':40s}{2:10d}\n"))


if __name__ == "__main__":
    a = sys.argv[1:]; R = json.load(open(REF)) if os.path.exists(REF) else {}
    if a[:1] == ["oc"]:
        for n in a[1:] or DECKS: R[n] = reference(n); print(n, "gone", len(R[n]["id"]))
        json.dump(R, open(REF, "w"), separators=(",", ":")); sys.exit()
    single = a[:1] == ["32"]
    for n in a[single:] or LIMITS: compare(n, R[n], LIMITS[n], wp.float32 if single else wp.float64)
    if not a: other()
    print(f"FAIL: {len(bad)} checks: {', '.join(bad)}" if bad else "PASS: all checks"); sys.exit(bool(bad))
