"""What happens around an element that is gone: Erosion. Put it behind Solids and Contact and before the classes of links.py.

    ero = Erosion(deck, st, solids, contact, tied)      # contact and tied may be None

`solids.py` decides which elements go (/FAIL/JOHNSON, /DT/BRICK/DEL). In a step where one goes, this part, after all forces and before the ties,

Copied from OpenCourant (tagoff3n, chkstfn3n, chk2msr3nb in chkstfn3.F, check_nodal_state, find_surface_inter, check_surface_state,
check_active_elem_edge, check_remote_surface_state, i24optcd, s4lagsfem)
  * looks at every element once. Alive means OFF 1: an element that still fades out counts as gone already, but only this look, which
    needs one that is quite gone, notices it.
  * Contact, Idel 1: a face goes when no element that is alive holds all its nodes (of any part). Its neighbours get a free edge there. A
    node with no element left ends all its contacts for good; a node that touched a face that went is free and may start a new contact.
    TYPE24 adds NO new faces: the inside of a cracked part has no contact surface, only its nodes still feel the faces of others.
  * Ties, Idel2 1: a tied node is let go when a node of its segment has no element left, or when all of them belong to a gone element and
    none that is alive holds the segment. OpenCourant looks for that last one among the corners of the elements only, so on a TETRA10, whose
    segments have mid nodes, such a tie goes even if its own element is whole. The node gets its own mass back; the segment keeps the share it had
    been given, so the model gains mass (`tie_mass`).
  * The averaged volume change of the TETRA10 (Icpre 2) leaves the elements that are gone out.
  * The mass of the elements stays on their nodes.
Simplified
  * The nodes of shells and springs always count as held by an element: shells and springs do not break here.
  * Idel 2 and a mix of Idel 0 and 1 over the TYPE24 interfaces raise. Idel2 0 keeps the tie.
On the device everything is done by kernels. Each step reads one small array of counters; without a removed element nothing else is done."""
import numpy as np, warp as wp
import core
from contact import _hash

F10 = ((4, 5, 6), (4, 8, 7), (5, 9, 8), (6, 9, 7))            # mid nodes of the faces of a TETRA10
F4 = ((0, 1, 2), (0, 1, 3), (1, 2, 3), (0, 2, 3))
_k = {}


def make(real, el=None):
    """real: number type of the nodal arrays, el: of the solid elements (Solids.el)."""
    el = el or real
    if (real, el) in _k: return _k[real, el]
    T = core.types(real); R = real; vec3 = T.vec3; I = wp.int32; A = wp.array; idx10 = wp.types.vector(10, I); vec5 = wp.types.vector(5, el)

    @wp.func
    def whole(of: A(dtype=I), fs: A(dtype=vec5), fail: int, e: int):
        if of[e] < 0: return 0
        if fail == 1:
            if fs[e][0] != el(1.0): return 0
        return 1

    @wp.kernel(module="unique")
    def mark10(ids: A(dtype=I), conn: A(dtype=idx10), of: A(dtype=I), fs: A(dtype=vec5), fail: int, t: wp.float64, ex: A(dtype=I), tg: A(dtype=wp.float64), lv: A(dtype=I), dd: A(dtype=I)):
        e = wp.tid(); i = ids[e]; a = whole(of, fs, fail, e); ex[i] = a
        if of[e] < 0 and tg[i] < wp.float64(0.0): tg[i] = t
        for k in range(10):
            if a == 1: wp.atomic_max(lv, conn[e][k], 1)
            else: wp.atomic_max(dd, conn[e][k], 1)

    @wp.kernel(module="unique")
    def mark4(ids: A(dtype=I), conn: A(dtype=wp.vec4i), of: A(dtype=I), fs: A(dtype=vec5), fail: int, t: wp.float64, ex: A(dtype=I), tg: A(dtype=wp.float64), lv: A(dtype=I), dd: A(dtype=I)):
        e = wp.tid(); i = ids[e]; a = whole(of, fs, fail, e); ex[i] = a
        if of[e] < 0 and tg[i] < wp.float64(0.0): tg[i] = t
        for k in range(4):
            if a == 1: wp.atomic_max(lv, conn[e][k], 1)
            else: wp.atomic_max(dd, conn[e][k], 1)

    @wp.kernel(module="unique")
    def volume(conn: A(dtype=idx10), V: A(dtype=el), of: A(dtype=I), dn: A(dtype=real)):
        e = wp.tid()
        if of[e] < 0: return
        for k in range(4): dn[conn[e][k]] += R(V[e])

    @wp.kernel(module="unique")
    def volume4(conn: A(dtype=wp.vec4i), V: A(dtype=el), of: A(dtype=I), dn: A(dtype=real)):
        e = wp.tid()
        if of[e] < 0: return
        for k in range(4): dn[conn[e][k]] += R(V[e])

    @wp.kernel(module="unique")
    def inverse(node: A(dtype=I), dn: A(dtype=real), vi: A(dtype=real)):
        i = wp.tid(); v = dn[node[i]]
        if v > R(0.0): vi[i] = R(1.0) / v
        else: vi[i] = R(0.0)

    @wp.kernel(module="unique")
    def loose(lv: A(dtype=I), free: A(dtype=wp.uint8)):
        i = wp.tid()
        if lv[i] == 0: free[i] = wp.uint8(1)

    @wp.func
    def held(o: wp.vec2i, ex: A(dtype=I)):
        for k in range(2):
            if o[k] == -2: return 1                                  # a shell
            if o[k] >= 0:
                if ex[o[k]] == 1: return 1
        return 0

    @wp.kernel(module="unique")
    def faces(own: A(dtype=wp.vec2i), ex: A(dtype=I), pd: A(dtype=I), pm: A(dtype=wp.uint64)):
        p = wp.tid()
        if pd[p] == 0 and held(own[p], ex) == 0: pd[p] = 1; pm[p] = wp.uint64(0)

    @wp.kernel(module="unique")
    def edges(tp: A(dtype=I), pd: A(dtype=I), nbr: A(dtype=wp.vec3i)):
        t = wp.tid(); b = nbr[t]
        if pd[tp[t]] == 1: nbr[t] = wp.vec3i(-1, -1, -1); return
        for k in range(3):
            if b[k] >= 0:
                if pd[tp[b[k]]] == 1: b[k] = -1
        nbr[t] = b

    @wp.kernel(module="unique")
    def slots(sn: A(dtype=I), lv: A(dtype=I), tp: A(dtype=I), pd: A(dtype=I), sm: A(dtype=wp.uint64), first: A(dtype=I), ncand: A(dtype=I), cand: A(dtype=I),
              face: A(dtype=I), pen: A(dtype=real), Kl: A(dtype=real), fr: A(dtype=vec3), fn: A(dtype=vec3)):
        s = wp.tid(); w = wp.int32(0); f = face[s]
        if lv[sn[s]] == 0: sm[s] = wp.uint64(0)
        else:
            for c in range(first[s], first[s] + ncand[s]):
                if pd[tp[cand[c]]] == 0: cand[first[s] + w] = cand[c]; w = w + 1
        ncand[s] = w
        if f < 0: return
        if lv[sn[s]] == 1 and pd[tp[f]] == 0: return
        face[s] = -1; pen[s] = R(0.0); Kl[s] = R(0.0); fr[s] = vec3(); fn[s] = vec3()

    # A node without elements flies on alone. It must not make the contact search run more often: its place in the list of watched nodes goes to another one.
    @wp.kernel(module="unique")
    def other(un: A(dtype=I), lv: A(dtype=I), j0: A(dtype=I)):
        j = wp.tid()
        if lv[un[j]] == 1: wp.atomic_max(j0, 0, j)

    @wp.kernel(module="unique")
    def swap(un: A(dtype=I), ul: A(dtype=vec3), lv: A(dtype=I), j0: A(dtype=I), nu: A(dtype=I)):
        j = wp.tid(); nu[j] = un[j]
        if j0[0] >= 0 and lv[un[j]] == 0: nu[j] = un[j0[0]]; ul[j] = ul[j0[0]]

    @wp.func
    def torn(m: wp.vec4i, o: wp.vec2i, ex: A(dtype=I), lv: A(dtype=I), dd: A(dtype=I)):
        near = wp.int32(1)
        for a in range(4):
            if m[a] >= 0:
                if lv[m[a]] == 0: return 1
                if dd[m[a]] == 0: near = 0
        if near == 0: return 0
        return 1 - held(o, ex)

    @wp.kernel(module="unique")
    def ties(node: A(dtype=I), seg: A(dtype=wp.vec4i), own: A(dtype=wp.vec2i), ex: A(dtype=I), lv: A(dtype=I), dd: A(dtype=I), m0: A(dtype=real), j0: A(dtype=real),
             kind: A(dtype=I), fs: A(dtype=vec3), m: A(dtype=real), mi: A(dtype=real), J: A(dtype=real), Ji: A(dtype=real), n: A(dtype=I), dm: A(dtype=wp.float64)):
        k = wp.tid()
        if kind[k] < 0 or own[k][0] == -3 or torn(seg[k], own[k], ex, lv, dd) == 0: return
        kind[k] = -1; fs[k] = vec3(); s = node[k]; wp.atomic_add(n, 0, 1); wp.atomic_add(dm, 0, wp.float64(m0[k])); m[s] = m0[k]
        if m0[k] > R(0.0): mi[s] = R(1.0) / m0[k]
        if j0[k] > R(0.0): J[s] = j0[k]; Ji[s] = R(1.0) / j0[k]

    @wp.kernel(module="unique")
    def springs(seg: A(dtype=wp.vec4i), own: A(dtype=wp.vec2i), ex: A(dtype=I), lv: A(dtype=I), dd: A(dtype=I), K: A(dtype=real), C: A(dtype=real), n: A(dtype=I)):
        k = wp.tid()
        if K[k] == R(0.0) or own[k][0] == -3 or torn(seg[k], own[k], ex, lv, dd) == 0: return
        K[k] = R(0.0); C[k] = R(0.0); wp.atomic_add(n, 0, 1)
    _k[real, el] = core.NS(mark10=mark10, mark4=mark4, volume=volume, volume4=volume4, inverse=inverse, loose=loose, faces=faces, edges=edges, slots=slots, other=other, swap=swap, ties=ties, springs=springs)
    return _k[real, el]


def owners(d, want):
    """For every row of `want` (three node numbers, their order does not matter; the three mid nodes for a face of a TETRA10) the up to two
    elements with that face, as an index into d.t10 followed by d.t4. -1: no more; -2: a shell holds the nodes."""
    out = np.full((len(want), 2), -1, np.int32)
    if not len(want): return out
    key = lambda a: _hash(np.sort(np.asarray(a, np.int64), 1).T); use = np.zeros(len(d.X), bool); use[want] = True; H, E = [], []
    for c, F, o in ((d.t10, F10, 0), (d.t4, F4, len(d.t10))):
        for f in F:
            if not len(c): continue
            t = c[:, f]; k = np.flatnonzero(use[t].all(1)); H.append(key(t[k])); E.append(k + o)
    w = key(want)
    if H:
        h, e = np.concatenate(H), np.concatenate(E); o = np.argsort(h, kind="stable"); h, e = h[o], e[o]; a, b = np.searchsorted(h, w, "left"), np.searchsorted(h, w, "right")
        for j in (0, 1): k = a + j < b; out[k, j] = e[(a + j)[k]]
    if len(d.sh4):
        q = np.concatenate([d.sh4[:, f] for f in ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3))]); out[np.isin(w, key(q))] = -2
    return out


class Erosion(core.Part):
    """`on` is False, and nothing is done, when the deck has neither failure nor /DT/BRICK/DEL."""
    name = "erosion"

    def __init__(s, deck, st, solids, contact=None, tied=None):
        s.d, s.sol, s.con, s.tie = deck, solids, contact if contact is not None and contact.on else None, tied if tied is not None and tied.work else None
        s.on = not solids.empty and bool(solids.fail.any() or solids.del2 > 0); s.ne = len(deck.t10) + len(deck.t4); s.looks = 0; s.told = -1; s.had = 0
        if not s.on: return
        idel = {q.idel for q in deck.type24} if s.con else set()
        if idel - {0, 1} or len(idel) > 1: raise ValueError(f"TYPE24 with Idel {sorted(idel)}: only all 0 or all 1 when elements can go")
        if idel == {0}: s.con = None
        for t in deck.type2 if s.tie else ():
            if t.idel not in (0, 1): raise ValueError(f"TYPE2 {t.id}: Idel2 {t.idel} not supported when elements can go")

    def start(s, st):
        if not s.on: return
        d, A, z, I = s.d, st.arr, st.zeros, wp.int32; i = lambda a: A(np.asarray(a).astype(np.int32), I); s.k = make(st.real, s.sol.el); always = np.zeros(st.nn, np.int32)
        always[d.sh4.ravel()] = 1
        for q in d.springs: always[q.n] = 1
        s.always = i(always); s.lv, s.dd = z(st.nn, I), z(st.nn, I); s.ex = i(np.ones(s.ne)); s.tg = A(np.full(s.ne, -1.0), wp.float64); s.ntie = z(1, I); s.mtie = z(1, wp.float64); s.tie_mass = 0.0
        s.free = A(np.asarray(st.is_mid).astype(np.uint8), wp.uint8); s.ids = [i(g.ids + (0 if g.ten else len(d.t10))) for g in s.sol.groups]
        s.part = np.r_[d.t10_part, d.t4_part].astype(np.int64); s.eid = np.r_[d.t10_id, d.t4_id]; s.em = np.r_[s.sol.M10, s.sol.M4]
        if s.con:
            q = s.con.np_; f, n = q.pt.T; solid = q.side[f] == 0; own = np.full((len(f), 2), -2, np.int32)
            own[solid] = owners(d, q.tri[f + np.where(n == 4, 3, 0)][solid])                       # fourth triangle of a TETRA10 face: its three mid nodes
            if (own[:, 0] == -1).any(): raise RuntimeError("erosion: a contact face without an element")
            tp = np.empty(len(q.tri), np.int64); r = np.repeat(np.arange(len(f)), n); tp[np.repeat(f, n) + np.arange(len(r)) - np.repeat(np.cumsum(n) - n, n)] = r
            s.own, s.tp, s.pd, s.j0, s.un = A(own, wp.vec2i), i(tp), z(len(f), I), z(1, I), z(s.con.nu, I)
        s.kin = s.spr = None
        if s.tie:
            t = s.tie; idel = np.array([q.idel for q in d.type2])
            def make_(seg, tie):
                own = np.full((len(seg), 2), -1, np.int32); four = seg[:, 3] >= 0; mid = np.zeros(st.nn, bool); mid[d.t10[:, 4:]] = True; flat = ~four & ~mid[np.maximum(seg[:, :3], 0)].any(1) & (tie >= 0)
                own[flat] = owners(d, seg[flat][:, :3]); own[four] = -2; own[tie < 0] = -3; own[(tie >= 0) & (idel[np.maximum(tie, 0)] == 0)] = -3; return A(seg.astype(np.int32), wp.vec4i), A(own, wp.vec2i)
            r = st.T.np
            if len(t.node): s.kin = make_(t.seg, t.tie) + (A(t.own_m.astype(r), st.real), A(t.own_j.astype(r), st.real))
            if t.np_: s.spr = make_(t.pen.seg, t.pen.tie)

    def gather(s, st, t, dt):
        if not s.on or st.blind: return                             # core.Sim(ahead=N): only at every N-th step, so the host need not wait at the others
        n = int(s.sol.fc.numpy()[1::2].sum())
        if n == s.had: return
        s.had = n; s.look(st, t)

    def look(s, st, t):
        L = lambda k, n, a: wp.launch(k, n, a, device=st.device); k, sol = s.k, s.sol; s.looks += 1
        wp.copy(s.lv, s.always); s.dd.zero_()
        for g, i in zip(sol.groups, s.ids): L(k.mark10 if g.ten else k.mark4, g.n, [i, g.conn, g.of, g.fs, g.fail, wp.float64(t), s.ex, s.tg, s.lv, s.dd])
        two = [g for g in sol.groups if g.law == 2 and (g.ten or g.cond)]
        if two:
            sol.dn.zero_()
            for g in two: L(k.volume if g.ten else k.volume4, g.n, [g.conn, g.V, g.of, sol.dn])
            L(k.inverse, len(sol.avg[0]), [sol.avg[0], sol.dn, sol.avg[1]])
        L(k.loose, st.nn, [s.lv, s.free])
        if s.con:
            c = s.con; L(k.faces, c.npr, [s.own, s.ex, s.pd, c.pm]); L(k.edges, c.nt, [s.tp, s.pd, c.nbr])
            L(k.slots, c.ns, [c.sn, s.lv, s.tp, s.pd, c.sm, c.first, c.ncand, c.cand, c.face, c.pen, c.Kl, c.fr, c.fn])
            s.j0.fill_(-1); L(k.other, c.nu, [c.un, s.lv, s.j0]); L(k.swap, c.nu, [c.un, c.ul, s.lv, s.j0, s.un]); wp.copy(c.un, s.un)
        if s.kin: seg, own, m, j = s.kin; q = s.tie; L(k.ties, len(q.node), [q.a_node, seg, own, s.ex, s.lv, s.dd, m, j, q.a_kind, q.fs, st.m, st.mi, st.j, st.ji, s.ntie, s.mtie])
        if s.spr: seg, own = s.spr; q = s.tie.p; L(k.springs, s.tie.np_, [seg, own, s.ex, s.lv, s.dd, q.K, q.C, s.ntie])

    # ---- results
    def removed(s):
        """Elements that are gone, in the order they went: deck element id, part id, time in s, mass in t."""
        if not s.on: return np.zeros(0, int), np.zeros(0, int), np.zeros(0), np.zeros(0)
        t = s.tg.numpy(); k = np.flatnonzero(t >= 0); k = k[np.argsort(t[k], kind="stable")]; return s.eid[k], s.part[k], t[k].copy(), s.em[k]

    def by_part(s):
        """part id -> (elements gone, their mass in t)."""
        _, p, _, m = s.removed(); return {int(q): (int((p == q).sum()), float(m[p == q].sum())) for q in np.unique(p)}

    def record(s, st, t):
        """gone<part>, gone_mass<part>: elements removed so far and their mass (t); ties_torn: tied nodes that were let go; faces_gone: contact faces."""
        if not s.on: return {}
        r = {}; q = s.by_part()
        for p in s.sol.pids: a = q.get(int(p), (0, 0.0)); r[f"gone{p}"], r[f"gone_mass{p}"] = float(a[0]), a[1]
        r["ties_torn"] = float(s.ntie.numpy()[0]); r["faces_gone"] = float(s.pd.numpy().sum()) if s.con else 0.0; s.tie_mass = float(s.mtie.numpy()[0]); return r
