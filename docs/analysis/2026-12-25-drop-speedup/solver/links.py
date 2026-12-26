"""Rigid links and ties: Rbe2 (/RBE2), Rbody (/RBODY), Rbe3 (/RBE3) and Tied (/INTER/TYPE2, Spotflag 0 and 27).

How it works. Every constraint has slave nodes and master nodes. `link` gives the slaves' mass to the masters, `gather` gives their
forces, moments and nodal stiffness to the masters, `scatter` sets the slaves' velocity from the masters. A master may be the slave
of another constraint (a shell edge node that carries an edge band and is tied as well): the four classes share one chain (`_Chain`)
that sorts all constraints by depth, gathers from the deepest one up and scatters back down. A loop, or a node that is the slave of
two constraints, raises. The chain runs once per phase, when the last of the four classes in the part list is called, so their order
among each other does not matter; they must only stand next to each other in the list.

What the other parts must know
* Slaves have mass 0 after `link`; their f, mo, k, kr are zeroed by `gather`.
* Everything that adds forces, k, kr must do so in `forces`, or in a `gather` before this one. Held nodes and floor act on masters, so
  their `scatter` must run before this one.
* `Rbody` moves its master node to the centre of gravity in `link` (st.X and st.x0). Read node positions in `start` or later.
* Mid nodes of TETRA10 are slaves and masters of ties. With condensed solids (st.is_mid, solids.py) or Itetra10 = 2 a tied mid node leaves
  the tie and follows the mean of its two corners, as in OpenCourant (INT2MODIF_ND); the list is `tied.follow_mid`. Part order then:
  Floor, Held, Solids, the classes here, solids.late. `Solids` must come after Floor and Held, because ties read mid-node velocities.

Copied from OpenCourant
* TYPE2 search on the segments OpenCourant uses: a TETRA10 face is four triangles over corners and mid nodes (I2BUC1, I2DST3, I2DST3_27, I2TID3): distance to each segment, bounding box test, |s|,|t| limits, choice between equally
  near segments, nodes without a segment dropped (Ignore 1), mass shares from the clamped projection.
* Spotflag 0 (I2FOR3N, I2MOM3N, I2VIT3N): shares h_i, offset moment and inertia only to masters with rotation. On solids the offset moment
  is dropped, as there.
* Spotflag 27: which nodes switch to penalty (ITAGSL2), penalty stiffness (INIEND, STIFINT) and damping (I2FOR27_PEN). On solids the
  segment's least-squares spin moves the offset and the offset moment comes back as statically equal nodal forces (I2FOR27_CIN).
* Slave mass that a tie puts on a condensed mid node or on a slave of a rigid body has no inertia in rigid motion: OpenCourant loses it.
  Tied(tied_mass="kept") keeps it, which is the better physics.
* RBE3 (RBE3CL, RBE3F, RBE3V): weighted least-squares split and motion, mass shares.
* RBE2 inertia 2 m d^2 per slave (INIRBE2, the trace of its tensor), RBODY centre of gravity and full tensor (INIRBY, Ispher 2, Icog 1).

Simplified
* Spotflag 27 on solids: the couple is split as f_i = (J^-1 M) x r_i, the exact transpose of the spin formula. The same as I2LOCEQ_27 on a
  triangle under the slave; slightly different on warped quads and for a couple about the segment normal.
* Penalty ties: the stretch is computed from positions in a frame on the segment, not summed up from velocities. No rotational penalty:
  a penalty slave with rotation on a shell raises.
* Nodal stiffness of penalty, Spotflag 27 and Rbe3 masters is an upper bound of the same size as OpenCourant's.
* Rbody keeps angular momentum exactly; OpenCourant steps Euler's equations. Rbe2 and Rbody slaves are placed by the exact rotation.
* RBE3 stays kinematic. OpenCourant switches it to a penalty when the reference node has rotary stiffness and sits off the centre of its nodes.
* Thermal and failure options are not there. Idel2 (a tie whose main element is removed) is in erosion.py.
"""
from types import SimpleNamespace as NS
import numpy as np, warp as wp
from scipy.spatial import cKDTree
import core, deck as deckmod

_cache = {}
D = wp.float64


def make(real):
    """All kernels for one precision."""
    if real in _cache: return _cache[real]
    T = core.types(real); R = real; vec3, vec4, mat33 = T.vec3, T.vec4, T.mat33
    A, NA = wp.array, wp.array(dtype=int)
    v3, sc = wp.array(dtype=vec3), wp.array(dtype=real)

    @wp.func
    def up(a: vec3): return wp.vec3d(D(a[0]), D(a[1]), D(a[2]))

    @wp.func
    def down(a: wp.vec3d): return vec3(R(a[0]), R(a[1]), R(a[2]))

    @wp.func
    def spinq(a: wp.vec3d):
        """Quaternion of the rotation vector a."""
        t2 = wp.dot(a, a)
        if t2 < D(1e-8):
            s = D(0.5) - t2 / D(48.0); c = D(1.0) - t2 / D(8.0)
        else:
            t = wp.sqrt(t2); s = wp.sin(D(0.5) * t) / t; c = wp.cos(D(0.5) * t)
        return wp.quatd(a[0] * s, a[1] * s, a[2] * s, c)

    # ---- bodies: Rbe2 and Rbody share the slave side
    @wp.kernel(module="unique")
    def body_gather(ids: NA, node: NA, body: NA, master: NA, r0: A(dtype=wp.vec3d), q: A(dtype=wp.quatd), rot: NA,
                    f: v3, mo: v3, k: sc, kr: sc, fs: v3, want_k: int):
        i = ids[wp.tid()]; s = node[i]; b = body[i]; m = master[b]
        r = down(wp.quat_rotate(q[b], r0[i])); F = f[s]; M = wp.cross(r, F)
        if rot[s] == 1: M = M + mo[s]
        f[m] += F; mo[m] += M; fs[i] = F
        if want_k == 1:
            k[m] += k[s]; kr[m] += kr[s] + wp.dot(r, r) * k[s]
            k[s] = R(0.0); kr[s] = R(0.0)
        f[s] = vec3(); mo[s] = vec3()

    @wp.kernel(module="unique")
    def body_turn(ids: NA, master: NA, w: v3, q: A(dtype=wp.quatd), qp: A(dtype=wp.quatd), dt: D):
        b = ids[wp.tid()]; qp[b] = q[b]
        q[b] = wp.normalize(spinq(up(w[master[b]]) * dt) * q[b])

    @wp.kernel(module="unique")
    def body_scatter(ids: NA, node: NA, body: NA, master: NA, r0: A(dtype=wp.vec3d), q: A(dtype=wp.quatd), qp: A(dtype=wp.quatd), rot: NA,
                     v: v3, w: v3, dt: D):
        i = ids[wp.tid()]; s = node[i]; b = body[i]; m = master[b]
        v[s] = v[m] + down((wp.quat_rotate(q[b], r0[i]) - wp.quat_rotate(qp[b], r0[i])) / dt)   # lands exactly on the turned offset
        if rot[s] == 1: w[s] = w[m]

    # ---- Rbody: angular momentum L is kept, spin is found at the middle of the step
    @wp.func
    def omega(q: wp.quatd, J: wp.mat33d, L: wp.vec3d):
        return wp.quat_rotate(q, wp.mul(wp.inverse(J), wp.quat_rotate_inv(q, L)))

    @wp.kernel(module="unique")
    def rbody_spin(ids: NA, master: NA, q: A(dtype=wp.quatd), J0: A(dtype=wp.mat33d), j0: A(dtype=D), wd: A(dtype=wp.vec3d), wold: v3,
                   j: sc, w: v3, mo: v3, dtp: D, dtv: D, dt: D):
        b = ids[wp.tid()]; m = master[b]
        o = wd[b]; s = up(wold[b])
        if wp.length(o - s) > D(1e-6) * wp.length(o): o = s                          # someone else changed the spin: use it
        add = wp.max(D(0.0), D(j[m]) - j0[b]); J = J0[b] + wp.diag(wp.vec3d(add, add, add))   # inertia added by the time step control
        qh = wp.normalize(spinq(o * (D(-0.5) * dtp)) * q[b])
        L = wp.quat_rotate(qh, wp.mul(J, wp.quat_rotate_inv(qh, o))) + up(mo[m]) * dtv
        n = o
        for it in range(6): n = omega(wp.normalize(spinq(n * (D(0.5) * dt)) * q[b]), J, L)
        wd[b] = n; w[m] = down(n)

    @wp.kernel(module="unique")
    def keep_spin(ids: NA, master: NA, w: v3, wold: v3, f: v3, mo: v3, fb: v3, mb: v3):
        b = ids[wp.tid()]; m = master[b]; wold[b] = w[m]; fb[b] = f[m]; mb[b] = mo[m]

    # ---- ties and mid nodes
    @wp.func
    def seg(s: int, m: wp.vec4i, h: vec4, x0: v3, u: v3):
        """Offset of the slave from its point on the segment."""
        d = vec3()
        for a in range(4):
            if m[a] >= 0: d = d + ((x0[s] - x0[m[a]]) + (u[s] - u[m[a]])) * h[a]
        return d

    @wp.func
    def arm(a: int, m: wp.vec4i, x0: v3, u: v3):
        """Node a of the segment from its centroid."""
        r = vec3(); n = R(3.0)
        if m[3] >= 0: n = R(4.0)
        for b in range(4):
            if m[b] >= 0: r = r + ((x0[m[a]] - x0[m[b]]) + (u[m[a]] - u[m[b]]))
        return r / n

    @wp.func
    def spin_inv(kind: int, m: wp.vec4i, x0: v3, u: v3):
        """Inverse of J = sum(|r|^2 I - r r^T): turns sum(r x v) into the least-squares spin of the segment."""
        tr = R(0.0); J = mat33()
        for a in range(4):
            if m[a] >= 0:
                r = arm(a, m, x0, u); J = J - wp.outer(r, r); tr = tr + wp.dot(r, r)
        I = wp.identity(n=3, dtype=real)
        if kind == 2:                                                               # needle-shaped segment: no spin about its long axis
            e = (x0[m[1]] - x0[m[0]]) + (u[m[1]] - u[m[0]]); g = (x0[m[2]] - x0[m[0]]) + (u[m[2]] - u[m[0]])
            if wp.dot(g, g) > wp.dot(e, e): e = g
            e = wp.normalize(e); return (I - wp.outer(e, e)) * (R(1.0) / tr)
        s = R(1.0) / tr                                                             # scaled, so single precision has no trouble with mm^6
        return wp.inverse((J + I * tr) * s) * s

    @wp.func
    def top(B: mat33): return wp.max(R(0.0), wp.max(B[0, 0], wp.max(B[1, 1], B[2, 2])))

    @wp.kernel(module="unique")
    def tie_gather(ids: NA, node: NA, mas: A(dtype=wp.vec4i), h: A(dtype=vec4), kind: NA, rot: NA, x0: v3, u: v3,
                   f: v3, mo: v3, k: sc, kr: sc, fs: v3, want_k: int):
        i = ids[wp.tid()]; s = node[i]; m = mas[i]; g = h[i]
        if kind[i] < 0: return                                                      # torn, see erosion.py
        F = f[s]; fs[i] = F
        M = vec3(); K = R(0.0); KR = R(0.0)
        if rot[s] == 1: M = mo[s]
        if want_k == 1:
            K = k[s]; k[s] = R(0.0); KR = kr[s] * R(rot[s]); kr[s] = R(0.0)
        if kind[i] == 3:                                                            # mid node between two corners
            for a in range(2):
                f[m[a]] += F * R(0.5)
                if want_k == 1: k[m[a]] += K * R(0.5)
        else:
            d = seg(s, m, g, x0, u); M = M + wp.cross(d, F)
            if kind[i] == 0:                                                        # shares; moments only where a master can turn
                for a in range(4):
                    if m[a] >= 0:
                        f[m[a]] += F * g[a]
                        if rot[m[a]] == 1: mo[m[a]] += M * g[a]
                        if want_k == 1:
                            k[m[a]] += wp.abs(g[a]) * K
                            if rot[m[a]] == 1: kr[m[a]] += wp.abs(g[a]) * (KR + wp.dot(d, d) * K)
            else:                                                                   # solid under Spotflag 27: moment as forces
                B = spin_inv(kind[i], m, x0, u); t = wp.mul(B, M); w2 = top(B); c = wp.length(d) * wp.sqrt(w2)
                for a in range(4):
                    if m[a] >= 0:
                        f[m[a]] += F * g[a] + wp.cross(t, arm(a, m, x0, u))
                        if want_k == 1: k[m[a]] += K * (R(1.0) + c) * (wp.abs(g[a]) + c) + KR * w2
        f[s] = vec3(); mo[s] = vec3()

    @wp.kernel(module="unique")
    def tie_scatter(ids: NA, node: NA, mas: A(dtype=wp.vec4i), h: A(dtype=vec4), kind: NA, rot: NA, x0: v3, u: v3, v: v3, w: v3, dt: real):
        i = ids[wp.tid()]; s = node[i]; m = mas[i]; g = h[i]; V = vec3(); W = vec3()
        if kind[i] < 0: return
        for a in range(4):
            if m[a] >= 0: V = V + v[m[a]] * g[a]
        if kind[i] != 3:
            if kind[i] == 0:
                for a in range(4):
                    if m[a] >= 0:
                        if rot[m[a]] == 1: W = W + w[m[a]] * g[a]
            else:
                for a in range(4):
                    if m[a] >= 0: W = W + wp.cross(arm(a, m, x0, u), v[m[a]] - v[m[0]])
                W = wp.mul(spin_inv(kind[i], m, x0, u), W)
            t = wp.cross(W, seg(s, m, g, x0, u)); V = V + t + wp.cross(W, t) * (R(0.5) * dt)
        v[s] = V
        if rot[s] == 1: w[s] = W

    @wp.func
    def frame(m: wp.vec4i, x0: v3, u: v3):
        """Axes that turn with the segment (I2REP): columns e1, e2, normal."""
        a = arm(0, m, x0, u); b = arm(1, m, x0, u); c = arm(2, m, x0, u)
        if m[3] >= 0:
            e = arm(3, m, x0, u); p = b + c - a - e; n = wp.cross(p, c + e - a - b)
        else:
            p = b + c - a * R(2.0); n = wp.cross(b - a, c - a)
        p = wp.normalize(p); n = wp.normalize(n); q = wp.cross(n, p)
        return wp.matrix_from_cols(p, q, n)

    @wp.kernel(module="unique")
    def pen_first(node: NA, mas: A(dtype=wp.vec4i), h: A(dtype=vec4), x0: v3, u: v3, d0: v3):
        i = wp.tid(); m = mas[i]; d0[i] = wp.mul(wp.transpose(frame(m, x0, u)), seg(node[i], m, h[i], x0, u))

    @wp.kernel(module="unique")
    def pen_force(node: NA, mas: A(dtype=wp.vec4i), h: A(dtype=vec4), kind: NA, K: sc, C: sc, visc: sc, d0: v3, x0: v3, u: v3, v: v3,
                  f: v3, k: sc, fs: v3, e: sc, work: A(dtype=D), dt: real, want_k: int):
        i = wp.tid(); s = node[i]; m = mas[i]; g = h[i]
        E = frame(m, x0, u); d = seg(s, m, g, x0, u); at = wp.mul(E, d0[i]); dx = d - at
        B = spin_inv(kind[i], m, x0, u); W = vec3(); V = vec3()
        for a in range(4):
            if m[a] >= 0:
                W = W + wp.cross(arm(a, m, x0, u), v[m[a]] - v[s]); V = V + (v[s] - v[m[a]]) * g[a]
        V = V - wp.cross(wp.mul(B, W), at)
        F = dx * K[i] + V * C[i]                                                    # pulls the masters towards the slave
        e[i] = R(0.5) * K[i] * wp.dot(dx, dx); work[i] = work[i] + D(C[i] * wp.dot(V, V) * dt)
        t = wp.mul(B, wp.cross(d, F)); c = wp.length(d) * wp.sqrt(top(B)); fs[i] = -F
        f[s] -= F
        z = visc[i] + wp.sqrt(visc[i] * visc[i] + R(1.0) + c); S = K[i] * z * z
        if want_k == 1: k[s] += S
        for a in range(4):
            if m[a] >= 0:
                f[m[a]] += F * g[a] + wp.cross(t, arm(a, m, x0, u))
                if want_k == 1: k[m[a]] += S * (wp.abs(g[a]) + c)

    # ---- Rbe3: one thread per reference node
    @wp.func
    def cloud(o: int, a: int, b: int, node: NA, wt: sc, x0: v3, u: v3):
        c = vec3()
        for n in range(a, b): c = c + ((x0[node[n]] - x0[o]) + (u[node[n]] - u[o])) * wt[n]
        return c                                                                    # weighted centre, seen from the reference node

    @wp.func
    def cloud_inv(o: int, a: int, b: int, c: vec3, node: NA, wt: sc, x0: v3, u: v3):
        J = mat33(); tr = R(0.0)
        for n in range(a, b):
            r = ((x0[node[n]] - x0[o]) + (u[node[n]] - u[o])) - c; J = J - wp.outer(r, r) * wt[n]; tr = tr + wp.dot(r, r) * wt[n]
        s = R(1.0) / tr
        return wp.inverse((J + wp.identity(n=3, dtype=real) * tr) * s) * s

    @wp.kernel(module="unique")
    def rbe3_gather(ids: NA, ref: NA, ptr: NA, node: NA, wt: sc, rot: NA, x0: v3, u: v3, f: v3, mo: v3, k: sc, kr: sc, fs: v3, ms: v3, want_k: int):
        i = ids[wp.tid()]; o = ref[i]; a = ptr[i]; b = ptr[i + 1]; F = f[o]; M = vec3()
        if rot[o] == 1: M = mo[o]
        fs[i] = F; ms[i] = M
        c = cloud(o, a, b, node, wt, x0, u); B = cloud_inv(o, a, b, c, node, wt, x0, u); t = wp.mul(B, M - wp.cross(c, F))
        K = R(0.0); KR = R(0.0); q = R(0.0); l = wp.length(c); st = R(0.0); sg = R(0.0)
        if want_k == 1:
            K = k[o]; KR = kr[o] * R(rot[o])
            for y in range(3): q = wp.max(q, wp.abs(B[y, 0]) + wp.abs(B[y, 1]) + wp.abs(B[y, 2]))
            for n in range(a, b):
                g = wt[n] * wp.length(((x0[node[n]] - x0[o]) + (u[node[n]] - u[o])) - c) * q; sg = sg + g; st = st + wt[n] + g * l
        for n in range(a, b):
            j = node[n]; r = ((x0[j] - x0[o]) + (u[j] - u[o])) - c
            f[j] += (F + wp.cross(t, r)) * wt[n]
            if want_k == 1:
                g = wt[n] * wp.length(r) * q; k[j] += (wt[n] + g * l) * st * K + g * sg * KR
        f[o] = vec3(); mo[o] = vec3()
        if want_k == 1:
            k[o] = R(0.0); kr[o] = R(0.0)

    @wp.kernel(module="unique")
    def rbe3_scatter(ids: NA, ref: NA, ptr: NA, node: NA, wt: sc, rot: NA, x0: v3, u: v3, v: v3, w: v3, dt: real):
        i = ids[wp.tid()]; o = ref[i]; a = ptr[i]; b = ptr[i + 1]
        c = cloud(o, a, b, node, wt, x0, u); B = cloud_inv(o, a, b, c, node, wt, x0, u); v1 = v[node[a]]; V = vec3(); W = vec3()
        for n in range(a, b):
            j = node[n]; dv = v[j] - v1; V = V + dv * wt[n]
            W = W + wp.cross(((x0[j] - x0[o]) + (u[j] - u[o])) - c, dv) * wt[n]
        W = wp.mul(B, W); t = wp.cross(W, -c)
        v[o] = v1 + V + t + wp.cross(W, t) * (R(0.5) * dt)
        if rot[o] == 1: w[o] = W

    _cache[real] = NS(**{n: x for n, x in locals().items() if isinstance(x, wp.Kernel)})
    return _cache[real]


# --------------------------------------------------------------------------------------------------------------------- the shared chain
class _Chain:
    """Order of all constraints of one State, see the module text."""

    def __init__(s): s.parts, s.count, s.levels, s.linked, s.dtp = [], 0, 0, False, 0.0; s.tied_mass, s.lost = "oc", 0.0

    def last(s):
        s.count += 1
        if s.count < len(s.parts): return False
        s.count = 0; return True

    def add(s, p):
        if s.linked: raise ValueError("links: a State can be used for one Sim only")
        if any(type(q) is type(p) for q in s.parts): raise ValueError("links: two " + type(p).__name__ + " parts on one State")
        s.parts.append(p)

    def link(s, st):
        """Order of the constraints, then masses from the deepest level up."""
        d = s.parts[0].d; nn = st.nn
        s.rot_np = st.j_np > 0                                                                  # nodes that can turn: shells, springs, body masters
        for p in s.parts:
            if isinstance(p, _Bodies): s.rot_np[p.master] = True
        s.m0 = st.m_np.copy(); q = getattr(st, "is_mid", None); s.is_mid = q if q is not None and len(q) else None      # condensed mid nodes, solids.py
        s.ends = np.full((nn, 2), -1, np.int64) if s.is_mid is None else np.where(s.is_mid[:, None], _ends(d), -1); s.extra = np.zeros(nn)
        for p in s.parts: p.prepare(st, s)
        nc, mc, mn, sc, sn, who = 0, [], [], [], [], []
        for p in s.parts:
            c, a, b, e, g = p.graph(); p.base = nc
            mc.append(np.asarray(a) + nc); mn.append(b); sc.append(np.asarray(e) + nc); sn.append(g); who += [p.name] * c; nc += c
        mc, mn, sc, sn = (np.concatenate(x).astype(np.int64) for x in (mc, mn, sc, sn))
        o = np.argsort(sn, kind="stable"); two = np.flatnonzero(sn[o][1:] == sn[o][:-1])
        if len(two):
            a = o[two[0]]; b = o[two[0] + 1]
            raise ValueError(f"links: {len(two)} node(s) are slave of two constraints, first node {d.nid[sn[a]]}: {who[sc[a]]} and {who[sc[b]]}")
        bad = sn[st.fixed_np[sn] | (_bcs_nodes(d) & (_ends(d)[:, 0] < 0))[sn]]                  # mid nodes only follow their corners
        if len(bad): raise ValueError(f"links: {len(bad)} slave node(s) are also held by /BCS, first node {d.nid[bad[0]]}")
        lev, at = np.zeros(nc, np.int64), np.full(nn, -1, np.int64)
        for it in range(min(nc, 60) + 1):
            at[sn] = lev[sc]; new = np.zeros(nc, np.int64); np.maximum.at(new, mc, at[mn] + 1); same = (new == lev).all(); lev = new
            if same: break
        else: raise ValueError(f"links: constraints form a loop, one of them is {who[int(lev.argmax())]} with master node {d.nid[mn[mc == lev.argmax()][0]]}")
        s.levels = int(lev.max(initial=0)) + 1; s.linked = True
        s.rot = st.arr(s.rot_np.astype(np.int32), int)
        for p in s.parts: p.split(st, lev[p.base:], s)
        for l in reversed(range(s.levels)):
            for p in s.parts: p.masses(st, l)

    def give(s, st, n, m):
        """Slave mass m onto master nodes n. A condensed mid node gets heavier relative to its corners; with tied_mass="kept" the corners get the
        mass as well. OpenCourant leaves them without it ("oc"), so that part (s.lost) has no inertia in rigid motion."""
        c = s.ends[n]; q = c[:, 0] >= 0
        np.add.at(st.m_np, n[~q], m[~q]); np.add.at(s.extra, n[q], m[q])
        if s.tied_mass == "kept": np.add.at(st.m_np, c[q], .5 * m[q, None])
        else: s.lost += m[q].sum()

    def drop(s, st, n):
        """Before a rigid body collects its slaves n: OpenCourant's starter weighs it without the mass that ties have put on them."""
        if s.tied_mass == "oc": e = np.maximum(st.m_np[n] - s.m0[n], 0); st.m_np[n] -= e; s.lost += e.sum()

    def start(s, st):
        k = np.flatnonzero(s.extra)
        if len(k): m, mi = st.m.numpy(), st.mi.numpy(); k = k[mi[k] > 0]; m[k] += s.extra[k]; mi[k] = 1 / m[k]; st.m.assign(m); st.mi.assign(mi)

    def gather(s, st):
        for l in reversed(range(s.levels)):
            for p in s.parts: p.up(st, l, s)

    def scatter(s, st):
        for l in range(s.levels):
            for p in s.parts: p.down(st, l, s)
        s.dtp = st.dt


class _Link(core.Part):
    """A part that takes its turn in the chain. `work` tells if the deck has such a block."""
    work = False
    def __init__(s, deck, st): s.d = deck; s.chain = None
    def mass(s, st):
        if s.work:
            if not hasattr(st, "_links"): st._links = _Chain()
            s.chain = st._links; s.chain.add(s); s.K = make(st.real)
    def link(s, st):
        if s.work and s.chain.last(): s.chain.link(st)
    def start(s, st):
        if s.work and s.chain.last(): s.chain.start(st)
    def gather(s, st, t, dt):
        if s.work and s.chain.last(): s.chain.gather(st)
    def scatter(s, st, t, dt):
        if s.work and s.chain.last(): s.chain.scatter(st)
    def prepare(s, st, chain): pass


def _by_level(st, lev, n):
    """One device index list per level (None where a level has nothing)."""
    out = []
    for l in range(n):
        a = np.flatnonzero(lev == l); out.append(st.arr(a.astype(np.int32), int) if len(a) else None)
    return out


class _Bodies(_Link):
    """Slave side shared by Rbe2 and Rbody: s.master (body -> node), s.node and s.body (slave -> node, body)."""

    def lists(s, bodies):
        g = [np.unique(s.d.grnod[b.gr]) for b in bodies]
        s.master = np.array([b.master for b in bodies], np.int32); s.ids = [b.id for b in bodies]
        g = [a[a != b.master] for a, b in zip(g, bodies)]
        for a, b in zip(g, bodies):
            if not len(a): raise ValueError(f"{s.name} {b.id} has no slave nodes")
        s.node = np.concatenate(g).astype(np.int32); s.body = np.repeat(np.arange(len(g)), [len(a) for a in g]).astype(np.int32)
        s.work = True

    def graph(s): return len(s.master), np.arange(len(s.master)), s.master, s.body, s.node

    def split(s, st, lev, chain):
        lev = lev[:len(s.master)]; n = chain.levels; s.lev = lev; s.slev = lev[s.body]
        s.b_ids, s.s_ids = _by_level(st, lev, n), _by_level(st, s.slev, n)
        s.r0_np = np.zeros((len(s.node), 3))

    def start(s, st):
        super().start(st)
        if not s.work: return
        T = st.T; i = lambda a: st.arr(a, int)
        s.a_master, s.a_node, s.a_body = i(s.master), i(s.node), i(s.body); s.r0 = st.arr(s.r0_np, wp.vec3d)
        q = np.tile([0., 0., 0., 1.], (len(s.master), 1)); s.q, s.qp = st.arr(q, wp.quatd), st.arr(q, wp.quatd); s.fs = st.zeros(len(s.node), T.vec3)

    def up(s, st, l, ch):
        if s.s_ids[l] is None: return
        wp.launch(s.K.body_gather, len(s.s_ids[l]), [s.s_ids[l], s.a_node, s.a_body, s.a_master, s.r0, s.q, ch.rot, st.f, st.mo, st.k, st.kr, s.fs, int(st.want_k)], device=st.device)

    def down(s, st, l, ch):
        if s.s_ids[l] is None: return
        wp.launch(s.K.body_turn, len(s.b_ids[l]), [s.b_ids[l], s.a_master, st.w, s.q, s.qp, D(st.dt)], device=st.device)
        wp.launch(s.K.body_scatter, len(s.s_ids[l]), [s.s_ids[l], s.a_node, s.a_body, s.a_master, s.r0, s.q, s.qp, ch.rot, st.v, st.w, D(st.dt)], device=st.device)


class Rbe2(_Bodies):
    """/RBE2 with all six directions tied. The slaves' mass sits in the master node, as in OpenCourant, so a body turns about its master."""
    name = "rbe2"

    def __init__(s, deck, st):
        super().__init__(deck, st)
        for b in deck.rbe2:
            if (b.tr, b.rot) not in (("111", "111"), ("000", "000")) or b.skew: raise ValueError(f"RBE2 {b.id}: only 111 111 without skew")
        if deck.rbe2: s.lists(deck.rbe2)

    def masses(s, st, l):
        k = np.flatnonzero(s.slev == l)
        if not len(k): return
        n, m = s.node[k], s.master[s.body[k]]; s.chain.drop(st, n); r = st.X[n] - st.X[m]; s.r0_np[k] = r
        np.add.at(st.j_np, m, st.j_np[n] + 2 * st.m_np[n] * (r * r).sum(1)); np.add.at(st.m_np, m, st.m_np[n])
        st.m_np[n] = 0; st.j_np[n] = 0


class Rbody(_Bodies):
    """/RBODY with the defaults (Icog 1, Ispher 2). The master, a free node that may carry a spring, is moved to the centre of gravity."""
    name = "rbody"

    def __init__(s, deck, st):
        super().__init__(deck, st)
        for b in deck.rbody:
            if b.sensor or b.icog not in (0, 1) or b.ispher not in (0, 2) or b.mass or any(b.J) or any(b.Jx):
                raise ValueError(f"RBODY {b.id}: sensor, added mass or inertia, Icog other than 1 or Ispher other than 2 not supported")
        if deck.rbody: s.lists(deck.rbody)

    def prepare(s, st, chain):
        held = _bcs_nodes(s.d); bad = [i for i, m in zip(s.ids, s.master) if held[m] or st.fixed_np[m]]
        if bad: raise ValueError(f"RBODY {bad}: held master node not supported")

    def split(s, st, lev, chain):
        super().split(st, lev, chain)
        allsl = np.concatenate([p.graph()[4] for p in chain.parts]); bad = np.isin(s.master, allsl)
        if bad.any(): raise ValueError(f"RBODY {np.array(s.ids)[bad]}: its master is the slave of another constraint")
        n = len(s.master); s.J0_np, s.j0_np, s.w0_np = np.zeros((n, 3, 3)), np.zeros(n), np.zeros((n, 3))

    def masses(s, st, l):
        for b in np.flatnonzero(s.lev == l):                                                    # ten bodies in the real deck
            k = np.flatnonzero(s.body == b); n = np.r_[s.master[b], s.node[k]]; s.chain.drop(st, n); m = st.m_np[n]; M = m.sum()
            if M <= 0: raise ValueError(f"RBODY {s.ids[b]} has no mass")
            X = st.X[n] - st.X[n[1]]; c = (m[:, None] * X).sum(0) / M; r = X - c
            J = np.eye(3) * ((m * (r * r).sum(1)).sum() + st.j_np[n].sum()) - np.einsum("i,ij,ik", m, r, r)
            e, Q = np.linalg.eigh(J); e = np.where(e < 1e-3 * e[2], e + 0.1 * e[2], e); J = Q @ np.diag(e) @ Q.T      # INIRBY
            v = (m[:, None] * st.v_np[n]).sum(0) / M
            s.w0_np[b] = np.linalg.solve(J, (m[:, None] * np.cross(r, st.v_np[n] - v)).sum(0))
            st.X[n[0]] = st.X[n[1]] + c; st.v_np[n[0]] = v; st.m_np[n] = 0; st.j_np[n] = 0; st.m_np[n[0]] = M; st.j_np[n[0]] = e[0]
            s.J0_np[b] = J; s.j0_np[b] = e[0]; s.r0_np[k] = r[1:]
        if l == 0: st.x0.assign(st.X.astype(st.T.np))

    def start(s, st):
        super().start(st)
        if not s.work: return
        n = len(s.master); s.J0, s.j0 = st.arr(s.J0_np, wp.mat33d), st.arr(s.j0_np.astype(st.T.np).astype(float), D)
        s.wd, s.wold, s.fb, s.mb = st.arr(s.w0_np, wp.vec3d), st.zeros(n, st.T.vec3), st.zeros(n, st.T.vec3), st.zeros(n, st.T.vec3)
        if s.w0_np.any():
            w = st.w.numpy(); w[s.master] = s.w0_np; st.w.assign(w)

    def up(s, st, l, ch):
        super().up(st, l, ch)
        if s.b_ids[l] is not None: wp.launch(s.K.keep_spin, len(s.b_ids[l]), [s.b_ids[l], s.a_master, st.w, s.wold, st.f, st.mo, s.fb, s.mb], device=st.device)

    def down(s, st, l, ch):
        if s.b_ids[l] is None: return
        wp.launch(s.K.rbody_spin, len(s.b_ids[l]), [s.b_ids[l], s.a_master, s.q, s.J0, s.j0, s.wd, s.wold, st.j, st.w, st.mo, D(ch.dtp), D(st.dtv), D(st.dt)], device=st.device)
        super().down(st, l, ch)

    def record(s, st, t):
        """Resultant force and moment on each body, N and N mm."""
        if not s.work: return {}
        F, M = np.linalg.norm(s.fb.numpy(), axis=1), np.linalg.norm(s.mb.numpy(), axis=1)
        return {**{f"rbody{i}_F": float(a) for i, a in zip(s.ids, F)}, **{f"rbody{i}_M": float(a) for i, a in zip(s.ids, M)}}


class Rbe3(_Link):
    """/RBE3: the reference node follows the weighted mean motion of its nodes (translations only, I_modif and Iform default)."""
    name = "rbe3"

    def __init__(s, deck, st):
        super().__init__(deck, st)
        if not deck.rbe3: return
        ref, ptr, node, wt = [], [0], [], []
        for q in deck.rbe3:
            if q.imod not in (0, 1) or q.ref_tr != "111" or q.ref_rot != "111": raise ValueError(f"RBE3 {q.id}: only 111 111 with I_modif 0 or 1")
            n, w = [], []
            for z in q.sets:
                if z.tr not in ("111",) or z.rot not in ("000", "0", "") or z.skew: raise ValueError(f"RBE3 {q.id}: only sets with translations and no skew")
                a = np.unique(s.d.grnod[z.gr]); n.append(a); w.append(np.full(len(a), z.w or 1.0))
            n, w = np.concatenate(n), np.concatenate(w); r = st.X[n] - np.average(st.X[n], axis=0, weights=w)
            e = np.linalg.eigvalsh(np.eye(3) * (w * (r * r).sum(1)).sum() - np.einsum("i,ij,ik", w, r, r))
            if e[0] < 1e-6 * e[2]: raise ValueError(f"RBE3 {q.id}: its nodes lie on a line")
            ref.append(q.ref); node.append(n); wt.append(w / w.sum()); ptr.append(ptr[-1] + len(n))
        s.ids = [q.id for q in deck.rbe3]; s.ref, s.ptr, s.node, s.wt = np.array(ref, np.int32), np.array(ptr, np.int32), np.concatenate(node).astype(np.int32), np.concatenate(wt)
        s.owner = np.repeat(np.arange(len(ref)), np.diff(s.ptr)); s.work = True

    def graph(s): n = len(s.ref); return n, s.owner, s.node, np.arange(n), s.ref

    def prepare(s, st, chain):
        if (chain.ends[s.node] >= 0).any(): raise ValueError("RBE3: condensed mid nodes of TETRA10 among its nodes (OpenCourant refuses this with Itetra10 = 2)")

    def split(s, st, lev, chain): s.lev = lev[:len(s.ref)]; s.r_ids = _by_level(st, s.lev, chain.levels)

    def masses(s, st, l):
        for i in np.flatnonzero(s.lev == l):
            a = slice(s.ptr[i], s.ptr[i + 1]); n, w, o = s.node[a], s.wt[a], s.ref[i]; r = st.X[n] - w @ st.X[n]
            B = np.linalg.inv(np.eye(3) * (w * (r * r).sum(1)).sum() - np.einsum("i,ij,ik", w, r, r))
            G = w[:, None] * sum(np.cross(e, r) for e in B.T)                                   # force on each node from a unit moment about all three axes
            s.chain.give(st, n, w * st.m_np[o] + abs(G).sum(1) * st.j_np[o] / 3)                # RBE3T1; the inertia term mixes units there too
            st.m_np[o] = 0; st.j_np[o] = 0

    def start(s, st):
        super().start(st)
        if not s.work: return
        i = lambda a: st.arr(a, int); s.a_ref, s.a_ptr, s.a_node, s.a_wt = i(s.ref), i(s.ptr), i(s.node), st.arr(s.wt, st.real)
        s.fs, s.ms = st.zeros(len(s.ref), st.T.vec3), st.zeros(len(s.ref), st.T.vec3)

    def up(s, st, l, ch):
        if s.r_ids[l] is None: return
        wp.launch(s.K.rbe3_gather, len(s.r_ids[l]), [s.r_ids[l], s.a_ref, s.a_ptr, s.a_node, s.a_wt, ch.rot, st.x0, st.u, st.f, st.mo, st.k, st.kr, s.fs, s.ms, int(st.want_k)], device=st.device)

    def down(s, st, l, ch):
        if s.r_ids[l] is None: return
        wp.launch(s.K.rbe3_scatter, len(s.r_ids[l]), [s.r_ids[l], s.a_ref, s.a_ptr, s.a_node, s.a_wt, ch.rot, st.x0, st.u, st.v, st.w, st.real(st.dt)], device=st.device)

    def record(s, st, t):
        if not s.work: return {}
        return {f"rbe3{i}_F": float(a) for i, a in zip(s.ids, np.linalg.norm(s.fs.numpy(), axis=1))}


# --------------------------------------------------------------------------------------------------------------------- search for ties
def _tri(P, A, B, C):
    """I2BAR3: plane-projection weights of B and C, distance to the triangle, and the place on edge if outside."""
    n = np.cross(B - A, C - A); s2 = np.maximum(1e-20, np.linalg.norm(n, axis=1)); n = n / s2[:, None]
    dot = lambda a, b: np.einsum("ij,ij->i", a, b)
    p = dot(n, P - A); Q = P - n * p[:, None]
    lb = dot(n, np.cross(C - Q, A - Q)) / s2; lc = dot(n, np.cross(A - Q, B - Q)) / s2
    c1 = 1 - lb - lc < 0; c2 = ~c1 & (lb < 0); c3 = ~c1 & ~c2 & (lc < 0); dist = np.abs(p); al = np.zeros(len(p))
    for c, a, b in ((c1, B, C), (c2, C, A), (c3, A, B)):
        if c.any(): d, t = _sub_edge(P, a, b, c); dist[c] = d; al[c] = t
    return lb, lc, dist, al, c2, c3


def _sub_edge(P, a, b, c):
    P, a, b = P[c], a[c], b[c]; e = b - a; t = np.clip(np.einsum("ij,ij->i", P - a, e) / np.maximum(1e-20, np.einsum("ij,ij->i", e, e)), 0, 1)
    return np.linalg.norm(P - a - e * t[:, None], axis=1), t


def _shape(st_):
    s, t = st_[:, 0], st_[:, 1]; return np.stack([(1 - t) * (1 - s), (1 - t) * (1 + s), (1 + t) * (1 + s), (1 + t) * (1 - s)], 1) / 4


def search(X, slaves, segs, dsearch, spot, ignore=1, chunk=2_000_000):
    """Nearest main segment of every slave node, as OpenCourant's starter finds it. segs (n,4), last column -1 for a triangle.
    Returns keep (index into slaves), seg, h (n,4) force shares, h2 (n,4) mass shares, dist, st (n,2) as in the starter listing."""
    segs = np.asarray(segs); slaves = np.asarray(slaves); tri = segs[:, 3] < 0; P4 = X[np.where(segs < 0, segs[:, 2:3], segs)]
    if dsearch <= 0:
        e = P4 - np.roll(P4, -1, 1); dsearch = float(np.sqrt((e * e).sum(2).sum(1).mean() / 4))
    lo, hi = P4.min(1), P4.max(1); S = X[slaves]; sl, sh = S.min(0) - dsearch, S.max(0) + dsearch
    near = np.flatnonzero(((lo <= sh) & (hi >= sl)).all(1)); half = np.linalg.norm(hi - lo, axis=1) / 2; mid = (lo + hi) / 2
    best = NS(d=np.full(len(slaves), np.inf), a=np.full(len(slaves), np.inf), seg=np.full(len(slaves), -1), st=np.zeros((len(slaves), 2)))
    if len(near):
        size = np.floor(np.log2(np.maximum(half[near], 1e-3 * half[near].max()))).astype(int); ts = cKDTree(S)
        for z in np.unique(size):                                                               # one tree per segment size
            g = near[size == z]; rad = half[g].max() + dsearch * np.sqrt(3)
            for q in range(0, len(g), 200_000):
                gq = g[q:q + 200_000]; pr = cKDTree(mid[gq]).sparse_distance_matrix(ts, rad, output_type="coo_matrix"); e, n = gq[pr.row], pr.col
                ok = ((S[n] >= lo[e] - dsearch) & (S[n] <= hi[e] + dsearch)).all(1) & (segs[e] != slaves[n, None]).all(1); e, n = e[ok], n[ok]
                for c in range(0, len(e), chunk): _rank(S, P4, tri, e[c:c + chunk], n[c:c + chunk], dsearch, spot, ignore, best)
    ok = best.seg >= 0; t = tri[np.maximum(best.seg, 0)]; s_, t_ = best.st.T
    if spot == 27: ok &= np.where(t, (s_ >= -.25) & (t_ >= -.25) & (s_ + t_ <= 1.25), (abs(best.st) <= 1.5).all(1))
    if ignore == 0 and not ok.all(): raise ValueError(f"TYPE2: {(~ok).sum()} slave nodes find no main segment (Ignore 0)")
    k = np.flatnonzero(ok); sg, xy, t = best.seg[k], best.st[k], t[k]; h = np.zeros((len(k), 4)); h2 = h.copy()
    h[~t] = _shape(xy[~t]); h2[~t] = _shape(np.clip(xy[~t], -1, 1))
    q = xy[t]
    if spot != 27: a = (1 - q[:, 1]) / 2; q = np.stack([a * (1 - q[:, 0]) / 2, a * (1 + q[:, 0]) / 2], 1)      # back to weights of nodes 1, 2
    h[t, 0], h[t, 1], h[t, 2] = q[:, 0], q[:, 1], 1 - q.sum(1)
    c = np.maximum(0, h[t]); h2[t] = c / c.sum(1, keepdims=True)
    return k, sg, h, h2, best.d[k], xy


def _rank(S, P4, tri, e, n, gap, spot, ignore, best):
    if not len(e): return
    P, Q = S[n], P4[e]; t = tri[e]; st = np.zeros((len(e), 2)); dist = np.full(len(e), np.inf)
    if t.any():
        lb, lc, d, _, _, _ = _tri(P[t], Q[t, 2], Q[t, 0], Q[t, 1]); dist[t] = d
        if spot == 27: st[t] = np.stack([lb, lc], 1)
        else:
            T = 1 - 2 * (lb + lc); s = np.where(T < 1 - 1e-10, (lc - lb) / np.where(abs(lb + lc) > 0, lb + lc, 1), np.where(lb < -1e-10, 2., np.where(lc < -1e-10, -2., 0.)))
            st[t] = np.stack([s, T], 1)
    f = ~t
    if f.any():
        Pf, Qf = P[f], Q[f]; X0 = Qf.mean(1); bd, bst = np.full(len(Pf), np.inf), np.zeros((len(Pf), 2))
        for a, (i, j) in enumerate(((0, 1), (1, 2), (2, 3), (3, 0))):
            lb, lc, d, al, c2, c3 = _tri(Pf, X0, Qf[:, i], Qf[:, j])
            lb, lc = np.where(c2, 0, np.where(c3, al, lb)), np.where(c2, 1 - al, np.where(c3, 0, lc))
            z = ((-lb + lc, -lb - lc), (lb + lc, -lb + lc), (lb - lc, lb + lc), (-lb - lc, lb - lc))[a]
            b = d < bd - 1e-12; bd[b] = d[b]; bst[b] = np.stack(z, 1)[b]
        dist[f] = bd; st[f] = bst
    ok = dist < gap
    if ignore >= 1 and spot != 27: ok &= (abs(st) < 1.5).all(1)
    if spot == 27: ok &= t | (abs(st) < 1.5).all(1)
    e, n, st, dist, t = e[ok], n[ok], st[ok], dist[ok], t[ok]
    if spot == 27: a = np.where(t, ((st - 1 / 3) ** 2).sum(1), (st ** 2).sum(1)) + 1e3 * np.where(t, (st.min(1) < -1e-9) | (st.sum(1) > 1 + 1e-9), (abs(st) > 1 + 1e-9).any(1))
    else: a = abs(st).max(1)
    dr = np.round(dist / gap, 9); a = np.round(a, 9); o = np.lexsort((e, a, dr, n)); first = np.r_[True, n[o][1:] != n[o][:-1]] if len(o) else o; o = o[first]
    e, n, st, dist, dr, a = e[o], n[o], st[o], dist[o], dr[o], a[o]
    bdr = np.where(np.isfinite(best.d[n]), np.round(best.d[n] / gap, 9), np.inf); w = (dr < bdr) | ((dr == bdr) & ((a < best.a[n]) | ((a == best.a[n]) & (e < best.seg[n]))))
    n, e, st, dist, a = n[w], e[w], st[w], dist[w], a[w]; best.d[n] = dist; best.a[n] = a; best.seg[n] = e; best.st[n] = st


def segments(d, parts):
    """Main segments of a tie: a TETRA10 face gives four small triangles over corners and mid nodes, as in OpenCourant; a TETRA4 face one;
    a shell its quad. Returns segs (n,4) with -1 for "no fourth node", the corner triangle each belongs to, and the number of triangles."""
    f = deckmod.outer_faces(d, parts); t, m = f.tri.astype(np.int64), f.mid.astype(np.int64); q = m[:, 0] >= 0; c, m = t[q], m[q]
    s = np.concatenate([t[~q]] + [np.stack(x, 1) for x in ((c[:, 0], m[:, 0], m[:, 2]), (c[:, 1], m[:, 1], m[:, 0]), (c[:, 2], m[:, 2], m[:, 1]), (m[:, 0], m[:, 1], m[:, 2]))])
    quad = f.quad.astype(np.int64); s = np.concatenate([np.c_[s, np.full(len(s), -1)], quad.reshape(-1, 4)]); face = np.concatenate([t[~q], c, c, c, c, np.full((len(quad), 3), -1)])
    return s, face, len(s) - len(quad)


def _ends(d):
    """mid node of a TETRA10 -> its two corners, -1 for all other nodes."""
    par = np.full((len(d.X), 2), -1, np.int64)
    for (a, b), m in deckmod.MIDS.items(): par[d.t10[:, m]] = d.t10[:, [a, b]]
    return par


def _bcs_nodes(d):
    a = np.zeros(len(d.X), bool)
    for b in d.bcs: a[d.grnod[b.gr]] = True
    return a


def stifint(d, X=None):
    """OpenCourant's nodal stiffness for interfaces (SBULK3, ASSTIFI): mean bulk modulus x (2 nodal volume)^(1/3), plus mean E t of the shells."""
    X = d.X if X is None else X; n = len(X); vol, bv, et, ns = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)
    for c, part in ((d.t10, d.t10_part), (d.t4, d.t4_part)):
        if not len(c): continue
        P = X[c[:, :4]]; V = abs(np.einsum("ij,ij->i", np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), P[:, 3] - P[:, 0])) / 6
        if c.shape[1] == 10: V = V / 4                                                          # the starter passes the volume of one Gauss point here (s10init3)
        bulk = np.zeros(max(d.parts) + 1)
        for p in np.unique(part): m = d.mats[d.parts[p].mat]; bulk[p] = m.E / 3 / (1 - 2 * m.nu)
        q = 3 / 14; w = np.array([q] * 4 + [1.] * 6) / (4 * q + 6) if c.shape[1] == 10 else np.full(4, .25)
        for a in range(c.shape[1]): vol += np.bincount(c[:, a], V * w[a], n); bv += np.bincount(c[:, a], V * w[a] * bulk[part], n)
    for p in np.unique(d.sh4_part):
        c = d.sh4[d.sh4_part == p].ravel(); q = d.parts[p]; pr = d.props[q.prop]; k = np.bincount(c, minlength=n); ns += k; et += k * d.mats[q.mat].E * pr.thick
    return bv / np.maximum(vol, 1e-30) * np.cbrt(2 * vol) + et / np.maximum(ns, 1)


class Tied(_Link):
    """/INTER/TYPE2 with Spotflag 0 (or 5) and 27.

    mid="auto": tied mid nodes of TETRA10 follow their two corners where the property has Itetra10 = 2, as in OpenCourant; "follow" or "tie"
    forces one way for all. tied_mass="oc" or "kept": see _Chain.give; "kept" is the better physics, "oc" matches OpenCourant.
    After `link`: s.count[id] = NS(slaves, found, tied, penalty, follow), s.follow_mid = nodes that follow corners,
    st._links.lost = tied slave mass without inertia, t.
    """
    name = "tied"
    TRIES = 5e-3                                                                                # RATIO of I2CIN_ROT27: needle-shaped segment

    def __init__(s, deck, st, mid="auto", tied_mass="oc"):
        super().__init__(deck, st)
        if mid not in ("auto", "tie", "follow") or tied_mass not in ("oc", "kept"): raise ValueError("Tied: mid or tied_mass")
        s.tied_mass = tied_mass
        s.mid = mid; s.ties = []; s.follow_mid = np.zeros(0, np.int64); s.np_ = 0; s.count = {}
        for t in deck.type2:
            if t.spotflag not in (0, 5, 27): raise ValueError(f"TYPE2 {t.id}: Spotflag {t.spotflag} not supported")
            if t.ignore > 1: raise ValueError(f"TYPE2 {t.id}: Ignore {t.ignore} not supported")
            if t.spotflag == 27 and t.istf not in (0, 2): raise ValueError(f"TYPE2 {t.id}: Istf {t.istf} not supported")
            segs, face, nt = segments(deck, deck.surf[t.surf].parts); sl = np.unique(deck.grnod[t.gr]); spot = 27 if t.spotflag == 27 else 0
            k, e, h, h2, dist, xy = search(deck.X, sl, segs, t.dsearch, spot, t.ignore)
            s.ties.append(NS(id=t.id, spot=spot, node=sl[k], mas=segs[e], shell=e >= nt, face=face[e], h=h, h2=h2, dist=dist, st=xy, n=len(sl),
                             stfac=t.stfac or 1.0, visc=t.visc or 0.05))
        s.work = any(len(t.node) for t in s.ties)

    def _mids(s):
        """mid node -> its two corners, for the TETRA10 whose tied mid nodes follow."""
        if s.mid == "tie" or not len(s.d.t10): return np.full((len(s.d.X), 2), -1, np.int64)
        if s.mid == "auto" and s.chain.is_mid is not None: return s.chain.ends
        par = _ends(s.d); d = s.d
        if s.mid == "auto": q = [p for p in np.unique(d.t10_part) if d.props[d.parts[p].prop].itetra10 != 2]; par[d.t10[np.isin(d.t10_part, q)][:, 4:]] = -1
        return par

    def prepare(s, st, chain):
        """Which slaves are tied, which follow corners, which get a penalty spring (ITAGSL2, INT2MODIF_ND)."""
        chain.tied_mass = s.tied_mass; nn = st.nn; par = s._mids(); is_mid = par[:, 0] >= 0; pen = _bcs_nodes(s.d) | st.fixed_np; seen = np.zeros(nn, int); t27 = [t for t in s.ties if t.spot == 27]
        for p in chain.parts:
            if p is not s:
                g = p.graph(); pen[g[4]] = True
                if p.name != "rbody": pen[g[2]] = True                                          # Rbe2 and Rbe3 masters
                else: pen[p.master] = True
        for t in t27:                                                                           # the same node on the same segment twice: keep the first
            key = np.c_[t.node, np.sort(t.mas, 1)]; t.key = key
        if len(t27) > 1:
            K = np.concatenate([t.key for t in t27]); _, first = np.unique(K, axis=0, return_index=True); keep = np.zeros(len(K), bool); keep[first] = True; o = 0
            for t in t27: s._cut(t, keep[o:o + len(t.node)]); o += len(keep[o:o + len(t.key)])
        zero = np.zeros(nn, bool)
        for t in s.ties:
            if t.spot == 27: seen[t.node] += 1
            else: zero[t.node] = True
        pen |= zero | (seen > 1)
        for t in s.ties: m = t.mas[t.mas >= 0]; pen[m] = True
        master27 = np.zeros(nn, bool); kin27 = np.zeros(nn, bool)
        for t in t27:
            here = np.zeros(nn, bool); here[t.node] = True; m = t.node[is_mid[t.node] & ~pen[t.node]]
            pen[m[~here[par[m]].all(1)]] = True; master27[t.mas[t.mas >= 0]] = True
        for t in t27: kin27[t.node[~pen[t.node]]] = True
        q = np.flatnonzero(is_mid & (pen | master27)); c = par[q].ravel(); pen[c[kin27[c]]] = True
        rows, fol = [], []
        for i, t in enumerate(s.ties):
            p = pen[t.node] if t.spot == 27 else np.zeros(len(t.node), bool); fm = is_mid[t.node] & ~p; fol.append(t.node[fm]); ok = ~fm
            rows.append(NS(tie=np.full(ok.sum(), i), node=t.node[ok], mas=t.mas[ok], seg=t.mas[ok].copy(), h=t.h[ok], h2=t.h2[ok], shell=t.shell[ok], face=t.face[ok], pen=p[ok], spot=np.full(ok.sum(), t.spot),
                           stfac=np.full(ok.sum(), t.stfac), visc=np.full(ok.sum(), t.visc)))
            s.count[t.id] = NS(slaves=t.n, found=len(t.node), tied=int((ok & ~p).sum()), penalty=int(p.sum()), follow=int(fm.sum()))
        r = NS(**{k: np.concatenate([getattr(x, k) for x in rows]) for k in vars(rows[0])}); s.follow_mid = f = np.unique(np.concatenate(fol))
        # a condensed mid node as master hands force to its corners after this chain; where such a corner is itself a slave, use the corner triangle instead
        sl = np.zeros(nn + 1, bool); sl[r.node[~r.pen]] = True; sl[f] = True
        for p in chain.parts:
            if p is not s: sl[p.graph()[4]] = True
        e = np.where(r.mas[:, :, None] >= 0, chain.ends[r.mas], -1); k = np.flatnonzero(sl[e].any((1, 2)) & ~r.pen); c = r.face[k]; m, e = r.mas[k][:, :3], e[k][:, :3]
        W = (m[:, :, None] == c[:, None]) + .5 * (e[:, :, None, :] == c[:, None, :, None]).any(3)
        for h in (r.h, r.h2): h[k, :3] = np.einsum("nij,ni->nj", W, h[k][:, :3])
        r.mas[k, :3] = c; s.on_corners = len(k)
        P = st.X[np.where(r.mas < 0, r.mas[:, 2:3], r.mas)]; e = np.roll(P, -1, 1) - P; area = np.linalg.norm(np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 1]), axis=1)
        t3 = r.mas[:, 3] < 0; area[t3] = np.linalg.norm(np.cross(P[t3, 1] - P[t3, 0], P[t3, 2] - P[t3, 0]), axis=1); needle = area < s.TRIES * (e * e).sum(2).max(1)
        r.kind = np.where((r.spot == 27) & (~r.shell | r.pen), np.where(needle, 2, 1), 0)
        s.pen = NS(**{k: v[r.pen] for k, v in vars(r).items()}); s.np_ = len(s.pen.node)
        if chain.rot_np[s.pen.node[s.pen.shell]].any(): raise ValueError("TYPE2 Spotflag 27: penalty tie of a node with rotation on a shell not supported")
        k = ~r.pen; nf = len(f); m2 = np.full((nf, 4), -1); m2[:, :2] = par[f]; h2 = np.zeros((nf, 4)); h2[:, :2] = .5
        s.tie = np.r_[r.tie[k], np.full(nf, -1)]; s.node = np.r_[r.node[k], f].astype(np.int32); s.mas = np.r_[r.mas[k], m2].astype(np.int32)
        s.seg = np.r_[r.seg[k], np.full((nf, 4), -1)]; s.own_m = np.zeros(len(s.node)); s.own_j = np.zeros(len(s.node))       # own mass, for a node whose tie tears
        s.h, s.h2, s.kind = np.r_[r.h[k], h2], np.r_[r.h2[k], h2], np.r_[r.kind[k], np.full(nf, 3)].astype(np.int32)

    def _cut(s, t, keep):
        for k in ("node", "mas", "shell", "face", "h", "h2", "dist", "st"): setattr(t, k, getattr(t, k)[keep])

    def graph(s):
        if not hasattr(s, "tie"): z = np.zeros(0, np.int64); return 0, z, z, z, z
        n = len(s.node); a, b = np.nonzero(s.mas >= 0); return n, a, s.mas[a, b], np.arange(n), s.node

    def split(s, st, lev, chain): s.rot_np = chain.rot_np; s.m0 = chain.m0; s.lev = lev[:len(s.node)]; s.t_ids = _by_level(st, s.lev, chain.levels)

    def masses(s, st, l):
        k = np.flatnonzero(s.lev == l)
        if not len(k): return
        n, m, h = s.node[k], s.mas[k], s.h2[k]; P = st.X[np.maximum(m, 0)]; d = st.X[n] - np.einsum("ij,ijk->ik", s.h[k], P); jj = st.j_np[n] + st.m_np[n] * (d * d).sum(1)
        s.own_m[k] = st.m_np[n]; s.own_j[k] = st.j_np[n]
        for a in range(4):
            q = m[:, a] >= 0; s.chain.give(st, m[q, a], h[q, a] * st.m_np[n[q]])
            q &= s.rot_np[np.maximum(m[:, a], 0)] & (s.kind[k] == 0); np.add.at(st.j_np, m[q, a], h[q, a] * jj[q])
        st.m_np[n] = 0; st.j_np[n] = 0

    def start(s, st):
        super().start(st)
        if not s.work: return
        T = st.T; i = lambda a: st.arr(a, int)
        if len(s.node): s.a_node, s.a_mas, s.a_h, s.a_kind, s.fs = i(s.node), st.arr(s.mas, wp.vec4i), st.arr(s.h, T.vec4), i(s.kind), st.zeros(len(s.node), T.vec3)
        p = s.pen; s.fsum = np.zeros(len(s.ties))
        if s.np_:
            si = stifint(s.d); m0 = s.m0 if s.chain.is_mid is None else np.where(s.chain.is_mid, st.m.numpy(), s.m0); q = p.mas >= 0; nm = q.sum(1); mm = np.where(q, p.mas, p.mas[:, :1])
            K = p.stfac * .5 * ((si[mm] * q).sum(1) / nm + si[p.node]); M = np.where(q, m0[mm], 1.); ms = m0[p.node]; bad = (M <= 0).any(1) | (ms <= 0)
            har = np.where(bad, 0, 1 / (1 / np.where(ms > 0, ms, 1) + (q / np.where(M > 0, M, 1)).sum(1))); n = s.np_; s.Kpen = K
            s.p = NS(node=i(p.node.astype(np.int32)), mas=st.arr(p.mas.astype(np.int32), wp.vec4i), h=st.arr(p.h, T.vec4), kind=i(p.kind.astype(np.int32)), K=st.arr(K, st.real), C=st.arr(p.visc * np.sqrt(2 * K * har), st.real),
                     visc=st.arr(p.visc, st.real), d0=st.zeros(n, T.vec3), fs=st.zeros(n, T.vec3), e=st.zeros(n, st.real), work=st.zeros(n, D))
            wp.launch(s.K.pen_first, n, [s.p.node, s.p.mas, s.p.h, st.x0, st.u, s.p.d0], device=st.device)

    def forces(s, st, t, dt):
        if not s.np_: return
        p = s.p; wp.launch(s.K.pen_force, s.np_, [p.node, p.mas, p.h, p.kind, p.K, p.C, p.visc, p.d0, st.x0, st.u, st.v, st.f, st.k, p.fs, p.e, p.work, st.real(dt), int(st.want_k)], device=st.device)

    def up(s, st, l, ch):
        if s.t_ids[l] is None: return
        wp.launch(s.K.tie_gather, len(s.t_ids[l]), [s.t_ids[l], s.a_node, s.a_mas, s.a_h, s.a_kind, ch.rot, st.x0, st.u, st.f, st.mo, st.k, st.kr, s.fs, int(st.want_k)], device=st.device)

    def down(s, st, l, ch):
        if s.t_ids[l] is None: return
        wp.launch(s.K.tie_scatter, len(s.t_ids[l]), [s.t_ids[l], s.a_node, s.a_mas, s.a_h, s.a_kind, ch.rot, st.x0, st.u, st.v, st.w, st.real(st.dt)], device=st.device)

    def energy(s, st):
        if not s.np_: return {}
        return {"tie": float(s.p.e.numpy().astype(float).sum()), "tie_damping": float(s.p.work.numpy().sum())}

    def record(s, st, t):
        """Resultant force of each tie on its main surface, N."""
        if not s.work: return {}
        F = np.zeros((len(s.ties), 3))
        if len(s.node): k = s.tie >= 0; np.add.at(F, s.tie[k], s.fs.numpy()[k])
        if s.np_: np.add.at(F, s.pen.tie, -s.p.fs.numpy())
        return {f"tie{x.id}_F": float(a) for x, a in zip(s.ties, np.linalg.norm(F, axis=1))}
