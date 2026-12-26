"""The early-stop rule of stop.py on the 24 published OpenCourant drops that ran 2.5 ms or longer: what would stopping have lost?
stop_series.npz, per drop: t (ms), y = height of the cells, board strain (worst 1 %, highest), lid opening, gaps between the cells, every 50 us; h, g = floor force, g of the cells and the board, every 5 us.
Lid opening and gaps are measured on the simplified surfaces of the replay files, so they show when the peaks come, not how high they are."""
import os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, "..")]
import stop
z = np.load(os.path.join(H, "stop_series.npz")); names = sorted({k.split("/")[0] for k in z.files}); bad = 0


def run(k, hold):
    t, y, h, g = (z[f"{k}/{c}"].astype(float) for c in "tyhg"); t, h = t * 1e-3, h * 1e-3
    for i in range(2, len(t)):
        j = h <= t[i]; P = {n: (h[j], g[c][j]) for c, n in enumerate(["floor force", "C1", "C2", "C3", "C4", "board g"])}; P.update({n: (t[:i + 1], y[:i + 1, c]) for c, n in ((1, "strain p99"), (2, "strain max"), (3, "lid opening"))})
        r = stop.rule(t[i], (t[:i + 1], y[:i + 1, 0]), P, (t[:i + 1], y[:i + 1, 4:]), hold, t[-1])
        if r.stop: break
    lost = {n: 100 * (1 - g[c][h <= t[i]].max() / g[c].max()) for c, n in enumerate(["floor force", "C1", "C2", "C3", "C4", "board g"])}; lost.update({n: 100 * (1 - y[:i + 1, c].max() / max(y[:, c].max(), 1e-9)) for c, n in ((1, "strain p99"), (2, "strain max"), (3, "lid opening")) if y[:, c].max() > .05})
    return t[i] * 1e3, t[-1] * 1e3, r, {n: v for n, v in lost.items() if v > .5}, y[:i + 1, 4:].min() - y[:, 4:].min()


for hold in (stop.HOLD, 0.4e-3):
    a = b = 0; hurt = 0
    for k in names:
        at, end, r, lost, gap = run(k, hold); a += at; b += end; hurt += bool(lost) or gap > .02
        if hold == stop.HOLD: print(f"      {k:26s} turned {r.turn * 1e3:.2f}, stopped {at:.2f} of {end:.2f} ms  lost: {', '.join(f'{n} {v:.1f} %' for n, v in lost.items()) or 'nothing'}{f', cell gap {gap:.2f} mm' if gap > .02 else ''}")
    if hold != stop.HOLD: print("      with this hold:", "; ".join(f"{k} {lost} gap {gap:.2f}" for k in names for at, end, r, lost, gap in [run(k, hold)] if lost or gap > .02))
    ok = hurt == 0 if hold == stop.HOLD else hurt > 0; bad += not ok
    print(f"{'PASS' if ok else 'FAIL'}  hold {hold * 1e3:.1f} ms: {hurt} of {len(names)} drops lose a peak{'' if hold == stop.HOLD else ' (so the hold time matters)'}; {100 * (1 - a / b):.0f} % less simulated time")
sys.exit(bad)
