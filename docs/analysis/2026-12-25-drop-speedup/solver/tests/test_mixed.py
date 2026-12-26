"""Checks of --elements 32 (single precision inside the solid elements, all sums between nodes in double). Run: python tests/test_mixed.py [turn] [foam]

turn   a small loose block flies and turns 184 rad/s for 25,000 steps: momentum, kinetic energy and false stress against double    (2 min)
foam   the LAW70 foam amplifies rounding by itself, so mixed must differ from double no more than double from double with its
       nodes moved by 1e-9 mm                                                                                              (1 min)"""
import os, sys
import numpy as np, warp as wp
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import bench, core
from solids import Solids

F32, F64 = wp.float32, wp.float64; OK = []


def check(name, got, limit):
    OK.append(bool(got <= limit)); print(f"  {'PASS' if OK[-1] else 'FAIL'} {name}: {got:.2e}, limit {limit:.1e}", flush=True)


def start(X, C, law, el, v, damp):
    d = bench.fake(X, C, law); st = core.State(X, F64, "cpu"); d.damp = d.damp if damp else []
    sol = Solids(d, st, elements=el); sim = core.Sim(st, [sol, sol.late], cfl=0.9, dtmin=1e-7); st.v.assign(v); sol._follow(st, 0.0)
    return st, sol, sim


def turn(n=25000):
    X, C = bench.block(500); w = np.array([60.0, -150.0, 90.0]); v = np.array([300.0, 0, -4400.0]) + np.cross(w, X - X.mean(0))
    for law in (2, 70):
        R = []
        for el in (F64, F32):
            st, sol, sim = start(X, C, law, el, v, False); mom = lambda: next(x for k, x in sol.record(st, 0).items() if k.startswith("mom")); p0 = mom()
            for _ in range(n): sim.step()
            R.append((np.linalg.norm(mom() - p0) / np.linalg.norm(p0), sol.kinetic(st), np.abs(sol.stress()).max(), st.u.numpy().copy()))
        a, b = R; print(f"LAW{law}, {n} steps: largest stress double {a[2]:.2e}, mixed {b[2]:.2e} MPa")
        check("momentum lost or gained, mixed", b[0], 1e-6); check("kinetic energy against double", abs(b[1] / a[1] - 1), 1e-5)
        check("stress against double, MPa", abs(b[2] - a[2]), 0.02); check("displacement against double", np.abs(a[3] - b[3]).max() / np.abs(a[3]).max(), 1e-4)


def foam(n=1000):
    X, C = bench.block(3000); v = np.zeros_like(X); v[:, 2] = 15e3 * np.sin(X[:, 0] / 6) * np.cos(X[:, 1] / 7); v[:, 0] = 5e3 * np.sin(X[:, 2] / 3); R = []
    for el, move in ((F64, 0.0), (F32, 0.0), (F64, 1e-9)):
        st, sol, sim = start(X + move * np.random.default_rng(5).uniform(-1, 1, X.shape), C, 70, el, v, True)
        for _ in range(n): sim.step()
        R.append((st.u.numpy().copy(), sol._en().sum(0)[0]))
    d = [np.abs(r[0] - R[0][0]).max() / np.abs(R[0][0]).max() for r in R]; e = [abs(r[1] / R[0][1] - 1) for r in R]
    print(f"foam, {n} steps, double with moved nodes against double: displacement {d[2]:.1e}, internal energy {e[2]:.1e}")
    check("displacement, mixed against double", d[1], 5 * max(d[2], 1e-4)); check("internal energy, mixed against double", e[1], 5 * max(e[2], 1e-4))


if __name__ == "__main__":
    for k in sys.argv[1:] or ("turn", "foam"): globals()[k]()
    print("ALL PASS" if all(OK) else "FAILED"); sys.exit(not all(OK))
