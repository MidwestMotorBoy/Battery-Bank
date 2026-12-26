"""Turns a results folder, ours or OpenCourant's, into the .npz that the replay page is made from (arrays as in docs/analysis/2026-12-22-flat-pack/drop-replay/README.md).

    python replay.py DECK_0000.rad FOLDER OUT.npz [--step 5e-5]          FOLDER holds <root>A001... and <root>T01

A stand-in for the replay.py on the PC, which is not in the repo. That one should work on our folders as they are; this one is for when it does not, or for a run without it.
Differences that could show: the surfaces are simplified again (at most TOL off, by fast_simplification: pip install fast-simplification), so vertex numbers are not those of the
published files; the strain is the largest |principal| strain, as in report.py; the snap keys, buttons, sockets and pad columns are not drawn, as before; removed elements are still drawn."""
import argparse, glob, os, re
import numpy as np
import deck as deckmod, report

TOL = 0.1                                                           # mm between the drawn surface and the mesh
# which parts of the deck are drawn as what: by title, first match. None: not drawn
NAMES = [(r"snap keys|sockets|buttons|columns|dots|edge band|inductor|screw \d", None), (r"cup screw ears|cup (walls|ribs)", "cup"), (r"^lid", "lid"), (r"port guard", "guard"), (r"cover pad", "gpad"), (r"^top (bumper|face|back)|floor pad", "bump_top"),
         (r"^bottom (bumper|face|back)|side strips", "bump_bot"), (r"top holder", "hold_t"), (r"bottom holder", "hold_b"), (r"carrier", "carrier"), (r"rails_.?n", "rails_n"), (r"rails_.?p", "rails_p"), (r"spacers", "spacers"), (r"cell (C?)(\d)", "C"), (r"USB", "usb"), (r"^cup|^cap", "cup")]
ORDER = "shell_pa12 cup lid guard gpad bump_top bump_bot carrier hold_t hold_b rails_n rails_p spacers C1 C2 C3 C4 usb".split()
# tall parts that are only mass in the deck: box from the board's middle plane (x), from the board's middle (y) and from its lower edge (z), mm
BOXES = {"C421": ((-2.9, 16.4, 37.5), (-.9, 20.7, 44.8)), "C556": ((-2.9, -20.6, 37.5), (-.9, -16.3, 44.8)), "C456": ((-2.9, 2.4, 37.5), (-.9, 6.7, 44.8)), "L201": ((.8, -15.4, 6.9), (3.8, -11.4, 10.9)), "L401": ((.8, 8., 40.7), (3.9, 15.7, 48.5)),
         "L501": ((.8, -15.1, 40.7), (3.9, -7.4, 48.5)), "C531": ((.8, -6., 35.8), (3.3, -2.8, 38.3)), "C534": ((.8, -6., 39.1), (3.3, -2.8, 41.6))}
CUBE = np.array([[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [0, 1, 4], [1, 5, 4], [2, 6, 3], [3, 6, 7], [0, 4, 2], [2, 4, 6], [1, 3, 5], [3, 7, 5]])


def groups(d):
    """{name: deck parts}, in drawing order."""
    g = {}; today = any("cap plate" in q.title for q in d.parts.values()); solid = set(d.t10_part) | set(d.t4_part)
    for p, q in d.parts.items():
        if p not in solid: continue
        n, m = next(((n, m) for r, n in NAMES for m in [re.search(r, q.title)] if m), (re.sub(r"\W+", "_", q.title)[:10], None))
        if n == "C": n += m.group(2)
        if n == "cup" and today: n = "shell_pa12"
        if n: g.setdefault(n, []).append(p)
    return {k: g[k] for k in [*[o for o in ORDER if o in g], *[o for o in g if o not in ORDER]]}


def nearest(P, X, T, k=16):
    """For points P the nearest place on the triangles T of X: (distance, corner nodes (n, 3), weights (n, 3))."""
    from scipy.spatial import cKDTree
    c = X[T]; big = np.linalg.norm(np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]), axis=1); T = T[big > 1e-9 * big.max()]; c = X[T]; K = cKDTree(c.mean(1)).query(P, min(k, len(T)))[1].reshape(len(P), -1); D = np.abs(report.tri_distance(np.repeat(P[:, None], K.shape[1], 1), *c[K].transpose(2, 0, 1, 3))); j = K[np.arange(len(P)), D.argmin(1)]
    a, b, e = c[j].transpose(1, 0, 2); n = np.cross(b - a, e - a); nn = (n * n).sum(1); w = np.stack([(np.cross(b - P, e - P) * n).sum(1), (np.cross(e - P, a - P) * n).sum(1), (np.cross(a - P, b - P) * n).sum(1)], 1) / nn[:, None]
    w = np.clip(w, 0, 1); return D.min(1), T[j], w / w.sum(1)[:, None]


def simple(X, T, tol=TOL):
    """Fewer triangles for a closed surface: (vertices, triangles, how far the mesh nodes are from the new surface at most)."""
    import fast_simplification as fs
    u, t = np.unique(T, return_inverse=True); V, t = X[u], t.reshape(-1, 3); n = max(len(t) // 64, 200)
    while n < len(t):
        a, b = fs.simplify(V.astype(np.float32), t.astype(np.int32), target_count=n); a, b = np.asarray(a, float), np.asarray(b, int); far = nearest(V, a, b)[0]
        if np.percentile(far, 99.8) < tol: return a, b, float(far.max())
        n = int(n * 1.4)
    return V, t, 0.0


def follow(X, U, nodes, P):
    """Points P carried along rigidly by the deck nodes `nodes` (best fit in every frame). -> (frames, n, 3)"""
    A = X[nodes]; c = A.mean(0); out = []
    for u in U:
        B = A + u; W, _, V = np.linalg.svd((B - B.mean(0)).T @ (A - c)); R = W @ np.diag([1, 1, np.sign(np.linalg.det(W @ V))]) @ V; out.append((P - c) @ R.T + B.mean(0))
    return np.array(out)


def export(deck, folder, out, step=5e-5):
    d = deckmod.read(deck); h = report.oc_history(d, folder, frames=False); n = report.drop_dir(d); G = groups(d); N, W, T, tp, names, worst = [], [], [], [], [], {}; nv = 0
    for g, ps in G.items():
        t = deckmod.outer_faces(d, ps).tri; v, f, worst[g] = simple(d.X, t); _, c, w = nearest(v, d.X, t); N.append(c); W.append(w); T.append(f + nv); tp.append(np.full(len(f), len(names))); names.append(g); nv += len(v)
    q = d.sh4[d.sh4_part == 71]; bn, qi = np.unique(q, return_inverse=True); qi = qi.reshape(-1, 4); first = nv; N.append(np.repeat(bn[:, None], 3, 1)); W.append(np.tile([1., 0, 0], (len(bn), 1))); f = np.concatenate([qi[:, [0, 1, 2]], qi[:, [0, 2, 3]]]); T.append(f + nv); tp.append(np.full(len(f), len(names))); names.append("board"); nv += len(bn)
    B = d.X[bn]; flat = np.ptp(B[:, 0]) < .5 and np.ptp(B[:, 2]) > 70; box = {}                                   # the packs' board: normal x, long side z. Other decks have no boxes
    if flat:
        o = np.array([np.median(B[:, 0]), (B[:, 1].min() + B[:, 1].max()) / 2, B[:, 2].min()])
        for k, (lo, hi) in BOXES.items():
            lo, hi = o + lo, o + hi; c = np.array([[(lo, hi)[(i >> a) & 1][a] for a in range(3)] for i in range(8)]); under = bn[((B[:, 1:] > lo[1:] - .5) & (B[:, 1:] < hi[1:] + .5)).all(1)]; box[k] = (c, under); T.append(CUBE + nv); tp.append(np.full(12, len(names))); names.append(k); nv += 8
    if nv > 65535: raise ValueError(f"{nv} vertices, the page can take 65,535: raise TOL")
    N, W = np.concatenate(N), np.concatenate(W); F = sorted((x for x in glob.glob(os.path.join(folder, "*A*")) if re.search(r"A\d{3,}$", x)), key=lambda x: int(re.search(r"A(\d+)$", x).group(1))); P, S, tt = [], [], []; last = -1.0; at = None
    for i, a in enumerate(F):
        if i and i < len(F) - 1 and report.read_time(a) < last + step * .98: continue
        r = report.read_anim(a); last = r.t
        if at is None: o = np.argsort(r.nid); at = o[np.searchsorted(r.nid, d.nid, sorter=o)]; b = np.flatnonzero(r.shell.part == 71); so = b[np.argsort(r.shell.id[b])]; k = so[np.searchsorted(r.shell.id[so], d.sh4_id[d.sh4_part == 71])]; cnt = np.bincount(qi.ravel(), minlength=len(bn))
        x = r.x[at]; p = np.einsum("ij,ijk->ik", W, x[N]); P.append(np.concatenate([p] + [follow(d.X, [x[u] - d.X[u]], u, c)[0] for c, u in box.values()])); tt.append(r.t)
        e = np.maximum(*[report.principal(r.shell.tens[next(z for z in r.shell.tens if w in z)][k]) for w in ("upper", "lower")]) * 1e6; S.append(np.bincount(qi.ravel(), np.repeat(e, 4), len(bn)) / cnt)
    P = np.array(P); scale = np.abs(P).max() / 32767; pid = list(h["part_ids"]); ht = np.arange(0, h["t"][-1], 5e-6); smooth = lambda c: np.interp(ht, c.t, c.y).astype(np.float32); acc = lambda p: smooth(report.accel_g(h["t"], h["part_v"][:, pid.index(p)], 2000.0)) if p in pid else np.zeros(len(ht), np.float32)
    w = d.rwall[0]; np.savez_compressed(out, pos=np.round(P / scale).astype(np.int16), scale=np.float32(scale), tri=np.concatenate(T).astype(np.uint16), tri_part=np.concatenate(tp).astype(np.int16), part_names=np.array(names), t_ms=np.array(tt, np.float32) * 1e3, board_first=np.int32(first), board_count=np.int32(len(bn)),
        board_strain_ue=np.clip(np.round(S), 0, 65535).astype(np.uint16), drop_dir=(-n).astype(np.float32), floor_point=(n * (w.p @ n)).astype(np.float32), hist_t_ms=(ht * 1e3).astype(np.float32), floor_kN=smooth(report.floor_force(h["t"], h["floor_p"], n, 3000.0)) / 1e3, cell_g=np.array([acc(p) for p in report.CELLS]), board_g=acc(71))
    return f"{out}: {len(P)} frames, {nv} vertices, {sum(map(len, T))} triangles, parts {', '.join(names)}; drawn surface at most {max(worst.values()):.2f} mm off the mesh nodes ({max(worst, key=worst.get)}); {os.path.getsize(out) / 1e6:.1f} MB"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a = p.add_argument; a("deck"); a("folder"); a("out"); a("--step", type=float, default=5e-5, help="seconds between the frames of the replay")
    o = p.parse_args(); print(export(o.deck, o.folder, o.out, o.step))
