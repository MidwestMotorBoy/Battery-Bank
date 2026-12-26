"""When is a drop over? The rule behind run.py --early-stop. Off by default: a run normally goes to the /RUN time of the deck.

The run may end at time t when all of this holds:
  1. The pack has turned round at least HOLD (0.6 ms) ago: the cells' lowest point along the drop lies that far back.
  2. No watched peak has grown by more than 1 % in the last HOLD: floor force, g of every cell and of the board (all low-passed as in report.py), board
     strain (worst 1 % of the shells and the highest shell), lid opening (most, and worst 1 %).
  3. The least gap between the cells has not shrunk by more than 0.01 mm in the last HOLD, and no two cells are closing in: with the speed of the last
     0.15 ms, no pair gets more than 0.02 mm below the least gap so far before the planned end.

Where the numbers come from: the 24 published OpenCourant drops that ran 2.5 ms or longer (both packs, all sides; `tests/stop_series.npz`). The rule ends
them after 1.5 to 3.5 ms, 11 % less simulated time in total, and loses no peak: nothing above 0.5 % and no cell gap above 0.02 mm (tests/test_stop.py). With HOLD 0.4 ms one of
them loses 0.16 mm of cell gap, so HOLD should not be made shorter. The numbers were chosen on these same drops; a new kind of drop can still have a later peak.
What the end of the run itself shows (end speed, lasting port slide, `end time`) does change. For a result that is close to a limit, run the whole time."""
from types import SimpleNamespace as NS
import numpy as np

HOLD, GROW, GAP, LOOK, SOON = 0.6e-3, 0.01, 0.01, 0.15e-3, 0.02


def rule(t, height, peaks, gaps=None, hold=HOLD, tend=None):
    """t: now. height (times, curve): how high the cells are above the floor. peaks {name: (times, curve)}: each counts with its running maximum. gaps (times, (n, pairs)).
    -> NS(stop, wait): wait names what the run is still waiting for."""
    wait = []; low = height[0][np.argmin(height[1])]
    if t - low < hold: return NS(stop=False, wait=["the pack to turn round" if low >= t - LOOK else "time after the turn"], turn=low)
    for k, (x, y) in peaks.items():
        y = np.asarray(y, float); now, then = y.max(), y[x <= t - hold].max(initial=-np.inf)
        if now > 0 and now - then > GROW * now: wait.append(k)
    if gaps is not None and len(gaps[0]) > 1:
        x, G = gaps; G = np.maximum(G, 0); least = G.min()
        if G[x <= t - hold].min(initial=np.inf) - least > GAP: wait.append("cell gap")
        else:
            i = min(np.searchsorted(x, x[-1] - LOOK - 1e-9), len(x) - 2); v = np.minimum((G[-1] - G[i]) / (x[-1] - x[i]), 0)
            if (np.maximum(G[-1] + v * max((tend or t) - t, 0), 0) < least - SOON).any(): wait.append("cells closing in")
    return NS(stop=not wait, wait=wait, turn=low)


def check(h, d, hold=HOLD, tend=None, pairs=None):
    """The rule on a history of report.py, ours or OpenCourant's, up to its last record."""
    import report as r
    t = h["t"]; n = r.drop_dir(d); pid = list(h["part_ids"]); C = [pid.index(p) for p in r.CELLS if p in pid] or range(len(pid)); m = np.asarray(h["part_m"])[list(C)]
    v = np.einsum("tpk,p,k->t", h["part_v"][:, list(C)], m, n) / m.sum(); z = np.r_[0, np.cumsum((v[1:] + v[:-1]) / 2 * np.diff(t))]
    if t[-1] - t[np.argmin(z)] < hold: return rule(t[-1], (t, z), {}, hold=hold, tend=tend)
    F = r.floor_force(t, h["floor_p"], n); P = {"floor force": (F.t, F.y)}
    for p in (*r.CELLS, 71):
        if p in pid: a = r.accel_g(t, h["part_v"][:, pid.index(p)]); P[f"g of part {p}"] = (a.t, a.y)
    if "board_eps" in h: e = np.maximum.accumulate(h["board_eps"].max(1), 0); x = r.times(h, "board_eps"); P["board strain, worst 1 %"] = (x, np.percentile(e, 99, axis=1)); P["board strain, highest"] = (x, e.max(1))
    if pairs is not None and "watch_u" in h: o = r.lid_opening(h["watch_u"], d.X, h["watch"], pairs); x = r.times(h, "watch_u"); P["lid opening, most"] = (x, o.max(1)); P["lid opening, worst 1 %"] = (x, np.percentile(o, 99, axis=1))
    return rule(t[-1], (t, z), P, (r.times(h, "cell_gap"), h["cell_gap"]) if "cell_gap" in h else None, hold, tend)
