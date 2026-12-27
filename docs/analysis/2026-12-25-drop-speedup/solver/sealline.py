"""Finds the seal line of any lid in the drop deck itself. run.py, drop.py and report.py do this on their own when no --seal is given; started alone it shows the
line and writes it to a file, for a look or for other programs.

    python sealline.py DECK_0000.rad SEAL.json [--cup 1,2,3,41] [--lid 5,42] [--end 3.8e-3] [--check OLD_SEAL.json]

Only the deck is needed: no drawing, no results folder, no folder name. So it works before the first run and can't pick another version's line.

The line is the middle of the groove that holds the root of the soft lips: of all level strips on top of the cup that run once round its opening, close under the
lid, the lowest. A cup without a groove gives the middle of its flat rim. The line gets a point every STEP mm, and there the opening is read three times: at the inner lip,
in the middle of the groove and at the outer lip. The lips lean outwards, so each touches the lid further out than its foot stands (LIPS). A plane through the nodes on the lid's
underside round the point gives the lid's movement where the lip touches, a plane through the tops of BOTH walls of the groove that of the foot; corner nodes of elements only.
When the groove tilts, the foot may tilt with it and swing the lip's tip up or down, or the soft lip may only be carried up. The model has no lips and can't tell, so the larger opening of the two counts:
wcup holds the weights for the foot carried up (first half of its places) and for the foot tilting with the groove (second half, the plane read where the lip touches). They differ by up to 0.08 mm.
Until 2026-12-27 three nearest nodes were taken instead. Often they all lay on one wall, and as the walls move apart that was wrong by up to 0.1 mm.
The seal holds for sure as long as one of the two lips is closed all round.
It gives up, and says why, when there is no such strip, when the line isn't closed, or when more than a tenth of it has no lid above it.
--check compares with an older file: how far its points lie from this line, and whether both name the same nodes."""
import argparse, json, sys
import numpy as np
from types import SimpleNamespace as NS
from scipy import ndimage
from scipy.spatial import cKDTree
import deck as deckmod

GRID, STEP, NEAR, REACH, DEEP = 0.1, 2.0, 2.2, 0.05, 5.0       # mm: raster, distance of the points, farthest node, thickness of a level, how far below the lid to look
LIPS = ((-0.92, 0.17), (0., 0.), (0.48, 1.57))                    # inner lip, middle, outer lip: how far outside the middle of the groove the foot stands and the pressed lip touches the lid (cut from the drawing of 5c4ebb7: lips 2.1 mm tall, 1.4 mm apart)
LIMIT = 0.65                                                   # mm the lid may lift: new lips (drawn for 0.90, less print and set)
AGED = 0.50                                                    # the same once the lips have aged


def levels(X, tri, up):
    """Flat faces that look up (up = 1) or down (-1) along z: (faces, height of each, area of each)"""
    P = X[tri]; n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); a = np.linalg.norm(n, axis=1); k = n[:, 2] * up > .98 * a; return tri[k], P[k][:, :, 2].mean(1), a[k] / 2


def paint(P, lo, shape):
    """Raster of triangles P (n, 3, 2)."""
    M = np.zeros(shape, bool); Q = (P - lo) / GRID
    for t in Q:
        a, b = np.floor(t.min(0)).astype(int), np.ceil(t.max(0)).astype(int) + 1; x, y = np.meshgrid(np.arange(a[0], b[0]) + .5, np.arange(a[1], b[1]) + .5, indexing="ij")
        c = lambda i, j: (t[j, 0] - t[i, 0]) * (y - t[i, 1]) - (t[j, 1] - t[i, 1]) * (x - t[i, 0]); w = np.stack([c(0, 1), c(1, 2), c(2, 0)]); M[a[0]:b[0], a[1]:b[1]] |= (w >= -1e-9).all(0) | (w <= 1e-9).all(0)
    return M


def ring(M):
    """The connected piece of M that runs once round something, with the largest hole: (piece, hole), or None."""
    l, n = ndimage.label(M, np.ones((3, 3))); best = None
    for i, s in enumerate(ndimage.find_objects(l)):
        if min(q.stop - q.start for q in s) * GRID < 10: continue
        m = np.pad(l[s] == i + 1, 1); h, k = ndimage.label(ndimage.binary_fill_holes(m) & ~m)
        if not k: continue
        z = np.bincount(h.ravel())[1:]; j = z.argmax()
        if z[j] * GRID ** 2 < 100 or (best and z[j] <= best[2]): continue
        big = [np.zeros(M.shape, bool) for _ in "ab"]; big[0][s] = m[1:-1, 1:-1]; big[1][s] = (h == j + 1)[1:-1, 1:-1]; best = (big[0], big[1], z[j])
    return best[:2] if best else None


def middle(piece, hole):
    """Points along the middle of a ring, in raster steps, in order round it, and whether it closes."""
    whole = hole | piece; whole = ndimage.binary_fill_holes(whole); din, dout = ndimage.distance_transform_edt(~hole), ndimage.distance_transform_edt(whole); f = np.where(whole & ~hole, din - dout, np.where(hole, -1., 1.)); P = []
    for ax in (0, 1):
        a, b = (f[:-1], f[1:]) if ax == 0 else (f[:, :-1], f[:, 1:]); i = np.argwhere((a < 0) != (b < 0)); u, v = a[tuple(i.T)], b[tuple(i.T)]; q = i + .5; q[:, ax] += u / (u - v); P.append(q)
    P = np.concatenate(P); t = cKDTree(P); left = np.ones(len(P), bool); k = 0; O = [0]; left[0] = False
    while True:                                                                             # walk to the nearest point not yet visited
        c = [j for j in t.query(P[k], 24)[1] if left[j]]
        if not c or np.linalg.norm(P[c[0]] - P[k]) > 4: break
        k = c[0]; left[k] = False; O.append(k)
    return P[O], np.linalg.norm(P[O[-1]] - P[0]) < 6 and left.mean() < .1


def find(X, cup, lid, live=None):
    """X nodes, cup and lid outer triangles with their normals outward, the lid on the +z side -> NS(Q points (n, 2), lid (n, 3) and cup (n, 3) nodes, heights, ...)"""
    say = []; T, h, a = levels(X, lid, -1); cf, ch, ca = levels(X, cup, 1)
    lo = X[cup].reshape(-1, 3)[:, :2].min(0) - 1; shape = tuple(np.ceil((X[cup].reshape(-1, 3)[:, :2].max(0) + 1 - lo) / GRID).astype(int)); top = X[cup][:, :, 2].max()
    bins = np.round(h / REACH).astype(int); u = [k for k in np.unique(bins) if abs(k * REACH - top) < DEEP]                  # underside of the lid: the largest level near the cup's top
    if not u: raise ValueError("no flat underside of the lid near the top of the cup")
    zl = np.average(h[bins == (b := max(u, key=lambda k: a[bins == k].sum()))], weights=a[bins == b]); R = []
    k = (ch > zl - DEEP) & (ch < zl + REACH); lev = np.round(ch / REACH).astype(int)
    for b in np.unique(lev[k]):
        q = abs(ch - b * REACH) < REACH
        if ca[q].sum() < 50: continue
        r = ring(paint(X[cf[q]][:, :, :2], lo, shape))
        if r: R.append((np.average(ch[q], weights=ca[q]), *r))
    if not R: raise ValueError(f"no level strip runs round the cup's opening within {DEEP} mm under the lid (z {zl:.2f})")
    zg, piece, hole = min(R, key=lambda r: r[0]); zr = max(r[0] for r in R); P, closed = middle(piece, hole); P = P * GRID + lo; width = piece.sum() * GRID ** 2 / max(1e-9, np.linalg.norm(np.diff(P, axis=0), axis=1).sum())
    if not closed: raise ValueError(f"the middle of the strip at z {zg:.2f} does not close")
    P = np.stack([ndimage.uniform_filter1d(P[:, i], 9, mode="wrap") for i in (0, 1)], 1); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1))]; n = round(s[-1] / STEP)
    Q = np.stack([np.interp(np.arange(n) * s[-1] / n, s, np.r_[P[:, i], P[0, i]]) for i in (0, 1)], 1); live = np.ones(len(X), bool) if live is None else live
    own = lambda F, z: (lambda i: i[(abs(X[i, 2] - z) < .02) & live[i]])(np.unique(F)); il, iu = own(T, zl), own(cf, zr); groove = zr - zg > .3
    if min(len(il), len(iu)) < 3: raise ValueError("no nodes on the underside of the lid or on the rim")
    t = np.roll(Q, -1, 0) - np.roll(Q, 1, 0); t /= np.linalg.norm(t, axis=1)[:, None]; x, y = Q.T; e = np.stack([t[:, 1], -t[:, 0]], 1) * np.sign((x * np.roll(y, -1) - np.roll(x, -1) * y).sum())        # along the line, and outwards
    lips = LIPS if groove else ((0., 0.),); N, W, ok, far = {}, {}, np.ones(len(Q), bool), {}
    for name, n, at in (("lid", il, [b for _, b in lips]), ("cup", iu, [a for a, _ in lips] + [b for _, b in lips])):
        R_ = X[n, :2][None] - Q[:, None]; S, U = np.einsum("pni,pi->pn", R_, e), np.einsum("pni,pi->pn", R_, t); near = (abs(S) < width / 2 + 1.6) & (abs(U) < 3.5)
        if name == "cup" and groove: want = [(near & (S < 0), 0., 6), (near & (S > 0), 0., 6)]              # six of each wall
        else: want = [(near, a, 4) for a in (at if groove else (-.5, 0., .5))]
        I = []
        for ok_, a, k in want: D = np.where(ok_, (S - a) ** 2 + U ** 2, np.inf); j = np.argsort(D, 1)[:, :k]; I.append(j); D = np.take_along_axis(D, j, 1); ok &= np.isfinite(D[:, 1]) & (D[:, 0] < NEAR ** 2); far[name] = max(far.get(name, 0.), np.sqrt(D[ok, 0].max(initial=0.)))
        j = np.concatenate(I, 1); s_, u_, r = (np.take_along_axis(q, j, 1) for q in (S, U, near)); w = np.zeros((len(Q), len(at), j.shape[1]))
        for k, a in enumerate(at):
            g = r / (.25 + u_ ** 2 + (0. if name == "cup" else (s_ - a) ** 2)); g /= np.maximum(g.sum(1), 1e-30)[:, None]; m = [(g * q).sum(1) for q in (s_, u_)]        # weighted plane through the nodes, read at (a, 0)
            A = np.stack([s_ - m[0][:, None], u_ - m[1][:, None]], 2); C = np.einsum("pni,pn,pnj->pij", A, g, A); w[:, k] = g + g * np.einsum("pni,pij,pj->pn", A, np.linalg.pinv(C, rcond=1e-3, hermitian=True), np.stack([a - m[0], -m[1]], 1))
        N[name], W[name] = n[j], w
    if ok.mean() < .9: raise ValueError(f"{(~ok).sum()} of {len(Q)} points have no lid above them or no rim on both sides, first at x {Q[~ok][0, 0]:.1f} y {Q[~ok][0, 1]:.1f}")
    return NS(Q=Q[ok], lid=N["lid"][ok], cup=N["cup"][ok], wlid=W["lid"][ok], wcup=W["cup"][ok], names=("inner lip", "middle", "outer lip") if groove else ("middle",), z=(zg, zr, zl), width=width, length=s[-1], left_out=Q[~ok], line=P, far=tuple(far.values()))


def from_deck(d, cup=(1, 2, 3, 41), lid=(5, 42), have=None):
    """have: use only these nodes, those that a finished run has recorded."""
    if not any(p in d.parts for p in cup) or not any(p in d.parts for p in lid): raise ValueError("no cup or no lid in the deck")
    has = lambda ps: [p for p in ps if p in d.parts]; f = [deckmod.outer_faces(d, has(p)).tri for p in (cup, lid)]; live = np.zeros(len(d.X), bool); live[np.concatenate([d.t10[:, :4].ravel(), d.t4.ravel()]).astype(int)] = True
    if have is not None: k = np.zeros(len(d.X), bool); k[have] = True; live &= k
    return find(d.X, *f, live)


def check(d, r, old):
    """How an older seal file lies against this line."""
    q = json.load(open(old)); O = np.column_stack([q["x"], q["y"]]); g = cKDTree(r.line).query(O)[0]; S = set(r.lid.ravel()) | set(r.cup.ravel()); at = {int(n): i for i, n in enumerate(d.nid)}; n = [at.get(int(x)) for k in ("lid", "cup") for t in q[k] for x in t]
    z = [d.X[i, 2] for i in n if i is not None]; return f"{old}: {len(O)} points, distance to this line median {np.median(g):.2f}, most {g.max():.2f} mm; {sum(i is None for i in n)} nodes not in this deck; heights {min(z):.2f} to {max(z):.2f}; {100 * np.mean([i in S for i in n]):.0f} % of its nodes used here too"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a = p.add_argument; ids = lambda s: [int(x) for x in s.split(",")]
    a("deck"); a("out"); a("--cup", type=ids, default=(1, 2, 3, 41)); a("--lid", type=ids, default=(5, 42)); a("--end", type=float, default=4e-3); a("--limit", type=float, default=LIMIT); a("--check")
    o = p.parse_args(); d = deckmod.read(o.deck)
    try: r = from_deck(d, o.cup, o.lid)
    except ValueError as e: sys.exit(f"nothing written: {e}")
    t = np.arange(0, o.end * 1e3 + 1e-9, .02).round(5); seg = np.linalg.norm(np.roll(r.Q, -1, 0) - r.Q, axis=1)
    json.dump(dict(rule="opening at a point and lip k = sum over its lid nodes of weight_lid[point][k] x z displacement - the same for the cup, once with weight_cup[point][k] and once with [k + number of places], the larger counts, mm; node ids are the deck's own", made_by="sealline.py, 2026-12-27", places=r.names, weight_lid=r.wlid.round(6).tolist(), weight_cup=r.wcup.round(6).tolist(), limit_mm=o.limit, x=r.Q[:, 0].round(2).tolist(), y=r.Q[:, 1].round(2).tolist(),
                   length_mm=seg.round(2).tolist(), lid=d.nid[r.lid].tolist(), cup=d.nid[r.cup].tolist(), t_ms=t.tolist(), most_open_mm=[None] * len(t)), open(o.out, "w"))
    print(f"seal line {r.length:.0f} mm, {len(r.Q)} points, strip {r.width:.1f} mm wide at z {r.z[0]:.2f}, rim {r.z[1]:.2f}, lid {r.z[2]:.2f}; farthest node {max(r.far):.2f} mm away; {len(r.left_out)} points left out")
    if o.check: print(check(d, r, o.check))
