"""Compares a drop run of OpenCourant with a run of our solver: the same figures, the same filters, one table.

    report.py DECK OC_DIR OURS.npz             table for one deck (OC_DIR holds <root>T01 and <root>A001...)
    report.py DECK OC_DIR_A OC_DIR_B           two OpenCourant runs, for its scatter against itself

Both solvers are first turned into the same 'history' (a dict of arrays, see HISTORY below); every figure is then a function of plain arrays.
Units t, mm, s, N; g = 9806.65 mm/s2; strain in microstrain only where the name ends in _ue.

HISTORY, and what the solver has to put into its record() dict (floats or 1-D arrays; a vector per item is flattened, x y z x y z ...):
  name         size            what                                                                               needed for
  t            1               time                                                                               all
  added        1               added mass / start mass                                                            added mass
  floor_p      3               impulse the floor has given to the body so far, N s (NOT the force)                floor force
  part_v       3 x parts       mean velocity of each part, order of `part_ids`: mean over its elements, weighted   cell g, end speed
                               with element start mass, of the plain mean of the element's CORNER node velocities
                               (OpenCourant does exactly this; LAW70 parts differ by up to 0.4 % of the drop speed
                               because its printed foam mass wanders). part_weights() gives nodes and weights
  contact_p    3 x interfaces  impulse of each contact so far, order of `contact_ids`, normal + friction, on       tracing
                               the side of surf_ID1 for TYPE24, on the main surface for TYPE2
  contact_n    3 x interfaces  the normal part alone                                                               tracing
  spring_f     3 x springs     force in each spring, positive when node 2 has moved to + relative to node 1        tracing
  watch_u      3 x nodes       displacement of the nodes `watch` (constant list, see watch_nodes)                 lid opening, tracing
  cell_gap     pairs           smallest gap of every two neighbouring cells, order of `cell_pairs` (CellGap)       cell gap
  board_eps    2 x shells      largest |principal| strain on the upper, then the lower face of each board shell   board strain, ceramics
  E_kin, E_int 1               energies, N mm                                                                     tracing
t, added, floor_p, part_v, contact_p, spring_f, E_*: every 1 us, as the real decks do (/TFILE). watch_u and board_eps: every 10 us (/ANIM/DT);
a key may be missing from records in between, save_log keeps its own times. Constants go to save_log(..., part_ids=..., part_m=start mass, contact_ids=...,
spring_ids=..., watch=...).

Definitions. The script that made the published figures ran on the PC and is not in the repo; what is known of it is in
drop-benchmark-plan.md, the rest is chosen here and marked (*).
  floor force   gradient of the floor impulse along the drop direction, low-pass FC (*)
  cell g        length of the acceleration vector of the cell's mean velocity, low-pass FC (*)
  FC            2.0 kHz, 2nd order Butterworth run forwards and backwards, as in the published results of the drops (flat pack, face: board 620 g)
  board strain  per shell the largest |principal strain| on either face over the whole run (the envelope); "worst 1 %" is its 99th percentile over
                the shells, unweighted, all shells or only those further than 4 mm from a mounting point
  ceramics      a part named C<number> among the lumped masses, without the four tantalum ones; its strain is the envelope of the shells whose four nodes are
                all in its node patch, or, if there is none, of those with the most nodes in it (*)
  lid opening   growth of the distance between cup rim and lid along the rim's normal, at every rim node that starts within GAP of the lid (*);
                peak, and 99th percentile over the rim nodes at each time, largest over time
  cell gap      least distance between the corner nodes of one cell and the faces of its neighbour, over all pairs and frames; 0 or a little below: they touch (*)
  end speed     mean velocity of all parts along the drop direction at the end, positive = away from the floor
"""
import os, re, struct, sys, glob
from types import SimpleNamespace as NS
import numpy as np

G = 9806.65
FC = 2000.0
TANTALUM = ("C421", "C456", "C521", "C556")            # capacitors of the lumped parts that are not ceramic
GAP = 0.6
LIMITS = {"floor force": (3, "%"), "cell g": (3, "%"), "strain": (5, "%"), "lid opening": (0.03, "mm")}


# ---------------------------------------------------------------- OpenCourant files
def read_t01(path):
    """Binary time history (big endian Fortran records). -> NS(t, glob dict, parts {id: NS(title, vars, data)}, groups [NS(id, type, title, ids, names, vars, data (nt, n, nvar))])"""
    b = open(path, "rb").read(); n = len(b); p = 0

    def rec():
        nonlocal p
        k = struct.unpack_from(">i", b, p)[0]; r = b[p + 4:p + 4 + k]
        if len(r) < k or p + 8 + k > n: raise EOFError
        p += 8 + k; return r
    I = lambda r: np.frombuffer(r, ">i4").astype(int); txt = lambda r: r.decode("latin1").strip()
    head = rec(); vers = I(head[:4])[0]; rec(); tl = 40
    if vers >= 3050: rec(); tl = int(I(rec())[0]); rec()
    npart, nmat, nprop, nsub, ngr, nglob = I(rec()); rec() if nglob else None
    parts, groups, order = {}, [], []
    for _ in range(npart):
        r = rec(); q = NS(id=int(I(r[:4])[0]), title=txt(r[4:4 + tl])); nv = int(I(r[4 + tl:])[3]); q.vars = I(rec()).tolist() if nv else []; parts[q.id] = q; order.append((q, 1, nv))
    for _ in range(nmat + nprop): rec()
    for _ in range(nsub):
        r = I(rec()[:20])
        if r[2]: rec()
        if r[3]: rec()
        if r[4]: rec()
        order.append((NS(), 1, int(r[4])))
    for _ in range(ngr):
        r = rec(); h = I(r[:20]); q = NS(id=int(h[0]), type=int(h[1]), title=txt(r[20:]), ids=[], names=[])
        for _ in range(h[3]): x = rec(); q.ids.append(int(I(x[:4])[0])); q.names.append(txt(x[4:]))
        q.vars = I(rec()).tolist() if h[4] else []; groups.append(q); order.append((q, int(h[3]), int(h[4])))
    ncol = nglob + sum(a * c for _, a, c in order); T, A = [], []
    try:
        while p < n:
            t = np.frombuffer(rec(), ">f4")[0]; row = []; k = 0
            while k < ncol: row.append(np.frombuffer(rec(), ">f4")); k += len(row[-1])
            T.append(t); A.append(np.concatenate(row))
    except EOFError: pass                                         # the solver is still writing, or stopped
    A = np.array(A, float); names = "ie ke px py pz mass dt re wext spring contact hourglass e_contact f_contact d_contact plastic added_mass added_pct min mout ein eout last".split()
    c = nglob
    for q, a, nv in order: q.data = A[:, c:c + a * nv].reshape(len(A), a, nv); c += a * nv
    for q in parts.values(): q.data = q.data[:, 0]
    return NS(t=np.array(T, float), glob={k: A[:, i] for i, k in enumerate(names[:nglob])}, parts=parts, groups=groups)


def read_t01_csv(path):
    """Same content from th_to_csv: column names as written there (strings) and the table."""
    import csv
    r = list(csv.reader(open(path, errors="replace"))); return [x.strip() for x in r[0]], np.array([[float(x) for x in q if x.strip()] for q in r[1:]])


def read_anim(path, solids=False):
    """Binary animation file A001... -> NS(t, x, nid, vect {name: (n,3)}, shell: NS(conn, id, part, scal, tens {name: (n,3) xx yy xy})). x is the moved position."""
    b = np.memmap(path, np.uint8, "r"); p = 0

    def get(ty, k):
        nonlocal p
        d = np.dtype(ty); a = np.frombuffer(b[p:p + k * d.itemsize], d); p += k * d.itemsize
        if len(a) < k: raise EOFError(path)
        return a
    ints = lambda k: get(">i4", k).astype(int); flo = lambda *s: get(">f4", int(np.prod(s))).astype(float).reshape(s)
    texts = lambda k, w: [bytes(get("u1", w)).split(b"\0")[0].decode("latin1").strip() for _ in range(k)]
    if ints(1)[0] != 21548: raise ValueError("not an animation file: " + path)
    t = float(flo(1)[0]); texts(3, 81); flag = ints(10); nn, nf, npt, nfun, nef, nv, nt, nsk = ints(8)
    get(">i2", 6 * nsk); x = flo(nn, 3); conn = ints(4 * nf).reshape(-1, 4); off = get("u1", nf); dp = ints(npt); pt = texts(npt, 50); get(">i2", 3 * nn)
    names = texts(nfun + nef, 81); scal_n = {k: flo(nn) for k in names[:nfun]}; scal = {k: flo(nf) for k in names[nfun:]}
    vect = {k: None for k in texts(nv, 81)}
    for k in vect: vect[k] = flo(nn, 3)
    tens = {k: None for k in texts(nt, 81)}
    for k in tens: tens[k] = flo(nf, 3)
    if flag[0]: flo(nf); flo(nn)
    nid = ints(nn) if flag[1] else np.arange(1, nn + 1); eid = ints(nf) if flag[1] else np.arange(1, nf + 1)
    # part of each facet: dp holds the end index of every part
    part = np.zeros(nf, int); num = [int(re.match(r"\s*(\d+)", s).group(1)) if re.match(r"\s*(\d+)", s) else 0 for s in pt]; a = 0
    for q, e in zip(num, dp): part[a:e] = q; a = e
    r = NS(t=t, x=x, nid=nid, scal=scal_n, vect=vect, shell=NS(conn=conn, id=eid, part=part, on=off > 0, scal=scal, tens=tens))
    if solids and flag[2]:
        if flag[4]: ints(3 * npt)
        ne, np3, nef3, nt3 = ints(4); c = ints(8 * ne).reshape(-1, 8); on = get("u1", ne) > 0; dp = ints(np3); pt = texts(np3, 50); nm = texts(nef3, 81)
        s = {k: flo(ne) for k in nm}; tn = {k: None for k in texts(nt3, 81)}
        for k in tn: tn[k] = flo(ne, 6)
        if flag[0]: flo(ne)
        e3 = ints(ne) if flag[1] else np.arange(1, ne + 1); part = np.zeros(ne, int); a = 0
        for q, e in zip([int(re.match(r"\s*(\d+)", z).group(1)) for z in pt], dp): part[a:e] = q; a = e
        r.solid = NS(conn=c, id=e3, part=part, on=on, scal=s, tens=tn)
    return r


def read_time(path): return struct.unpack(">f", open(path, "rb").read(8)[4:])[0]


def principal(e):
    """Largest |principal| value of in-plane tensors (..., 3) = xx, yy, xy (tensor shear, not 2 xy)."""
    m, r = (e[..., 0] + e[..., 1]) / 2, np.hypot((e[..., 0] - e[..., 1]) / 2, e[..., 2]); return abs(m) + r


def oc_removed(folder, root):
    """Broken elements of an OpenCourant run: (numbers, times in s). A screen log in the folder (*.log, *.txt) gives the times, <root>_0001.out alone only up to its last printed cycle before. None without that file."""
    out = os.path.join(folder, root + "_0001.out"); E = {}; now = 0.0
    if not os.path.exists(out): return None
    for l in open(out, errors="replace"):
        if (m := re.match(r"\s*(?:-- )?DELETE SOLID ELEMENTS?(?: NUMBER)?\s+(\d+)", l)): E.setdefault(int(m[1]), now)
        elif (m := re.match(r"\s+\d+\s+(\d\.\d+(?:E[+-]\d+)?)\s+\d\.\d+E[+-]\d+\s+[A-Z]", l)): now = float(m[1])
    for f in glob.glob(os.path.join(folder, "*.log")) + glob.glob(os.path.join(folder, "*.txt")) if E else []:
        for i, t in re.findall(r"DELETE SOLID ELEMENT NUMBER\s+(\d+)\s+AT TIME :\s*(\S+)", open(f, errors="replace").read()):
            if int(i) in E: E[int(i)] = float(t)
    k = sorted(E, key=E.get); return np.array(k, int), np.array([E[i] for i in k], float)


def oc_history(d, folder, root=None, watch=None, board=71, frames=True):
    """History dict of one OpenCourant run. d = deck.read(...). `watch`: 0-based node list, default watch_nodes(d)."""
    f = sorted(glob.glob(os.path.join(folder, (root or "*") + "T01")))
    if not f: raise FileNotFoundError("no T01 in " + folder)
    root = root or os.path.basename(f[0])[:-3]; th = read_t01(f[0]); g = th.glob; nt = len(th.t)
    pid = [i for i, q in th.parts.items() if q.vars[:6] == [1, 2, 3, 4, 5, 6]]; P = np.stack([th.parts[i].data for i in pid], 1)
    # momentum over the mass of the same moment: for LAW70 the mass OpenCourant prints wanders by 20 % (density x volume), the ratio does not
    h = {"t": th.t, "added": g["added_mass"] / g["mass"][0], "part_ids": np.array(pid), "part_v": P[:, :, 2:5] / P[:, :, 5:6], "part_m": P[0, :, 5], "E_kin": g["ke"] + g["re"], "E_int": g["ie"], "E_contact": g["contact"], "dt": g["dt"]}
    for q in th.groups:
        if q.type == 101: h["contact_ids"] = np.array(q.ids); h["contact_n"] = q.data[:, :, :3]; h["contact_p"] = q.data[:, :, :3] + q.data[:, :, 3:6]
        elif q.type == 102: h["floor_p"] = -(q.data[:, 0, :3] + q.data[:, 0, 3:6])          # the file holds what the body gives to the wall
        elif q.type == 6: h["spring_ids"] = np.array(q.ids); h["spring_f"] = q.data[:, :, :3]
        elif q.type == 0 and q.names and len(q.vars) >= 3: h["th_node_ids"] = np.array(q.ids); h["th_node_u"] = q.data[:, :, :3]
    if "floor_p" not in h: raise ValueError("no /TH/RWALL in the run")
    q = oc_removed(folder, root)
    if q: h["gone_element"], h["gone_time"] = q
    A = sorted((x for x in glob.glob(os.path.join(folder, root + "A*")) if re.search(r"A\d+$", x)), key=lambda x: int(re.search(r"A(\d+)$", x).group(1))) if frames else []
    if A:
        watch = watch_nodes(d) if watch is None else np.asarray(watch); T, U, S, Q = [], [], [], []; mp = None; gap = CellGap(d)
        for a in A:
            try: r = read_anim(a)
            except EOFError: break
            if mp is None: o = np.argsort(r.nid); mp = o[np.searchsorted(r.nid, d.nid[watch], sorter=o)]; b = np.flatnonzero(r.shell.part == board); eid = r.shell.id[b]; gp = o[np.searchsorted(r.nid, d.nid[gap.nodes], sorter=o)]
            T.append(r.t); U.append(r.x[mp] - d.X[watch])
            if gap.pairs: Q.append(gap(r.x[gp]))
            if len(b): S.append(np.stack([principal(r.shell.tens[next(k for k in r.shell.tens if w in k)][b]) for w in ("upper", "lower")]))
        T = np.array(T); h["watch"] = watch; h["watch_u"] = np.array(U); h["watch_u@t"] = T
        if Q: h["cell_gap"] = np.array(Q); h["cell_gap@t"] = T; h["cell_pairs"] = np.array(gap.pairs)
        if S:
            so = np.argsort(eid); want = d.sh4_id[d.sh4_part == board]; k = so[np.searchsorted(eid, want, sorter=so)]; assert (eid[k] == want).all()
            h["board_eps"] = np.array(S)[:, :, k]; h["board_eps@t"] = T
    return h


# ---------------------------------------------------------------- our solver's log
def pack_log(log, **const):
    """log: list of dicts of floats and 1-D arrays (core.Sim.run). One array per name, first axis = record. A name that is missing from some
    records also gets '<name>@t', the times it has. const: arrays that do not change (part_ids, part_m, contact_ids, spring_ids, watch)."""
    out = {k: np.asarray(v) for k, v in const.items()}; t = np.array([r["t"] for r in log], float)
    for k in dict.fromkeys(k for r in log for k in r):
        i = [j for j, r in enumerate(log) if k in r]; a = np.array([np.asarray(log[j][k]) for j in i]); out[k] = a if k in ("t", "added") or k.startswith("E_") or a.dtype != np.float64 else a.astype(np.float32)
        if len(i) < len(log): out[k + "@t"] = t[i]
    return out


def save_log(path, log, **const):
    """pack_log into a file, by way of a second name, so a run that is killed in the middle leaves the last whole file."""
    np.savez_compressed(path + ".part.npz", **pack_log(log, **const)); os.replace(path + ".part.npz", path)


def load_log(path):
    with np.load(path) as z: return shape_log({k: z[k] for k in z.files})


def shape_log(h):
    """Turns the flattened vectors back into (record, item, 3)."""
    for k in ("floor_p", "part_v", "contact_p", "contact_n", "spring_f", "watch_u", "th_node_u"):
        if k in h: h[k] = h[k].astype(float).reshape((len(h[k]), 3) if k == "floor_p" else (len(h[k]), -1, 3))
    if "board_eps" in h: h["board_eps"] = h["board_eps"].reshape(len(h["board_eps"]), 2, -1)
    return h


def save_history(path, h, every=1, bits={"board_eps": 11, "watch_u": 13}):
    """Stores a history compactly, only each `every`-th record of the fast histories (and the last): float32 with the last mantissa bits cut (16 of 23 kept, fewer for the big arrays), a relative error below 1e-5."""
    out = {}
    nt = len(h["t"]); keep = np.unique(np.r_[np.arange(0, nt, every), nt - 1])
    for k, a in h.items():
        a = np.asarray(a)
        if a.ndim and len(a) == nt and k + "@t" not in h and k[:5] != "gone_": a = a[keep]
        if a.dtype.kind == "f" and a.ndim and k not in ("t",) and not k.endswith("@t"):
            cut = 23 - bits.get(k, 16); a = ((a.astype(np.float32).view(np.uint32) + (1 << (cut - 1))) >> cut << cut).view(np.float32)
        out[k] = a.reshape(len(a), -1) if a.ndim > 2 else a
    np.savez_compressed(path, **out)


def times(h, k): return h.get(k + "@t", h["t"])


# ---------------------------------------------------------------- what to record, from the deck
def drop_dir(d):
    v = d.inivel[0].v; return -v / np.linalg.norm(v)                 # away from the floor


def lumped(path):
    """Names of the lumped parts: {'C101': 0-based nodes} from the /ADMAS titles ('part C101 (F.Cu) ...')."""
    import deck
    d = deck.read(path); out = {}
    for key, b in deck.blocks(path):
        if key[0] == "ADMAS":
            m = re.match(r"part (\S+)", b[0]); g = int(b[1][20:30])
            if m: out[m.group(1)] = d.grnod[g]
    return out


def mounts(d):
    """Mounting points of the board: centre of every separate TPU button (part 75), else the lid screws' rigid bodies."""
    if (d.t10_part == 75).any():
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        c = d.t10[d.t10_part == 75][:, :4]; n = len(d.X); _, l = connected_components(coo_matrix((np.ones(3 * len(c)), (np.repeat(c[:, 0], 3), c[:, 1:].ravel())), (n, n)), False)
        u = np.unique(c); return np.array([d.X[u[l[u] == q]].mean(0) for q in np.unique(l[u])])
    return np.array([d.X[r.master] for r in d.rbody]).reshape(-1, 3)


def seal_pairs(d, cup=(1, 2, 3, 41), lid=(5, 42, 6, 43), axis=None, gap=GAP):
    """Rim nodes of the cup that face the lid: NS(node (n,), tri (n,3) lid corner nodes, w (n,3), axis). axis: from cup to lid, default the direction from the
    middle of the cup's parts to the middle of the lid's, snapped to a coordinate axis. Only corner nodes; a pair counts if its gap at the start is below `gap`."""
    import deck
    from scipy.spatial import cKDTree
    cup = [p for p in cup if p in d.parts]; lid = [p for p in lid if p in d.parts]
    if not cup or not lid: return None
    if axis is None:
        a = d.X[d.part_nodes(lid)].mean(0) - d.X[d.part_nodes(cup)].mean(0); axis = np.eye(3)[abs(a).argmax()] * np.sign(a[abs(a).argmax()])
    axis = np.asarray(axis, float); e1 = np.eye(3)[abs(axis).argmin()]; e1 = np.cross(axis, e1); e1 /= np.linalg.norm(e1); E = np.array([e1, np.cross(axis, e1)])
    fc, fl = deck.outer_faces(d, cup), deck.outer_faces(d, lid)
    nrm = lambda T: (lambda v: v / np.linalg.norm(v, axis=1)[:, None])(np.cross(d.X[T[:, 1]] - d.X[T[:, 0]], d.X[T[:, 2]] - d.X[T[:, 0]]))
    rim = np.unique(fc.tri[nrm(fc.tri) @ axis > .9]); low = fl.tri[nrm(fl.tri) @ axis < -.9]
    if not len(low) or not len(rim): return None
    P = d.X[rim] @ E.T; h = d.X[rim] @ axis; Q = d.X[low] @ E.T; hl = d.X[low] @ axis
    k = cKDTree(Q.mean(1)).query(P, min(24, len(low)))[1]                         # candidate faces, then barycentric test
    A, B, C = Q[k, 0], Q[k, 1], Q[k, 2]; cr = lambda a, b: a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]; D = cr(B - A, C - A); p = P[:, None]
    w = np.stack([cr(B - p, C - p), cr(C - p, A - p), cr(A - p, B - p)], -1) / D[..., None]; g = (w * hl[k]).sum(-1) - h[:, None]
    ok = (w > -1e-6).all(-1) & (g > -.3) & (g < gap); s = ok.any(1); j = np.where(ok, abs(g), 1e9).argmin(1)[s]; i = np.flatnonzero(s)
    node, tri, w = rim[i], low[k[i, j]], w[i, j]; q = (tri != node[:, None]).all(1)        # one mesh for cup and lid: a shared node cannot open
    return NS(node=node[q], tri=tri[q], w=w[q], axis=axis) if q.any() else None


def part_weights(d, parts=None):
    """For recording part_v: (node, column, weight, part_ids, part_m); part_v[column] += weight * v[node]. Element start mass, spread over the CORNER nodes."""
    ids = [p for p in d.parts if p in set(d.t10_part) | set(d.t4_part) | set(d.sh4_part)] if parts is None else list(parts); N, C, W, M = [], [], [], []
    for j, p in enumerate(ids):
        rho = d.mats[d.parts[p].mat].rho; w = np.zeros(len(d.X))
        for c, q in ((d.t10, d.t10_part), (d.t4, d.t4_part), (d.sh4, d.sh4_part)):
            c = c[q == p][:, :4]; x = d.X[c]
            if not len(c): continue
            if q is d.sh4_part: m = rho * d.props[d.parts[p].prop].thick * np.linalg.norm(np.cross(x[:, 2] - x[:, 0], x[:, 3] - x[:, 1]), axis=1) / 2
            else: m = rho * abs(np.einsum("ij,ij->i", np.cross(x[:, 1] - x[:, 0], x[:, 2] - x[:, 0]), x[:, 3] - x[:, 0])) / 6
            np.add.at(w, c, m[:, None] / 4)
        i = np.flatnonzero(w); N.append(i); C.append(np.full(len(i), j)); W.append(w[i] / w.sum()); M.append(w.sum())
    return np.concatenate(N), np.concatenate(C), np.concatenate(W), np.array(ids), np.array(M)


CELLS = (21, 22, 23, 24)


def tri_distance(p, a, b, c):
    """Distance of points to triangles, both (n, 3); negative when the point lies right behind the face (normal: a b c counter-clockwise)."""
    ab, ac, ap = b - a, c - a, p - a; dot = lambda x, y: np.einsum("...i,...i->...", x, y); n = np.cross(ab, ac)
    def edge(u, v): e = v - u; t = np.clip(dot(p - u, e) / dot(e, e), 0, 1); return u + t[..., None] * e
    w = np.stack([edge(a, b), edge(b, c), edge(c, a)]); L = ((p - w) ** 2).sum(-1); q = np.take_along_axis(w, L.argmin(0)[None, ..., None], 0)[0]
    nn = dot(n, n); h = dot(ap, n); f = p - (h / nn)[..., None] * n; inside = (dot(np.cross(ab, f - a), n) >= 0) & (dot(np.cross(c - b, f - b), n) >= 0) & (dot(np.cross(a - c, f - c), n) >= 0)
    r = np.where(inside, abs(h) / np.sqrt(nn), np.linalg.norm(p - q, axis=-1)); return np.where(inside & (h < 0), -r, r)


class CellGap:
    """Smallest gap between every two cells, from the moved positions x of `nodes`: gap(x) -> mm per pair, at most a little below 0 when they touch.
    Corner nodes of one cell against the faces of the other, both ways, only where they face each other: within `reach` more than the gap at the start."""

    def __init__(s, d, cells=CELLS, reach=1.5):
        import deck, itertools
        from scipy.spatial import cKDTree
        cells = [c for c in cells if c in d.parts]; F = {c: deck.outer_faces(d, [c]).tri for c in cells}; N = {c: np.unique(F[c]) for c in cells}; T = {c: cKDTree(d.X[N[c]]) for c in cells}; s.pairs, s.sides, use = [], [], []
        for a, b in itertools.combinations(cells, 2):
            q = [T[y].query(d.X[N[x]])[0] for x, y in ((a, b), (b, a))]; lim = min(q[0].min(), q[1].min()) + reach
            if lim > 6: continue                                              # opposite cells, never close
            near = [N[x][k <= lim] for x, k in zip((a, b), q)]; s.pairs.append((a, b)); s.sides.append([(near[i], F[c][np.isin(F[c], near[1 - i]).any(1)]) for i, c in ((0, b), (1, a))])
            use += [x.ravel() for q in s.sides[-1] for x in q]
        s.nodes = np.unique(np.concatenate(use)).astype(int) if use else np.zeros(0, int); s.sides = [[(np.searchsorted(s.nodes, n), np.searchsorted(s.nodes, t)) for n, t in q] for q in s.sides]

    def __call__(s, x):
        from scipy.spatial import cKDTree
        x = np.asarray(x, float); out = []
        for q in s.sides:
            g = []
            for n, t in q:
                T = x[t]; k = cKDTree(T.mean(1)).query(x[n])[1]; k0 = tri_distance(x[n], *T[k].transpose(1, 0, 2)); e = np.linalg.norm(T - T.mean(1)[:, None], axis=2).max()
                m = np.flatnonzero(k0 <= k0.min() + 2 * e); K = cKDTree(T.mean(1)).query(x[n[m]], min(12, len(T)))[1].reshape(len(m), -1)      # the nodes that can be nearest, against the faces around them
                D = tri_distance(np.repeat(x[n[m]][:, None], K.shape[1], 1), *T[K].transpose(2, 0, 1, 3)); j = abs(D).argmin(1); g.append(D[np.arange(len(m)), j].min())
            out.append(min(g))
        return np.array(out)


def watch_nodes(d, extra=(), **kw):
    """Every node whose displacement the figures need: the seal pairs, the seal line, the ports and the lid round them, plus `extra`."""
    s = seal_pairs(d, **kw); return np.unique(np.concatenate([np.asarray(extra, int), seal_nodes(d), *[x for q in port_nodes(d) for x in q]] + ([s.node, s.tri.ravel()] if s else []))).astype(int)


# ---------------------------------------------------------------- figures, from plain arrays
def lowpass(t, y, fc=FC):
    """2nd order Butterworth forwards and backwards on an even 1 us grid. -> (time, filtered). Ends are held constant, so a steady start stays steady."""
    from scipy.signal import butter, sosfiltfilt
    y = np.asarray(y, float); dt = 1e-6; tt = np.arange(t[0], t[-1] + dt / 2, dt); y2 = y.reshape(len(y), -1); u = np.stack([np.interp(tt, t, c) for c in y2.T], 1)
    if not fc: return tt, u.reshape((len(tt),) + y.shape[1:])
    n = int(1 / fc / dt); u = np.concatenate([np.repeat(u[:1], n, 0), u, np.repeat(u[-1:], n, 0)])
    u = sosfiltfilt(butter(2, fc, fs=1 / dt, output="sos"), u, axis=0)
    return tt, u[n:-n].reshape((len(tt),) + y.shape[1:])


def rate(t, y, fc=FC):
    """Filtered time derivative: of an impulse a force, of a velocity an acceleration."""
    tt = np.arange(t[0], t[-1] + 5e-7, 1e-6); y = np.asarray(y, float); u = np.stack([np.interp(tt, t, c) for c in y.reshape(len(y), -1).T], 1)
    return lowpass(tt, np.gradient(u, 1e-6, axis=0).reshape((len(tt),) + y.shape[1:]), fc)


def floor_force(t, floor_p, n, fc=FC):
    """Curve and peak of the force of the floor along n. floor_p (nt, 3)."""
    tt, F = rate(t, floor_p, fc); F = F @ n; return NS(t=tt, y=F, peak=float(F.max()), tpeak=float(tt[F.argmax()]))


def accel_g(t, v, fc=FC):
    """Acceleration in g of one body from its mean velocity (nt, 3)."""
    tt, a = rate(t, v, fc); a = np.linalg.norm(a, axis=1) / G; return NS(t=tt, y=a, peak=float(a.max()), tpeak=float(tt[a.argmax()]))


def envelope_ue(board_eps):
    """(nf, 2, ne) -> microstrain per shell, largest over both faces and all frames."""
    return np.asarray(board_eps, float).max((0, 1)) * 1e6


def worst1(env): return float(np.percentile(env, 99)) if len(env) else float("nan")


def far_from(centres, points, axis, r=4.0):
    """True for shells whose centre is further than r from every mounting point, measured in the board's plane (axis = board normal)."""
    if not len(points): return np.ones(len(centres), bool)
    v = centres[:, None] - points[None]; v = v - (v @ axis)[..., None] * axis; return (np.linalg.norm(v, axis=2) > r).all(1)


def ceramics_ue(env, conn, caps):
    """{name: strain} for caps {name: nodes}; conn (ne, 4) in the same node numbers."""
    out = {}
    for k, n in caps.items():
        c = np.isin(conn, n).sum(1); s = c == max(c.max(), 1)
        if s.any(): out[k] = float(env[s].max())
    return out


def lid_opening(u, X, watch, pairs):
    """(nf, pairs) opening in mm. u (nf, len(watch), 3). The rim's normal is turned with the rim's best-fit rotation in every frame."""
    ix = np.full(int(max(watch.max(), pairs.tri.max(), pairs.node.max())) + 1, -1); ix[watch] = np.arange(len(watch)); a, b = ix[pairs.node], ix[pairs.tri]
    if min(a.min(), b.min()) < 0: raise ValueError("watch list misses seal nodes")
    x0 = X[pairs.node]; q = x0 - x0.mean(0); g0 = np.einsum("nk,nkj->nj", pairs.w, X[pairs.tri]) - x0; out = []
    for f in np.asarray(u, float):
        p = x0 + f[a]; U, _, V = np.linalg.svd((p - p.mean(0)).T @ q); R = U @ np.diag([1, 1, np.sign(np.linalg.det(U @ V))]) @ V      # p = R q
        n = R @ pairs.axis; g = np.einsum("nk,nkj->nj", pairs.w, X[pairs.tri] + f[b]) - p; out.append(g @ n - g0 @ pairs.axis)
    return np.array(out)


def curve_distance(t1, y1, t2, y2, n=2000):
    """rms(y2 - y1) / rms(y1) in percent, over the shared time. inf if the first curve is zero throughout and the second is not."""
    a, b = max(t1[0], t2[0]), min(t1[-1], t2[-1]); t = np.linspace(a, b, n); f = lambda t0, y: np.stack([np.interp(t, t0, c) for c in np.asarray(y, float).reshape(len(y), -1).T], 1)
    p, q = f(t1, y1), f(t2, y2); e, r = ((q - p) ** 2).sum(), (p ** 2).sum()
    return 0.0 if e == 0 else float(100 * np.sqrt(e / r)) if r else float("inf")


def figures(h, d, caps=None, points=None, cells=CELLS, board=71, pairs=None, fc=FC, probes=(), seal=None):
    """Every figure of one history: NS(values {name: (number, unit, limit class)}, curves {name: (t, y)}).
    probes: deck node ids whose displacement is compared too; OpenCourant's come from /TH/NODE, ours from `watch_u`.
    seal: json of the seal line, default the one found in the deck (seal_of). Its opening carries the limit, not that of the whole rim, which on the real packs is mostly the screw ears."""
    n = drop_dir(d); V, C, W = {}, {}, {}; t = h["t"]; pid = list(h["part_ids"]); m = h["part_m"]
    f = floor_force(t, h["floor_p"], n, fc); V["floor force, peak"] = (f.peak, "N", "floor force"); V["floor force, time of peak"] = (f.tpeak * 1e3, "ms", None); C["floor force"] = (f.t, f.y); W["floor force"] = f.tpeak * 1e3
    for p in [*cells, board]:
        if p in pid:
            i = pid.index(p); a = accel_g(t, h["part_v"][:, i], fc); nm = "board" if p == board else f"cell {p - 20}"; V[nm + ", peak"] = (a.peak, "g", "cell g"); C[nm + " g"] = (a.t, a.y); W[nm + " g"] = a.tpeak * 1e3
    if "board_eps" in h:
        T = times(h, "board_eps"); env = envelope_ue(h["board_eps"]); con = d.sh4[d.sh4_part == board]; cen = d.X[con].mean(1); u, s, v = np.linalg.svd(cen - cen.mean(0), full_matrices=False)
        V["board strain, worst 1 %"] = (worst1(env), "ue", "strain"); V["board strain, highest"] = (float(env.max()), "ue", None)
        points = mounts(d) if points is None else np.asarray(points); k = far_from(cen, points, v[2])
        if k.any() and not k.all(): V[f"board strain, worst 1 %, not within 4 mm of a mount ({k.sum()} of {len(k)} shells)"] = (worst1(env[k]), "ue", "strain")
        C["board strain, 99th percentile"] = (T, np.percentile(h["board_eps"].max(1), 99, axis=1) * 1e6)
        if caps:
            c = ceramics_ue(env, con, {k: v for k, v in caps.items() if re.fullmatch(r"C\d+", k) and k not in TANTALUM}); x = np.array(list(c.values()))
            for lim in (1000, 2000) if len(x) else (): V[f"ceramics above {lim} ue, of {len(x)}"] = (int((x > lim).sum()), "", None)
            if len(x): V["worst ceramic"] = (float(x.max()), "ue", None)
    pairs = seal_pairs(d) if pairs is None else pairs
    try:
        q = seal_line(h, d, seal); seal = True
        for k, nm in enumerate(q.names): nm = "seal line, most open" + (", " + nm if len(q.names) > 1 else ""); V[nm] = (float(q.open[:, :, k].max()), "mm", "lid opening"); C[nm] = (q.t, q.open[:, :, k].max(1))
        if len(q.names) > 1: V["seal line, better lip"] = (float(q.best.max()), "mm", "lid opening")
    except KeyError:
        q = seal_of(d, seal) if seal else None; seal = q is not None and q.oc is not None and "steps" not in h
        if seal: V["seal line, most open"] = (float(q.oc[q.t <= t[-1] * 1.0001].max()), "mm", "lid opening")                  # OpenCourant without frames: the values of the file
    for i, (T, u) in enumerate(port_slide(h, d)): V[f"port {i + 1}, slides against the lid"] = (float(np.hypot(u[:, 0], u[:, 1]).max()), "mm", None); C[f"port {i + 1}, slides against the lid"] = (T, u[:, :2])
    if pairs is not None and "watch_u" in h:
        cl = None if seal else "lid opening"; T = times(h, "watch_u"); o = lid_opening(h["watch_u"], d.X, h["watch"], pairs); V["lid opening, most"] = (float(o.max()), "mm", cl); V["lid opening, worst 1 %"] = (float(np.percentile(o, 99, axis=1).max()), "mm", cl)
        C["lid opening, most"] = (T, o.max(1))
    if "gone_element" in h:
        import cracks
        for nm, w, v, x in cracks.figures(d, h): V[f"{nm}, broken elements"] = (v, "mm3", None); V.update({f"{nm}, least wall left at a crack": (w, "mm", None)} if w is not None else {}); V.update({f"{nm}, cracks right through": (x, "", None)} if x else {})
    if "cell_gap" in h: q = h["cell_gap"].min(1); V["cell gap, least"] = (float(q.min()), "mm", None); C["cell gap, least"] = (times(h, "cell_gap"), q)
    w = np.einsum("tpk,p,k->t", h["part_v"], m, n) / m.sum(); V["end speed"] = (float(w[-1]) / 1e3, "m/s", None); C["mean speed"] = (t, w / 1e3)
    V["added mass"] = (float(h["added"][-1]) * 100, "%", None); V["end time"] = (float(t[-1]) * 1e3, "ms", None)
    # whole histories, for tracing: one curve per part, contact and spring
    for i, p in enumerate(pid): C[f"speed of part {p}"] = (t, h["part_v"][:, i] / 1e3)
    for k, nm in (("contact", "impulse of contact"), ("spring", "force of spring")):
        key = k + ("_p" if k == "contact" else "_f")
        if key in h:
            for i, c in enumerate(h[k + "_ids"]): C[f"{nm} {c}"] = (times(h, key), h[key][:, i])
    for i in probes:
        if "th_node_ids" in h and i in h["th_node_ids"]: C[f"displacement of node {i}"] = (t, h["th_node_u"][:, list(h["th_node_ids"]).index(i)])
        elif "watch_u" in h and (d.nid[h["watch"]] == i).any(): C[f"displacement of node {i}"] = (times(h, "watch_u"), h["watch_u"][:, np.flatnonzero(d.nid[h["watch"]] == i)[0]])
    for k in ("E_kin", "E_int"):
        if k in h: C[k] = (t, h[k])
    E = {"floor": float(np.linalg.norm(h["floor_p"][-1]))}
    if "contact_p" in h: E["contact"] = {int(c): h["contact_p"][-1, i] for i, c in enumerate(h["contact_ids"]) if h["contact_p"][-1, i].any()}
    return NS(values=V, curves=C, peaks=W, end=E)                    # peaks: time in ms of the filtered peaks; end: impulses at the end


def compare(a, b, names=("OpenCourant", "ours"), noise=None):
    """a, b from figures(). Two runs of different length fail: a peak that one of them never reached would pass unseen. noise: figures() of a second OpenCourant run with the nodes moved by 1e-6 mm. -> (text, all limits kept?)"""
    L = [f"{'figure':72s}{names[0]:>12s}{names[1]:>12s}{'difference':>14s}{'limit':>10s}{'pass':>7s}" + (f"{'OC scatter':>13s}" if noise else "")]; good = True
    for k, (x, unit, cl) in a.values.items():
        if k not in b.values: L.append(f"{k + (', ' + unit if unit else ''):72s}{x:12.4g}{'missing':>12s}" + (f"{'':14s}{'':10s}{'FAIL':>7s}" if cl else "")); good &= not cl; continue
        y = b.values[k][0]; pct = unit in ("N", "g", "ue"); df = lambda v: 100 * (v / x - 1) if pct and x else v - x; e = df(y); u = "%" if pct else unit; s = f"{e:+12.3g} {u:2s}"[:15].rjust(14)
        lim, ps = "", ""
        if cl: v, q = LIMITS[cl]; ok = abs(e) <= v; good &= bool(ok); lim, ps = f"{v:g} {q}", "ok" if ok else "FAIL"
        L.append(f"{k + (', ' + unit if unit else ''):72s}{x:12.4g}{y:12.4g}{s}{lim:>10s}{ps:>7s}" + (f"{df(noise.values[k][0]):+13.3g}" if noise and k in noise.values else ""))
    ends = [f.values["end time"][0] for f in (a, b)]
    if abs(ends[0] - ends[1]) > 2e-3: good = False; L += ["", f"FAIL: the runs end at {ends[0]:.4f} and {ends[1]:.4f} ms. Compare them over the same time (--tend, or cut())."]
    late = [k for k, t in a.peaks.items() if t > ends[0] - 1e3 / FC]
    if late: L += ["", f"Peak less than {1e3 / FC:g} ms before the end, so the filter bends it (same for both, but no figure to publish): " + ", ".join(late)]
    if "contact" in a.end and "contact" in b.end:
        x, y, big = a.end["contact"], b.end["contact"], a.end["floor"]; k = max(x, key=lambda i: np.linalg.norm(x[i] - y.get(i, 0 * x[i]))) if x else None
        if k is not None and k in y: L += ["", f"Contact impulse at the end: largest difference {100 * np.linalg.norm(x[k] - y[k]) / big:.2g} % of the floor's, at contact {k}"]
        gone = [i for i in x if i not in y]
        if gone: L += [f"Impulses only {names[0]} has: {len(gone)} ({', '.join(map(str, gone[:20]))})"]
    L += ["", f"{'whole curve: rms difference / rms, %':72s}{'':12s}{'':12s}{'distance':>14s}" + (f"{'OC scatter':>17s}" if noise else "")]
    for k, c in a.curves.items():
        if k in b.curves: L.append(f"  {k:94s}{curve_distance(*c, *b.curves[k]):14.3g}" + (f"{curve_distance(*c, *noise.curves[k]):17.3g}" if noise and k in noise.curves else ""))
    return "\n".join(L), good


def seal_of(d, file=None):
    """The seal line of this deck: from the file, or found in the deck itself (sealline.py). None if the deck has none; then d.no_seal says why.
    wlid, wcup (point, place, node): weights of the nodes for each place in `names`: inner lip, middle of the groove, outer lip."""
    import sealline, json
    if file is None:
        if not hasattr(d, "seal"):
            d.seal = None; d.no_seal = ""
            try: d.seal = _seal(d)
            except ValueError as e: d.no_seal = str(e)
        return d.seal
    q = json.load(open(file)); at = {int(n): i for i, n in enumerate(d.nid)}; oc = np.array(q["most_open_mm"], float); r = NS(**{k: np.array([[at[int(n)] for n in r] for r in q[k]]) for k in ("lid", "cup")}); live = np.zeros(len(d.X), bool)
    live[np.concatenate([d.t10.ravel(), d.t4.ravel(), d.sh4.ravel()]).astype(int)] = True; ok = np.ones(len(r.lid), bool)
    for k in ("lid", "cup"):                                                    # an older file: plain means of three nodes. Nodes that belong to no element (left over when TETRA10 become TETRA4) stand still and are left out
        w = np.array(q["weight_" + k]) if "weight_" + k in q else np.ones((len(r.lid), 1, r.lid.shape[1] if k == "lid" else r.cup.shape[1])); u = live[getattr(r, k)]
        if not u.all(): ok &= u.any(1); w = w * u[:, None] / np.maximum((w * u[:, None]).sum(2, keepdims=True), 1e-30)
        elif "weight_" + k not in q: w = w / w.shape[2]
        setattr(r, "w" + k, w)
    if not ok.any(): raise ValueError("no point of the seal line has nodes of elements on both sides")
    return NS(**{k: getattr(r, k)[ok] for k in ("lid", "cup", "wlid", "wcup")}, names=tuple(q.get("places", ("middle",))), Q=np.column_stack([q["x"], q["y"]])[ok], limit=q.get("limit_mm", sealline.LIMIT), t=np.array(q["t_ms"]) * 1e-3, oc=None if np.isnan(oc).all() else oc, lost=int((~ok).sum()))


def _seal(d, have=None):
    import sealline
    q = sealline.from_deck(d, have=have); return NS(**{k: getattr(q, k) for k in ("lid", "cup", "wlid", "wcup", "names", "Q")}, limit=sealline.LIMIT, t=None, oc=None, lost=len(q.left_out))


def seal_nodes(d, file=None): q = seal_of(d, file); return np.unique(np.r_[q.lid.ravel(), q.cup.ravel()]) if q else np.zeros(0, int)


def seal_line(h, d, file=None):
    """Opening along the seal line (seal_of). -> NS(text, t, open (time, point, place), names, q the seal line, best: at every time the most open spot of whichever lip is closed better).
    KeyError if the history doesn't hold the nodes; a run from before 2026-12-27 is read from those of its nodes that lie near the line, if there are enough."""
    q = seal_of(d, file); old = ""
    if q is None: raise KeyError("no seal line: " + d.no_seal)
    T = times(h, "watch_u"); at = np.full(len(d.X), -1); at[h["watch"]] = np.arange(len(h["watch"]))
    if min(at[q.lid].min(), at[q.cup].min()) < 0:
        if file is not None: raise KeyError("the history does not hold the seal line's nodes")
        try: q = _seal(d, h["watch"])
        except ValueError as e: raise KeyError(f"the history does not hold the seal line's nodes ({e})")
        old = f" (from the nodes this run has recorded; {q.lost} points have too few; up to 0.06 mm off beside a chip)"
    z = lambda k: np.einsum("tpn,pkn->tpk", h["watch_u"][:, at[getattr(q, k)], 2], getattr(q, "w" + k), optimize=True)
    o = z("lid"); c = z("cup"); K = o.shape[2]; o = o - (np.minimum(c[:, :, :K], c[:, :, K:]) if c.shape[2] > K else c); dt = np.median(np.diff(T)) if len(T) > 1 else 0.0; L = []
    for k, name in enumerate(q.names):
        x = o[:, :, k]; m = x.max(1); i, j = np.unravel_index(x.argmax(), x.shape)
        L.append(f"seal line, {name}: opens {x[i, j]:.3f} mm at most, at {T[i] * 1e3:.2f} ms at x {q.Q[j, 0]:.1f} y {q.Q[j, 1]:.1f}; {100 * (x.max(0) > q.limit).mean():.0f} % of it past {q.limit:g} mm at some time, together {(m > q.limit).sum() * dt * 1e3:.2f} ms; at the end {m[-1]:.3f} mm" + (old if not k else ""))
    m = o.max(1); best = m[:, [0, -1]].min(1)
    if len(q.names) > 1: L.append(f"  the better of the two lips opens {best.max():.3f} mm at most (limit {q.limit:g}), at {T[best.argmax()] * 1e3:.2f} ms")
    if q.oc is not None:
        m = m.max(1); ours = np.interp(q.t, T, m); r = q.t <= T[-1] * 1.0001
        L += ["  ms          " + " ".join(f"{x * 1e3:6.2f}" for x in q.t[r]), "  OpenCourant " + " ".join(f"{x:6.3f}" for x in q.oc[r]), "  ours        " + " ".join(f"{x:6.3f}" for x in ours[r]),
              f"  most at these times: OpenCourant {q.oc[r].max():.3f}, ours {ours[r].max():.3f}; largest difference {np.abs(ours - q.oc)[r].max():.3f}"]
    return NS(text="\n".join(L), t=T, open=o, names=q.names, q=q, best=best)


def port_nodes(d, ports=(72,), lid=(5, 42)):
    """For each port shell: (its nodes at the open end, nodes of the lid round it). Empty without ports or lid."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    if not any(p in d.parts for p in ports) or not any(p in d.parts for p in lid): return []
    E = [c[np.isin(q, ports)][:, :4] for c, q in ((d.t10, d.t10_part), (d.t4, d.t4_part), (d.sh4, d.sh4_part))]; E = np.concatenate([e for e in E if len(e)] or [np.zeros((0, 4), int)]).astype(int)
    if not len(E): return []
    n = len(d.X); l = connected_components(coo_matrix((np.ones(3 * len(E)), (np.repeat(E[:, 0], 3), E[:, 1:].ravel())), (n, n)), False)[1]; u = np.unique(E); out = []
    live = np.zeros(n, bool); live[np.concatenate([d.t10[:, :4].ravel(), d.t4.ravel()]).astype(int)] = True; b = d.part_nodes([p for p in lid if p in d.parts]); b = b[live[b]]
    for k in np.unique(l[u]):
        p = u[l[u] == k]; p = p[d.X[p, 2] > d.X[p, 2].max() - 1.2]; c = d.X[p].mean(0); q = b[(abs(d.X[b, 0] - c[0]) < 4.5) & (abs(d.X[b, 1] - c[1]) < 7) & (d.X[b, 2] > d.X[p, 2].min())]
        if len(q): out.append((p, q))
    return out


def port_slide(h, d):
    """How far each port moves against the lid in the plane of its opening: [(times, (nt, 3) movement)]. Empty if the history does not hold the nodes."""
    if "watch_u" not in h: return []
    at = np.full(len(d.X), -1); at[h["watch"]] = np.arange(len(h["watch"])); P = port_nodes(d)
    return [(times(h, "watch_u"), h["watch_u"][:, at[p]].mean(1) - h["watch_u"][:, at[q]].mean(1)) for p, q in P] if P and min(at[np.concatenate(x)].min() for x in P) >= 0 else []


def cut(h, end):
    """The history up to `end` seconds, so that two runs are compared over the same time."""
    t = h["t"]; out = {}; gone = ("gone_element", "gone_part", "gone_time", "gone_element_mass")                 # one entry per broken element, not per record
    for k, a in h.items():
        if k in gone or k == "gone_ids": out[k] = np.asarray(a)[np.asarray(h["gone_time"]) <= end + 1e-9] if k in gone else a; continue
        a = np.asarray(a); T = h[k + "@t"] if k + "@t" in h else a if k.endswith("@t") else t
        out[k] = a[T <= end + 1e-9] if a.ndim and len(a) == len(T) and k not in ("part_ids", "part_m", "contact_ids", "spring_ids", "watch", "th_node_ids", "cell_pairs") else a
    return out


def history(d, path, **kw): return load_log(path) if str(path).endswith(".npz") else oc_history(d, path, **kw)


if __name__ == "__main__":
    import argparse
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import deck
    p = argparse.ArgumentParser(description="Compares runs of one deck, all over the same time: OpenCourant's results folder or its .npz against one or more of ours."); a = p.add_argument
    a("deck"); a("ref", help="OpenCourant's folder, or a history saved with --save"); a("runs", nargs="+", help="our .npz, or folders"); a("--noise", help="a second OpenCourant run, to show its own scatter"); a("--seal", help="json; default: the seal line found in the deck"); a("--end", type=float, help="ms"); a("--save", help="store the history of `ref` here, so its frames need not be read again")
    o = p.parse_args(); d = deck.read(o.deck); caps = lumped(o.deck); ex = seal_nodes(d, o.seal) if o.seal else (); rd = lambda f: history(d, f) if f.endswith(".npz") else history(d, f, watch=watch_nodes(d, ex))
    H = [rd(f) for f in [o.ref, *o.runs, *([o.noise] if o.noise else [])]]
    if o.save: save_history(o.save, H[0])
    end = min([h["t"][-1] for h in H] + ([o.end * 1e-3] if o.end else [])); pr = H[0].get("th_node_ids", ()); F = [figures(cut(h, end), d, caps, probes=pr, seal=o.seal) for h in H]; N = F.pop() if o.noise else None; good = True
    print(f"all runs from 0 to {end * 1e3:.3f} ms" + (f"; no seal line: {d.no_seal}" if not o.seal and d.seal is None else ""))
    for f, g in zip(o.runs, F[1:]): txt, ok = compare(F[0], g, names=("OpenCourant", "ours" if f.endswith(".npz") else "second run"), noise=N); good &= ok; print(f"\n{f}\n{txt}")
    if len(F) > 2:
        print(f"\n{'figure':72s}{'OpenCourant':>12s}{'least':>12s}{'most':>12s}   of {len(F) - 1} runs")
        for k, (x, u, cl) in F[0].values.items():
            y = [g.values[k][0] for g in F[1:] if k in g.values]
            if y: print(f"{k + (', ' + u if u else ''):72s}{x:12.4g}{min(y):12.4g}{max(y):12.4g}" + ("   OpenCourant lies outside" if cl and not min(y) <= x <= max(y) else ""))
    print("ALL LIMITS KEPT" if good else "LIMIT BROKEN")
