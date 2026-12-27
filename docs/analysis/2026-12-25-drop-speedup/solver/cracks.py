"""Does a crack go through a wall, and how much of the wall is left? Works on any part, with no places written in.

    python cracks.py DECK_0000.rad RUN.npz [--end 2.5] [--oc OPENCOURANT_FOLDER_or_npz] [--least 0.02]

Broken elements that share a node are one crack. Through the middle and near the four corners of each of its elements a line is laid straight through the wall, square to the nearest outside face.
The part of the line inside broken elements is broken, the rest is left, and the crack's figure is the line with the least left. A crack is
  through     on some line less than THROUGH mm are left, on a wall thicker than CHIP
  from both   it reaches the outside on two faces that look apart, but no line is broken all the way: a slanting crack, or a rib whose edge is chipped. Look at it.
  a chip      all of a wall thinner than CHIP: a lip, a groove's edge. The cup's walls are 1.3 mm and more
Only as good as the mesh: one element is the smallest crack there is. A wall counts as solid until its elements are gone, however close they are to breaking.
With --oc the broken elements of both programs are compared one by one."""
import argparse, sys
import numpy as np
from types import SimpleNamespace as NS
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import deck as deckmod

GROUPS = {"cup": (1, 2, 3, 41), "lid": (5, 42), "port cover": (6, 43), "holders": (31, 32), "snap keys": (34,)}
THROUGH, CHIP, REACH, SQUARE, TIP = 0.05, 0.7, 8.0, 0.7, 0.9            # mm; REACH: thickest wall looked at; SQUARE: cosine between the line and the faces it goes through; TIP: how near the corners


def hits(p, n, T):
    """Where the line p + s n meets triangles T (k, 3, 3): the values s and the triangles."""
    a, e, f = T[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; h = np.cross(n, f); d = (e * h).sum(1); ok = abs(d) > 1e-12; d = np.where(ok, d, 1); s = p - a; u = (s * h).sum(1) / d; q = np.cross(s, e); v = q @ n / d
    k = np.flatnonzero(ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)); return ((f * q).sum(1) / d)[k], k


def cracks(d, gone, group):
    """gone: numbers of broken elements in d.t10, or len(d.t10) + number in d.t4 -> list of cracks in that group of parts, the least wall first"""
    n10 = len(d.t10); part = np.concatenate([d.t10_part, d.t4_part]); gone = np.asarray(gone, int); group = [p for p in group if p in d.parts]; g = gone[np.isin(part[gone], group)]
    if not len(g): return []
    C = np.array([d.t10[e, :4] if e < n10 else d.t4[e - n10] for e in g]).astype(int); u, inv = np.unique(C, return_inverse=True); inv = inv.reshape(C.shape); m = len(g)
    l = connected_components(coo_matrix((np.ones(4 * m), (np.repeat(np.arange(m), 4), m + inv.ravel())), (m + len(u),) * 2), False)[1][:m]
    X = d.X; F = deckmod.outer_faces(d, group); T = X[F.tri]; mid = T.mean(1); N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); N /= np.linalg.norm(N, axis=1)[:, None]; tree = cKDTree(mid); size = np.linalg.norm(T - mid[:, None], axis=2).max()
    P = X[C]; cen = P.mean(1); vol = abs(np.einsum("ij,ij->i", np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), P[:, 3] - P[:, 0])) / 6; fac = np.concatenate([P[:, k] for k in ([0, 1, 2], [0, 1, 3], [1, 2, 3], [0, 2, 3])]); out = []
    for k in np.unique(l):
        e = np.flatnonzero(l == k); best = None; open_ = np.flatnonzero(np.isin(F.telem, g[e]))
        for i, p in [(i, cen[i] + TIP * (q - cen[i])) for i in e for q in (cen[i], *P[i])]:
            near = np.array(tree.query_ball_point(p, REACH + size)); w = near[np.argsort(np.linalg.norm(mid[near] - p, axis=1))[:12]]
            dirs = N[w[np.unique((N[w] @ N[w].T > .95).argmax(1))]]                       # the few different directions of the nearest faces
            for n in dirs:
                s, j = hits(p, n, T[near]); c = N[near[j]] @ n; up, dn = s > 1e-9, s < -1e-9
                if not up.any() or not dn.any(): continue
                i1, i2 = np.where(up, s, np.inf).argmin(), np.where(dn, s, -np.inf).argmax(); a, b = s[i1], s[i2]; t = a - b
                if t > REACH or c[i1] < SQUARE or c[i2] > -SQUARE: continue                 # leaves through a face that is no opposite side of the wall
                s = hits(p, n, fac)[0]; z = np.unique(np.round(np.r_[a, b, s[(s < a) & (s > b)]], 7)); q = (z[1:] + z[:-1]) / 2; L = np.diff(z)
                M = P[:, 1:] - P[:, :1]; bary = np.einsum("eij,qej->qei", np.linalg.inv(M.transpose(0, 2, 1)), p + q[:, None, None] * n - P[None, :, 0]); ins = ((bary > -1e-7).all(2) & (bary.sum(2) < 1 + 1e-7)).any(1); left = L[~ins].sum()
                if best is None or left < best[0] - 1e-9 or (abs(left - best[0]) < 1e-9 and t > best[1]): best = (float(left), float(t), p + (a + b) / 2 * n)
        n = N[open_]; both = len(n) > 1 and (n @ n.T).min() < -.5; r = NS(elements=len(e), volume=float(vol[e].sum()), centre=(cen[e] * vol[e, None]).sum(0) / vol[e].sum(), left=best[0] if best else None, wall=best[1] if best else None, at=best[2] if best else None, both=both, which=g[e])
        r.kind = "not measured" if not best else "through" if r.left < THROUGH and r.wall > CHIP else "a chip" if r.left < THROUGH else "from both sides" if both else "part of the wall"; out.append(r)
    return sorted(out, key=lambda r: (r.left is None, r.left))


def gone_of(d, h, end=None):
    """Numbers of the broken elements of a history (its gone_element holds deck ids) up to `end` seconds, and their times."""
    if "gone_element" not in h: return None, None
    i = np.asarray(h["gone_element"]).astype(int); t = np.asarray(h["gone_time"], float); k = t <= (np.inf if end is None else end + 1e-9); ids = np.concatenate([d.t10_id, d.t4_id]); o = np.argsort(ids); return o[np.searchsorted(ids, i[k], sorter=o)], t[k]


def table(d, gone, least=.02, groups=GROUPS):
    L = []
    for name, ps in groups.items():
        Q = cracks(d, gone, ps); S = [q for q in Q if q.volume >= least]
        if Q: L.append(f"{name}: {sum(q.elements for q in Q)} elements gone, {sum(q.volume for q in Q):.2f} mm3, {len(Q)} cracks, {len(S)} of at least {least:g} mm3")
        for q in S: L.append(f"  {q.volume:6.2f} mm3 at x {q.centre[0]:6.1f} y {q.centre[1]:6.1f} z {q.centre[2]:6.1f}: " + (f"{q.kind}, {q.left:.2f} of {q.wall:.2f} mm left at x {q.at[0]:.1f} y {q.at[1]:.1f} z {q.at[2]:.1f}" if q.left is not None else q.kind))
    return "\n".join(L) or "nothing broke"


def figures(d, h, least=.02):
    """For report.figures: (group, least wall left in mm or None, broken volume in mm3, cracks right through)"""
    e = gone_of(d, h)[0]; out = []
    for name, ps in GROUPS.items():
        Q = cracks(d, e, ps) if e is not None and len(e) else []; S = [q for q in Q if q.volume >= least and q.left is not None and q.kind != "a chip"]
        if Q: out.append((name, min([q.left for q in S], default=None), sum(q.volume for q in Q), sum(q.kind == "through" for q in S)))
    return out


def same(d, a, b, groups=GROUPS):
    """a, b: (elements, times) of OpenCourant and of ours -> text"""
    X = [d.X[c[:, :4].astype(int)] for c in (d.t10, d.t4) if len(c)]; X = np.concatenate(X); v = abs(np.einsum("ij,ij->i", np.cross(X[:, 1] - X[:, 0], X[:, 2] - X[:, 0]), X[:, 3] - X[:, 0])) / 6; part = np.concatenate([d.t10_part, d.t4_part]); L = []
    for name, ps in {"all parts": None, **groups}.items():
        p, q = ({int(e): t for e, t in zip(*z) if ps is None or part[e] in ps} for z in (a, b)); s = p.keys() & q.keys(); w = lambda z: v[list(z)].sum() if z else 0.0
        if p or q: L.append(f"{name:12s} OpenCourant {len(p):4d} ({w(p):.2f} mm3), ours {len(q):4d} ({w(q):.2f} mm3), the same {len(s)} ({w(s):.2f} mm3)" + (f", typical difference in time {1e3 * np.median([abs(p[e] - q[e]) for e in s]):.3f} ms" if s else ""))
    return "\n".join(L)


if __name__ == "__main__":
    import report
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a = p.add_argument; a("deck"); a("run"); a("--end", type=float, help="ms"); a("--oc"); a("--least", type=float, default=.02, help="mm3, smaller cracks are only counted")
    o = p.parse_args(); d = deckmod.read(o.deck); H = [report.history(d, f) if f.endswith(".npz") else report.oc_history(d, f, frames=False) for f in (o.run, *([o.oc] if o.oc else []))]; end = min([h["t"][-1] for h in H] + ([o.end * 1e-3] if o.end else [])); G = [gone_of(d, h, end) for h in H]
    if any(g[0] is None for g in G): sys.exit("a run holds no list of broken elements")
    print(f"up to {end * 1e3:.3f} ms\n" + table(d, G[0][0], o.least))
    if o.oc: print("\nOpenCourant\n" + table(d, G[1][0], o.least) + "\n\n" + same(d, G[1], G[0]))
