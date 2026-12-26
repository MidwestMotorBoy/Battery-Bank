#!/usr/bin/env python3
"""Small drop deck with every feature of the real one, written with the real deck's own cards.

    make_mini.py OUTDIR [switch ...]      writes OUTDIR/mini_0000.rad and mini_0001.rad

A 40 x 30 x 24 mm box falls flat on its floor pads at 4430 mm/s (drop direction -z, floor at z = 0). Only for checking the solver,
NOT for design answers. Bodies (part id as in the real deck):
  1 cup PA12 TETRA10    5 lid PA12 TETRA10    11 two TPU strips TETRA10 (LAW2, nu 0.47)    12 gyroid slab TETRA10 (LAW70)
  21, 22 cells TETRA4   77 inductor TETRA4, soldered to the board    71 board, 11-layer shell with lumped parts    80 edge band shell
  2120, 2121 lid screws (rigid washer ring + spring + rigid thread)
Materials, properties and the screw spring are copied out of ../../../decks/cards/cards_flat_side_0000.rad.txt.

Switches (each drops one feature, the rest stays):
  nofric    friction 0 in every contact (the floor keeps 0.3)
  nodamp    no /DAMP/FREQUENCY_RANGE
  noties    no /INTER/TYPE2: floor pads share nodes with the cup, the inductor is left out
  noscrews  no lid screws, the lid just lies on the rim
  solids    cup and floor pads only, shared nodes, no contact, no ties, no damping: elements + floor + added mass
  shell     like solids, plus the board, its shell nodes shared with the cup's shelf
Values: noise=1e-6 moves every node at random by up to that much (seed=1); tend=1.2e-3; anim=1e-5
"""
import os, re, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CARDS = os.path.join(HERE, "..", "..", "..", "decks", "cards", "cards_flat_side_0000.rad.txt")
KUHN = [(0, 1, 3, 7), (0, 3, 2, 7), (0, 2, 6, 7), (0, 6, 4, 7), (0, 4, 5, 7), (0, 5, 1, 7)]
CORNER = np.array([[b & 1, b >> 1 & 1, b >> 2 & 1] for b in range(8)])
EDGES = [(0, 1), (1, 2), (0, 2), (0, 3), (1, 3), (2, 3)]
V0 = 4430.0


def real_blocks():
    out, key = {}, None
    for ln in open(CARDS):
        if ln[0] == "/": key = ln.strip(); out.setdefault(key, [])
        if key: out[key].append(ln)
    return {k: "".join(v) for k, v in out.items()}


def lines(*seg):
    """lines(a, (n, b), (n, c)): grid lines from a to b in n steps, then on to c."""
    out = [seg[0]]
    for n, b in seg[1:]: out += list(np.linspace(out[-1], b, n + 1)[1:])
    return np.array(out)


def body(g, lab, quad, seed, jitter=0.18):
    """Tets from a block grid. lab (nx, ny, nz) holds the part id of each block, 0 = empty. Blocks of different parts share nodes.
    Inner grid points are shifted at random wherever that does not change the shape, so the elements are not all alike."""
    lab = np.asarray(lab); n = np.array(lab.shape); M = 1000
    pad = np.pad(lab, 1); idx = np.stack(np.meshgrid(*[np.arange(k + 1) for k in n], indexing="ij"), -1).reshape(-1, 3)
    X = np.stack([g[a][idx[:, a]] for a in range(3)], 1); rng = np.random.default_rng(seed)
    around = np.stack([pad[tuple((idx + c).T)] for c in CORNER], 1)                       # part ids of the 8 blocks round each grid point
    for a in range(3):
        lo, hi = CORNER[:, a] == 0, CORNER[:, a] == 1
        ok = (around[:, lo] == around[:, hi]).all(1)
        d = np.diff(g[a]); w = np.minimum(np.r_[d[0], d][idx[:, a]], np.r_[d, d[-1]][idx[:, a]])
        X[:, a] += ok * rng.uniform(-jitter, jitter, len(X)) * w
    key = lambda i: (i[..., 0] * M + i[..., 1]) * M + i[..., 2]
    pos = dict(zip(key(2 * idx).tolist(), X)); T, P = [], []
    I = np.argwhere(lab > 0)
    for t in KUHN:
        v = [2 * (I + CORNER[k]) for k in t]
        if np.einsum("i,i->", np.cross(v[1][0] - v[0][0], v[2][0] - v[0][0]), v[3][0] - v[0][0]) < 0: v[1], v[2] = v[2], v[1]
        q = v + ([(v[a] + v[b]) // 2 for a, b in EDGES] if quad else [])
        T.append(np.stack([key(x) for x in q], 1)); P.append(lab[tuple(I.T)])
    T, P = np.concatenate(T), np.concatenate(P); u, inv = np.unique(T, return_inverse=True); inv = inv.reshape(T.shape)
    XX = np.full((len(u), 3), np.nan); c = np.unique(T[:, :4]); XX[np.searchsorted(u, c)] = [pos[k] for k in c.tolist()]
    if quad:
        for m, (a, b) in enumerate(EDGES): XX[inv[:, 4 + m]] = (XX[inv[:, a]] + XX[inv[:, b]]) / 2
    A = XX[inv[:, :4]]; vol = np.einsum("ij,ij->i", np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), A[:, 3] - A[:, 0]) / 6
    assert vol.min() > 0, vol.min()
    return XX, {int(p): inv[P == p] for p in np.unique(P)}


class Deck:
    def __init__(s): s.X, s.n, s.el, s.ne, s.out, s.tail = [], 0, [], 0, [], []
    def nodes(s, X): s.X.append(np.asarray(X, float).reshape(-1, 3)); o = s.n; s.n += len(s.X[-1]); return o
    def add(s, part, T, kind): s.el.append((part, T, kind))
    def w(s, t): s.tail.append(t)


def ints(a): return "".join("%10d" % x + ("\n" if i % 10 == 9 or i == len(a) - 1 else "") for i, x in enumerate(a))
def reals(*a): return "".join("%20.10g" % x for x in a) + "\n"


def make(out, sw=(), noise=0.0, seed=1, tend=1.2e-3, anim=1e-5):
    R = real_blocks(); D = Deck(); on = lambda k: k not in sw
    bare = "solids" in sw or "shell" in sw; glued = bare or "noties" in sw
    contacts = not bare; screws = contacts and on("noscrews"); damp = not bare and on("nodamp")
    # ---- cup (and, when glued, the floor pads on the same grid)
    xs = lines(0, (1, 1.6), (1, 4.0), (14, 36.0), (1, 38.4), (1, 40.0)); ys = lines(-4, (2, 0), (1, 1.6), (11, 28.4), (1, 30.0), (2, 34.0))
    zc = lines(4.07, (1, 5.67), (3, 13.8), (2, 16.8), (2, 22.0)); mx, my = (xs[1:] + xs[:-1]) / 2, (ys[1:] + ys[:-1]) / 2
    def cup(zs):
        X, Y, Z = np.meshgrid(mx, my, (zs[1:] + zs[:-1]) / 2, indexing="ij")
        box = (Y > 0) & (Y < 30) & (Z > 4.07); inner = (X > 1.6) & (X < 38.4) & (Y > 1.6) & (Y < 28.4) & (Z > 5.67)
        shelf = ((X < 4) | (X > 36)) & (Z > 13.8) & (Z < 16.8); ear = ((Y < 0) | (Y > 30)) & (abs(X - 20) < 4.6) & (Z > 13.8)
        l = np.where((box & (~inner | shelf)) | ear, 1, 0)
        pad = (Z < 4.07) & (Y > 1.6) & (Y < 28.4)
        l[pad & ((X > 1.6) & (X < 4) | (X > 36) & (X < 38.4)) & (abs(Y - 15) < 4)] = 11
        l[pad & (abs(X - 20) < 9.2) & (abs(Y - 15) < 8)] = 12
        return l
    zs = np.r_[lines(0.02, (3, 4.07))[:-1], zc] if glued else zc
    Xc, Tc = body((xs, ys, zs), cup(zs), True, 11); oc = D.nodes(Xc)
    for p in sorted(Tc): D.add(p, Tc[p] + oc, "TETRA10")
    # ---- floor pads as separate parts, tied
    if not glued:
        for p, (x0, x1, nx), (y0, y1, ny), nz, sd in ((11, (1.6, 4.0, 2), (11.1, 18.9, 5), 3, 21), (11, (36.0, 38.4, 2), (11.1, 18.9, 5), 3, 22), (12, (4.15, 35.85, 15), (10.0, 20.0, 5), 3, 23)):
            Xp, Tp = body((np.linspace(x0, x1, nx + 1), np.linspace(y0, y1, ny + 1), np.linspace(0.02, 4.02, nz + 1)), np.full((nx, ny, nz), p), True, sd)
            D.add(p, Tp[p] + D.nodes(Xp), "TETRA10")
    # ---- board: shell grid, on the shelf (shared nodes with the cup in the 'shell' variant)
    if not bare or "shell" in sw:
        if bare:
            bx, by, zb = xs[1:-1], ys[3:-3], 16.8
        else: bx, by, zb = np.linspace(1.8, 38.2, 23), np.linspace(1.8, 28.2, 17), 17.65
        I, J = np.meshgrid(np.arange(len(bx)), np.arange(len(by)), indexing="ij"); Xb = np.stack([bx[I], by[J], np.full(I.shape, zb)], -1).reshape(-1, 3)
        inner = ((I > 0) & (I < len(bx) - 1) & (J > 0) & (J < len(by) - 1)).ravel(); rng = np.random.default_rng(31)
        Xb[inner, :2] += rng.uniform(-.15, .15, (inner.sum(), 2)) * min(np.diff(bx).min(), np.diff(by).min())
        q = lambda i, j: i * len(by) + j
        i, j = [a.ravel() for a in np.meshgrid(np.arange(len(bx) - 1), np.arange(len(by) - 1), indexing="ij")]
        Q = np.stack([q(i, j), q(i + 1, j), q(i + 1, j + 1), q(i, j + 1)], 1)
        if bare:                                                      # take over the cup's shelf nodes, one by one from the block grid
            gid = {}; top = np.flatnonzero(abs(Xc[:, 2] - 16.8) < 1e-9); cor = np.unique(Tc[1][:, :4]); top = top[np.isin(top, cor)]
            for k, x in enumerate(Xb):
                a, b = divmod(k, len(by))
                if a < 2 or a >= len(bx) - 2 or b in (0, len(by) - 1):
                    d = np.abs(Xc[top, :2] - [bx[a], by[b]]); m = top[(d[:, 0] < 0.5 * 2.2) & (d[:, 1] < 0.5 * 2.2)]
                    if len(m): m = m[np.argmin(np.linalg.norm(Xc[m, :2] - [bx[a], by[b]], axis=1))]; gid[k] = int(m)
            new = np.full(len(Xb), -1); free = [k for k in range(len(Xb)) if k not in gid]; ob = D.nodes(Xb[free]); new[free] = ob + np.arange(len(free))
            for k, m in gid.items(): new[k] = m + oc
            D.nshared = len(gid); board = new; Q = new[Q]
        else: board = D.nodes(Xb) + np.arange(len(Xb)); Q = Q + board[0]
        D.add(71, Q, "SHELL")
        Xb = np.concatenate(D.X)[board]
        # lumped parts: a patch of nodes each
        for m, (nm, g, px, py, r) in enumerate([("C101", .02, 7, 6, 1.9), ("C102", .02, 11, 6, 1.9), ("C103", .02, 7, 24, 1.9), ("C104", .02, 11, 24, 1.9), ("C105", .02, 16, 5, 1.9), ("C106", .02, 16, 25, 1.9),
                                                 ("C107", .02, 30, 6, 1.9), ("C108", .02, 34, 6, 1.9), ("C109", .02, 30, 24, 1.9), ("C110", .02, 34, 24, 1.9), ("C111", .02, 20, 15, 1.9), ("C112", .02, 14, 15, 1.9),
                                                 ("Q101", .12, 9, 15, 2.6), ("Q102", .12, 32, 15, 2.6), ("U101", .30, 21, 21, 3.4)]):
            pick = board[(abs(Xb[:, 0] - px) < r) & (abs(Xb[:, 1] - py) < r)]; assert len(pick)
            D.w(f"/GRNOD/NODE/{1000 + m}\npart {nm} (F.Cu) {g:.3f} g\n{ints(pick + 1)}/ADMAS/1/{1 + m}\npart {nm} (F.Cu) {g:.3f} g\n#               MASS   grnd_ID\n{g * 1e-6:20.10g}{1000 + m:10d}\n")
    if not bare:
        # ---- edge band: four nodes on every board edge node, held to it by an RBE2, contact only
        nx, ny = len(bx) - 1, len(by) - 1
        loop = [(i, 0) for i in range(nx)] + [(nx, j) for j in range(ny)] + [(i, ny) for i in range(nx, 0, -1)] + [(0, j) for j in range(ny, 0, -1)]
        S = []
        for a, b in loop:
            p = np.array([bx[a], by[b], zb]); nrm = np.array([(a == nx) * 1. - (a == 0), (b == ny) * 1. - (b == 0), 0.])
            S += [p + [0, 0, -.795], p + [0, 0, .795], p - .4 * nrm + [0, 0, .795], p - .4 * nrm + [0, 0, -.795]]
        os_ = D.nodes(S); n = len(loop)
        E = [[4 * k + c, 4 * ((k + 1) % n) + c, 4 * ((k + 1) % n) + (c + 1) % 4, 4 * k + (c + 1) % 4] for k in range(n) for c in range(4)]
        D.add(80, np.array(E) + os_, "SHELL")
        for k, (a, b) in enumerate(loop):
            D.w(f"/GRNOD/NODE/{20000 + k}\nedge {k}\n{ints(np.arange(4) + os_ + 4 * k + 1)}/RBE2/{k + 1}\nedge {k}\n{board[q(a, b)] + 1:10d}   111 111{0:10d}{20000 + k:10d}\n")
        # ---- cells, lid (with a 0.05 mm row of blocks at x 28, so that the 1e-7 s step needs added mass), inductor
        for p, x0, x1, sd in ((21, 4.3, 19.98, 41), (22, 20.02, 35.7, 42)):
            Xe, Te = body((np.linspace(x0, x1, 7), np.linspace(2.0, 28.0, 11), np.linspace(5.77, 16.80, 5)), np.full((6, 10, 4), p), False, sd); D.add(p, Te[p] + D.nodes(Xe), "TETRA4")
        lx, ly, lz = lines(0, (1, 2.0), (1, 4.0), (10, 28.0), (1, 28.05), (4, 36.0), (1, 38.0), (1, 40.0)), lines(-4, (2, 0), (1, 1.9), (11, 28.1), (1, 30.0), (2, 34.0)), lines(18.50, (2, 22.05), (1, 23.65))
        X, Y, Z = np.meshgrid(*[(a[1:] + a[:-1]) / 2 for a in (lx, ly, lz)], indexing="ij")
        l = np.where((Z > 22.05) & ((Y > 0) & (Y < 30) | (abs(X - 20) < 4.6)), 5, 0); l[(Z < 22.05) & (((X > 2) & (X < 4)) | ((X > 36) & (X < 38))) & (Y > 1.9) & (Y < 28.1)] = 5
        Xl, Tl = body((lx, ly, lz), l, True, 51); ol = D.nodes(Xl); D.add(5, Tl[5] + ol, "TETRA10")
        if not glued:
            Xi, Ti = body((np.linspace(21, 27, 4), np.linspace(8, 14, 4), np.linspace(18.46, 21.46, 3)), np.full((3, 3, 2), 77), False, 61); oi = D.nodes(Xi); D.add(77, Ti[77] + oi, "TETRA4")
        # ---- lid screws
        sn = []
        if screws:
            for k, y in enumerate((-2.0, 32.0)):
                # corner nodes, plus the mid nodes between two of them (the starter refuses a lone mid node)
                def patch(T, o, ok):
                    a, b = T[:, [e[0] for e in EDGES]], T[:, [e[1] for e in EDGES]]; both = ok[a] & ok[b]
                    return np.unique(np.r_[a[both], b[both], T[:, 4:][both]]) + o
                r = lambda A: np.hypot(A[:, 0] - 20, A[:, 1] - y)
                wash = patch(Tl[5], ol, (abs(Xl[:, 2] - 23.65) < 1e-9) & (r(Xl) > .9) & (r(Xl) < 3.6)); thr = patch(Tc[1], oc, (abs(Xc[:, 0] - 20) < .9) & (abs(Xc[:, 1] - y) < 2.1) & (Xc[:, 2] > 16.5) & (Xc[:, 2] < 21.9))
                o = D.nodes([[20, y, 23.65], [20, y, 19.05]]); sn += [o, o + 1]; assert len(wash) > 5 and len(thr) > 5
                for c, (nm, g) in enumerate((("washer", wash), ("thread", thr))):
                    i = 2100 + 2 * k + c
                    D.w(f"/GRNOD/NODE/{i}\nlid screw {k + 1}: {nm}\n{ints(g + 1)}/RBODY/{i}\nlid screw {k + 1}: {nm}\n{o + c + 1:10d}{0:10d}{0:10d}{0:10d}{0:20d}{i:10d}{0:10d}{0:10d}{0:10d}\n{reals(0, 0, 0)}{reals(0, 0, 0)}{0:10d}{0:10d}{0:10d}\n")
                i = 2120 + k; D.w(R[f"/PROP/SPR_GENE/{i}"] + f"/PART/{i}\nlid screw {k + 1}\n{i:10d}{0:10d}{0:10d}\n/SPRING/{i}\n{3100000 + 10 * k:10d}{o + 1:10d}{o + 2:10d}\n")
            D.w("/TH/SPRING/2100\nlid screws\nFX        FY        FZ        LX        LY        LZ        MX        MY\n   3100000\n   3100010\n")
    parts = sorted({p for p, *_ in D.el}); X = np.concatenate(D.X); title = {1: "cup walls", 5: "lid", 11: "bottom bumper band TPU", 12: "bottom bumper slab gyroid", 21: "cell C1", 22: "cell C2", 77: "inductor L401", 71: "PCB shell", 80: "board edge band"}
    prop = {1: (1, 92), 5: (1, 92), 11: (1, 2), 12: (1, 3), 21: (2, 21), 22: (2, 22), 77: (2, 61), 71: (3, 50), 80: (80, 63)}
    pn = {p: np.unique(np.concatenate([T.ravel() for k, T, _ in D.el if k == p])) for p in parts}
    # ---- ties
    if contacts and not glued:
        tie = lambda i, nm, g, surf, spot, ds: D.w(f"/GRNOD/NODE/{i + 100}\n{nm}\n{ints(g + 1)}/INTER/TYPE2/{i}\n{nm}\n# grnd_IDs  surf_IDm    Ignore  Spotflag     Level   Isearch     Idel2  surf_IDs             dsearch\n"
                                                   f"{i + 100:10d}{surf:10d}{1:10d}{spot:10d}{0:10d}{0:10d}{1:10d}{0:10d}{ds:20g}\n#              Stfac                Visc                          Istf\n{0:20d}{0.05:20g}{'':20s}{0:10d}\n" if spot else
                                                   f"/GRNOD/NODE/{i + 100}\n{nm}\n{ints(g + 1)}/INTER/TYPE2/{i}\n{nm}\n{i + 100:10d}{surf:10d}{1:10d}{spot:10d}{0:10d}{0:10d}{1:10d}{0:10d}{ds:20g}\n")
        b = np.r_[pn[11], pn[12]]; tie(22, "bottom bumper printed on the cup", b[X[b, 2] > 4.01], 1, 27, .15)
        b = pn[77]; tie(47, "L401 soldered to the PCB at its pads", b[X[b, 2] < 18.47], 5, 0, 1)
    # ---- surfaces and contacts
    if contacts:
        surf = {1: ("cup", [1]), 2: ("cells", [21, 22]), 4: ("lid", [5]), 5: ("PCB shell", [71]), 10: ("bottom bumper band", [11]), 11: ("bottom bumper slab", [12]), 21: ("cell C1", [21]), 22: ("cell C2", [22]), 45: ("board edge band", [80])}
        if 77 in parts: surf[6] = ("inductor", [77])
        head = "".join(f"/SURF/PART/{'' if p[0] in (71, 80) else 'EXT/'}{i}\n{nm}\n{ints(p)}" for i, (nm, p) in surf.items())
        head += "/SURF/SURF/12\nPCB + inductor\n" + ints([5, 6] if 6 in surf else [5]); t24 = R["/INTER/TYPE24/1"].splitlines(True)
        pairs = [(1, "cells - cup walls", 2, 1), (3, "cell C1 - C2", 21, 22), (6, "cells - PCB/L401", 2, 12), (11, "PCB/L401 - cup", 12, 1), (12, "PCB/L401 - lid", 12, 4), (13, "lid - cup rim", 4, 1), (52, "board edge - cup", 45, 1), (53, "board edge - lid", 45, 4)]
        if not glued: pairs.append((17, "bumper slab - bumper band", 11, 10))
        for i, nm, a, b in pairs:
            c = list(t24); c[0] = f"/INTER/TYPE24/{i}\n"; c[1] = nm + "\n"; c[3] = f"{a:10d}{b:10d}" + c[3][20:]
            j = next(k for k, x in enumerate(c) if "Fric" in x) + 1
            if not on("nofric"): c[j] = c[j][:20] + "%20g" % 0 + c[j][40:]
            head += "".join(c)
        D.w(head + "/TH/INTER/2\ncontacts\nDEF\n" + ints([p[0] for p in pairs] + ([] if glued else [22, 47])))
    # ---- loads
    floor = np.unique(np.concatenate([pn[11], pn[12], pn[1]])); floor = floor[X[floor, 2] < 4.1]; floor = floor[(X[floor, 2] < 1.5) | np.isin(floor, pn[1])]
    D.w(f"/GRNOD/PART/1\neverything (initial velocity)\n{ints(parts)}/INIVEL/TRA/1\n1 m drop\n#                 Vx                  Vy                  Vz   Gnod_id   Skew_id\n{0:20d}{0:20d}{-V0:20g}{1:10d}{0:10d}\n#             tstart   sens_ID\n{0:20d}{0:10d}\n")
    if screws: D.w(f"/GRNOD/NODE/961\nlid screw nodes (initial velocity)\n{ints(np.array(sn) + 1)}/INIVEL/TRA/3\nlid screw nodes, same speed\n{0:20d}{0:20d}{-V0:20g}{961:10d}{0:10d}\n{0:20d}{0:10d}\n")
    D.w(f"/GRNOD/NODE/4\nfloor candidates\n{ints(floor + 1)}/RWALL/PLANE/1\nconcrete floor under the pack\n#  node_ID     Slide  grnd_ID1  grnd_ID2\n{0:10d}{2:10d}{4:10d}{0:10d}\n#                  d                fric            Diameter                           ifq\n{4:20g}{.3:20g}{0:20g}{'':30s}{0:10d}\n{reals(0, 0, 0)}{reals(0, 0, 1)}/TH/RWALL/1\nfloor\nDEF\n{1:10d}\n")
    if damp:
        for i, (c, nm, g) in enumerate([(.025, "PA12 (cup, lid): 2.5 % critical", [1, 5]), (.02, "PCB shell: 2 % critical", [71]), (.07, "TPU 95A band + slab: 7 % critical", [11, 12])], 1):
            D.w(f"/GRPART/PART/{i}\n{nm}\n{ints(g)}/DAMP/FREQUENCY_RANGE/{i}\n{nm}\n#              Cdamp                     grpart_id                        Tstart               Tstop\n{c:20g}{'':20s}{i:10d}{'':10s}{0:20g}{1e30:20g}\n#           Freq_low           Freq_high\n{500:20g}{3000:20g}\n")
    D.w("/TH/PART/3\nparts\nDEF\n" + ints(parts)); near = lambda p, x: int(pn[p][np.argmin(np.linalg.norm(X[pn[p]] - x, axis=1))])
    probe = {"cup floor middle": near(1, (20, 15, 4.07)), "cup rim end": near(1, (0, 15, 22)), "slab free face": near(12, (20, 15, .02)), "strip side": near(11, (1.6, 15, 2))}
    if 71 in parts: probe["board middle"] = near(71, (20, 15, 17)); probe["board edge"] = near(71, (20, 1.8, 17))
    if not bare: probe.update({"lid middle": near(5, (20, 15, 23.65)), "lid end": near(5, (0, 15, 22.05)), "cell C1 top": near(21, (12, 15, 16.8)), "cell C2 bottom": near(22, (28, 15, 5.77))})
    D.w("/TH/NODE/5\nprobes\nDX        DY        DZ        VX        VY        VZ\n" + "".join(f"{v + 1:10d}{0:10d}{k}\n" for k, v in probe.items()))
    # ---- write
    X = np.round(X, 7)
    if noise: X = X + np.random.default_rng(seed).uniform(-noise, noise, X.shape)
    os.makedirs(out, exist_ok=True); f = open(os.path.join(out, "mini_0000.rad"), "w")
    f.write("#RADIOSS STARTER\n/BEGIN\nmini\n      2026\n" + 2 * ("%20s%20s%20s\n" % ("Mg", "mm", "s")))
    for k in ["/MAT/PLAS_JOHNS/92", "/MAT/PLAS_JOHNS/2", "/MAT/LAW70/3", "/FUNCT/703"] + ["/MAT/PLAS_JOHNS/21", "/MAT/PLAS_JOHNS/22", "/MAT/PLAS_JOHNS/63", "/MAT/PLAS_JOHNS/61"] + [f"/MAT/PLAS_BRIT/{i}" for i in range(50, 57)] + ["/PROP/SOLID/1", "/PROP/SOLID/2", "/PROP/SH_SANDW/3", "/PROP/SHELL/80"]:
        t = R[k]
        if "SANDW" in k:                                              # the board lies flat here, so the layers' reference direction is x, not z
            a, b = "%20g%20g%20g" % (0, 0, 1), "%20g%20g%20g" % (1, 0, 0); assert t.count(a) == 1; t = t.replace(a, b)
        f.write(t)
    f.write("/NODE\n" + "".join("%10d%20.12g%20.12g%20.12g\n" % (i, *x) for i, x in enumerate(X, 1)))
    e = 0
    for p, T, kind in D.el:
        f.write(f"/{kind}/{p}\n")
        for t in T + 1:
            e += 1; f.write("%10d\n" % e + "".join("%10d" % k for k in t) + "\n" if kind == "TETRA10" else "%10d" % e + "".join("%10d" % k for k in t) + "\n")
    for p in parts: f.write(f"/PART/{p}\n{title[p]}\n{prop[p][0]:10d}{prop[p][1]:10d}{0:10d}\n")
    f.write("".join(D.tail) + "/END\n"); f.close()
    open(os.path.join(out, "mini_0001.rad"), "w").write(f"#RADIOSS ENGINE\n/RUN/mini/1\n{tend:20g}\n/PRINT/-200\n/DT/NODA/CST/0\n{.9:20g}{1e-7:20g}\n/DT/BRICK/DEL/0\n{.9:20g}{3e-9:20g}\n/TFILE/0\n{1e-6:20g}\n/ANIM/DT\n{0:20g}{anim:20g}\n"
        "/ANIM/ELEM/VONM\n/ANIM/ELEM/EPSP\n/ANIM/VECT/DISP\n/ANIM/VECT/VEL\n/ANIM/VECT/CONT\n/ANIM/SHELL/TENS/STRAIN/UPPER\n/ANIM/SHELL/TENS/STRAIN/LOWER\n/END\n")
    return X, {p: sum(len(T) for k, T, _ in D.el if k == p) for p in parts}, probe


if __name__ == "__main__":
    sw = [a for a in sys.argv[2:] if "=" not in a]; kw = {k: float(v) for k, v in (a.split("=") for a in sys.argv[2:] if "=" in a)}
    bad = set(sw) - {"nofric", "nodamp", "noties", "noscrews", "solids", "shell"}
    if bad: sys.exit(f"unknown switch {bad}")
    if "seed" in kw: kw["seed"] = int(kw["seed"])
    X, ne, pr = make(sys.argv[1], sw, **kw); print(sys.argv[1], sw or "full", len(X), "nodes", ne)
