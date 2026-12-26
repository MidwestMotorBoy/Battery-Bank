#!/usr/bin/env python3
"""Where and when two histories of one deck part: trace.py DECK_0000.rad REF OURS [OURS2] (REF, OURS: OpenCourant folder or .npz of run.py).
Prints board and cell g over time with the time of each peak, then, over time, the size of the speed difference of every part and the
difference of every contact impulse and spring force next to their size. Slow histories (folders) are read once and kept as REF.npz in the working folder."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deck, report


def load(d, p):
    if str(p).endswith(".npz"): return report.load_log(p)
    f = os.path.basename(os.path.normpath(p)) + "_history.npz"
    if not os.path.exists(f): report.save_history(f, report.oc_history(d, p), every=1)
    return report.load_log(f)


def at(h, k, i, T): t = report.times(h, k); return np.stack([np.interp(T, t, h[k][:, i, c]) for c in range(3)], 1)


if __name__ == "__main__":
    d = deck.read(sys.argv[1]); H = [load(d, p) for p in sys.argv[2:]]; a = H[0]; end = min(h["t"][-1] for h in H); np.set_printoptions(linewidth=250, suppress=True)
    T = np.arange(0.05e-3, end, 0.05e-3)
    for p in (71, 21, 22, 23, 24):
        if p not in list(a["part_ids"]): continue
        G = [report.accel_g(h["t"], h["part_v"][:, list(h["part_ids"]).index(p)], report.FC) for h in H]
        print(f"part {p} g: peaks", "  ".join(f"{g.peak:.1f} at {g.t[np.argmax(np.abs(g.y))] * 1e3:.3f} ms" for g in G))
        for g in G: print("   ", " ".join(f"{np.interp(t, g.t, g.y):6.0f}" for t in T))
    S = np.array([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.7, 2.0, 2.4]) * 1e-3; S = S[S <= end]; print("\nms".ljust(26), " ".join(f"{t * 1e3:8.1f}" for t in S))
    for k, ids, u in (("part_v", "part_ids", "speed, mm/s, part"), ("contact_p", "contact_ids", "impulse, mN s, contact"), ("contact_n", "contact_ids", "normal impulse, contact"), ("spring_f", "spring_ids", "force, N, spring")):
        if any(k not in h for h in H): continue
        f = 1e3 if k[:7] == "contact" else 1.0
        for j, i in enumerate(a[ids]):
            x = at(a, k, j, S) * f
            if k != "part_v" and not np.abs(x).any() : continue
            print(f"{u} {i}".ljust(26) + " ".join(f"{v:8.3g}" for v in np.linalg.norm(x, axis=1)))
            for h in H[1:]:
                if i not in list(h[ids]): continue
                q = list(h[ids]).index(i); print("   difference".ljust(26) + " ".join(f"{v:8.2g}" for v in np.linalg.norm(at(h, k, q, S) * f - x, axis=1)))
