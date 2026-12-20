"""Predict where a discharge will end, in Ah and Wh, while it is still running.

A linear guess (mAh so far / fraction of the voltage window used) is badly wrong for
these cells, because a Li-ion discharge curve is not a straight line: it falls fast
off the top, runs a long gentle slope through the middle, and then drops off a knee
at the bottom. Where the knee sits decides the answer, and the knee is still hours
ahead while the discharge runs.

So this fits a physical model of the cell's open-circuit voltage (OCV) to everything
the run has measured, and integrates the model down to the step's cut-off:

    OCV(q) = U_pos(y_top + q / Q_pos) - U_neg(x_top - q / Q_neg)

q is the charge taken out since the top of charge. U_pos and U_neg are the
open-circuit curves of the two electrodes; the fit finds how much of each electrode
the cell uses (x_top, Q_neg, y_top, Q_pos), which sets the shape and the position of
the knee. The curves are those of an NMC811 cathode against a graphite-SiOx anode,
the chemistry of the BAK N21700CX-65E class of high-energy 21700 cells:

- U_pos, U_gr: Chen et al., "Development of experimental techniques for
  parameterization of multi-scale lithium-ion battery models", J. Electrochem. Soc.
  167 (2020) 080534 (LG M50, NMC811 / graphite-SiOx), as coded in PyBaMM's Chen2020 set.
- U_si: silicon delithiation curve from PyBaMM's Ai2022 composite-anode set. More
  silicon in the anode stretches the bottom of the curve into a longer slope; the 65E's
  silicon share is not published, so the prediction is made for several shares and
  the ones the data cannot tell apart set the range.

What the model is fitted to (all read from the run log; currents from the
instruments' own meters, not the gauge):

1. the discharge so far (mean cell voltage, minus I x R_dis);
2. the constant-current part of the charge before it, mapped onto the same q axis
   (q = charge in - charge so far, plus I x R_chg with the same low-charge rise as below):
   it covers the middle of the curve the discharge has not reached yet;
3. the relaxed voltage at the end of the rest after the charge (the top), and the
   relaxed voltage before the charge, which sits a known number of Ah lower.

Below the lowest measured point the model alone carries the curve. The resistance
seen under load is taken to rise at low charge (R x (1 + K_LOW x (3.6 V - OCV)) when
the OCV is under 3.6 V), as the DC resistance of these cells does near empty.

Read-only: it reads log.csv and nothing else, so it is safe to run beside a live run.
Pure Python (no numpy), so it runs in tools/gauge/.venv as it is.
"""
from __future__ import annotations

import bisect
import csv
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

N_CELLS = 4
K_LOW = 1.0            # R rises by this fraction per volt of OCV below 3.6 V
SI_SHARES = (0.0, 0.075, 0.15)   # 0.15 already reaches the datasheet's 6.5 Ah
CHARGE_SKIP_S = 300.0  # the first minutes of a charge: polarisation still building
COST_SPREAD = 1.25     # scenarios within this factor of the best fit count for the range
ANCHOR_SIGMA = 0.012   # V: relaxation and hysteresis left in an extra anchor


# ---------------------------------------------------------------- electrode curves
def u_pos(y: float) -> float:
    """NMC811, V vs Li, y = lithium fraction (Chen 2020)."""
    return (-0.8090 * y + 4.4875 - 0.0428 * math.tanh(18.5138 * (y - 0.5542))
            - 17.7326 * math.tanh(15.7890 * (y - 0.3117)) + 17.5842 * math.tanh(15.9308 * (y - 0.3120)))


def u_gr(x: float) -> float:
    """Graphite-SiOx, V vs Li, x = lithium fraction (Chen 2020)."""
    return (1.9793 * math.exp(-39.3631 * x) + 0.2482 - 0.0909 * math.tanh(29.8538 * (x - 0.1234))
            - 0.04478 * math.tanh(14.9159 * (x - 0.2769)) - 0.0205 * math.tanh(30.4444 * (x - 0.6103)))


_SI = (-51.02, 161.3, -205.7, 140.2, -58.76, 16.87, -3.792, 0.9937)


def u_si(x: float) -> float:
    """Silicon on delithiation, V vs Li (PyBaMM Ai2022 / Mark 2016)."""
    s = 0.0
    for c in _SI:
        s = s * x + c
    return s


def _inverse(f, u: float) -> float:
    """x in [0, 1] with f(x) = u, for a falling f."""
    a, b = 0.0, 1.0
    for _ in range(40):
        m = (a + b) / 2
        if f(m) > u:
            a = m
        else:
            b = m
    return (a + b) / 2


class Anode:
    """Graphite-SiOx with a share `si` of its capacity in extra silicon. Both phases sit at the
    same potential; tabulated on a uniform lithium-fraction grid for speed."""
    N = 4000

    def __init__(self, si: float):
        self.si = si
        if si == 0:
            self._f = u_gr
            return
        us = [0.065 + 0.0005 * k for k in range(2300)]
        xs = [si * _inverse(u_si, u) + (1 - si) * _inverse(u_gr, u) for u in us]
        xs.reverse()
        us.reverse()
        tab = []
        for k in range(self.N + 1):
            x = k / self.N
            if x <= xs[0]:
                tab.append(us[0] + (xs[0] - x) * 50)
            elif x >= xs[-1]:
                tab.append(us[-1])
            else:
                j = bisect.bisect_left(xs, x)
                tab.append(us[j - 1] + (us[j] - us[j - 1]) * (x - xs[j - 1]) / (xs[j] - xs[j - 1]))
        self._tab = tab
        self._f = self._lookup

    def _lookup(self, x: float) -> float:
        f = x * self.N
        k = int(f)
        return self._tab[k] + (self._tab[k + 1] - self._tab[k]) * (f - k)

    def __call__(self, x: float) -> float:
        return self._f(x)


def cell_ocv(anode: Anode, p, q: float) -> float | None:
    xt, qn, yt, qp = p[:4]
    x, y = xt - q / qn, yt + q / qp
    if not (0.0 < x < 1.0 and 0.0 < y < 1.0):
        return None
    return u_pos(y) - anode(x)


# ---------------------------------------------------------------- the log
@dataclass
class Point:
    t: float
    q: float        # Ah moved in this step (positive), from the instrument's meter
    v: float        # mean cell, V
    vmin: float     # lowest cell, V
    i: float        # A, positive
    pack: float     # V, stack (sum of cells)
    load_v: float   # V at the load (discharge) or the supply (charge)


def _cells(r) -> list[float]:
    return [int(r[f"cell{k}_mv"]) / 1000 for k in range(1, N_CELLS + 1)]


def _integrate(rows, amp_key: str, volt_key: str) -> list[Point]:
    pts, q, last = [], 0.0, float(rows[0]["t"])
    for r in rows:
        t = float(r["t"])
        i = abs(float(r[amp_key] or 0))
        q += i * (t - last) / 3600
        last = t
        c = _cells(r)
        pts.append(Point(t, q, sum(c) / len(c), min(c), i, sum(c), float(r[volt_key] or 0)))
    return pts


@dataclass
class Segments:
    discharge_step: str
    discharge: list[Point]
    charge: list[Point]          # the charge to full before it
    top_ocv: float               # relaxed mean cell at the end of the rest after the charge
    base_ocv: float | None       # relaxed mean cell just before that charge
    charge_in: float             # Ah into the cells in that charge


def read_segments(log: Path) -> Segments:
    rows = list(csv.DictReader(open(log, newline="")))
    steps: list[tuple[str, list]] = []
    for r in rows:
        if not steps or steps[-1][0] != r["step"]:
            steps.append((r["step"], []))
        steps[-1][1].append(r)

    def kind(rs):
        modes = [r["mode"] for r in rs]
        return max(set(modes), key=modes.count)

    di = max((k for k, (_, rs) in enumerate(steps) if kind(rs) == "discharge"), default=None)
    if di is None:
        raise ValueError(f"{log}: no discharge step yet")
    ci = max((k for k in range(di) if kind(steps[k][1]) == "charge"), default=None)
    if ci is None:
        raise ValueError(f"{log}: no charge before {steps[di][0]}")
    dname, drows = steps[di]
    drows = [r for r in drows if r["mode"] == "discharge"]
    crows = [r for r in steps[ci][1] if r["mode"] == "charge"]
    rest_after = [r for k in range(ci + 1, di) for r in steps[k][1] if r["mode"] == "rest"]
    if not rest_after:
        raise ValueError(f"{log}: no rest between the charge and {dname}")
    before = [r for k in range(ci) for r in steps[k][1]]
    base = None
    if before and before[-1]["mode"] == "rest":
        base = sum(_cells(before[-1])) / N_CELLS
    charge = _integrate(crows, "supply_a", "supply_v")
    # the supply also feeds the board (about 1 mA at rest): not charge into the cells
    quiescent = min(abs(float(r["supply_a"] or 0)) for r in rest_after)
    charge_in = charge[-1].q - quiescent * (charge[-1].t - charge[0].t) / 3600
    return Segments(dname, _integrate(drows, "load_a", "load_v"), charge,
                    sum(_cells(rest_after[-1])) / N_CELLS, base, charge_in)


# ---------------------------------------------------------------- the fit
def _thin(pts: list[Point], dq: float) -> list[Point]:
    out, nxt = [], -1.0
    for p in pts:
        if p.q >= nxt:
            out.append(p)
            nxt = p.q + dq
    return out


def _nelder_mead(f, x0, step, iters):
    n = len(x0)
    pts = [list(x0)] + [[x0[j] + (step[j] if j == i else 0) for j in range(n)] for i in range(n)]
    vals = [f(x) for x in pts]
    for _ in range(iters):
        order = sorted(range(n + 1), key=vals.__getitem__)
        pts, vals = [pts[k] for k in order], [vals[k] for k in order]
        c = [sum(p[j] for p in pts[:-1]) / n for j in range(n)]
        xr = [2 * c[j] - pts[-1][j] for j in range(n)]
        fr = f(xr)
        if fr < vals[0]:
            xe = [3 * c[j] - 2 * pts[-1][j] for j in range(n)]
            fe = f(xe)
            pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < vals[-2]:
            pts[-1], vals[-1] = xr, fr
        else:
            xc = [(c[j] + pts[-1][j]) / 2 for j in range(n)]
            fc = f(xc)
            if fc < vals[-1]:
                pts[-1], vals[-1] = xc, fc
            else:
                for k in range(1, n + 1):
                    pts[k] = [(pts[0][j] + pts[k][j]) / 2 for j in range(n)]
                    vals[k] = f(pts[k])
    k = min(range(n + 1), key=vals.__getitem__)
    return pts[k], vals[k]


@dataclass
class Fit:
    si: float
    params: list[float]
    cost: float
    rms_mv: float
    anchors: list = field(default_factory=list)   # (Ah from the top, measured V, model V)
    q_total: float = 0.0       # Ah from the top to the cut-off
    e_total: float = 0.0       # Wh at the cell stack, top to cut-off
    curve: list = field(default_factory=list)     # predicted (Ah, mean cell V under load) from now on


STARTS = ([0.92, 5.8, 0.271, 12.5, 0.09, 0.05], [0.94, 6.7, 0.271, 12.0, 0.09, 0.05],
          [0.90, 6.0, 0.27, 9.0, 0.05, 0.05], [0.85, 7.5, 0.22, 7.5, 0.05, 0.05])


def fit_cell(seg: Segments, si: float, extra=()) -> Fit:
    """extra: (Ah below the pre-charge rest, relaxed mean cell V) from earlier logs."""
    anode = Anode(si)
    i_dis = sum(p.i for p in seg.discharge[-20:]) / len(seg.discharge[-20:])
    dis = [p for p in _thin(seg.discharge, 0.04) if p.q > 0.01]
    t0 = seg.charge[0].t
    i_cc = max(p.i for p in seg.charge)
    chg = [(seg.charge_in - p.q, p.v, p.i) for p in _thin(seg.charge, 0.06)
           if p.i > 0.97 * i_cc and p.t - t0 > CHARGE_SKIP_S]
    anchors = [(0.0, seg.top_ocv, 0.003)]
    if seg.base_ocv is not None:
        anchors.append((seg.charge_in, seg.base_ocv, 0.005))
        anchors += [(seg.charge_in + ah, v, ANCHOR_SIGMA) for ah, v in extra]

    def resid(p):
        xt, qn, yt, qp, rd, rc = p
        if qn < 2 or qp < 2 or rd < 0 or rc < 0:
            return None
        out = []
        for q, v, s in anchors:
            m = cell_ocv(anode, p, q)
            if m is None:
                return None
            out.append(((m - v) / s, 1.0))
        for pt in dis:
            m = cell_ocv(anode, p, pt.q)
            if m is None:
                return None
            out.append(((m - i_dis * rd - pt.v) / 0.004, 40 / len(dis)))
        for q, v, i in chg:
            m = cell_ocv(anode, p, q)
            if m is None:
                return None
            # the same rise of resistance at low charge as on the way down
            out.append(((m + i * rc * (1 + K_LOW * max(0.0, 3.6 - m)) - v) / 0.008, 40 / max(1, len(chg))))
        return out

    def cost(p):
        r = resid(p)
        return 1e12 if r is None else sum(w * e * e for e, w in r)

    # The electrode parameters trade off against each other, so the cost has long valleys:
    # several starts, and restarts until a restart no longer helps.
    best = None
    for x0 in STARTS:
        p, c = _nelder_mead(cost, x0, [0.03, 0.4, 0.03, 0.4, 0.01, 0.01], 1200)
        if best is None or c < best[1]:
            best = (p, c)
    p, c = best
    for _ in range(6):
        p2, c2 = _nelder_mead(cost, p, [0.01, 0.15, 0.01, 0.15, 0.004, 0.004], 1200)
        done = c2 > c * 0.999
        if c2 < c:
            p, c = p2, c2
        if done:
            break
    errs = [cell_ocv(anode, p, pt.q) - i_dis * p[4] - pt.v for pt in dis]
    rms = 1000 * math.sqrt(sum(e * e for e in errs) / len(errs))
    return Fit(si, p, c, rms, [(q, v, cell_ocv(anode, p, q)) for q, v, _ in anchors])


def loaded(anode: Anode, f: Fit, q: float, i: float, k_low: float = K_LOW) -> float | None:
    ocv = cell_ocv(anode, f.params, q)
    return None if ocv is None else ocv - i * f.params[4] * (1 + k_low * max(0.0, 3.6 - ocv))


def run_down(anode: Anode, f: Fit, q0: float, v0: float, i: float, v_cut: float, spread: float,
             k_low: float = K_LOW, dq: float = 0.002, curve: list | None = None) -> tuple[float, float]:
    """From q0 (where the mean cell measures v0) to the cut-off at current i: (Ah, Wh at the
    stack). The model is shifted to meet the measured voltage at q0; the lowest cell is taken
    to stay `spread` below the mean, as it is now."""
    m0 = loaded(anode, f, q0, i, k_low)
    shift = v0 - m0 if m0 is not None else 0.0
    q, e = q0, 0.0
    while q < 20:
        v = loaded(anode, f, q, i, k_low)
        if v is None:
            break
        v += shift
        if curve is not None:
            curve.append((q, v))
        if v - spread <= v_cut:
            break
        e += v * N_CELLS * dq
        q += dq
    return q - q0, e


# ---------------------------------------------------------------- the prediction
@dataclass
class Prediction:
    step: str
    i_a: float
    q_out: float
    e_stack_out: float
    e_load_out: float
    v_now: float
    q_total: float
    e_stack_total: float
    e_load_total: float
    q_range: tuple[float, float]
    e_range: tuple[float, float]
    end_utc: datetime
    charge_in: float
    fits: list[Fit] = field(default_factory=list)
    chosen: Fit | None = None
    settled_utc: datetime | None = None   # when the measured curve should tell the fits apart
    seg: Segments | None = None


def predict(log: Path, v_cut: float = 2.5, si_shares=SI_SHARES, extra=()) -> Prediction:
    seg = read_segments(Path(log))
    d = seg.discharge
    last = d[-20:]
    i = sum(p.i for p in last) / len(last)
    spread = sum(p.v - p.vmin for p in last) / len(last)
    v0 = sum(p.v for p in last[-5:]) / len(last[-5:])
    e_stack = sum((a.pack + b.pack) / 2 * (b.q - a.q) for a, b in zip(d, d[1:]))
    e_load = sum((a.load_v + b.load_v) / 2 * (b.q - a.q) for a, b in zip(d, d[1:]))
    load_share = e_load / e_stack if e_stack > 0 else 1.0

    fits, outcomes = [], []
    for si in si_shares:
        f = fit_cell(seg, si, extra)
        anode = Anode(si)
        # start the model from where the measured curve is now
        dq, de = run_down(anode, f, d[-1].q, v0, i, v_cut, spread, curve=f.curve)
        f.q_total, f.e_total = d[-1].q + dq, e_stack + de
        fits.append(f)
        for k in (0.0, 2 * K_LOW):           # the low-charge resistance rise: none, double
            q2, e2 = run_down(anode, f, d[-1].q, v0, i, v_cut, spread, k_low=k)
            outcomes.append((f, d[-1].q + q2, e_stack + e2))
    best = min(fits, key=lambda f: f.cost)
    ok = [f for f in fits if f.cost <= COST_SPREAD * best.cost]
    qs = [f.q_total for f in ok] + [q for f, q, _ in outcomes if f in ok]
    es = [f.e_total for f in ok] + [e for f, _, e in outcomes if f in ok]
    remaining_s = (best.q_total - d[-1].q) / i * 3600 if i > 0 else 0.0
    # the first charge at which the kept fits' curves are 20 mV apart: the data decides there
    settled = None
    if len(ok) > 1:
        n = min(len(f.curve) for f in ok)
        for k in range(n):
            vs = [f.curve[k][1] for f in ok]
            if max(vs) - min(vs) > 0.020:
                settled = d[-1].t + (ok[0].curve[k][0] - d[-1].q) / i * 3600
                break
    return Prediction(
        step=seg.discharge_step, i_a=i, q_out=d[-1].q, e_stack_out=e_stack, e_load_out=e_load,
        v_now=d[-1].v, q_total=best.q_total, e_stack_total=best.e_total,
        e_load_total=best.e_total * load_share, q_range=(min(qs), max(qs)), e_range=(min(es), max(es)),
        end_utc=datetime.fromtimestamp(d[-1].t + remaining_s, tz=timezone.utc), charge_in=seg.charge_in,
        fits=fits, chosen=best, seg=seg,
        settled_utc=datetime.fromtimestamp(settled, tz=timezone.utc) if settled else None)


def report(p: Prediction) -> str:
    def local(t: datetime) -> str:
        return f"{t.astimezone():%a %H:%M}"
    seg = p.seg
    lines = [
        f"{p.step}: {p.i_a * 1000:.0f} mA, mean cell now {p.v_now:.3f} V",
        f"  out so far      {p.q_out:6.3f} Ah  {p.e_stack_out:6.2f} Wh at the cells ({p.e_load_out:.2f} Wh at the load)",
        f"  predicted total {p.q_total:6.3f} Ah  {p.e_stack_total:6.2f} Wh at the cells ({p.e_load_total:.2f} Wh at the load)",
        f"  range           {p.q_range[0]:.2f}-{p.q_range[1]:.2f} Ah  {p.e_range[0]:.1f}-{p.e_range[1]:.1f} Wh",
        f"  ends about      {local(p.end_utc)} local ({(p.q_total - p.q_out) / p.i_a:.1f} h after the last log row)",
    ]
    if p.settled_utc:
        lines.append(f"  the fits part by 20 mV about {local(p.settled_utc)} local: run it again then for a firmer answer")
    if seg is not None:
        base = f" from a rest at {seg.base_ocv:.3f} V" if seg.base_ocv is not None else ""
        lines.append(f"  charge before it: {seg.charge_in:.3f} Ah in{base}; rest after it ended at {seg.top_ocv:.3f} V")
    lines.append("  fits by extra silicon share (* = best; fit cost; discharge rms; model at the rested points):")
    for f in p.fits:
        mark = "*" if f is p.chosen else " "
        anch = ", ".join(f"{v:.3f}->{m:.3f}" for _, v, m in f.anchors[1:])
        lines.append(f"   {mark} Si {f.si:5.3f}: {f.q_total:.3f} Ah {f.e_total:6.2f} Wh  cost {f.cost:7.1f}  "
                     f"rms {f.rms_mv:.1f} mV  R_dis {f.params[4] * 1000:.0f} mOhm  [{anch}]")
    return "\n".join(lines)


def svg(p: Prediction, title: str = "") -> str:
    """The measured curves and each fit's prediction, mean cell voltage against Ah from full."""
    W, H, L, R, T, B = 820, 500, 62, 20, 34, 46
    q_max = max(7.0, max(f.curve[-1][0] for f in p.fits if f.curve) + 0.3)
    v_lo, v_hi = 2.4, 4.3

    def X(q):
        return L + (W - L - R) * q / q_max

    def Y(v):
        return T + (H - T - B) * (v_hi - max(v_lo, min(v_hi, v))) / (v_hi - v_lo)

    def path(pts, style):
        d = " ".join(f"{X(q):.1f},{Y(v):.1f}" for q, v in pts)
        return f'<polyline fill="none" points="{d}" {style}/>'

    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="sans-serif" font-size="12">',
         f'<rect width="{W}" height="{H}" fill="white"/>']
    for k in range(int(q_max) + 1):
        o.append(f'<line x1="{X(k):.1f}" x2="{X(k):.1f}" y1="{T}" y2="{H - B}" stroke="#eee"/>'
                 f'<text x="{X(k):.1f}" y="{H - B + 16}" text-anchor="middle" fill="#555">{k}</text>')
    for k in range(5, 9):
        v = k / 2 if k != 5 else 2.5
        o.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#eee"/>'
                 f'<text x="{L - 6}" y="{Y(v) + 4:.1f}" text-anchor="end" fill="#555">{v:.1f}</text>')
    for v in (3.25, 3.75, 4.25):
        o.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#f4f4f4"/>')
    o.append(f'<text x="{(L + W - R) / 2}" y="{H - 10}" text-anchor="middle" fill="#333">Ah out from full</text>'
             f'<text transform="translate(16,{(T + H - B) / 2}) rotate(-90)" text-anchor="middle" fill="#333">'
             f'mean cell V</text>')
    if title:
        o.append(f'<text x="{L}" y="20" font-size="14" fill="#222">{title}</text>')
    for q, lab in ((6.35, "6.35 Ah rated min"), (6.5, "6.5 typ")):
        o.append(f'<line x1="{X(q):.1f}" x2="{X(q):.1f}" y1="{T}" y2="{H - B}" stroke="#bbb" stroke-dasharray="2,3"/>')
    o.append(f'<text x="{X(6.35) - 4:.1f}" y="{T + 12}" text-anchor="end" fill="#888">datasheet 6.35 / 6.5 Ah</text>')
    seg = p.seg
    if seg is not None:
        chg = [(seg.charge_in - c.q, c.v) for c in _thin(seg.charge, 0.02)]
        o.append(path(chg, 'stroke="#9aa" stroke-width="1.5"'))
        o.append(f'<text x="{X(2.6):.1f}" y="{Y(4.06):.1f}" fill="#788">the charge before it</text>')
    o.append(path([(c.q, c.v) for c in _thin(seg.discharge, 0.01)], 'stroke="#1f4e9c" stroke-width="2.5"'))
    colours = ("#d9822b", "#2f9e6e", "#b0479b", "#777")
    for k, f in enumerate(p.fits):
        c = colours[k % len(colours)]
        o.append(path(f.curve[::5] + f.curve[-1:], f'stroke="{c}" stroke-width="2" stroke-dasharray="6,4"'))
        qe, ve = f.curve[-1]
        star = " (best)" if f is p.chosen else ""
        o.append(f'<circle cx="{X(qe):.1f}" cy="{Y(ve):.1f}" r="3" fill="{c}"/>'
                 f'<line x1="{X(4.35):.1f}" x2="{X(4.6):.1f}" y1="{Y(4.12) + 18 * k - 4:.1f}" '
                 f'y2="{Y(4.12) + 18 * k - 4:.1f}" stroke="{c}" stroke-width="2" stroke-dasharray="6,4"/>'
                 f'<text x="{X(4.65):.1f}" y="{Y(4.12) + 18 * k:.1f}" fill="{c}">'
                 f'extra Si {f.si:.3f}: {qe:.2f} Ah, {f.e_total:.1f} Wh{star}</text>')
    for q, v, _ in p.chosen.anchors:
        o.append(f'<circle cx="{X(q):.1f}" cy="{Y(v):.1f}" r="4.5" fill="none" stroke="#222" stroke-width="1.5"/>')
    o.append(f'<text x="{X(0.15):.1f}" y="{Y(2.75):.1f}" fill="#333">blue: measured discharge</text>'
             f'<text x="{X(0.15):.1f}" y="{Y(2.75) + 16:.1f}" fill="#333">circles: rested voltages</text>'
             f'<text x="{X(0.15):.1f}" y="{Y(2.75) + 32:.1f}" fill="#333">dashed: model fits, down to the cut-off</text>')
    o.append("</svg>")
    return "\n".join(o)
