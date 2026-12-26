"""Edge strip of the board: a 0.02 mm shell strip standing on the edge of a 1.6 mm plate, sharing the plate's edge nodes, and a solid block flying at it.
Where does the contact start? Without Gap_max the shared nodes stand off by the plate's 0.8 mm; with Gap_max_s = Gap_max_m = 0.01 on the strip's /INTER/TYPE24 the
contact starts at the real surface. Run: python tests/test_edge.py (1 min); with --oc also OpenCourant itself."""
import os, sys
os.environ.setdefault("CONTACT_TMP", "/tmp/test_edge")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, fuzz_shell as F

V = 3500.0                                          # mm/s towards the edge in the straight cases
# gap mm, Gap_max, sideways speed, way to the first force in OpenCourant, its sideways impulse over its pressing one (no friction: must be 0)
CASES = [(0.3, 0.01, 0, 0.292, None), (0.6, 0.01, 0, 0.591, None), (1.3, 0.01, 0, 1.292, None), (1.3, 0, 0, 0.502, None), (0.6, 0.01, 800, 0.590, 0.02), (0.6, 0, 800, 0.479, 1.03)]


def case(gap, cap, side):
    c = F.draw(3, "ribbon"); c.thick = 1.6; c.skew = c.warp = c.bend = c.mu = 0.0; c.n = (8, 8); c.quad = c.back = c.swap = False; c.E = 1700.0; c.size = np.full(3, 3.0); c.m = np.full(3, 4)
    c.tilt = np.zeros(2); c.at = np.zeros(2); c.fixed = True; c.tend = 1.5e-3 if side else 5e-4; c.gap = gap - 0.03; c.cap = (cap, cap); c.v = np.array([side, 0.0 if side else -3000.0, 0.0])
    return F.make(c, f"edge{gap}_{cap}_{side}", every=1e-7)


def read(r, side):
    P = r.P - r.P[0]; k = np.flatnonzero(np.abs(P).max(1) > 1e-3 * abs(r.P[0, 1])); return (500.0 if side else V) * r.t[k[0]], abs(P[-1, 0] / P[-1, 1])


if __name__ == "__main__":
    ok = True
    for gap, cap, side, way, ratio in CASES:
        p, n = case(gap, cap, side); w, q = read(F.here(p, n), side); good = abs(w - way) < 0.02 and (ratio is None or abs(q - ratio) < 0.05); ok &= good
        o = "" if "--oc" not in sys.argv else "   OpenCourant now {:.3f} mm, {:.2f}".format(*read(F.oc(p, n), side))
        print(f"gap {gap} mm, Gap_max {cap:<4g}, sideways {side:3d} mm/s: force from {w:.3f} mm (OpenCourant {way}), sideways / pressing impulse {q:.2f}" + ("" if ratio is None else f" ({ratio})") + ("  ok" if good else "  WRONG") + o, flush=True)
    print("ALL PASS" if ok else "FAILED"); sys.exit(not ok)
