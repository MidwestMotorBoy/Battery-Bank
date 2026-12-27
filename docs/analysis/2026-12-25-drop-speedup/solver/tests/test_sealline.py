"""Finds the seal line on made-up cups whose line is known (a few seconds). python tests/test_sealline.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
import sealline as S
bad = 0


def check(what, ok, more=""):
    global bad; bad += not ok; print(f"{'PASS' if ok else 'FAIL'}  {what} {more}", flush=True)


H = 0.35; x, y = np.meshgrid(np.arange(-14, 28, H), np.arange(-50, 50, H), indexing="ij"); NX, NY = x.shape
R = lambda x, y: np.hypot(np.maximum(abs(y) - 34, 0), x - 8) - (9 + 1.2 * np.cos(np.pi * np.clip(y, -34, 34) / 17))             # distance to a wavy, oblong opening, roughly
r = np.random.default_rng(0); wob = lambda: H * .25 * r.uniform(-1, 1, x.shape)


def sheet(z, keep, up, off):
    """Flat faces of a height field: only cells whose four corners have one height."""
    X = np.stack([x + wob(), y + wob(), z], -1).reshape(-1, 3); i = np.arange(NX * NY).reshape(NX, NY); q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
    k = keep.ravel()[q].all(1) & (np.ptp(z.ravel()[q], axis=1) < 1e-9); q = q[k]; T = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); return X, (T if up else T[:, ::-1]) + off


def pack(groove=True, gap=False, short=False):
    d = R(x, y); z = np.full(x.shape, 77.55); z[abs(d - 2.2) < 1.2] = 76.35 if groove else 77.55; ear = np.hypot(x + 4, y) < 2.4; z[ear & (d > 4)] = 78.75; keep = (d > .3) & ((d < 4.4) | ear)
    z[d < -1] = 70.; keep |= d < -1                                                       # something level inside, deep under the lid
    if gap: keep &= ~((x > 14) & (abs(y) < 3))
    a, fa = sheet(z, keep, True, 0); b, fb = sheet(np.full(x.shape, 78.75), (d < 4.2) & ~(short & (y > 20)), False, len(a)); return np.concatenate([a, b]), fa, fb


def far(r): return abs(R(r.Q[:, 0], r.Q[:, 1]) - (2.2 if r.z[0] < 77 else 2.35))


X, c, l = pack(); a = S.find(X, c, l); check("groove: heights of floor, rim, lid", np.allclose(a.z, (76.35, 77.55, 78.75)), np.round(a.z, 2)); check("groove: line in its middle", far(a).max() < .25, f"most {far(a).max():.2f} mm")
check("points evenly round", len(a.Q) > 80 and np.linalg.norm(np.roll(a.Q, -1, 0) - a.Q, axis=1).max() < 2.5, f"{len(a.Q)} points, {a.length:.0f} mm")
check("lid nodes on the lid, cup nodes on the rim", np.allclose(X[a.lid, 2], 78.75) and np.allclose(X[a.cup, 2], 77.55) and set(a.lid.ravel()) <= set(l.ravel()) and set(a.cup.ravel()) <= set(c.ravel()))
side = np.sign(R(X[a.cup][:, :, 0], X[a.cup][:, :, 1]) - 2.2); check("cup nodes on both walls of the groove", (side[:, :6] < 0).all() and (side[:, 6:] > 0).all())
u = .01 * X[:, 0] - .02 * X[:, 1] + .3; o = np.tile(np.einsum("pkn,pn->pk", a.wlid, u[a.lid]), 2) - np.einsum("pkn,pn->pk", a.wcup, .5 * u[a.cup]); t = np.roll(a.Q, -1, 0) - np.roll(a.Q, 1, 0); t /= np.linalg.norm(t, axis=1)[:, None]; e = np.stack([t[:, 1], -t[:, 0]], 1); e *= np.sign(((R(*(a.Q + e).T) > R(*(a.Q - e).T)) * 2 - 1))[:, None]
at = lambda k: (a.Q + k * e) @ [.01, -.02] + .3; w = np.stack([at(tip) - .5 * at(foot) for foot, tip in S.LIPS] + [.5 * at(tip) for foot, tip in S.LIPS], 1); check("both parts tilted: the opening at each lip, exactly", abs(o - w).max() < 1e-6, f"worst {abs(o - w).max():.2g} mm of {np.ptp(w):.2f}")
rise = np.where(R(X[:, 0], X[:, 1]) > 2.2, .2, 0.); m = np.einsum("pkn,pn->pk", a.wcup, rise[a.cup]); check("outer wall 0.2 mm higher than the inner one: the middle is their mean", abs(m[:, 1] - .1).max() < .03 and (m[:, 0] < m[:, 1]).all() and (m[:, 2] > m[:, 1]).all() and (m[:, 5] > m[:, 2]).all(), f"{m.mean(0).round(3)}")
b = S.find(*pack(groove=False)); check("no groove: middle of the flat rim", far(b).max() < .3, f"most {far(b).max():.2f} mm")
live = np.ones(len(X), bool); live[a.cup[::3, 0]] = False; e = S.find(X, c, l, live); check("nodes without elements are not used", live[e.cup].all() and live[e.lid].all())
for nm, k in (("a cup with an open rim", dict(gap=True)), ("a lid that covers only part of the cup", dict(short=True))):
    try: S.find(*pack(**k)); check(nm + " is refused", False)
    except ValueError as q: check(nm + " is refused", True, f"({q})")
print("ALL PASS" if not bad else f"{bad} FAIL"); sys.exit(bad > 0)
