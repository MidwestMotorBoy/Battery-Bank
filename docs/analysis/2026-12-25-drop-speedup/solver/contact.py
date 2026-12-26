"""All /INTER/TYPE24 contacts of a deck in one Part: node to surface penalty contact with Coulomb friction. See CONTRACT.md.

Copied from OpenCourant (starter i24sti3, i24surfi, i24inisu_nei, i7remnode; engine i24trivox, i24dst3, i24for3):
  * Both surfaces are main and secondary. Per interface a node touches at most one face at a time. A TETRA10 face is four flat triangles
    (corner, two mid nodes), mid nodes are ordinary nodes. A shell quad is four triangles round its centre, once per side.
  * A contact starts only when the node's path crosses the face from outside to inside within the step (2.5 % beyond the edge of a triangle
    still counts, but only inside the face's box, i24optcd), so the back of a thin wall never catches it. With no gap a node already just
    behind a face (depth < 0.001 sqrt(2 area)) is also taken. In that first step every
    face crossed pushes the node; after it the deepest face is kept, with the largest stiffness and friction of them all.
    Nodes that lie inside at the start (Inacti 0) are not taken by that last rule until they have come out. Which nodes those are depends
    on the order of the faces, and is copied from the starter (inside.py compares the numbers with its listing).
    Of the four triangles of a shell quad only the one crossed first counts (INTERSECV).
  * In contact the node slides from face to face through the face neighbours (bisector test; 2.5 % overlap and a turned normal at a convex edge).
    In the step of a slide the stiffness is still that of the old face, and the two shared corners keep their old normals.
    Between the triangles of one shell quad the weights alone decide (I24NEXTTRIA).
  * A node that rises off the edge of its face hangs on: as long as it lies past the edge and less than 0.05 mean edge lengths outside
    (MARGE025), the contact stays with depth 1e-15. Only the damping acts then, but the history goes on and no new contact starts.
    The history (friction force, last depth, last stiffness) belongs to the node and interface, so it survives sliding and every new search.
  * Face stiffness: solids A^2 K / (1.5 V) with four times the area of the small triangle (one side of a TETRA4: its own area), bulk modulus
    and volume of its tetrahedron; shells E t.
    With Istf 0 the node's own stiffness is not used. Normal force = 0.5 Stfac K depth. If the depth grows faster than the normal velocity
    explains (a change of face), K is lowered to keep the force continuous. That velocity is taken along the face's own normal even when
    the force uses the turned one: with the turned normal K drifts down at every edge and rounded parts become too soft in contact.
  * Corners and faces are kept in OpenCourant's order: its rules at a corner and between equally deep faces depend on it.
  * Damping 0.05 sqrt(2 (0.5 K) m_red); friction: spring K, limited to mu |Fn| including the damping. Friction and impulse use the mean of the old and the new step.
  * Shell gap: half thickness of the main face plus half thickness of a shell node (0 at a free shell edge, Igap0 1); solids have none. The corners of a
    shell move out along normals made of the lines to the neighbour quads (NXX in i24dst3), the centre by the mean of the four.
    At a corner the thickest shell of the WHOLE deck counts, also one of another surface: a 0.02 mm strip on the edge of a 1.6 mm board stands off 0.8 mm there
    (tests/fuzz_shell.py, ribbon and lip) unless Gap_max_s (nodes) and Gap_max_m (faces) of the interface limit it. Only the starter's look for nodes that begin inside takes the face's own thickness.
  * Nodal stiffness for the time step: K + C/dt, only while touching.
  * A node tied by TYPE2 ignores the faces that carry a node of its tied segment, and the other way round (Irem_i2 default);
    not so tied mid nodes that only follow their corners.
Simplified: no thermal, wear, edge to edge (Iedge), Istf > 0, gap limits, Inacti > 0 or
Ifiltr > 0. Faces of removed elements (Idel) are taken out by erosion.py, without which they stay. The deck reader does not know Irem_i2 and sensors; their defaults are assumed. Other options raise an error.

Search: one bounding volume tree over all faces, refitted. It runs again only when a node may have moved more than half the margin against the
common motion. The candidate list is counted first and then filled, so it cannot overflow. Positions x0+u in single precision are used only there.

Short list (core.FAST["guard"]): of the slots with a face within the margin only a few can touch soon. At every look (each 10 steps) `guard` works out for each
slot how much relative motion it takes at least until `crossed` can say yes, and lists those that touch or need less than `allow` in `run`.
A step handles only them. It misses nothing: `drift` adds up on the card the largest speed of all surface nodes against the common motion, twice that sum is
more than any node has moved against any face, and in a step where it exceeds `allow` all slots are handled. Nothing is read back for this.
`faces`: the normals of a step are worked out only for the faces that a slot of the short list can meet and four rings of neighbours; a node that has slid
towards the edge of that patch (or a step that handles all slots) switches all faces on until the next look."""
import warnings
from types import SimpleNamespace as NS
import numpy as np, warp as wp
import core, links
from deck import outer_faces

EPS = 0.025            # overlap of neighbouring faces, share of the face height
_k = {}


def make(real):
    if real in _k: return _k[real]
    T = core.types(real); R = real; vec3 = T.vec3; mat33 = T.mat33
    f8 = wp.float64; v8 = wp.vec3d
    F32 = real is wp.float32
    TOLB = 2e-6 if F32 else 1e-8           # as i24dst3
    BOX = 7.5e-6 if F32 else 1e-8          # PREC in i24optcd
    RND = 1.2e-7 if F32 else 2.3e-16
    GUARD = 1e-4 if F32 else 1e-5          # mm for rounding and the tolerances of crossed
    TOLX = 1e-8 if F32 else 0.0            # a node this far inside before the step still counts as outside; OpenCourant has no such margin

    @wp.struct
    class Geo:
        x0: wp.array(dtype=vec3)
        u: wp.array(dtype=vec3)
        v: wp.array(dtype=vec3)
        m: wp.array(dtype=real)
        ml: wp.array(dtype=real)            # mass for the damping of nodes that have none here, see start
        tri: wp.array(dtype=wp.vec3i)       # node, or -1-q for the centre of quad q
        nbr: wp.array(dtype=wp.vec3i)       # triangle across edge 01, 12, 20
        rank: wp.array(dtype=wp.int32)      # place in OpenCourant's list of faces
        side: wp.array(dtype=wp.int32)      # 0 solid, 1 / 2 front / back of a shell
        vg: wp.array(dtype=vec3)            # half thickness at the corners
        K: wp.array(dtype=real)
        quad: wp.array(dtype=wp.vec4i)
        # worked out once per step by Contact.prepare, for all nodes together: less work and far less code in narrow
        qx: wp.array(dtype=vec3)            # centre of each shell quad: start position, displacement, velocity, mass
        qu: wp.array(dtype=vec3)
        qv: wp.array(dtype=vec3)
        qm: wp.array(dtype=real)
        A: wp.array(dtype=vec3)             # twice the area normal of each triangle, without gap
        M: wp.array(dtype=mat33)            # rows: normal at each corner, see normals
        ring: wp.array2d(dtype=wp.int32)    # one row per shell quad and side: its 4 corners, then OpenCourant's nodes 6 to 13 round it
        at4: wp.array(dtype=wp.int32)       # 4 x row in ring + number of the triangle in the quad, -1 for other faces
        rh: wp.array2d(dtype=real)          # per row of ring: half thickness at the 4 corners
        rn: wp.array2d(dtype=vec3)          # per row of ring: normals at the 4 corners, their mean, mean of the unit normals, mean of unit normal x half thickness

    @wp.func
    def at(G: Geo, a: wp.int32, i: wp.int32):
        """Corner a seen from node i, from differences only."""
        if a >= 0: return (G.x0[a] - G.x0[i]) + (G.u[a] - G.u[i])
        return (G.qx[-1 - a] - G.x0[i]) + (G.qu[-1 - a] - G.u[i])

    @wp.func
    def vel(G: Geo, a: wp.int32):
        if a >= 0: return G.v[a]
        return G.qv[-1 - a]

    @wp.func
    def mass1(G: Geo, i: wp.int32):
        if G.m[i] > R(0.0): return G.m[i]
        return G.ml[i]

    @wp.func
    def mass(G: Geo, a: wp.int32):
        if a >= 0: return mass1(G, a)
        return G.qm[-1 - a]

    @wp.kernel(module="unique")
    def centres(G: Geo, qx: wp.array(dtype=vec3), qu: wp.array(dtype=vec3), qv: wp.array(dtype=vec3), qm: wp.array(dtype=real)):
        j = wp.tid(); q = G.quad[j]; h = R(0.25)
        qx[j] = (G.x0[q[0]] + G.x0[q[1]] + G.x0[q[2]] + G.x0[q[3]]) * h; qu[j] = (G.u[q[0]] + G.u[q[1]] + G.u[q[2]] + G.u[q[3]]) * h
        qv[j] = (G.v[q[0]] + G.v[q[1]] + G.v[q[2]] + G.v[q[3]]) * h; qm[j] = (mass1(G, q[0]) + mass1(G, q[1]) + mass1(G, q[2]) + mass1(G, q[3])) * h

    @wp.kernel(module="unique")
    def areas(G: Geo, A: wp.array(dtype=vec3), lev: wp.array(dtype=wp.int32), every: wp.array(dtype=wp.int32)):
        t = wp.tid(); n = G.tri[t]
        if every[0] == 0 and lev[t] < 1: return
        if n[0] >= 0: A[t] = wp.cross(at(G, n[1], n[0]), at(G, n[2], n[0])); return
        c = -1 - n[0]; a = (G.x0[n[1]] - G.qx[c]) + (G.u[n[1]] - G.qu[c]); b = (G.x0[n[2]] - G.qx[c]) + (G.u[n[2]] - G.qu[c]); A[t] = wp.cross(a, b)

    @wp.kernel(module="unique")
    def rings(G: Geo, rn: wp.array2d(dtype=vec3)):
        """Normal at each corner of a shell quad (NXX in i24dst3): cross product of the two lines through the corner, each from the node of the next quad to the node of this one."""
        j = wp.tid(); s = vec3(); e = vec3(); h = vec3()
        for k in range(4):
            n = wp.cross(at(G, G.ring[j, (k + 1) % 4], G.ring[j, 4 + (2 * k + 7) % 8]), at(G, G.ring[j, (k + 3) % 4], G.ring[j, 4 + 2 * k])); rn[j, k] = n; s += n; n = wp.normalize(n); e += n; h += n * G.rh[j, k]
        rn[j, 4] = s * R(0.25); rn[j, 5] = e * R(0.25); rn[j, 6] = h * R(0.25)

    @wp.kernel(module="unique")
    def normals(G: Geo, M: wp.array(dtype=mat33), lev: wp.array(dtype=wp.int32), every: wp.array(dtype=wp.int32)):
        """Rows: at a corner of a triangle its area normal plus those of its two neighbours there; for a shell quad see rings (always, a node can cross two of its triangles in one step)."""
        t = wp.tid(); q = G.at4[t]
        if q >= 0: M[t] = wp.matrix_from_rows(G.rn[q // 4, 4], G.rn[q // 4, q % 4], G.rn[q // 4, (q + 1) % 4]); return
        if every[0] == 0 and lev[t] < 3: return
        o = G.A[t]; b = G.nbr[t]
        r0 = o; r1 = o; r2 = o
        if b[0] >= 0: r0 = G.A[b[0]]
        if b[1] >= 0: r1 = G.A[b[1]]
        if b[2] >= 0: r2 = G.A[b[2]]
        M[t] = wp.matrix_from_rows(o + r0 + r2, o + r0 + r1, o + r1 + r2)

    @wp.func
    def corners(G: Geo, t: wp.int32, i: wp.int32, gs: real):
        """Corners of t seen from node i, moved out by the gap along the corner normals. Rows of a matrix."""
        n = G.tri[t]; P = wp.matrix_from_rows(at(G, n[0], i), at(G, n[1], i), at(G, n[2], i)); g = G.vg[t]
        if gs + g[0] + g[1] + g[2] > R(0.0):
            M = G.M[t]; q = G.at4[t]
            for k in range(3):
                if q >= 0 and k == 0: P[k] = P[k] + G.rn[q // 4, 5] * gs + G.rn[q // 4, 6]
                else: P[k] = P[k] + wp.normalize(M[k]) * (gs + g[k])
        return P

    @wp.func
    def first4(G: Geo, t: wp.int32):
        """First of the four triangles of the shell quad that t belongs to; those of the back run the other way round."""
        q = G.at4[t] % 4
        if G.side[t] == 2: q = (4 - q) % 4
        return t - q

    @wp.func
    def bary(P: mat33, N: vec3):
        """Weights of the origin projected on the triangle with (double) area normal N."""
        s = wp.max(wp.dot(N, N), R(1e-30)); a = wp.dot(N, wp.cross(P[1], P[2])) / s; b = wp.dot(N, wp.cross(P[2], P[0])) / s
        return vec3(a, b, R(1.0) - a - b)

    @wp.func
    def clamp(w: vec3):
        o = R(1.0); z = R(0.0)
        if w[0] < z:
            if w[1] < z: return vec3(z, z, o)
            if w[2] < z: return vec3(z, o, z)
            return vec3(z, w[1] / (w[1] + w[2]), w[2] / (w[1] + w[2]))
        if w[1] < z:
            if w[2] < z: return vec3(o, z, z)
            return vec3(w[0] / (w[0] + w[2]), z, w[2] / (w[0] + w[2]))
        if w[2] < z: return vec3(w[0] / (w[0] + w[1]), w[1] / (w[0] + w[1]), z)
        return w

    @wp.func
    def limit(N: vec3, n: vec3):
        """Turns N to within 45 degrees of n."""
        c = wp.dot(N, n); s = wp.dot(N, N)
        if R(2.0) * c * c < s: N = N + n * (wp.sqrt(wp.max(s - c * c, R(0.0))) - c)
        if wp.dot(N, n) <= R(1e-20): return n
        return N

    @wp.func
    def shrink(P: mat33, M: mat33, near: real):
        """Depth below the triangle P, weights (unclamped) on the triangle shrunk to the node's depth along the corner normals M, and normal. Depth 1e-15: just outside, see i24dst3."""
        N = wp.cross(P[1] - P[0], P[2] - P[0]); n = wp.normalize(N); b = -wp.dot(P[0], n); pen = wp.max(-b, R(0.0))
        if b >= R(0.0) and b < near: pen = R(1e-15); return pen, bary(P, N), n                 # 1e-15 mm vanishes in OpenCourant's rounding
        Q = mat33()
        for k in range(3):
            a = limit(M[k], n); Q[k] = P[k] - a * (pen / wp.dot(a, n))
        S = wp.cross(Q[1] - Q[0], Q[2] - Q[0])
        if wp.dot(S, n) <= R(0.0):
            for k in range(3): Q[k] = P[k] - n * pen
            S = N
        return pen, bary(Q, S), n

    @wp.func
    def place(G: Geo, t: wp.int32, i: wp.int32, gs: real, near: real):
        P = corners(G, t, i, gs); pen, w, n = shrink(P, G.M[t], near); return pen, w, n

    @wp.func
    def follow(G: Geo, f: wp.int32, i: wp.int32, gs: real, near: real, depth: real):
        """Node already in contact with face f: same face, the next one, or -1 when it has left. Two normals: of the force (turned at a convex edge) and of the face.
        Depth 1e-15: it hangs on just outside the edge of a face; it only feels the damping, but its history goes on.
        depth: 0, or the depth to use instead (first step)."""
        t = wp.int32(f); P = corners(G, t, i, gs); N = wp.cross(P[1] - P[0], P[2] - P[0]); n = wp.normalize(N); shell = G.at4[f] >= 0
        S = wp.length(N); pen = wp.max(wp.dot(P[0], n), R(0.0)); w = bary(P, N); g = G.vg[f]; z = R(0.0); e_ = R(EPS)
        if depth > z: pen = depth
        large = pen * pen > e_ * e_ * S; gap = gs + wp.max(g[0], wp.max(g[1], g[2])); p0 = pen; n0 = n; w0 = clamp(w); hop = wp.int32(0)
        while shell and hop < 2 and (w[1] < R(-1e-4) or w[2] < R(-1e-4)):       # inside a shell quad: on to the next of its four triangles, twice at most (i24nexttria)
            if w[1] < R(-1e-4): t = G.nbr[t][2]
            else: t = G.nbr[t][0]
            P = corners(G, t, i, gs); N = wp.cross(P[1] - P[0], P[2] - P[0]); n = wp.normalize(N); pen = wp.max(wp.dot(P[0], n), z); w = bary(P, N); hop += 1
        go = wp.int32(-1); wm = R(1e30); turn = wp.int32(0); nb = G.nbr[t]                                 # turn (IZLIM): 1 held at a convex edge, -1 to move on
        inner = hop == 2 and (w[1] < R(-1e-4) or w[2] < R(-1e-4))
        if inner:
            if w[1] < R(-1e-4): t = nb[2]
            else: t = nb[0]
        for h in range(3):
            e = (h + 1) % 3; o = w[h]; leave = wp.bool(False); hard = wp.bool(False)                      # corners in OpenCourant's order, edge e lies opposite
            if inner or (shell and e != 1): continue
            if o < -e_ or (hop == 0 and pen == z and o < z): leave = wp.bool(True); hard = leave
            elif o < e_:
                vol = z
                if nb[e] >= 0:
                    d = G.tri[nb[e]]; j = wp.int32(0)
                    for k in range(3):
                        if G.nbr[nb[e]][k] == t: j = (k + 2) % 3
                    D = at(G, d[j], i)
                    if gap > z: D = D + wp.normalize(G.A[nb[e]]) * (gs + G.vg[nb[e]][j])
                    vol = wp.dot(n, D - P[e])
                elif gap > z: vol = R(-1.0)                                   # free edge of a shell: OpenCourant's stand-in for the missing neighbour lies lower, so it counts as convex
                if gap < e_ and (w[1] < e_ or w[2] < e_): vol = -wp.abs(vol)
                if large: leave = wp.bool(True)
                elif vol < z: turn = 1
                elif o < R(-1e-4): leave = wp.bool(True)
            if leave:
                if go < 0 or o < wm or (turn == 1 and not hard): go = e
                turn = -1
            wm = wp.min(wm, o)
        nf = n
        if hop == 0:
            if turn == 1:                                                     # the last corner decides: it can keep the node although another one lets it go on (then nf stays that of the old face)
                M = G.M[f]; n = wp.normalize(limit(M[0] * w0[0] + M[1] * w0[1] + M[2] * w0[2], n))
            if go < 0 or turn == 1:
                if pen == z: return -1, z, w, n, n
                if go < 0: return f, pen, w0, n, nf
        elif go < 0 and turn == 1:
            w0 = clamp(w)
            if pen == z: return -1, z, w, n, n
        if go < 0: p1, w1, n1 = place(G, t, i, gs, near); back = w1[0]
        else:
            # across an outer edge: OpenCourant builds the next triangle from what it knows of the old face, for this one step
            b = P[go]; c = P[(go + 1) % 3]; nx = nb[go]; Nn = N; Q = P; j = wp.int32(0)
            if nx >= 0:
                tn = G.tri[nx]; An = G.A[nx]
                for k in range(3):
                    if G.nbr[nx][k] == t: j = (k + 2) % 3
                D = at(G, tn[j], i); gn = gs + G.vg[nx][j]
                if gap > z or gn > z:
                    un = wp.normalize(An)
                    if tn[j] < 0:                                                # centre of the next quad: mean of its corners, two of them moved as corners of the old one
                        D = D + (b - at(G, tn[(j + 2) % 3], i) + c - at(G, tn[(j + 1) % 3], i) + un * (R(2.0) * gs + R(4.0) * G.vg[nx][j] - G.vg[nx][(j + 1) % 3] - G.vg[nx][(j + 2) % 3])) * R(0.25)
                    else: D = D + un * gn
                Q = wp.matrix_from_rows(D, c, b); Nn = wp.cross(c - D, b - D)
            if -wp.dot(wp.cross(N + Nn, c - b), b) < z:
                if nx < 0: return -1, z, w, n, n
                Mt = G.M[t]; p1, w1, n1 = shrink(Q, wp.matrix_from_rows(G.A[nx], Mt[(go + 1) % 3], Mt[go]), near); back = w1[0]; t = nx
                wr = vec3(); wr[j] = w1[0]; wr[(j + 1) % 3] = w1[1]; wr[(j + 2) % 3] = w1[2]; w1 = wr
            else: p1, w1, n1 = place(G, t, i, gs, near); back = w1[0]
        if p1 == z: return -1, z, w, n, n
        if turn != 1 or hop > 0: nf = n1
        if w1[0] >= z and w1[1] >= z and w1[2] >= z:
            if p1 == R(1e-15): return -1, z, w, n, n
            return t, p1, w1, n1, nf
        if p0 - p1 > R(TOLB) and back < z:
            if hop == 0: return f, p0, w0, n0, n0
            return t, p0, w0, n0, n0
        return t, p1, clamp(w1), n1, nf


    @wp.func
    def within(w: vec3, q: real):
        """Weights between -q and 1 + q (INTERSECV): past a sharp corner the upper bound is the narrower one."""
        return wp.min(w[0], wp.min(w[1], w[2])) >= -q and wp.max(w[0], wp.max(w[1], w[2])) <= R(1.0) + q

    @wp.func
    def crossed(G: Geo, t: wp.int32, i: wp.int32, gs: real, dt: real, fresh: wp.int32):
        """How long ago the node went through t, as a share of the last step (1 if it lies just behind it since longer), else -1."""
        no = R(-1.0); n = G.tri[t]; g = G.vg[t]; vi = G.v[i]
        P = wp.matrix_from_rows(at(G, n[0], i), at(G, n[1], i), at(G, n[2], i))
        A = vel(G, n[0]) - vi; B = vel(G, n[1]) - vi; D = vel(G, n[2]) - vi
        for k in range(3):                                   # i24optcd: the node must be in the face's box, grown by the way of this step or the gap
            r = wp.max(R(BOX), wp.max(gs + wp.max(g[0], wp.max(g[1], g[2])), R(1.01) * dt * wp.max(wp.abs(A[k]), wp.max(wp.abs(B[k]), wp.abs(D[k])))))
            if wp.min(P[0, k], wp.min(P[1, k], P[2, k])) > r or wp.max(P[0, k], wp.max(P[1, k], P[2, k])) < -r: return no
        if gs + g[0] + g[1] + g[2] > R(0.0): P = corners(G, t, i, gs)
        N = wp.cross(P[1] - P[0], P[2] - P[0]); V = wp.dot(N, P[0]); L = wp.length(N)
        if V < R(0.0) or L < R(1e-20): return no
        O = wp.matrix_from_rows(P[0] - A * dt, P[1] - B * dt, P[2] - D * dt)
        No = wp.cross(O[1] - O[0], O[2] - O[0]); Vo = wp.dot(No, O[0])
        size = wp.length(G.u[i]) + wp.length(P[0]) + wp.length(P[1])
        tol = R(0.0)                                         # none in OpenCourant either; single precision needs it
        if F32: tol = wp.max(R(TOLX), R(4.0 * RND) * size)
        q = R(1e-4)
        if Vo <= tol * wp.length(No):
            a = wp.clamp(V / wp.max(V - Vo, R(1e-30)), R(0.0), R(1.0))
            if n[0] >= 0: q = R(EPS)
            C = P + (O - P) * a
            w = bary(C, wp.cross(C[1] - C[0], C[2] - C[0]))
            if within(w, q): return a
            return no
        if fresh == 0 or gs + g[0] + g[1] + g[2] > R(1e-8): return no
        w = bary(O, No)
        if within(w, q) and (V / L) * (V / L) <= R(1e-6) * L: return R(1.0)
        return no

    @wp.func
    def spread(G: Geo, a: wp.int32, f: vec3, out: wp.array(dtype=vec3)):
        if a >= 0: out[a] += f
        else:
            q = G.quad[-1 - a]
            for k in range(4): out[q[k]] += f * R(0.25)

    @wp.func
    def spread1(G: Geo, a: wp.int32, f: real, out: wp.array(dtype=real)):
        if a >= 0: out[a] += f
        else:
            q = G.quad[-1 - a]
            for k in range(4): out[q[k]] += f * R(0.25)

    @wp.struct
    class Push:
        n: vec3                             # normal force on the node, with damping
        q: vec3                             # friction force on the node
        K: real                             # stiffness used (for next step's comparison)
        e: vec3                             # work: normal spring, friction, damping

    @wp.func
    def push(G: Geo, i: wp.int32, t: wp.int32, Kf: real, w: vec3, n: vec3, nf: vec3, p: real, p0: real, K0: real, q0: vec3, mu: real, vi: real, dt: real, dt2: real,
             want_k: wp.int32, f: wp.array(dtype=vec3), kn: wp.array(dtype=real)):
        """Force between node i and face t (i24for3), added to f and kn. p0, K0, q0: depth, stiffness and friction of the last step, p0 = 0 when new.
        Kf: stiffness of the face, in the step of a slide still that of the old one (CAND_E). dt2: mean of the last two steps, for friction (DT12)."""
        z = R(0.0); a = G.tri[t]; o = Push()
        vr = G.v[i] - vel(G, a[0]) * w[0] - vel(G, a[1]) * w[1] - vel(G, a[2]) * w[2]; vn = wp.dot(vr, n)
        Kc = Kf
        if p0 > z:
            dp = wp.max(-wp.dot(vr, nf) * dt, z); Kc = K0                      # along the face's own normal, not the turned one (NM1 in i24for3)
            if p > p0 and p - p0 - dp > R(16.0 * RND if F32 else 0.0) * (wp.length(G.u[i]) + R(1.0)): Kc = K0 * p0 / p + Kf * dp / p
        Kh = R(0.5) * Kc; ms = mass1(G, i); mm = mass(G, a[0]) * w[0] + mass(G, a[1]) * w[1] + mass(G, a[2]) * w[2]
        C = vi * wp.sqrt(R(2.0) * Kh * ms * (mm / wp.max(ms + mm, R(1e-30))))
        N = Kh * p - C * vn; q = q0 - vr * (Kf * dt2); q = q - n * wp.dot(q, n)
        lim = mu * wp.abs(N); l = wp.length(q)
        if l > lim: q = q * (lim / l)
        F = n * N + q
        f[i] += F
        for j in range(3): spread(G, a[j], -F * w[j], f)
        if want_k == 1:
            kk = Kf
            if dt > z: kk = kk + C / dt
            kn[i] += kk
            for j in range(3): spread1(G, a[j], kk * w[j], kn)
        o.n = n * N; o.q = q; o.K = Kc; o.e = vec3(-(R(0.25) * K0 * p0 + R(0.5) * Kh * p) * vn, -wp.dot(q, vr), C * vn * vn) * dt
        return o

    @wp.func
    def touches(G: Geo, t: wp.int32, i: wp.int32, gs: real):
        """First step (TT = 0 in i24dst3): distance from face t when the node touches it, 1e-15 when it lies exactly on it but past an edge, 0 when not, -1 when it lies deeper."""
        z = R(0.0); g = G.vg[t]; P = corners(G, t, i, gs); gap = gs + wp.max(g[0], wp.max(g[1], g[2]))
        N = wp.cross(P[1] - P[0], P[2] - P[0]); w = bary(P, N); m = wp.min(w[0], wp.min(w[1], w[2])); r = G.tri[t]
        if G.at4[t] >= 0:                                                     # shell quad: height above its first triangle, anywhere in the quad, counted once
            o = first4(G, t)
            for h in range(t - o):
                P = corners(G, o + h, i, gs); a = bary(P, wp.cross(P[1] - P[0], P[2] - P[0]))
                if wp.min(a[0], wp.min(a[1], a[2])) >= R(-5e-9): return z
            P = corners(G, o, i, gs); N = wp.cross(P[1] - P[0], P[2] - P[0]); r = G.tri[o]
        d = wp.dot(N, P[0]) / wp.max(wp.length(N), R(1e-30))
        if d != z and wp.abs(d) < R(1e-8):
            if m >= R(-5e-9): return wp.abs(d)                                # S_IN_M4
            return z
        if d < z or gap > R(1e-8): return z
        for k in range(3):                                                    # i24optcd: in the face's own box
            if wp.min(P[0, k], wp.min(P[1, k], P[2, k])) > R(1e-8) or wp.max(P[0, k], wp.max(P[1, k], P[2, k])) < R(-1e-8): return z
        if d > z:
            if within(w, R(1e-4)): return R(-1.0)                               # INTERSECV0
            return z
        if not within(w, R(EPS)): return z                                           # INTERSECV, then IKEEP: only a node past an edge counts
        e = at(G, r[1], r[0]); q = at(G, r[0], r[2]); N = wp.cross(q, e); L = wp.dot(N, N)                                     # same operations as there: the last bit decides
        x = wp.dot(N, wp.cross(P[1], P[2])) / L; y = wp.dot(N, wp.cross(P[2], P[0])) / L
        if wp.min(x, wp.min(y, R(1.0) - x - y)) < z: return R(1e-15)
        return z

    @wp.func
    def larger(a: vec3, b: vec3):
        """Per direction the one of larger size, as i24for3 keeps the friction of several faces."""
        r = a
        for k in range(3):
            if wp.abs(b[k]) > wp.abs(a[k]): r[k] = b[k]
        return r

    @wp.kernel(module="unique")
    def touching(G: Geo, act: wp.array(dtype=wp.int32), sn: wp.array(dtype=wp.int32), sk: wp.array(dtype=wp.int32), sg: wp.array(dtype=real), first: wp.array(dtype=wp.int32),
                 ncand: wp.array(dtype=wp.int32), cand: wp.array(dtype=wp.int32), fmu: wp.array(dtype=real), fst: wp.array(dtype=real), fvi: wp.array(dtype=real), face: wp.array(dtype=wp.int32),
                 pen: wp.array(dtype=real), f: wp.array(dtype=vec3), kn: wp.array(dtype=real), fnear: wp.array(dtype=real), want_k: wp.int32):
        """Before the first step: force and nodal stiffness (it decides the mass added) of all faces that touch from the start. The face kept comes first; single precision cannot tell the others."""
        s = act[wp.tid()]; i = sn[s]; gs = sg[s]; k = sk[s]; z = R(0.0); old = face[s]
        if old < 0: return
        for c in range(first[s] - 1, first[s] + ncand[s]):
            b = old; p = pen[s]
            if c >= first[s]:
                if F32 or cand[c] == old: continue
                b = cand[c]; p = touches(G, b, i, gs)
                if p <= z: continue
                if G.at4[b] >= 0: b = first4(G, b)
                if b == old: continue
            P = corners(G, b, i, gs); N = wp.cross(P[1] - P[0], P[2] - P[0]); n = wp.normalize(N); w = clamp(bary(P, N))
            if p > R(1e-15): b, p, w, n, nf = follow(G, b, i, gs, fnear[k], p)
            if b < 0: continue
            push(G, i, b, G.K[b] * fst[k], w, n, n, p, z, z, vec3(), fmu[k], fvi[k], z, z, want_k, f, kn)

    @wp.kernel(module="unique")
    def narrow(G: Geo, act: wp.array(dtype=wp.int32), sn: wp.array(dtype=wp.int32), sk: wp.array(dtype=wp.int32), sg: wp.array(dtype=real),
               first: wp.array(dtype=wp.int32), ncand: wp.array(dtype=wp.int32), cand: wp.array(dtype=wp.int32),
               fmu: wp.array(dtype=real), fst: wp.array(dtype=real), fvi: wp.array(dtype=real),
               face: wp.array(dtype=wp.int32), pen: wp.array(dtype=real), Kl: wp.array(dtype=real), fr: wp.array(dtype=vec3), fn: wp.array(dtype=vec3),
               jn: wp.array(dtype=vec3), jt: wp.array(dtype=vec3), en: wp.array(dtype=vec3),
               f: wp.array(dtype=vec3), kn: wp.array(dtype=real), dt: real, dt2: real, fnear: wp.array(dtype=real), want_k: wp.int32,
               run: wp.array(dtype=wp.int32), nrun: wp.array(dtype=wp.int32), every: wp.array(dtype=wp.int32), lev: wp.array(dtype=wp.int32)):
        s = act[wp.tid()]
        if every[0] == 0:
            if wp.tid() >= nrun[0]: return                                    # cannot touch yet, see guard
            s = run[wp.tid()]
        i = sn[s]; gs = sg[s]; k = sk[s]; z = R(0.0); old = face[s]; near = fnear[k]
        if old < 0:                                                           # new contact: in this one step every face the node went through pushes
            fresh = wp.int32(1); t = wp.int32(-1); p = z; K = z; N = vec3(); q = vec3()
            if old == -2: fresh = 0
            for c in range(first[s], first[s] + ncand[s]):
                b = cand[c]
                ago = crossed(G, b, i, gs, dt, fresh)
                if ago < z: continue
                if G.at4[b] >= 0:                                             # of the four triangles of a shell quad only the one crossed first
                    later = wp.bool(False); o4 = first4(G, b)
                    for h in range(4):
                        if o4 + h == b: continue
                        a4 = crossed(G, o4 + h, i, gs, dt, fresh)
                        if a4 > ago or (a4 == ago and G.rank[o4 + h] < G.rank[b]): later = wp.bool(True)
                    if later: continue
                p1, w1, n1 = place(G, b, i, gs, near)
                if p1 == z or (p1 == R(1e-15) and wp.min(w1[0], wp.min(w1[1], w1[2])) >= z): continue
                o = push(G, i, b, G.K[b] * fst[k], clamp(w1), n1, n1, p1, z, z, vec3(), fmu[k], fvi[k], dt, dt2, want_k, f, kn)
                # the deepest is kept (of equally deep ones the last in OpenCourant's list), with the largest stiffness and friction of all
                if t < 0 or p1 > p * R(1.0 + 8.0 * RND) or (p1 >= p * R(1.0 - 8.0 * RND) and G.rank[b] > G.rank[t]): t = b; p = p1
                K = wp.max(K, o.K); q = larger(q, o.q); N = N + o.n
                en[s] = en[s] + o.e; jn[s] = jn[s] + o.n * dt2; jt[s] = jt[s] + o.q * dt2
            if t >= 0:
                face[s] = t; pen[s] = p; Kl[s] = K; fr[s] = q; fn[s] = N
                if lev[t] < 4: every[1] = 1
            return
        t, p, w, n, nf = follow(G, old, i, gs, near, z)
        if t < 0:
            a = G.tri[old]; w = clamp(w); vr = G.v[i] - vel(G, a[0]) * w[0] - vel(G, a[1]) * w[1] - vel(G, a[2]) * w[2]
            en[s] = en[s] - vec3(R(0.5) * wp.dot(fn[s], vr) * dt, z, z)
            face[s] = -1; pen[s] = z; Kl[s] = z; fr[s] = vec3(); fn[s] = vec3()
            return
        o = push(G, i, t, G.K[old] * fst[k], w, n, nf, p, pen[s], Kl[s], fr[s], fmu[k], fvi[k], dt, dt2, want_k, f, kn)
        en[s] = en[s] + o.e; jn[s] = jn[s] + o.n * dt2; jt[s] = jt[s] + o.q * dt2
        face[s] = t; pen[s] = p; Kl[s] = o.K; fr[s] = o.q; fn[s] = o.n
        if lev[t] < 4: every[1] = 1                                           # near the edge of the patch with normals: all of them from the next step on

    @wp.func
    def dist2(P: mat33):
        """Squared distance of the origin to a triangle (Ericson)."""
        a = P[0]; b = P[1]; c = P[2]; ab = b - a; ac = c - a; z = R(0.0)
        d1 = -wp.dot(ab, a); d2 = -wp.dot(ac, a)
        if d1 <= z and d2 <= z: return wp.dot(a, a)
        d3 = -wp.dot(ab, b); d4 = -wp.dot(ac, b)
        if d3 >= z and d4 <= d3: return wp.dot(b, b)
        vc = d1 * d4 - d3 * d2
        if vc <= z and d1 >= z and d3 <= z: q = a + ab * (d1 / wp.max(d1 - d3, R(1e-30))); return wp.dot(q, q)
        d5 = -wp.dot(ab, c); d6 = -wp.dot(ac, c)
        if d6 >= z and d5 <= d6: return wp.dot(c, c)
        vb = d5 * d2 - d1 * d6
        if vb <= z and d2 >= z and d6 <= z: q = a + ac * (d2 / wp.max(d2 - d6, R(1e-30))); return wp.dot(q, q)
        va = d3 * d6 - d5 * d4
        if va <= z and d4 - d3 >= z and d5 - d6 >= z:
            q = b + (c - b) * ((d4 - d3) / wp.max(d4 - d3 + d5 - d6, R(1e-30))); return wp.dot(q, q)
        s = R(1.0) / (va + vb + vc); q = a + ab * (vb * s) + ac * (vc * s); return wp.dot(q, q)

    @wp.kernel(module="unique")
    def guard(G: Geo, act: wp.array(dtype=wp.int32), sn: wp.array(dtype=wp.int32), sg: wp.array(dtype=real), first: wp.array(dtype=wp.int32),
              ncand: wp.array(dtype=wp.int32), cand: wp.array(dtype=wp.int32), face: wp.array(dtype=wp.int32), allow: real, g: wp.array(dtype=wp.int32)):
        """g = 1: the slot touches, or a node that moves no more than `allow` against its faces could start to touch. `allow` covers 2 S + 7 w dt, with S the way of the
        fastest surface node against the common motion since now and w dt that of the last step alone, so that a corner moves less than d = 2 w dt in that step.
        Two lower bounds of the motion needed, of which the larger counts; both follow from what `crossed` asks for:
        box  the node must lie in the face's box grown by the gap or 1.01 d. It is off that box by some length in one direction now, and loses at most 2 S of it.
        dist only without a gap. A path through the face ends less than 3.3 d behind it, and beside it by twice the 2.5 % overlap of the longest edge at most
             (3 times taken; this covers the 0.001 sqrt(2 area) of a node just behind a face too). That needs a normal that turns by less than 60 degrees in a step:
             true while d is below an eighth of the smallest height, so the bound is not used beyond that.
        Whoever lets `crossed` catch more than that must widen this as well; tests/test_fast.py compares with all slots handled."""
        j = wp.tid(); s = act[j]; g[j] = 0
        if face[s] >= 0: g[j] = 1; return
        i = sn[s]; z = R(0.0); slack = R(GUARD)
        for c in range(first[s], first[s] + ncand[s]):
            t = cand[c]; n = G.tri[t]; v = G.vg[t]; gap = sg[s] + wp.max(v[0], wp.max(v[1], v[2]))
            P = wp.matrix_from_rows(at(G, n[0], i), at(G, n[1], i), at(G, n[2], i)); room = R(-1.0)
            for k in range(3): room = wp.max(room, wp.max(wp.min(P[0, k], wp.min(P[1, k], P[2, k])), -wp.max(P[0, k], wp.max(P[1, k], P[2, k]))) - gap)
            if gap <= z:
                e = wp.sqrt(wp.max(wp.length_sq(P[1] - P[0]), wp.max(wp.length_sq(P[2] - P[1]), wp.length_sq(P[0] - P[2]))))
                h = wp.length(wp.cross(P[1] - P[0], P[2] - P[0])) / wp.max(e, R(1e-30))
                room = wp.max(room, wp.min(wp.sqrt(dist2(P)) - R(3.0 * EPS) * e, R(0.125) * h))
            if not (room > allow + slack): g[j] = 1; return                   # also when a position is not a number

    @wp.kernel(module="unique")
    def order(act: wp.array(dtype=wp.int32), g: wp.array(dtype=wp.int32), pos: wp.array(dtype=wp.int32), run: wp.array(dtype=wp.int32), nrun: wp.array(dtype=wp.int32), n: wp.int32):
        """The marked slots in their old order. nrun: how many there are."""
        j = wp.tid()
        if g[j] == 1: run[pos[j]] = act[j]
        if j == n - 1: nrun[0] = pos[j] + g[j]

    @wp.kernel(module="unique")
    def seed(act: wp.array(dtype=wp.int32), g: wp.array(dtype=wp.int32), first: wp.array(dtype=wp.int32), ncand: wp.array(dtype=wp.int32), cand: wp.array(dtype=wp.int32),
             face: wp.array(dtype=wp.int32), lev: wp.array(dtype=wp.int32)):
        """Faces a marked slot can meet get level 5, `ring` gives their neighbours one less, and so on. From a face of level 4 on, one step needs the corner normals of
        its neighbours (level 3), and those the area normals of up to two rings more (level 1): see follow, place, normals.
        In a shell quad a node can pass two triangles and then the edge: levels 3, 2 and 1, of which it needs the area normals only."""
        j = wp.tid(); s = act[j]
        if g[j] == 0: return
        if face[s] >= 0: wp.atomic_max(lev, face[s], 5)
        for c in range(first[s], first[s] + ncand[s]): wp.atomic_max(lev, cand[c], 5)

    @wp.kernel(module="unique")
    def ring(nbr: wp.array(dtype=wp.vec3i), lev: wp.array(dtype=wp.int32)):
        t = wp.tid(); l = lev[t] - 1; b = nbr[t]
        if l < 1: return
        for k in range(3):
            if b[k] >= 0 and lev[wp.max(b[k], 0)] < l: wp.atomic_max(lev, b[k], l)

    @wp.kernel(module="unique")
    def drift(un: wp.array(dtype=wp.int32), v: wp.array(dtype=vec3), c: wp.array(dtype=v8), nu: f8, way: wp.array(dtype=f8)):
        q = v[un[wp.tid()]]; wp.atomic_max(way, 1, wp.length(v8(f8(q[0]), f8(q[1]), f8(q[2])) - c[1] / nu))

    @wp.kernel(module="unique")
    def gauge(way: wp.array(dtype=f8), dt: f8, start: wp.int32, allow: f8, every: wp.array(dtype=wp.int32), full: wp.array(dtype=wp.int32)):
        """way: motion since the look, largest speed in this step. every: 1 = handle all slots and faces in this step, 1 = and in all until the next look."""
        d = way[1] * dt; way[1] = f8(0.9) * way[1]                            # not 0: only the few fastest nodes then have to write, and too large a speed is safe
        if start == 1: way[0] = f8(0.0); every[1] = 0
        else: way[0] = way[0] + d
        every[0] = 0
        if every[1] == 1 or not (f8(2.0) * way[0] + f8(7.0) * d <= allow): every[0] = 1; full[0] = full[0] + 1

    @wp.kernel(module="unique")
    def inside_starter(G: Geo, act: wp.array(dtype=wp.int32), sn: wp.array(dtype=wp.int32), sg: wp.array(dtype=real), first: wp.array(dtype=wp.int32),
                       ncand: wp.array(dtype=wp.int32), cand: wp.array(dtype=wp.int32), own: wp.array(dtype=real), deep: wp.array(dtype=real), far: wp.array(dtype=real), face: wp.array(dtype=wp.int32)):
        """Initial penetrations of the starter (i24pen3 with Inacti 0): the node is marked -2, not caught just behind a face until it has come out.
        The starter goes through the faces within `far` in its order, and the first one that the node lies on or in decides: in it by 1e-8 mm or more, marked; on it, not.
        A shell face counts with its own thickness here (GAP_M), in the run with the thickest shell at each corner, of any part (GAP_N)."""
        s = act[wp.tid()]; i = sn[s]; r = wp.int32(2147483647); hit = wp.bool(False)
        for c in range(first[s], first[s] + ncand[s]):
            t = cand[c]; gap = sg[s] + own[t]; n = G.tri[t]
            if G.rank[t] > r: continue
            P = wp.matrix_from_rows(at(G, n[0], i), at(G, n[1], i), at(G, n[2], i)); N = wp.cross(P[1] - P[0], P[2] - P[0])
            h = -wp.dot(N, P[0]) / wp.max(wp.length(N), R(1e-30)); w = bary(P, N); p = gap - h
            if wp.sqrt(dist2(P)) >= gap + far[s] or wp.min(w[0], wp.min(w[1], w[2])) < R(-1e-6) or p <= R(-1e-8): continue
            if G.side[t] != 0:
                if h < R(0.0): continue
            elif p >= deep[t]: continue
            hit = wp.bool(p >= R(1e-8)); r = G.rank[t]
        if hit: face[s] = -2

    @wp.kernel(module="unique")
    def inside_engine(G: Geo, act: wp.array(dtype=wp.int32), sn: wp.array(dtype=wp.int32), sg: wp.array(dtype=real), first: wp.array(dtype=wp.int32),
                      ncand: wp.array(dtype=wp.int32), cand: wp.array(dtype=wp.int32), face: wp.array(dtype=wp.int32), pen: wp.array(dtype=real), K: wp.array(dtype=real), Kl: wp.array(dtype=real)):
        """First step of the engine (TT = 0 in i24dst3). Less than 1e-8 mm off a face, on either side but not exactly on it: touching from the start,
        with the largest stiffness of all faces touched. Deeper, with no gap and in the face's own box (INTERSECV0): marked -2 as well."""
        s = act[wp.tid()]; i = sn[s]; b = wp.int32(-1); p = R(0.0); mark = wp.bool(False); gs = sg[s]; ks = R(0.0)
        for c in range(first[s], first[s] + ncand[s]):
            t = cand[c]; d = touches(G, t, i, gs)
            if d < R(0.0): mark = wp.bool(True)
            if d <= R(0.0): continue
            if G.at4[t] >= 0: t = first4(G, t)
            ks = wp.max(ks, K[t])
            if b < 0 or d > p or (d == p and G.rank[t] > G.rank[b]): b = t; p = d
        if b >= 0: face[s] = b; pen[s] = p; Kl[s] = ks
        elif mark: face[s] = -2

    @wp.func
    def low(x: vec3): return wp.vec3(wp.float32(x[0]), wp.float32(x[1]), wp.float32(x[2]))

    @wp.kernel(module="unique")
    def boxes(G: Geo, pt: wp.array(dtype=wp.vec2i), lo: wp.array(dtype=wp.vec3), hi: wp.array(dtype=wp.vec3)):
        p = wp.tid(); a = wp.vec3(1e30, 1e30, 1e30); b = -a; h = wp.float32(0.0)
        for t in range(pt[p][0], pt[p][0] + pt[p][1]):
            for k in range(3):
                j = G.tri[t][k]; h = wp.max(h, wp.float32(G.vg[t][k]))
                if j >= 0: q = low(G.x0[j] + G.u[j]); a = wp.min(a, q); b = wp.max(b, q)
        e = wp.vec3(h, h, h); lo[p] = a - e; hi[p] = b + e

    @wp.kernel(module="unique")
    def search(G: Geo, bvh: wp.uint64, pt: wp.array(dtype=wp.vec2i), pm: wp.array(dtype=wp.uint64), un: wp.array(dtype=wp.int32),
               us: wp.array(dtype=wp.int32), uh: wp.array(dtype=real), sm: wp.array(dtype=wp.uint64), sg: wp.array(dtype=real),
               xs: wp.array(dtype=wp.int32), xn: wp.array(dtype=wp.int32), rad: real,
               first: wp.array(dtype=wp.int32), ncand: wp.array(dtype=wp.int32), cand: wp.array(dtype=wp.int32), fill: wp.int32, thin: real):
        """Faces within rad of each surface node, per slot (node, interface). fill 0 counts, fill 1 writes. Nodes further than thin x gap inside a shell are left out."""
        j = wp.tid(); i = un[j]; o = wp.uint64(0)
        for s in range(us[j], us[j + 1]):
            o = o | sm[s]; ncand[s] = 0
        x = low(G.x0[i] + G.u[i]); r = wp.float32(rad + uh[j]) * 1.0001 + 2e-5; e = wp.vec3(r, r, r)
        it = wp.bvh_query_aabb(bvh, x - e, x + e); p = wp.int32(0)
        while wp.bvh_query_next(it, p):
            if (pm[p] & o) == wp.uint64(0): continue
            for t in range(pt[p][0], pt[p][0] + pt[p][1]):
                a = G.tri[t]; P = wp.matrix_from_rows(at(G, a[0], i), at(G, a[1], i), at(G, a[2], i)); g = G.vg[t]
                h = wp.max(g[0], wp.max(g[1], g[2])); flat = h - wp.min(g[0], wp.min(g[1], g[2])); d = wp.sqrt(dist2(P))     # flat: by how much the outside of the shell lies lower at its thinnest corner
                if not (d <= rad + uh[j] + h): continue                 # also when a position is not a number
                if xs[j + 1] > xs[j]:
                    skip = wp.bool(False)
                    for c in range(xs[j], xs[j + 1]):
                        if xn[c] == a[0] or xn[c] == a[1] or xn[c] == a[2]: skip = wp.bool(True)
                        if a[0] < 0:
                            q = G.quad[-1 - a[0]]
                            for k in range(4):
                                if xn[c] == q[k]: skip = wp.bool(True)
                    if skip: continue
                out = -wp.dot(P[0], wp.normalize(wp.cross(P[1] - P[0], P[2] - P[0])))
                for s in range(us[j], us[j + 1]):
                    if (pm[p] & sm[s]) == wp.uint64(0): continue
                    gap = sg[s] + h
                    if not (d <= rad + gap) or (gap > R(0.0) and (out - gap > rad + thin * gap or gap - flat - out > rad + thin * gap)): continue
                    if fill == 1: cand[first[s] + ncand[s]] = t
                    ncand[s] = ncand[s] + 1

    @wp.kernel(module="unique")
    def flag(ncand: wp.array(dtype=wp.int32), face: wp.array(dtype=wp.int32), g: wp.array(dtype=wp.int32)):
        s = wp.tid(); g[s] = 0
        if ncand[s] > 0 or face[s] >= 0: g[s] = 1

    @wp.kernel(module="unique")
    def tally(ncand: wp.array(dtype=wp.int32), out: wp.array(dtype=wp.int64)):
        out[0] += wp.int64(ncand[wp.tid()])

    @wp.kernel(module="unique")
    def compact(g: wp.array(dtype=wp.int32), pos: wp.array(dtype=wp.int32), act: wp.array(dtype=wp.int32)):
        s = wp.tid()
        if g[s] == 1: act[pos[s]] = s

    @wp.kernel(module="unique")
    def keep(un: wp.array(dtype=wp.int32), u: wp.array(dtype=vec3), ul: wp.array(dtype=vec3)):
        ul[wp.tid()] = u[un[wp.tid()]]

    @wp.kernel(module="unique")
    def common(un: wp.array(dtype=wp.int32), u: wp.array(dtype=vec3), v: wp.array(dtype=vec3), ul: wp.array(dtype=vec3), c: wp.array(dtype=v8), step: wp.int32):
        # any vector will do as the common motion: half the margin against ANY of them keeps node and face from passing the margin. A good one only makes searches rarer.
        j = wp.tid() * step; i = un[j]; d = u[i] - ul[j]
        c[0] += v8(f8(d[0]), f8(d[1]), f8(d[2])); c[1] += v8(f8(v[i][0]), f8(v[i][1]), f8(v[i][2]))

    @wp.kernel(module="unique")
    def motion(un: wp.array(dtype=wp.int32), u: wp.array(dtype=vec3), v: wp.array(dtype=vec3), ul: wp.array(dtype=vec3), c: wp.array(dtype=v8), nu: f8, out: wp.array(dtype=f8)):
        j = wp.tid(); i = un[j]; d = u[i] - ul[j]; a = c[0] / nu; b = c[1] / nu
        wp.atomic_max(out, 0, wp.length(v8(f8(d[0]), f8(d[1]), f8(d[2])) - a))
        q = v8(f8(v[i][0]), f8(v[i][1]), f8(v[i][2]))
        wp.atomic_max(out, 1, wp.length(q - b)); wp.atomic_max(out, 2, wp.length(q))

    @wp.kernel(module="unique")
    def total(sk: wp.array(dtype=wp.int32), sd: wp.array(dtype=real), face: wp.array(dtype=wp.int32), fn: wp.array(dtype=vec3), fr: wp.array(dtype=vec3),
              jn: wp.array(dtype=vec3), jt: wp.array(dtype=vec3), en: wp.array(dtype=vec3), out: wp.array2d(dtype=v8)):
        """Per interface: normal and friction force, their impulses since the last call, energies, touching nodes."""
        s = wp.tid(); k = sk[s]; g = sd[s]
        if face[s] >= 0:
            a = fn[s] * g; out[k, 0] += v8(f8(a[0]), f8(a[1]), f8(a[2]))
            a = fr[s] * g; out[k, 1] += v8(f8(a[0]), f8(a[1]), f8(a[2]))
            out[k, 5] += v8(f8(1.0), f8(0.0), f8(0.0))
        a = jn[s] * g; b = jt[s] * g; c = en[s]; d = jt[s]
        if wp.dot(a, a) > R(0.0) or wp.dot(b, b) > R(0.0) or c[0] != R(0.0):
            out[k, 2] += v8(f8(a[0]), f8(a[1]), f8(a[2])); out[k, 3] += v8(f8(b[0]), f8(b[1]), f8(b[2])); out[k, 4] += v8(f8(c[0]), f8(c[1]), f8(c[2])); out[k, 6] += v8(f8(d[0]), f8(d[1]), f8(d[2]))
            jn[s] = vec3(); jt[s] = vec3(); en[s] = vec3()

    @wp.kernel(module="unique")
    def nearest(G: Geo, bvh: wp.uint64, pt: wp.array(dtype=wp.vec2i), pm: wp.array(dtype=wp.uint64), list_: wp.array(dtype=wp.int32),
                sn: wp.array(dtype=wp.int32), sm: wp.array(dtype=wp.uint64), sg: wp.array(dtype=real), face: wp.array(dtype=wp.int32), pen: wp.array(dtype=real),
                r0: real, best: wp.array(dtype=real)):
        s = list_[wp.tid()]; i = sn[s]
        if face[s] >= 0: wp.atomic_min(best, 0, -pen[s]); return
        r = wp.min(r0, wp.max(best[0], R(0.0))); x = low(G.x0[i] + G.u[i]); h = wp.float32(r + sg[s]) + 2e-5; e = wp.vec3(h, h, h); m = r
        it = wp.bvh_query_aabb(bvh, x - e, x + e); p = wp.int32(0)
        while wp.bvh_query_next(it, p):
            if (pm[p] & sm[s]) == wp.uint64(0): continue
            for t in range(pt[p][0], pt[p][0] + pt[p][1]):
                m = wp.min(m, wp.sqrt(dist2(corners(G, t, i, sg[s]))))
        if m < r: wp.atomic_min(best, 0, m)

    _k[real] = NS(Geo=Geo, narrow=narrow, touching=touching, starter=inside_starter, engine=inside_engine, centres=centres, areas=areas, rings=rings, normals=normals, boxes=boxes, search=search, tally=tally, flag=flag, compact=compact, keep=keep, common=common,
                  motion=motion, total=total, nearest=nearest,
                  guard=guard, order=order, seed=seed, ring=ring, drift=drift, gauge=gauge)
    return _k[real]


# ---------------------------------------------------------------------------------------------------------------- set-up, numpy
def _mix(a):
    a = a.astype(np.uint64) + np.uint64(0x9E3779B97F4A7C15)
    with np.errstate(over="ignore"):
        a = (a ^ (a >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9); a = (a ^ (a >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    return a ^ (a >> np.uint64(31))


def _hash(cols):
    h = np.zeros(len(cols[0]), np.uint64)
    with np.errstate(over="ignore"):
        for c in cols: h = _mix(h * np.uint64(31) + _mix(np.asarray(c).astype(np.int64).view(np.uint64)))
    return h


def shell_stiffness(d, p):
    """E t of a shell part; a layered one uses the thickness-weighted mean E (globmat.F)."""
    q = d.props[p.prop]
    if q.kind == "SH_SANDW": return sum(d.mats[l.mat].E * l.t for l in q.layers)
    return d.mats[p.mat].E * q.thick


def shell_half(d):
    """Largest half thickness of the shells at each node, whole deck."""
    h = np.zeros(len(d.X))
    for p in np.unique(d.sh4_part):
        n = np.unique(d.sh4[d.sh4_part == p]); h[n] = np.maximum(h[n], 0.5 * d.props[d.parts[int(p)].prop].thick)
    return h


def neighbours(X, tri, side, ctr):
    """Triangle across each edge (01, 12, 20) or -1. ctr: node numbers with the quad centres made unique per side."""
    n = len(tri); M = np.int64(ctr.max() + 1); a = ctr.astype(np.int64); b = np.roll(a, -1, 1); L = side.astype(np.int64)[:, None] * M * M
    fwd = (L + a * M + b).ravel(); rev = (L + b * M + a).ravel()
    o = np.argsort(fwd, kind="stable"); ks = fwd[o]; lo = np.searchsorted(ks, rev, "left"); hi = np.searchsorted(ks, rev, "right")
    out = np.where(hi > lo, o[np.minimum(lo, len(o) - 1)] // 3, -1)
    P = X[tri]; N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); N /= np.maximum(np.linalg.norm(N, axis=1), 1e-300)[:, None]
    for e in np.flatnonzero(hi - lo > 1):                                   # an edge shared by more than two faces: the flattest partner
        c = o[lo[e]:hi[e]] // 3; out[e] = c[np.argmax(N[c] @ N[e // 3])]
    ok = out >= 0; own = np.repeat(np.arange(n), 3); bad = ok & (np.einsum("ij,ij->i", N[own], N[out]) < -0.99)
    out[bad] = -1
    if (side > 0).any():
        w = np.searchsorted(ks, fwd, "right") - np.searchsorted(ks, fwd, "left")
        if (w[np.repeat(side > 0, 3)] > 1).any(): raise ValueError("contact: neighbouring shells have opposite normals, or three shells share an edge")
    return out.reshape(-1, 3)


def surface(d, parts, half, cap=np.inf):
    """Triangles of one contact surface: tri, side, prim (corner face or quad they belong to), nbr, vg, K, key (OpenCourant's
    order of the faces), and its nodes with their own gap."""
    s = outer_faces(d, parts); nn = len(d.X); T, S, PR, K, G, C, O, D, H = ([] for _ in range(9))
    np_ = 0; pos = {int(p): i for i, p in enumerate(d.parts)}; size = len(d.t10) + len(d.t4) + len(d.sh4) + 1
    order = lambda kind, part, elem: ((kind * len(pos) + np.array([pos[int(p)] for p in part], np.int64)) * size + elem) * 16
    if len(s.tri):
        el = np.zeros((len(s.telem), 4), np.int64); q = s.telem < len(d.t10)
        if q.any(): el[q] = d.t10[s.telem[q], :4]
        if (~q).any(): el[~q] = d.t4[s.telem[~q] - len(d.t10)]
        P = d.X[el]; V = np.abs(np.einsum("ij,ij->i", np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), P[:, 3] - P[:, 0])) / 6
        P = d.X[s.tri]; A = 0.5 * np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1)
        bulk = {p: d.mats[d.parts[int(p)].mat].E / (3 * (1 - 2 * d.mats[d.parts[int(p)].mat].nu)) for p in np.unique(s.tpart)}
        # the starter takes a tetrahedron's volume with its brick formula (VOLINT), which gives 1.5 V
        k = A * A / (1.5 * V) * np.array([bulk[p] for p in bulk])[np.searchsorted(np.array(list(bulk)), s.tpart)]
        dp = 1.5 * V / A; lin = s.mid[:, 0] < 0; f = np.arange(len(s.tri))
        # corners in OpenCourant's order (ssurftag.F), its last one first, as the centre of a shell quad: follow() does not treat the three alike
        r = (s.tri[:, 0] == el[:, 1])[:, None]; tri = np.where(r, np.roll(s.tri, 1, 1), s.tri); mid = np.where(r, np.roll(s.mid, 1, 1), s.mid)
        miss = np.argmin((el[:, :, None] == s.tri[:, None, :]).any(2), 1); ky = np.where(lin, 0, 1)
        u, i = np.unique(s.tpart, return_inverse=True); ky = order(0, u, 0)[i] + ky * len(pos) * size * 16 + s.telem * 16 + np.array([1, 2, 3, 0])[miss] * 4
        for m, sub in enumerate(((5, 0, 3), (3, 1, 4), (4, 2, 5), (5, 3, 4))):
            O.append(ky[~lin] + m)
            c = np.concatenate([tri, mid], 1)[~lin][:, sub]; T.append(c); PR.append(f[~lin])
            P = d.X[c]; r = 2 * np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / A[~lin]         # 1 while the mid nodes lie on the edges
            K.append(k[~lin] * r * r); D.append(1.5 * dp[~lin] / r)              # stiffness from the small triangle's own area, deepest start inside that counts (3/8 V / small area): i24sti3.F
        O.append(ky[lin]); T.append(np.roll(tri[lin], 1, 1)); PR.append(f[lin]); K.append(k[lin]); D.append(dp[lin])
        n = sum(map(len, T)); S.append(np.zeros(n, np.int32)); G.append(np.zeros((n, 3))); C.append(np.concatenate(T)); np_ = len(s.tri)
    gs = {}
    nodes = [np.unique(np.concatenate(T))] if T else []
    if len(s.quad):
        q = s.quad.astype(np.int64); qi = s.qelem; th = {p: 0.5 * d.props[d.parts[int(p)].prop].thick for p in np.unique(s.qpart)}; th = np.array([th[p] for p in s.qpart])
        f = np_ + np.arange(len(q)); deg = (q[:, 2] == q[:, 3])
        e = {p: shell_stiffness(d, d.parts[int(p)]) for p in np.unique(s.qpart)}; k = np.array([e[p] for p in s.qpart]); h = np.minimum(half[q], cap); th = np.minimum(th, cap); hc = h.mean(1)
        u, i = np.unique(s.qpart, return_inverse=True); ky = order(0, u, 0)[i] + 2 * len(pos) * size * 16 + qi * 16
        for back in (0, 1):
            for m, (a, b) in enumerate(((0, 1), (1, 2), (2, 3), (3, 0))):
                if back: a, b = b, a
                r = ~deg; O.append(ky[r] + back * len(pos) * size * 16 + ((4 - m) % 4 if back else m))     # the back is the quad 2 1 4 3
                T.append(np.stack([-1 - qi[r], q[r, a], q[r, b]], 1)); C.append(np.stack([nn + 2 * qi[r] + back, q[r, a], q[r, b]], 1))
                G.append(np.stack([hc[r], h[r, a], h[r, b]], 1)); PR.append(f[r]); K.append(k[r]); H.append(th[r]); S.append(np.full(r.sum(), 1 + back, np.int32))
            o = [2, 1, 0] if back else [2, 0, 1]; O.append(ky[deg] + back * len(pos) * size * 16)
            T.append(q[deg][:, o]); C.append(q[deg][:, o]); G.append(h[deg][:, o]); PR.append(f[deg]); K.append(k[deg]); H.append(th[deg]); S.append(np.full(deg.sum(), 1 + back, np.int32))
        ed = np.sort(np.concatenate([q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 3]], q[:, [3, 0]]]), 1); ed = ed[ed[:, 0] != ed[:, 1]]
        u, c = np.unique(ed, axis=0, return_counts=True); gs = dict(shell=np.unique(q), rim=np.unique(u[c == 1])); nodes.append(gs["shell"])
    tri, side, pr, K, vg, ctr, key = (np.concatenate(a) for a in (T, S, PR, K, G, C, O)); D = np.concatenate(D + [np.zeros(len(tri) - sum(map(len, D)))])
    H = np.concatenate([np.zeros(len(tri) - sum(map(len, H)))] + H)                 # own half thickness of a face's shell, 0 for solids: the starter's gap
    c = np.concatenate(C[:1]) if len(s.tri) else np.zeros((0, 3), int); per = [np.linalg.norm(d.X[c] - d.X[np.roll(c, 1, 1)], axis=2).sum()]; cnt = len(c)
    if len(s.quad): q = d.X[s.quad.astype(np.int64)]; per.append(2 * np.linalg.norm(q - np.roll(q, 1, 1), axis=2).sum()); cnt += 2 * len(s.quad)
    if len(c): D[:len(c)] = np.minimum(D[:len(c)], np.linalg.norm(d.X[c] - d.X[np.roll(c, 1, 1)], axis=2).max(1))
    X = d.X
    if len(d.sh4): X = np.concatenate([d.X, d.X[d.sh4].mean(1)[::-1]])      # so that index -1-q finds the centre of quad q
    nbr = neighbours(X, tri, side, ctr)
    return NS(tri=tri, side=side, prim=pr, K=K, deep=D, own=H, vg=vg, nbr=nbr, key=key, nodes=np.unique(np.concatenate(nodes)), gs=gs, edge=(sum(per) / 4, cnt))


def _morton(X):
    a = ((X - X.min(0)) / max(np.ptp(X, axis=0).max(), 1e-30) * 1023).astype(np.uint64); r = np.zeros(len(X), np.uint64)
    for b in range(10):
        for k in range(3): r |= ((a[:, k] >> np.uint64(b)) & np.uint64(1)) << np.uint64(3 * b + k)
    return r


def shell_rings(tri, side, nbr, pt, vg):
    """For every shell quad and side in the list of faces: row of 12 nodes (4 corners in the order of this side, then the two nodes of the next quad across each edge, the one at the first end of
    the edge first; the corner itself where there is no next quad, twice the third node of a triangle); per triangle, 4 x row + its number in the quad or -1; and the half thickness at the 4 corners of every row."""
    at4 = np.full(len(tri), -1); g = pt[pt[:, 1] == 8, 0]; g = g[tri[g, 0] < 0]
    if not len(g): return np.zeros((1, 12), int), at4, np.zeros((1, 4))
    t = (g[:, None, None] + 4 * np.arange(2)[:, None] + np.array([[0, 1, 2, 3], [0, 3, 2, 1]])).reshape(-1, 4)          # triangles 5-1-2, 5-2-3, 5-3-4, 5-4-1 of each side
    c = tri[t, 1]; out = np.zeros((len(t), 12), int); out[:, :4] = c
    for k in range(4):
        a, b, n = c[:, k], tri[t[:, k], 2], nbr[t[:, k], 1]; x, y = a.copy(), b.copy()
        q = (n >= 0) & (tri[n, 0] < 0); m = n[q]; x[q] = tri[nbr[m, 2], 2]; y[q] = tri[nbr[m, 0], 1]                        # next quad: triangle (centre, b, a) and those beside it
        q = (n >= 0) & (tri[n, 0] >= 0); x[q] = y[q] = tri[n[q]].sum(1) - a[q] - b[q]
        out[:, 4 + 2 * k], out[:, 5 + 2 * k] = x, y
    at4[t.ravel()] = np.arange(4 * len(t)); return out, at4, vg[t, 1]


class Contact(core.Part):
    """Options: margin (mm added to the search radius), closest (interface ids whose smallest gap goes into every record).
    List this part before the constraints: it keeps the node masses they start from for the contact damping."""
    name = "contact"

    def __init__(s, deck, st, margin=0.12, closest=(), rows=("FN", "FT", "PN", "PT")):
        s.d, s.on, s.margin, s.want, s.rows = deck, len(deck.type24) > 0, margin, tuple(closest), rows; s.trust = 10       # OpenCourant looks every step (i24buce_crit)
        if not s.on: return
        for q in deck.type24:
            bad = [n for n in "istf grnd iedge stmin stmax ipen0 ipenmax inacti ifric ifiltr".split() if getattr(q, n)]
            if bad or not q.surf2 or q.stfac < 0: raise ValueError(f"TYPE24 {q.id}: option not supported: {bad or 'one surface or Stfac < 0'}")
        s.ids = [q.id for q in deck.type24]; s.k = make(st.real); s.T = st.T
        s.build(deck, st)

    # ---- set-up
    def build(s, d, st):
        half = shell_half(d); shells = set(np.unique(d.sh4_part).tolist()); names = {}; S = []; idx = {}
        for q in d.type24:
            for i in (q.surf1, q.surf2):
                pts = tuple(sorted(set(d.surf[i].parts))); cap = q.gapmax_m if q.gapmax_m > 0 and any(p in shells for p in pts) else np.inf; key = pts, cap
                if key not in names: names[key] = len(S); S.append(surface(d, list(pts), half, cap))
                idx[q.id, i] = names[key]
        if len(S) > 64: raise ValueError("contact: more than 64 different surfaces")
        # The same patch of faces often sits in several surfaces (one cell, all cells). Patches with the same faces and the same neighbours are stored once.
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        seen = np.zeros(0, np.uint64); seen_prims = []; out = []; mask = []; nt = 0; npr = 0
        for b, a in enumerate(S):
            n = len(a.tri); r = np.repeat(np.arange(n), 3); c = a.nbr.ravel(); ok = c >= 0
            first = np.zeros(a.prim.max() + 1, np.int64); first[a.prim[::-1]] = np.arange(n)[::-1]          # all triangles of one element face stay together
            nc, lab = connected_components(coo_matrix((np.ones(ok.sum() + n, bool), (np.r_[r[ok], np.arange(n)], np.r_[c[ok], first[a.prim]])), (n, n)), directed=False)
            h = _hash([a.tri[:, 0], a.tri[:, 1], a.tri[:, 2], a.side, *np.rint(a.vg.T * 1e9)]); hn = np.where(a.nbr >= 0, h[a.nbr], np.uint64(1))
            g = _hash([h, hn[:, 0], hn[:, 1], hn[:, 2]]); o = np.argsort(lab, kind="stable"); cut = np.searchsorted(lab[o], np.arange(nc))
            with np.errstate(over="ignore"): sig = np.add.reduceat(g[o], cut)
            bit = np.uint64(1) << np.uint64(b); old = {int(x): j for j, x in enumerate(seen)}; new = np.array([int(x) not in old for x in sig])
            for x in sig[~new]: mask[old[int(x)]] |= bit
            use = new[lab]; t = np.flatnonzero(use)
            cid = np.cumsum(new) - 1 + len(seen)
            if len(t):
                t = t[np.argsort(a.prim[t], kind="stable")]; pos = np.full(n, -1); pos[t] = nt + np.arange(len(t))
                nb = np.where(a.nbr[t] >= 0, pos[a.nbr[t]], -1); up, pi = np.unique(a.prim[t], return_inverse=True)
                out.append((a.tri[t], a.side[t], npr + pi, a.K[t], a.vg[t], nb, cid[lab[t]], a.key[t], a.deep[t], a.own[t])); nt += len(t); npr += len(up)
            seen = np.concatenate([seen, sig[new]]); mask += [bit] * int(new.sum())
        tri, side, prim, K, vg, nbr, comp, key, deep, thin = (np.concatenate(x) for x in zip(*out)); mask = np.array(mask, np.uint64)
        # element faces along a space-filling curve
        Xc = d.X if not len(d.sh4) else np.concatenate([d.X, d.X[d.sh4].mean(1)[::-1]])
        fst = np.flatnonzero(np.r_[True, np.diff(prim) > 0]); cnt = np.diff(np.r_[fst, len(prim)]); o = np.argsort(_morton(Xc[tri[fst]].mean(1)), kind="stable")
        new0 = np.cumsum(np.r_[0, cnt[o][:-1]]); perm = np.repeat(fst[o] - new0, cnt[o]) + np.arange(len(tri)); inv = np.empty(len(tri), np.int64); inv[perm] = np.arange(len(tri))
        rank = np.empty(len(tri), np.int64); rank[np.argsort(key[perm], kind="stable")] = np.arange(len(tri)); s.rank = st.arr(rank.astype(np.int32), wp.int32)
        tri, side, K, vg, nbr, comp = tri[perm], side[perm], K[perm], vg[perm], np.where(nbr[perm] >= 0, inv[nbr[perm]], -1), comp[perm]
        pt = np.stack([new0, cnt[o]], 1); pm = mask[comp[new0]]
        s.far = np.array([0.2 * (S[idx[q.id, q.surf1]].edge[0] + S[idx[q.id, q.surf2]].edge[0]) / (S[idx[q.id, q.surf1]].edge[1] + S[idx[q.id, q.surf2]].edge[1]) for q in d.type24])   # MARGE_ST in i24buc1: the starter looks this far
        s.near = st.arr((0.25 * s.far * (1.0 if len(d.X) <= 1.5e6 else 1.5 if len(d.X) <= 2.5e6 else 2.0)).astype(st.T.np), st.real)             # MARGE025 in i24dst3, BUMULT in hm_read_inter_type24
        # slots: one per (node, interface) for nodes on one side only
        N_, I_, M_, G_, D_ = [], [], [], [], []
        for k, q in enumerate(d.type24):
            for own, other, sgn in ((idx[q.id, q.surf1], idx[q.id, q.surf2], 1.0), (idx[q.id, q.surf2], idx[q.id, q.surf1], -1.0)):
                n = S[own].nodes; n = n[~np.isin(n, S[other].nodes, assume_unique=True)]; g = np.zeros(len(d.X))
                if S[own].gs:
                    g[S[own].gs["shell"]] = np.minimum(half[S[own].gs["shell"]], q.gapmax_s or np.inf)
                    if q.igap0: g[S[own].gs["rim"]] = 0
                N_.append(n); I_.append(np.full(len(n), k)); M_.append(np.full(len(n), np.uint64(1) << np.uint64(other))); G_.append(g[n]); D_.append(np.full(len(n), sgn))
        sn, sk, sm, sg, sd = (np.concatenate(x) for x in (N_, I_, M_, G_, D_))
        un = np.unique(sn); un = un[np.argsort(_morton(d.X[un]), kind="stable")]; rank = np.full(len(d.X), -1); rank[un] = np.arange(len(un))
        o = np.argsort(rank[sn], kind="stable"); sn, sk, sm, sg, sd = sn[o], sk[o], sm[o], sg[o], sd[o]
        us = np.searchsorted(rank[sn], np.arange(len(un) + 1)); uh = np.maximum.reduceat(sg, us[:-1])
        ring, at4, rh = shell_rings(tri, side, nbr, pt, vg)
        T, r = st.T, st.T.np; s.ns, s.nu, s.nt, s.npr = len(sn), len(un), len(tri), len(pt); A = st.arr; I = wp.int32
        s.np_ = NS(tri=tri, deep=deep[perm], own=thin[perm], side=side, nbr=nbr, K=K, vg=vg, pt=pt, pm=pm, sn=sn, sk=sk, sg=sg, sd=sd, un=un, rh=rh)
        s.tri, s.nbr, s.side = A(tri.astype(np.int32), wp.vec3i), A(nbr.astype(np.int32), wp.vec3i), A(side.astype(np.int32), I)
        s.vg, s.K = A(vg.astype(r), T.vec3), A(K.astype(r), st.real); s.quad = A(d.sh4.astype(np.int32) if len(d.sh4) else np.zeros((1, 4), np.int32), wp.vec4i)
        s.pt, s.pm = A(pt.astype(np.int32), wp.vec2i), A(pm, wp.uint64); s.lo, s.hi = st.zeros(s.npr, wp.vec3), st.zeros(s.npr, wp.vec3)
        s.ring, s.at4 = A(ring.astype(np.int32), I), A(at4.astype(np.int32), I)
        s.sn, s.sk, s.sm, s.sg, s.sd = A(sn.astype(np.int32), I), A(sk.astype(np.int32), I), A(sm, wp.uint64), A(sg.astype(r), st.real), A(sd.astype(r), st.real)
        s.un, s.us, s.uh = A(un.astype(np.int32), I), A(us.astype(np.int32), I), A(uh.astype(r), st.real)
        s.fmu, s.fst, s.fvi = (A(np.array(x, r), st.real) for x in ([q.fric for q in d.type24], [q.stfac or 1.0 for q in d.type24], [q.viss or 0.05 for q in d.type24]))
        z = st.zeros
        s.face = A(np.full(s.ns, -1, np.int32), I); s.pen, s.Kl = z(s.ns, st.real), z(s.ns, st.real)
        s.fr, s.fn, s.jn, s.jt, s.en = (z(s.ns, T.vec3) for _ in range(5))
        s.first, s.ncand, s.flg, s.pos, s.act = (z(s.ns, I) for _ in range(5)); s.cand = z(1, I); s.ul = z(s.nu, T.vec3)
        s._c = z(2, wp.vec3d); s._m = z(3, wp.float64); s._o = wp.zeros((len(s.ids), 7), dtype=wp.vec3d, device=st.device)
        s.sum = np.zeros((len(s.ids), 7, 3)); s.nact = 0; s.wait = 0; s.left = s.last = 0.0; s.ran = s.touch = False; s.searches = s.checks = s.late = 0; s.collected = -1; s.bvh = None; s.new = False; s.sample = 6000
        s.run, s.lev = z(s.ns, I), z(s.nt, I); s.nrun, s.every, s.all, s.full = st.arr(np.array([s.ns]), I), st.arr(np.array([1, 0]), I), st.arr(np.array([1, 1]), I), z(1, I); s.way = z(2, wp.float64); s.stale = True; s.guarded = s.few = 0; s.speed = s.allow = 0.0; s.most = 0; s.lists = {}

    def tied(s, st):
        """Nodes whose faces a node must ignore because TYPE2 ties them together: both directions, as a compressed list per surface node.
        Tied mid nodes that only follow their two corners (Itetra10 2) are no longer in the tie when OpenCourant makes this list, so they keep their contacts."""
        d, un = s.d, s.np_.un; A, B = [], []; rank = np.full(len(d.X), -1); rank[un] = np.arange(len(un)); free = np.zeros(len(d.X), bool)
        for p in getattr(getattr(st, "_links", None), "parts", []): free[getattr(p, "follow_mid", [])] = True
        for q in d.type2:
            seg, _, _ = links.segments(d, d.surf[q.surf].parts); n = np.unique(d.grnod[q.gr])
            k, hit, *_ = links.search(d.X, n, seg, q.dsearch, 27 if q.spotflag == 27 else 0, q.ignore); keep = ~free[n[k]]; n = n[k][keep]; seg = np.where(seg < 0, seg[:, 2:3], seg)[hit[keep]]
            a = np.repeat(n, 4); b = seg.ravel(); A += [a, b]; B += [b, a]
        if not A: return np.zeros(len(un) + 1, int), np.zeros(1, int)
        a, b = np.concatenate(A), np.concatenate(B); k = rank[a] >= 0; p = np.unique(np.stack([rank[a[k]], b[k]], 1), axis=0)
        return np.searchsorted(p[:, 0], np.arange(len(un) + 1)), (p[:, 1] if len(p) else np.zeros(1, int))

    def link(s, st):
        if s.on: s.ml_np = st.m_np.copy()

    def geo(s, st, k=None, real=None):
        """Struct of arrays for the kernels; with another precision: a copy of the start state, only for the first classification."""
        g = (k or s.k).Geo(); g.tri, g.nbr, g.side, g.quad, g.rank, g.ring, g.at4 = s.tri, s.nbr, s.side, s.quad, s.rank, s.ring, s.at4
        T = core.types(real or st.real); nq = len(s.quad)
        g.qx, g.qu, g.qv, g.qm = st.zeros(nq, T.vec3), st.zeros(nq, T.vec3), st.zeros(nq, T.vec3), st.zeros(nq, T.real); g.A, g.M = st.zeros(s.nt, T.vec3), st.zeros(s.nt, T.mat33); g.rn = st.zeros((len(s.ring), 7), T.vec3); g.rh = st.arr(s.np_.rh.astype(T.np), T.real)
        if real is None: g.x0, g.u, g.v, g.m, g.ml, g.vg, g.K = st.x0, st.u, st.v, st.m, s.ml, s.vg, s.K; return g
        z = lambda t: st.zeros(st.nn, t)
        g.x0, g.u = st.arr(st.X, T.vec3), st.arr(st.u.numpy().astype(float), T.vec3); g.v = z(T.vec3); g.m = g.ml = z(real); g.K = st.zeros(1, real)
        g.vg = st.arr(s.np_.vg, T.vec3); return g

    def start(s, st):
        if not s.on: return
        # MS at the end of OpenCourant's first step: rigid bodies leave their nodes the mass, kinematic TYPE2 ties take it, and a mid node keeps the relative one even where it is held straight
        for q in s.d.type2: s.ml_np[s.d.grnod[q.gr]] = 0
        if hasattr(st, "mid_np"): s.ml_np = np.where(st.is_mid, st.mid_np, s.ml_np)
        s.ml = st.arr(s.ml_np.astype(st.T.np), st.real); s.G = s.geo(st); s.xs, s.xn = (st.arr(np.asarray(a).astype(np.int32), wp.int32) for a in s.tied(st))

    # ---- run
    def centres(s, st, g=None, k=None):
        """Quad centres and the corner normals of the quads."""
        g, k = g or s.G, k or s.k
        if len(s.d.sh4): core.launch(k.centres, len(s.quad), [g, g.qx, g.qu, g.qv, g.qm], st.device); core.launch(k.rings, len(s.ring), [g, g.rn], st.device)

    def normals(s, st, g=None, k=None, every=None):
        """Area normals and corner normals at the present positions: of all faces, or where s.lev says so when every[0] is 0."""
        g, k = g or s.G, k or s.k; e = every or s.all
        wp.launch(k.areas, s.nt, [g, g.A, s.lev, e], device=st.device); wp.launch(k.normals, s.nt, [g, g.M, s.lev, e], device=st.device)

    def prepare(s, st, g=None, k=None): s.centres(st, g, k); s.normals(st, g, k)

    def shorten(s, st, dt):
        """After a look, with the present quad centres: which slots can touch, and which faces can they meet, until the next look?"""
        L = lambda k, n, *a: wp.launch(k, n, [*a], device=st.device); k, n = s.k, s.nact; s.guarded += 1
        s.allow = 1.25 * s.speed * dt * (2 * max(s.trust - 1, 1) + 7)       # speeds may grow by a quarter; if they grow more, gauge switches all slots on
        L(k.guard, n, s.G, s.act, s.sn, s.sg, s.first, s.ncand, s.cand, s.face, st.real(s.allow), s.flg)
        wp.utils.array_scan(s.flg[:n], s.pos[:n], inclusive=False); L(k.order, n, s.act, s.flg, s.pos, s.run, s.nrun, n)
        if not core.FAST["faces"]: s.lev.fill_(5); return
        s.lev.zero_(); L(k.seed, n, s.act, s.flg, s.first, s.ncand, s.cand, s.face, s.lev)
        for _ in range(4): L(k.ring, s.nt, s.nbr, s.lev)

    def tree(s, st):
        wp.launch(s.k.boxes, s.npr, [s.G, s.pt, s.lo, s.hi], device=st.device)
        if s.bvh is None: s.bvh = wp.Bvh(s.lo, s.hi)
        else: s.bvh.refit()

    def search(s, st, thin=0.1, margin=None, xs=None):
        L = lambda k, n, a: wp.launch(k, n, a, device=st.device); k = s.k; R = st.real
        s.tree(st); s.centres(st)
        q = [s.G, s.bvh.id, s.pt, s.pm, s.un, s.us, s.uh, s.sm, s.sg, s.xs if xs is None else xs, s.xn, R(margin or s.margin), s.first, s.ncand]
        L(k.search, s.nu, q + [s.cand, 0, R(thin)])
        wp.utils.array_scan(s.ncand, s.first, inclusive=False)
        L(k.flag, s.ns, [s.ncand, s.face, s.flg]); wp.utils.array_scan(s.flg, s.pos, inclusive=False); L(k.compact, s.ns, [s.flg, s.pos, s.act])
        end = lambda a, b: int(a[-1:].numpy()[0]) + int(b[-1:].numpy()[0])
        n = s.listed(st); s.nact = end(s.pos, s.flg); s.most = max(s.most, n)
        if n > len(s.cand): s.cand = st.zeros(int(1.3 * n) + 1000, wp.int32)
        if n: L(k.search, s.nu, q + [s.cand, 1, R(thin)])
        L(k.keep, s.nu, [s.un, st.u, s.ul]); s.searches += 1; s.stale = True

    def listed(s, st):
        """Length of the candidate list, added up in 64 bits: past 2^31 the 32-bit sums in s.first wrap and the list would be written out of bounds."""
        o = st.zeros(1, wp.int64); wp.launch(s.k.tally, s.ns, [s.ncand, o], device=st.device); n = int(o.numpy()[0])
        if n > 2**30:
            v = np.linalg.norm(st.v.numpy().astype(float), axis=1); j = int(np.nanargmax(v))
            raise RuntimeError(f"contact: {n} pairs of node and face at {st.t * 1e3:.4f} ms, far too many: the faces of a runaway node cover the model. "
                               f"Fastest: node {s.d.nid[j]} (part {s.part_of(j)}, at {np.round(st.X[j], 2)}) with {v[j] / 1e3:.0f} m/s")
        return n

    def look(s, st, dt):
        """How far did surface nodes move against the common motion since the last search? Searches if needed and sets when to look again."""
        L = lambda k, n, a: wp.launch(k, n, a, device=st.device); half = 0.5 * s.margin
        e = max(1, s.nu // s.sample) if core.FAST["sample"] else 1; s.few = (s.nu + e - 1) // e      # one node in e for the common motion, all for the largest
        s._c.zero_(); s._m.zero_(); L(s.k.common, s.few, [s.un, st.u, st.v, s.ul, s._c, e])
        L(s.k.motion, s.nu, [s.un, st.u, st.v, s.ul, s._c, wp.float64(s.few), s._m]); s.checks += 1; m = s._m.numpy(); s.speed = float(m[1]); s.new = True
        if m[0] > half:
            s.late += 1
            if s.late <= 5:
                n = s.un.numpy(); x = st.u.numpy()[n].astype(float) - s.ul.numpy(); x -= x.mean(0); j = int(np.linalg.norm(x, axis=1).argmax()); n = n[j]; v = st.v.numpy()[n].astype(float)
                warnings.warn(f"contact: at {st.t * 1e3:.4f} ms node {s.d.nid[n]} (part {s.part_of(n)}, at {np.round(st.X[n], 2)}, mass {float(st.m.numpy()[n]):.2e} t, speed {np.linalg.norm(v):.0f} mm/s) moved {m[0]:.3f} mm between two looks, "
                              f"more than the search allows ({half} mm); a contact may have started late")
        fast = max(2 * m[1], m[2]) + 1e-30                                  # twice the largest relative speed now, at least the largest speed itself
        s.left = (half - m[0]) / fast
        if s.left < max(5 * dt, 0.25 * half / fast): s.search(st); s.left = half / fast
        s.wait = s.trust                                                    # nodes can speed up: never trust a look for longer than this many steps

    def part_of(s, n):
        d = s.d
        for c, p in ((d.t10, d.t10_part), (d.t4, d.t4_part), (d.sh4, d.sh4_part)):
            k = np.flatnonzero((np.asarray(c) == n).any(1)) if len(c) else []
            if len(k): return int(p[k[0]])
        return "?"

    def forces(s, st, t, dt):
        if not s.on: return
        if not s.ran:                                                       # first call: contacts that exist in the drawing
            s.ran = True; k = make(wp.float64); r = wp.float64; same = st.real is r; g = s.G if same else s.geo(st, k, r); s.prepare(st, g, k)
            sg = s.sg if same else st.arr(s.np_.sg, r); p = st.zeros(s.ns, r); low = lambda f, *a: s.nact and wp.launch(f, s.nact, [g, s.act, s.sn, sg, s.first, s.ncand, s.cand, *a], device=st.device)
            s.search(st, 2.0, s.far.max(), st.zeros(s.nu + 1, wp.int32))    # the starter does not leave out the tied pairs here
            low(k.starter, st.arr(s.np_.own, r), st.arr(s.np_.deep, r), st.arr(s.far[s.np_.sk], r), s.face)
            s.np_.starter = s.face.numpy() == -2; s.search(st); kl = st.zeros(s.ns, r); low(k.engine, s.face, p, st.arr(s.np_.K, r), kl)
            s.touch = bool((s.face.numpy() >= 0).any()); K = kl.numpy() * s.fst.numpy()[s.np_.sk]; s.pen.assign(p.numpy().astype(st.T.np)); s.Kl.assign(K.astype(st.T.np))
            s.search(st)
        if dt <= 0 and not s.touch: return
        dt2 = 0.5 * (dt + s.last); s.last = dt
        if dt > 0 and (s.wait <= 0 or s.left < dt): s.look(st, dt)
        s.wait -= 1; s.left -= dt; R = st.real
        if s.nact and dt <= 0:
            s.prepare(st); wp.launch(s.k.touching, s.nact, [s.G, s.act, s.sn, s.sk, s.sg, s.first, s.ncand, s.cand, s.fmu, s.fst, s.fvi, s.face, s.pen, st.f, st.k, s.near, int(st.want_k)], device=st.device)
        elif s.nact:
            s.centres(st); on = core.FAST["guard"]; s.stale |= not on       # after a step without it the short list waits for the next look
            if s.new and on: s.shorten(st, dt); s.stale = False
            on = on and not s.stale
            if on:                                                          # how far may nodes have moved since the look: decided on the card, nothing is read back
                wp.launch(s.k.drift, s.nu, [s.un, st.v, s._c, wp.float64(s.few), s.way], device=st.device)
                wp.launch(s.k.gauge, 1, [s.way, wp.float64(dt), int(s.new), wp.float64(s.allow), s.every, s.full], device=st.device)
            s.new = False; s.normals(st, every=s.every if on else s.all)
            core.launch(s.k.narrow, s.nact, [s.G, s.act, s.sn, s.sk, s.sg, s.first, s.ncand, s.cand, s.fmu, s.fst, s.fvi, s.face, s.pen, s.Kl, s.fr, s.fn,
                                           s.jn, s.jt, s.en, st.f, st.k, R(dt), R(dt2), s.near, int(st.want_k), s.run, s.nrun, s.every if on else s.all, s.lev], st.device, block=64)

    # ---- results
    def collect(s, st):
        if s.collected == st.n: return s.sum                                # energy and record ask one after the other
        s.collected = st.n; s._o.zero_(); wp.launch(s.k.total, s.ns, [s.sk, s.sd, s.face, s.fn, s.fr, s.jn, s.jt, s.en, s._o], device=st.device)
        o = s._o.numpy(); s.sum[:, :2] = o[:, :2]; s.sum[:, 5] = o[:, 5]; s.sum[:, 2:5] += o[:, 2:5]; s.sum[:, 6] -= o[:, 6]; return s.sum

    def energy(s, st):
        """elastic: work still stored in the contact springs; friction and damping: work lost so far."""
        if not s.on: return {}
        e = s.collect(st)[:, 4].sum(0); return {"contact": e[0], "contact_friction": e[1], "contact_damping": e[2]}

    def record(s, st, t):
        """Force on surface 1 of each interface: FN normal, FT friction (N); PN, PT their impulses since the start (N s).
        PN is what OpenCourant's TH/INTER writes as FNX, FNY, FNZ. Its FTX, FTY, FTZ add the friction on the faces of both surfaces
        without turning the sign for surface 2: that sum is PF, only for comparing; the resultant is PT."""
        if not s.on: return {}
        o = s.collect(st); r = {f"{n}{i}": o[k, j].copy() for k, i in enumerate(s.ids) for j, n in enumerate(("FN", "FT", "PN", "PT")) if n in s.rows}
        r.update({f"PF{i}": o[k, 6].copy() for k, i in enumerate(s.ids)}); r["contact_nodes"] = o[:, 5, 0].copy(); r.update({f"gap{i}": s.closest(st, i) for i in s.want}); return r

    def closest(s, st, i, start=0.5, stop=50.0):
        """Smallest distance (mm) between a node of one surface and a face of the other in interface i, for shells to the face moved out
        by the gap; negative: depth of contact. Two edges that cross in the air can be nearer than this."""
        if i not in s.lists: s.lists[i] = st.arr(np.flatnonzero(s.np_.sk == s.ids.index(i)).astype(np.int32), wp.int32)
        k, R = s.k, st.real; b = st.arr(np.array([1e30], st.T.np), R); r = start; l = s.lists[i]
        s.tree(st); s.prepare(st)
        while True:
            b.fill_(1e30); wp.launch(k.nearest, len(l), [s.G, s.bvh.id, s.pt, s.pm, l, s.sn, s.sm, s.sg, s.face, s.pen, R(r), b], device=st.device)
            v = float(b.numpy()[0])
            if v < 1e29: return v
            if r >= stop: return float("inf")
            r = min(4 * r, stop)

    def tell(s):
        """One line on the short list, for profiles."""
        if not s.on: return "no contact"
        g = core.FAST["guard"] and not s.stale; f = g and core.FAST["faces"]
        return (f"contact: {min(int(s.nrun.numpy()[0]), s.nact) if g else s.nact} of {s.nact} slots near a face handled per step, {int((s.face.numpy() >= 0).sum())} touch; normals of {int((s.lev.numpy() > 0).sum()) if f else s.nt} of {s.nt} faces; "
                f"{int(s.full.numpy()[0])} steps so far fell back to all of them; {s.searches} searches, {s.checks} looks, {s.late} late")

    def memory(s):
        """Bytes held on the device by this part."""
        return sum(a.capacity for a in vars(s).values() if isinstance(a, wp.array))
