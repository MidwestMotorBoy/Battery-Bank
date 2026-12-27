"""Loads and supports: AddedMass, InitialVelocity, Held (/BCS), PointLoads (/CLOAD), Springs (TYPE8), Floor (/RWALL/PLANE)
and Damping (/DAMP/FREQUENCY_RANGE).

ORDER IN THE PART LIST: Damping first (it fills this step's coefficients in `forces`, the elements read them);
Floor, then Held, then the constraints (OpenCourant: wall, held nodes again, then slave velocities from masters).

HOW THE DAMPING WORKS (engine damping_range_solid.F90 / damping_range_shell.F90, starter damping_range_compute_param.F90)
It is not a nodal damping. Every integration point carries three Maxwell branches (spring + damper) next to the material.
Their stress is added to the material stress for the nodal forces only; it never enters the yield check or the stored stress.
Per branch j, with alpha_j and tau_j fitted to the wanted ratio over flo..fhi:
    S_j <- exp(-dt/tau_j) S_j + alpha_j exp(-dt/(2 tau_j)) dt et [ 2 G dev(D) + E tr(D) I ]        extra stress = S_1 + S_2 + S_3
D is the strain rate of the stress update, E and G are the material CARD values, and the volume part uses E, not the bulk
modulus (OpenCourant does so; copied). OpenCourant keeps deviator and pressure apart (21 numbers); both decay alike,
so one symmetric tensor per branch (18 numbers) is the same thing. The history is not rotated, as in OpenCourant.

solids.py and shells.py carry this inside their own kernels; tests/test_loads.py model shows that they give OpenCourant's ratios on the
same deck. The Damping part below is then not needed in a run; it is the documented reference and serves elements that have no copy.
What an element kernel does (module-level docs of `make` give the signatures):
  start()   s.slot = st.damp.slot(part ids) if hasattr(st, "damp") else all -1;  H = st.zeros(n_points, LK.mat36) for damped elements
  kernel    c = slot[e]; if c >= 0: H[p] = damp_solid(H[p], D, G, E, et, dec[c], gain[c]); sig_force = sig + damp_sum(H[p])
            with dec, gain = st.damp.dec, st.damp.gain. D = (xx, yy, zz, xy, yz, zx), shear as TENSOR components (half of gamma rate)
  et        solids LAW2: 1 always. LAW70: secant factor the law scales its trial stress with (incl. unloading factor).
            Shells LAW27 per layer: 1 while elastic, H/(H+E) in a step where the layer yields.
"""
from types import SimpleNamespace as NS
import numpy as np, warp as wp
import core

d3 = wp.vec3d
_mk = {}


# ---------------------------------------------------------------- frequency-range damping: parameters
def damping_range_params(cdamp, flo, fhi):
    """alpha[3], tau[3] of the Maxwell branches, as the starter computes them (0.965 is single precision there)."""
    if not (0 < flo < fhi): raise ValueError("DAMP/FREQUENCY_RANGE needs 0 < flo < fhi")
    f = np.array([flo, np.sqrt(flo * fhi), fhi]); fac = np.array([np.float32(.965), 1., np.float32(.965)], float)
    r = f[:, None] / f[None]; e = np.linalg.solve(4 * cdamp * r / (2 + 2 * r * r), cdamp * fac) * cdamp
    a = 8 * e ** 2 + 4 * e * np.sqrt(4 * e ** 2 + 1)
    return a, 1 / (np.sqrt(a + 1) * 2 * np.pi * f)


def damping_range_ratio(cdamp, flo, fhi, f, nu=None):
    """Damping ratio and frequency factor the branches give a freely decaying bar of undamped frequency f.
    nu None: extra modulus is E for all strains. nu given: uniaxial stress in the bar, with OpenCourant's E used for the volume part."""
    a, tau = damping_range_params(cdamp, flo, fhi); z, w = [], []
    for w0 in 2 * np.pi * np.atleast_1d(np.asarray(f, float)):
        s = complex(0, w0)
        for _ in range(200):                                          # s^2 + w0^2 Y(s) = 0 with Y = E*(s)/E
            g = np.sum(a * s * tau / (1 + s * tau))                   # relaxation part: 1 + g on G, and g E on the volume part
            if nu is None: Y = 1 + g
            else:
                G = (1 + g) / (2 * (1 + nu)); K = 1 / (3 * (1 - 2 * nu)) + g; Y = 9 * K * G / (3 * K + G)
            n = 1j * w0 * np.sqrt(Y); s = 0.5 * (s + n)
        z.append(-s.real / abs(s)); w.append(abs(s.imag) / w0)
    return np.array(z), np.array(w)


# ---------------------------------------------------------------- kernels
def make(real):
    """Kernels and functions for one precision. For the elements:
    mat36                                         history of one integration point: 3 branches x (xx, yy, zz, xy, yz, zx)
    damp_solid(H, D, G, E, et, dec, gain) -> H    D vec6 strain rate, tensor shear
    damp_shell(H, D, G, E, et, dec, gain) -> H    same in the shell's local axes; D[2] is ignored, the zz rate follows from S_zz = 0
    damp_sum(H) -> vec6                           extra stress of the point
    damp_work(H0, H1, D) -> real                  power per volume, times V dt = energy taken out (keep it apart from internal energy)"""
    if real in _mk: return _mk[real]
    T = core.types(real); R = real; vec3 = T.vec3; F = wp.float64
    vec6 = wp.types.vector(6, real); mat36 = wp.types.matrix((3, 6), real)

    # ---- damping
    @wp.func
    def damp_solid(H: mat36, D: vec6, G: real, E: real, et: real, dec: vec3, gain: vec3):
        tr = D[0] + D[1] + D[2]; g = R(2.0) * G * et; p = (E * et - g / R(3.0)) * tr
        q = vec6(g * D[0] + p, g * D[1] + p, g * D[2] + p, g * D[3], g * D[4], g * D[5]); O = H
        for j in range(3):
            for i in range(6):
                O[j, i] = H[j, i] - dec[j] * H[j, i] + gain[j] * q[i]
        return O

    @wp.func
    def damp_shell(H: mat36, D: vec6, G: real, E: real, et: real, dec: vec3, gain: vec3):
        a = H[0, 2] + H[1, 2] + H[2, 2] - dec[0] * H[0, 2] - dec[1] * H[1, 2] - dec[2] * H[2, 2]
        b = (gain[0] + gain[1] + gain[2]) * et; Q = D
        Q[2] = (-a + b * (R(2.0) / R(3.0) * G - E) * (D[0] + D[1])) / wp.max(b * (R(4.0) / R(3.0) * G + E), R(1.0e-20))
        return damp_solid(H, Q, G, E, et, dec, gain)

    @wp.func
    def damp_sum(H: mat36):
        s = vec6()
        for i in range(6): s[i] = H[0, i] + H[1, i] + H[2, i]
        return s

    @wp.func
    def damp_work(H0: mat36, H1: mat36, D: vec6):
        s = damp_sum(H0) + damp_sum(H1)
        return R(0.5) * (s[0] * D[0] + s[1] * D[1] + s[2] * D[2]) + s[3] * D[3] + s[4] * D[4] + s[5] * D[5]

    @wp.kernel(module="unique")
    def damp_coef(alpha: wp.array(dtype=d3), tau: wp.array(dtype=d3), dt: F, dec: wp.array(dtype=vec3), gain: wp.array(dtype=vec3)):
        c = wp.tid(); a = alpha[c]; q = tau[c]; o = vec3(); g = vec3()
        for j in range(3):
            o[j] = R(F(1.0) - wp.exp(-dt / q[j])); g[j] = R(a[j] * wp.exp(-dt / (F(2.0) * q[j])) * dt)
        dec[c] = o; gain[c] = g

    # ---- function tables: straight lines, extended beyond both ends with the end slopes, as OpenCourant does
    @wp.func
    def table(x: F, o: int, n: int, px: wp.array(dtype=F), py: wp.array(dtype=F)):
        if n == 1: return py[o]
        lo = int(0); hi = int(n - 1)
        while hi - lo > 1:
            m = (lo + hi) // 2
            if px[o + m] <= x: lo = m
            else: hi = m
        a = o + lo
        return py[a] + (x - px[a]) * (py[a + 1] - py[a]) / (px[a + 1] - px[a])

    @wp.func
    def load_at(t: F, tb: wp.vec4d, o: int, n: int, px: wp.array(dtype=F), py: wp.array(dtype=F)):
        # tb: start time, stop time, 1/time scale, force scale
        if t < tb[0] or t > tb[1]: return F(0.0)
        return tb[3] * table((t - tb[0]) * tb[2], o, n, px, py)

    @wp.kernel(module="unique")
    def cload(node: wp.array(dtype=int), dirn: wp.array(dtype=int), tb: wp.array(dtype=wp.vec4d), fn: wp.array(dtype=wp.vec2i),
              px: wp.array(dtype=F), py: wp.array(dtype=F), t: F, dt: F, v: wp.array(dtype=vec3), w: wp.array(dtype=vec3),
              f: wp.array(dtype=vec3), mo: wp.array(dtype=vec3), work: wp.array(dtype=F)):
        e = wp.tid(); i = node[e]; a = dirn[e]; F1 = load_at(t, tb[e], fn[e][0], fn[e][1], px, py)
        q = vec3(); k = a % 3; q[k] = R(F1); s = v[i][k]
        if a < 3: f[i] += q
        else: mo[i] += q; s = w[i][k]
        if dt > F(0.0): wp.atomic_add(work, 0, F(0.5) * (F1 + load_at(t - dt, tb[e], fn[e][0], fn[e][1], px, py)) * F(s) * dt)

    # ---- springs, all in float64
    @wp.func
    def stif(K: F, C: F, m2: F):
        # nodal stiffness for a step sqrt(2 m / k) that a spring with damper allows; m2 = twice the node's mass
        if C <= F(0.0): return K
        if K <= F(0.0): return F(4.0) * C * C / m2
        a = C + wp.sqrt(C * C + K * m2); return a * a / m2

    @wp.func
    def six(d: d3, r: d3, dv: d3, dw: d3, p: int, kc: wp.array2d(dtype=wp.vec4d), fn: wp.array2d(dtype=wp.vec2i),
            px: wp.array(dtype=F), py: wp.array(dtype=F)):
        O = wp.spatial_vectord()
        for j in range(6):
            q = kc[p, j]; g = fn[p, j]; x = d[j % 3]; s = dv[j % 3]
            if j > 2: x = r[j % 3]; s = dw[j % 3]
            if g[1] > 0: O[j] = q[2] * table(x * q[3], g[0], g[1], px, py) + q[1] * s
            else: O[j] = q[0] * x + q[1] * s
        return O

    @wp.func
    def slip(e: int, j: int, K: F, dx: F, fn: wp.vec2i, px: wp.array(dtype=F), py: wp.array(dtype=F), ep: wp.array2d(dtype=F), dp: wp.array2d(dtype=F)):
        # H = 1 as in redef3: elastic with K until the function's force is reached, then it slides; the function's abscissa is slip + force / K
        q = ep[e, j] + K * dx; s = F(1.0)
        if q < F(0.0): s = F(-1.0)
        y = table(s * dp[e, j] + q / K, fn[0], fn[1], px, py)
        if (q - y) * s > F(0.0): dp[e, j] = dp[e, j] + (q - y) * s / K; q = y
        ep[e, j] = q; return q

    @wp.kernel(module="unique")
    def spring(n: wp.array(dtype=wp.vec2i), prop: wp.array(dtype=int), kc: wp.array2d(dtype=wp.vec4d), fn: wp.array2d(dtype=wp.vec2i),
               hard: wp.array2d(dtype=int), ep: wp.array2d(dtype=F), dp: wp.array2d(dtype=F),
               lim: wp.array2d(dtype=F), t0: wp.array(dtype=F), reset: wp.array(dtype=int), px: wp.array(dtype=F), py: wp.array(dtype=F),
               u: wp.array(dtype=vec3), uc: wp.array(dtype=vec3), v: wp.array(dtype=vec3), w: wp.array(dtype=vec3),
               m: wp.array(dtype=real), jn: wp.array(dtype=real), t: F, dt: F, wantk: int, on: wp.array(dtype=int), ref: wp.array(dtype=d3),
               rot: wp.array(dtype=d3), old: wp.array(dtype=wp.spatial_vectord), en: wp.array(dtype=F),
               f: wp.array(dtype=vec3), mo: wp.array(dtype=vec3), k: wp.array(dtype=real), kr: wp.array(dtype=real)):
        e = wp.tid(); a = n[e][0]; b = n[e][1]; p = prop[e]
        dv = d3(v[b] - v[a]); dw = d3(w[b] - w[a])
        d = d3(u[b]) - d3(u[a]) - (d3(uc[b]) - d3(uc[a])); r = rot[e] + dw * dt
        live = t0[p] < F(0.0) or t > t0[p]
        if live and on[e] == 0:
            on[e] = 1
            if reset[p] == 1: ref[e] = d - dv * dt; r = dw * dt       # Isflag 2: length one step before activation is the free length
        rot[e] = r; d = d - ref[e]
        if live:
            if dt <= F(0.0): dv = d3(); dw = d3()
            Q = six(d, r, dv, dw, p, kc, fn, px, py); P = old[e]; W = F(0.0)
            for j in range(6):
                if hard[p, j] == 1:
                    q = dv[j % 3]
                    if j > 2: q = dw[j % 3]
                    Q[j] = slip(e, j, kc[p, j][0], q * dt, fn[p, j], px, py, ep, dp) + kc[p, j][1] * q
            for j in range(3): W = W + F(0.5) * dt * ((Q[j] + P[j]) * dv[j] + (Q[j + 3] + P[j + 3]) * dw[j])
            en[e] = en[e] + W; old[e] = Q
            A = vec3(R(Q[0]), R(Q[1]), R(Q[2])); B = vec3(R(Q[3]), R(Q[4]), R(Q[5]))
            f[a] += A; f[b] -= A; mo[a] += B; mo[b] -= B
            if wantk == 1:
                for s in range(2):
                    i = n[e][s]; m2 = F(2.0) * F(m[i]); j2 = F(2.0) * F(jn[i])
                    if m2 <= F(0.0): m2 = lim[p, 4]
                    if j2 <= F(0.0): j2 = lim[p, 5]
                    k[i] += R(stif(lim[p, 0], lim[p, 1], m2)); kr[i] += R(stif(lim[p, 2], lim[p, 3], j2))

    # ---- floor
    @wp.kernel(module="unique")
    def floor(node: wp.array(dtype=int), h0: wp.array(dtype=F), nrm: d3, slide: int, fric: real, dt: real, dtv: real,
              u: wp.array(dtype=vec3), uc: wp.array(dtype=vec3), m: wp.array(dtype=real), mi: wp.array(dtype=real), f: wp.array(dtype=vec3),
              v: wp.array(dtype=vec3), jn: wp.array(dtype=d3), jt: wp.array(dtype=d3), lost: wp.array(dtype=F)):
        i = node[wp.tid()]; V = v[i]; h = h0[wp.tid()] + wp.dot(d3(u[i]) - d3(uc[i]) + d3(V) * F(dt), nrm)
        if h > F(0.0): return
        n = vec3(R(nrm[0]), R(nrm[1]), R(nrm[2])); vn = wp.dot(V, n)
        if vn > R(0.0) or m[i] <= R(0.0) or mi[i] <= R(0.0): return
        N = n * vn; S = V - N; X = vec3()                             # X: tangential velocity taken away
        if slide == 1: X = S
        elif slide == 2:
            s = wp.length(S)
            if s <= -fric * vn: X = S
            else: X = S * (-fric * vn / s)
        W = V - N - X; v[i] = W; M = F(m[i]); O = V - f[i] * (mi[i] * dtv)          # O: velocity half a step ago
        wp.atomic_add(jn, 0, d3(N) * M); wp.atomic_add(jt, 0, d3(X) * M)
        wp.atomic_add(lost, 0, F(0.5) * M * wp.dot(d3(N), d3(O + W))); wp.atomic_add(lost, 1, F(0.5) * M * wp.dot(d3(X), d3(O + W)))

    # ---- held nodes
    @wp.kernel(module="unique")
    def hold(node: wp.array(dtype=int), tr: wp.array(dtype=vec3), ro: wp.array(dtype=vec3), v: wp.array(dtype=vec3), w: wp.array(dtype=vec3)):
        e = wp.tid(); i = node[e]; v[i] = wp.cw_mul(v[i], tr[e]); w[i] = wp.cw_mul(w[i], ro[e])

    _mk[real] = NS(vec6=vec6, mat36=mat36, damp_solid=damp_solid, damp_shell=damp_shell, damp_sum=damp_sum, damp_work=damp_work,
                   damp_coef=damp_coef, cload=cload, spring=spring, floor=floor, hold=hold)
    return _mk[real]


# ---------------------------------------------------------------- helpers
def _tables(d, ids, st):
    """All functions in one array pair; returns {id: (offset, count)} and the device arrays."""
    at, X, Y, o = {}, [], [], 0
    for i in sorted(set(ids)):
        if i not in d.funcs: raise ValueError(f"function {i} is not in the deck")
        a = d.funcs[i]
        if len(a) > 1 and (np.diff(a[:, 0]) <= 0).any(): raise ValueError(f"function {i}: abscissa must increase")
        at[i] = (o, len(a)); X.append(a[:, 0]); Y.append(a[:, 1]); o += len(a)
    c = lambda q: st.arr(np.concatenate(q) if q else np.zeros(1), wp.float64)
    return at, c(X), c(Y)


def _sensor(d, i):
    if i not in d.sensors: raise ValueError(f"sensor {i} is not in the deck")
    q = d.sensors[i]; return q.tdelay, q.tstop if q.tstop > 0 else 1e30


# ---------------------------------------------------------------- parts
class Damping(core.Part):
    """/DAMP/FREQUENCY_RANGE. Holds the branch parameters; the elements apply them (see the top of this file). Must be the first part.
    Refused: a start or stop time (OpenCourant ignores them for this type, so a deck that sets them would mislead).
    slot(part_ids): card index per element, -1 undamped; a later card wins, as in the starter. grpart 0 = all parts.
    sum_alpha(part_ids): how much the branches stiffen the element: OpenCourant raises c^2 by (4/3 G + E) et sum_alpha / rho for
    LAW70 in its time step, not for LAW2 and not for the layered shells."""
    name = "damping"

    def __init__(s, deck, st):
        s.card = {}; s.K = make(st.real); s.n = len(deck.damp); s.dec = s.gain = None
        for c, q in enumerate(deck.damp):
            if q.tstart > 0 or 0 < q.tstop < 1e20: raise ValueError("DAMP/FREQUENCY_RANGE with start or stop time")
            for p in (deck.grpart[q.grpart] if q.grpart else deck.parts): s.card[int(p)] = c
        if not s.n: return
        par = [damping_range_params(q.cdamp, q.flo, q.fhi) for q in deck.damp]
        s.alpha_np = np.array([a for a, _ in par]); s.tau_np = np.array([t for _, t in par])
        s.alpha, s.tau = st.arr(s.alpha_np, d3), st.arr(s.tau_np, d3)
        s.dec, s.gain = st.zeros(s.n, st.T.vec3), st.zeros(s.n, st.T.vec3); st.damp = s

    def slot(s, part_ids):
        u, i = np.unique(np.asarray(part_ids), return_inverse=True)
        return np.array([s.card.get(int(p), -1) for p in u], np.int32)[i] if len(u) else np.zeros(0, np.int32)

    def sum_alpha(s, part_ids):
        c = s.slot(part_ids); return np.where(c >= 0, s.alpha_np.sum(1)[c], 0.0) if s.n else np.zeros(len(c))

    def forces(s, st, t, dt):
        if s.n: core.launch(s.K.damp_coef, s.n, [s.alpha, s.tau, wp.float64(dt), s.dec, s.gain], st.device)


class AddedMass(core.Part):
    """/ADMAS/0 (this mass on every node) and /ADMAS/1 (this mass shared evenly by the nodes)."""
    name = "admas"

    def __init__(s, deck, st):
        s.todo = [(deck.grnod[q.gr], q.mass, q.type) for q in deck.admas]
        if any(q[2] not in (0, 1) for q in s.todo): raise ValueError("ADMAS type other than 0 and 1")

    def mass(s, st):
        for g, m, ty in s.todo:
            if len(g): np.add.at(st.m_np, g, m if ty == 0 else m / len(g))


class InitialVelocity(core.Part):
    """/INIVEL/TRA. A later card overwrites an earlier one."""
    name = "inivel"

    def __init__(s, deck, st): s.todo = [(deck.grnod[q.gr], q.v) for q in deck.inivel]

    def mass(s, st):
        for g, v in s.todo: st.v_np[g] = v


class Held(core.Part):
    """/BCS in global axes, any of the six directions; several cards on a node add up. Zeroes the velocities after the update, like
    OpenCourant's zeroed accelerations for a node at rest (a held direction with an initial velocity starts from 0 here).
    All six held: st.fixed_np from mass(). Three translations held: also 1/m = 0 and st.fixed_np, but only from start() on,
    because freeze() would stop the rotation of a fixed node too."""
    name = "held"

    def __init__(s, deck, st):
        s.K = make(st.real); s.n = 0
        if not deck.bcs: return
        tr, ro = np.zeros((st.nn, 3), bool), np.zeros((st.nn, 3), bool)
        for q in deck.bcs:
            if q.skew: raise ValueError("BCS with a skew frame")
            tr[deck.grnod[q.gr]] |= [c == "1" for c in q.tr]; ro[deck.grnod[q.gr]] |= [c == "1" for c in q.rot]
        i = np.flatnonzero(tr.any(1) | ro.any(1)); s.idx, s.tr, s.ro, s.n = i, tr[i], ro[i], len(i)

    def mass(s, st):
        if s.n:
            st.fixed_np[s.idx[s.tr.all(1) & s.ro.all(1)]] = True
            v = st.v_np[s.idx]; v[s.tr] = 0; st.v_np[s.idx] = v

    def start(s, st):
        if not s.n: return
        q = s.idx[s.tr.all(1)]; mi = st.mi.numpy(); mi[q] = 0; st.mi.assign(mi); st.fixed_np[q] = True
        v = st.v.numpy(); a = v[s.idx]; a[s.tr] = 0; v[s.idx] = a; st.v.assign(v)
        s.a = [st.arr(s.idx, wp.int32), st.arr((~s.tr).astype(st.T.np), st.T.vec3), st.arr((~s.ro).astype(st.T.np), st.T.vec3)]

    def scatter(s, st, t, dt):
        if s.n: core.launch(s.K.hold, s.n, s.a + [st.v, st.w], st.device)


class PointLoads(core.Part):
    """/CLOAD on every node of a group, global X Y Z (force) and XX YY ZZ (moment): fscale * f((t - sensor delay) / ascale), off before
    the sensor's start and after its stop. No nodal stiffness, as in OpenCourant. Energy: work done on the nodes (trapezoid)."""
    name = "cload"

    def __init__(s, deck, st):
        s.K = make(st.real); s.n = 0
        if not deck.cload: return
        N, D, TB, FN = [], [], [], []; at, s.px, s.py = _tables(deck, [q.fct for q in deck.cload], st)
        for q in deck.cload:
            if q.skew: raise ValueError("CLOAD with a skew frame")
            if q.dir.upper() not in ("X", "Y", "Z", "XX", "YY", "ZZ"): raise ValueError("CLOAD direction " + q.dir)
            a, b = _sensor(deck, q.sensor) if q.sensor else (0.0, 1e30); g = deck.grnod[q.gr]
            N.append(g); D += [["X", "Y", "Z", "XX", "YY", "ZZ"].index(q.dir.upper())] * len(g)
            TB += [(a, b, 1 / q.ascale, q.fscale)] * len(g); FN += [at[q.fct]] * len(g)
        s.n = len(D)
        if s.n: s.a = [st.arr(np.concatenate(N), wp.int32), st.arr(D, wp.int32), st.arr(TB, wp.vec4d), st.arr(FN, wp.vec2i), s.px, s.py]
        s.work = st.zeros(1, wp.float64)

    def forces(s, st, t, dt):
        if s.n: core.launch(s.K.cload, s.n, s.a + [wp.float64(t), wp.float64(dt), st.v, st.w, st.f, st.mo, s.work], st.device)

    def energy(s, st): return {"loads": float(s.work.numpy()[0])} if s.n else {}


class Springs(core.Part):
    """/SPRING with /PROP/SPR_GENE (TYPE8), skew 0. Copied from rforc3 / r2def3 / r2sens3 / redef3 / r2len3 / r2cum3.
    Six independent springs along the fixed GLOBAL axes. Stretch = (u2 - u1), so the start distance (zero or not) is the free length;
    turn = time sum of (w2 - w1). Node 1 gets +F and +M, node 2 -F and -M. There is no lever arm: with a finite length the pair F, -F
    has a moment that nobody balances (Iequil 0, OpenCourant too), so keep the ends together or the load along the spring.
    Force: K d + C d', or A f(d / Ascale) + C d' with a function (extended past its ends with the end slopes).
    With a function and H = 1 the direction slides: elastic with K up to the function's force, then along it (redef3, isotropic). A function that is -F below
    -F / K and +F above F / K is dry friction. It is looked up at negative abscissas too, so one that is positive there pushes the wrong way: refused.
    Sensor, Isflag 0: no force before tdelay, but stretch is still counted from t = 0, so the force can jump at tdelay.
    Isflag 2: stretch and turn restart from 0 at tdelay.
    Mass and inertia: half to each node. Nodal stiffness: OpenCourant's K and C formula with the node's own mass; only once active.
    All arithmetic is float64. Refused: H other than 1 with a function, B, D, E, F, functions 2-4, failure limits, Isflag 1, skew, Iequil, sensor stop.
    record: spring_f, spring_m (n x 3, flattened, force on node 1 = tension positive), spring_d. energy: springs (stored + damper loss)."""
    name = "springs"

    def __init__(s, deck, st):
        s.K = make(st.real); s.n = len(deck.springs)
        if not s.n: return
        pid = [deck.parts[q.prop].prop for q in deck.springs]; s.props = sorted(set(pid)); P = [deck.props[p] for p in s.props]
        for p in P: s._check(p)
        at, px, py = _tables(deck, [q.fct1 for p in P for q in p.dof if q.fct1], st)
        hard = np.array([[int(q.H == 1 and q.fct1 > 0) for q in p.dof] for p in P], np.int32)
        kc, fn, lim, t0 = np.zeros((len(P), 6, 4)), np.zeros((len(P), 6, 2), np.int32), np.zeros((len(P), 6)), np.full(len(P), -1.0)
        for i, p in enumerate(P):
            kt = np.zeros(6)
            for j, q in enumerate(p.dof):
                A, L = (q.A or 1.0) if q.fct1 else 1.0, q.ascale or 1.0; kc[i, j] = q.K, q.C, A, 1 / L; kt[j] = q.K
                if q.fct1:
                    fn[i, j] = at[q.fct1]; a = deck.funcs[q.fct1]
                    if hard[i, j] and (len(a) < 2 or a[0, 0] >= 0 or a[0, 1] > 0): raise ValueError(f"spring property {p.id}: with hardening flag 1 the function has to run through negative values too")
                    if len(a) > 1: kt[j] = max(kt[j], A / L * (np.diff(a[:, 1]) / np.diff(a[:, 0])).max())
            c = kc[i, :, 1]; lim[i] = kt[:3].max(), c[:3].max(), kt[3:].max(), c[3:].max(), p.mass, p.inertia
            if p.sensor:
                t0[i], b = _sensor(deck, p.sensor)
                if b < 1e20: raise ValueError("spring sensor with a stop time")
        s.ip = np.array([s.props.index(p) for p in pid], np.int32); s.nodes = np.array([q.n for q in deck.springs], np.int32)
        s.ids = np.array([q.id for q in deck.springs]); s.pm = np.array([(p.mass, p.inertia) for p in P])[s.ip]
        f8 = wp.float64
        s.a = [st.arr(s.nodes, wp.vec2i), st.arr(s.ip, wp.int32), st.arr(kc, wp.vec4d), st.arr(fn, wp.vec2i), st.arr(hard, wp.int32), st.zeros((s.n, 6), f8), st.zeros((s.n, 6), f8), st.arr(lim, f8), st.arr(t0, f8),
               st.arr([int(p.isflag == 2) for p in P], wp.int32), px, py]
        s.at = st.arr(s.nodes.ravel(), wp.int32)
        s.on, s.ref, s.rot = st.zeros(s.n, wp.int32), st.zeros(s.n, d3), st.zeros(s.n, d3)
        s.old, s.en = st.zeros(s.n, wp.spatial_vectord), st.zeros(s.n, f8)

    @staticmethod
    def _check(p):
        def no(x): raise ValueError(f"spring property {p.id}: {x} not supported")
        if p.kind != "SPR_GENE": no(p.kind)
        if p.skew: no("skew frame")
        if getattr(p, "iequil", 0): no("Iequil 1")
        if p.isflag not in (0, 2): no("Isflag 1")
        if p.isflag and not p.sensor: no("Isflag without sensor")
        if any(x.strip().strip("0. ") for x in p.tail): no("velocity / scaling card after the six directions")
        for q in p.dof:
            if q.fct2 or q.fct3 or q.fct4: no("functions 2 to 4")
            if q.B or q.D or q.E or q.F: no("B, D, E or F")
            if q.fct1 and q.H == 1:
                if not q.K: no("hardening flag 1 without a stiffness")
                if q.A not in (0, 1) or q.ascale not in (0, 1) or p.isflag: no("hardening flag 1 with A, Ascale or Isflag")
            elif q.H and (q.fct1 or q.H > 11): no("hardening flag")
            if abs(q.dmin) not in (0, 1e30) or abs(q.dmax) not in (0, 1e30): no("failure limit")

    def mass(s, st):
        if s.n:
            for e in range(2):
                np.add.at(st.m_np, s.nodes[:, e], 0.5 * s.pm[:, 0]); np.add.at(st.j_np, s.nodes[:, e], 0.5 * s.pm[:, 1])

    def forces(s, st, t, dt):
        if s.n:
            core.launch(s.K.spring, s.n, s.a + [st.u, st.uc, st.v, st.w, st.m, st.j, wp.float64(t), wp.float64(dt), int(st.want_k),
                                              s.on, s.ref, s.rot, s.old, s.en, st.f, st.mo, st.k, st.kr], st.device)

    def energy(s, st): return {"springs": float(s.en.numpy().sum())} if s.n else {}

    def record(s, st, t):
        if not s.n: return {}
        q = s.old.numpy(); u = wp.indexedarray(st.u, [s.at]).numpy().astype(float).reshape(-1, 2, 3)      # only the ends: all nodes are 45 MB on a real deck
        return {"spring_f": q[:, :3].ravel(), "spring_m": q[:, 3:].ravel(), "spring_d": (u[:, 1] - u[:, 0] - s.ref.numpy()).ravel()}


class Floor(core.Part):
    """/RWALL/PLANE, fixed. Copied from rgwall.F / rgwal0.F: a node that would end the coming step at or behind the plane while not moving
    away loses its normal velocity. Slide 0: nothing else; 1: sticks; 2: sticks if the tangential momentum is within
    friction x normal momentum, else loses that much of it. The position is not corrected.
    Nodes: within `dist` of the plane at the start (dist > 0), plus group 1, minus group 2, minus nodes without own mass
    (slaves: their masters move them right after, and OpenCourant overwrites the wall's result there too).
    OpenCourant leaves out the mid nodes of TETRA10 with Itetra10 = 2, because there they only carry a bulge relative to their edge.
    mid_nodes None: leave out st.is_mid if the solids set it (all False in their plain mode), else follow Itetra10; True / False: keep / leave out.
    record: floor_impulse (vector, normal part, pointing INTO the floor, like FNX FNY FNZ of /TH/RWALL), floor_impulse_t (friction,
    like FTX FTY FTZ), floor_force (both, mean over the time since the last record). A second wall gets _<id> behind the names.
    energy: floor_normal, floor_friction: energy taken from the body (kinetic energy change of the velocity correction, exact)."""
    name = "floor"

    def __init__(s, deck, st, mid_nodes=None):
        s.auto = mid_nodes is None; s.K = make(st.real); s.w = []
        for q in deck.rwall:
            if q.node: raise ValueError("moving RWALL")
            if q.ifq: raise ValueError("RWALL friction filter")
            if q.slide not in (0, 1, 2): raise ValueError("RWALL slide flag")
            h = (deck.X - q.p) @ q.n; use = (h >= 0) & (h <= q.dist) if q.dist else np.zeros(len(h), bool)
            if q.gr1: use[deck.grnod[q.gr1]] = True
            if q.gr2: use[deck.grnod[q.gr2]] = False
            s.w.append(NS(q=q, h=h, use=use, tag="" if len(deck.rwall) == 1 else f"_{q.id}"))
        s.mid = np.zeros(st.nn, bool)
        if not mid_nodes and len(deck.t10):
            two = [p for p, a in deck.parts.items() if getattr(deck.props.get(a.prop), "itetra10", 0) == 2]
            s.mid[deck.t10[np.isin(deck.t10_part, two)][:, 4:].ravel()] = True

    def start(s, st):
        m = (st.m.numpy() > 0) & ~(st.is_mid if s.auto and hasattr(st, "is_mid") else s.mid)
        for w in s.w:
            i = np.flatnonzero(w.use & m); w.n = len(i); w.node, w.h0 = st.arr(i, wp.int32), st.arr(w.h[i], wp.float64)
            w.jn, w.jt, w.lost = st.zeros(1, d3), st.zeros(1, d3), st.zeros(2, wp.float64); w.last = (0.0, np.zeros(3)); w.F = np.zeros(3)

    def scatter(s, st, t, dt):
        R = st.real
        for w in s.w:
            if w.n: core.launch(s.K.floor, w.n, [w.node, w.h0, d3(*w.q.n), w.q.slide, R(w.q.fric), R(st.dt), R(st.dtv), st.u, st.uc, st.m, st.mi,
                                               st.f, st.v, w.jn, w.jt, w.lost], st.device)

    def energy(s, st):
        L = sum((w.lost.numpy() for w in s.w), np.zeros(2)); return {"floor_normal": float(L[0]), "floor_friction": float(L[1])} if s.w else {}

    def record(s, st, t):
        r = {}
        for w in s.w:
            a, b = w.jn.numpy()[0].copy(), w.jt.numpy()[0].copy(); t0, J0 = w.last
            if t > t0: w.F = (a + b - J0) / (t - t0); w.last = (t, a + b)
            r.update({"floor_impulse" + w.tag: a, "floor_impulse_t" + w.tag: b, "floor_force" + w.tag: w.F})
        return r
