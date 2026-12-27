"""Solid elements of the drop solver: TETRA10 (four Gauss points) and TETRA4 (one point), LAW2 and LAW70.

    sol = Solids(deck, st)                  # mode="condensed" (default), "plain", or "deck" (follow Itetra10 of each property)
    sim = core.Sim(st, [sol, ..., sol.late])  # Solids first, sol.late last (it must be there in condensed mode)

Copied from OpenCourant
  Kinematics  what its defaults give (see PART ELEMENT/MATERIAL PARAMETER REVIEW in *_0000.out):
              LAW2: Ismstr 4, large strain, B matrix of the current shape, velocity gradient at the end-of-step shape, first-order
              stress rotation (s10defo3, s4defo3 with its second-order term, srota3).
              LAW70: Ismstr 11, small TOTAL strain: gradients of the start shape, which is turned with the element (s10mallb3), engineering
              strain, constant volume and constant length for the step (s10derit3, s4derit3).
  Icpre 2     LAW2 TETRA10: as soon as an element yields, its volume change is taken from the average around its corner nodes
              (s4lagsfem, s10_icp, s10sigp3) so that plastic flow does not lock.
  Itetra4 3   LAW2 TETRA4: volume, pressure and rate of volume change always come from the average around the four corners (s4voln_m.F, s4lagsfem.F),
              TETRA10 of Icpre 2 at the same nodes count in it. In a mesh of both types single light nodes can ring at up to about 150 m/s for some
              10 us next to a crushed spot; OpenCourant has the same. A mesh of TETRA4 alone does not.
  LAW2        m2law.F: A + B ep^n with the hardening slope of the last step (no iteration), pressure K (rho/rho0 - 1),
              1 + C ln(rate/rate0) on the unfiltered total strain rate, sigmax, and no shear stress beyond epsmax.
  LAW70       sigeps70.F with Iflag 4: total strain -> stress along C:eps with the size read from the
              curve; E grows with strain up to Emax; unloading factor 1 - (1 - hys)(1 - (W/Wmax)^shape). Starter side
              (law70_upd.F): points left of zero dropped, monotonic curve, automatic Emax, epsmax and E0 corrections.
  Viscosity   mqviscb.F, compression only, qa 1.1 and qb 0.05 when the property has 0; both 0 for LAW70 in that case.
  Damping     /DAMP/FREQUENCY_RANGE of the deck (damping=False leaves it out). OpenCourant does not damp nodes: it adds the stress of
              three Maxwell elements at every Gauss point (damping_range_solid.F90), scaled with the tangent ratio of the law, so it
              is done here with the solids' own parameters. loads.Damping is not needed for it. Its work is energy()["maxwell"];
              OpenCourant counts it in INTERNAL ENERGY for LAW70 but not for LAW2.
  Crushed     an element whose own step falls below /DT/BRICK/DEL is removed for good (its mass stays on the nodes; erosion.py
              takes its contact faces and ties away). When a Gauss point of a LAW2 element would turn inside out, the element goes on at small strain: with the
              shape of the step before, turned with it, and a density that follows the strain rate (s10deri3, s10mallb3, srho3).
              `events()` tells which elements.
  Breaking    /FAIL/JOHNSON on LAW2 (fail_johnson.F, hm_read_fail_johnson.F): each Gauss point sums d(plastic strain) / failure strain,
              which depends on triaxiality and strain rate. Ifail_so says what a point with damage 1 does: 1 (and 0) the element goes with its
              first point; else it stays for good and the point keeps only its pressure (2), only compression (3) or nothing (4). An element
              that goes fades: its stress is scaled with OFF = 0.8, 0.64, ... once per Gauss point and step, until OFF < 0.1 removes it (about
              3 steps for a TETRA10, 11 for a TETRA4). Without a /FAIL card none of this code is compiled into the kernels.
  Mass, step  s10mass3.F, s10len3.F, s10cumu3.F, s4deri3.F. See `mode`.
Different from OpenCourant
  Its stiffness for the time step looks only at the four corners of a TETRA10. A mid node pushed into its element squeezes one Gauss point, the
  true stiffness rises with 1 / J^2 there and nothing notices: the step gets unstable (w^2 dt^2 far above 4, tests/test_solids.py squeeze) and a light
  node can be thrown away. So LAW2 elements also count what each Gauss point has beyond the corners. An element in good shape is not touched. squeeze=0 turns it off.
  The other way round, the four corners of a bent TETRA10 can come to lie in one plane while its Gauss points are in good shape. The stiffness from the corners
  then goes to infinity, and mass scaling gives the nodes up to 1e5 times their mass, for good: heavy points that plough through a soft part and end in a
  breakdown (a crushed TPU bumper; OpenCourant does so too). So it counts at most THIN times what the Gauss points have (tests/test_solids.py flat), and an
  element that /DT/BRICK/DEL removes counts no stiffness in its last step.
  With the average of Icpre 2 nothing resists when one Gauss point of a yielding TETRA10 shrinks while its neighbours grow: its force is
  pressure x average volume x gradient, and the gradient goes to infinity as the point's own volume goes to zero. Such an element gains energy from nothing
  and throws its nodes away; OpenCourant does so too (tests/test_apart.py). So a point whose volume is less than 1/2.7 or more than 2.7 times the average
  goes over to its own volume (all of it from a factor 4.5), which resists. Points closer to the average are computed as before, bit by bit.
  The same rule holds for a TETRA4 with Itetra4 = 3.
  Nodes where two materials meet get no average, as OpenCourant intends. Its starter looks at only two of the four corners there (sfem_exclude.F90) and misses some.
Simplified
  Edges must be straight at the start (checked). /FAIL: only JOHNSON, only on LAW2, no D5; anything else raises. Itetra4 = 1 (converted to TETRA10) raises, 3 with LAW70 too. `failure=False` leaves the cards out
  (`ignored_failure` tells if there were any).
  LAW70: one loading curve, no unloading curve, Iflag 4, no tension curve; anything else raises. LAW2: no VP 1 or 3 with C.

mode="condensed" (OpenCourant Itetra10 = 2, about 2-3 times fewer steps)
  The corner nodes carry the whole mass, a quarter of the element each, like a TETRA4. A mid-side node m of edge (a, b) only
  stores its movement RELATIVE to the edge centre, r = v_m - (v_a + v_b)/2, with its own mass m_r = 28/3 x (element mass / 4):
      dv_a/dt = (f_a + 1/2 sum f_m) / m_a          dr/dt = f_m / m_r          v_m = r + (v_a + v_b)/2
  Rigid motion and momentum are exact, the mass coupling between corners and mid nodes is dropped. The step is that of the
  TETRA4 on the same corners. k is OpenCourant's; the largest element frequency is at most 1.23 x 2k/m, so 0.9 sqrt(2m/k) holds.
What other parts have to know about mid nodes (condensed mode only)
  * st.u, st.v of a mid node are absolute, like any node: contact, floor gaps and output may read them.
  * Forces on a mid node are simply added to st.f (and st.k). `gather` passes half to each end and keeps f as the relative force.
  * st.m of a mid node is the RELATIVE mass, no real mass. Do not use it for momentum, kinetic energy (use `kinetic`) or gravity.
    Until `start` st.m_np of a mid node is a tiny marker; mass added to it in `mass()` is moved to the ends (addmast10.F).
  * A mid node may be a master of a tie (sol.late passes the force on). It must not be a slave: OpenCourant takes mid nodes out
    of /RBODY, /RBE2, kinematic TYPE2 slave lists and /BCS and keeps their edge straight (r = 0 for good).
  * Edges kept straight (`straight`, dim_s10edg.F): mid nodes in such a list; mid nodes whose two corners carry the same kinds of kinematic
    condition (BCS, RBODY, RBE2, kinematic tie, RWALL node list); and any mid node whose mass another part took (m_np = 0 after link)
    or that is in st.fixed_np. So a wall whose node list is a whole part makes ALL edges of that part straight, from the first step on,
    contact or not. That stiffens the part (foam block: crush 3.59 mm, 3.70 mm without the rule). If the other part still
    handles the node, nothing breaks: its force is already passed on and zero, and sol.late sets its velocity last.
    OpenCourant lets straight mid nodes still limit the time step although they cannot move; here they do not (up to 1/3 larger step).
  * A start velocity on a mid node is ignored, r starts at 0, as in OpenCourant.
  * The floor must skip mid nodes (st.is_mid); they follow the corners. OpenCourant removes them from /RWALL too.
  * Nodal damping of a mid node acts on r (sol.vrel, sol.mid_index), not on st.v.
  * Mass added for the time step (/DT/NODA/CST) on a mid node is relative mass too; OpenCourant counts it the same way.
mode="plain": ordinary TETRA10, mass 1/32 per corner and 7/48 per mid node. Its k is OpenCourant's element step x 1.05 in frequency.
"""
import numpy as np, warp as wp
import core

EDGES = np.array([(0, 1), (1, 2), (0, 2), (0, 3), (1, 3), (2, 3)])
RM = 28.0 / 3.0                                   # relative mass of a mid node against a corner share (FACIROT)
_NODE = [[0, 4, 6, 7], [4, 1, 5, 8], [6, 5, 2, 9], [7, 8, 9, 3]]      # corner i itself, or the mid node of edge (i, g)
NPAR = 32
APART0, APART1 = 1.0, 1.5       # |ln(volume of a Gauss point / average around the corners)| from which the average counts less, and from which it no longer counts
SQUEEZE = 400.0                                   # most a squeezed Gauss point may count in the stiffness for the time step, times the corners' value
THIN = 1.5                                        # most a TETRA10 whose corners lie nearly in one plane counts in the stiffness for the time step, times what its Gauss points have
CAP = 20000                                       # most elements per group that may go on at small strain
# parameter row of a part, both laws: RHO ... GF; then LAW2 or LAW70; then damping
RHO, QA2, QB, GF, G_, K_ = range(6)
A_, B_, N_, EPM, SGM, C_, EP0 = range(6, 13)
E0, AA, ESM, EXPO, HYS, EMX, YEM, A1F, A2F, GG = range(6, 16)
DGV, DAL, DBE = 20, 21, 24                        # sum of the Maxwell stiffness ratios, ratios, 1/tau
YOUNG = 27
DEC = 28                                          # exp(-dt / 2 tau) of the three Maxwell elements for the present step, see `decay`
IRHO = 31                                         # 1 / RHO
D1_, D2_, D3_, D4_, FE0, FMIN, FSO = range(13, 20)         # /FAIL/JOHNSON of a LAW2 part (LAW70 uses 13 to 15 for itself)

_cache = {}


def _make(node, real):
    """node: number type of the nodal arrays; real: of everything inside an element (see `elements` in Solids)."""
    if (node, real) in _cache: return _cache[node, real]
    T = core.types(real); R = real; vec3, mat33 = T.vec3, T.mat33; N = node; nvec3 = core.types(node).vec3
    vec6 = wp.types.vector(6, real); vec8 = wp.types.vector(8, real); vec4 = T.vec4; par_t = wp.types.vector(NPAR, real)
    mat36 = wp.types.matrix((3, 6), real); mat43 = wp.types.matrix((4, 3), real); mat103 = wp.types.matrix((10, 3), real)
    idx10 = wp.types.vector(10, wp.int32); F64 = wp.float64; vec5d = wp.types.vector(5, F64); vec8d = wp.types.vector(8, F64); vec5 = wp.types.vector(5, real)
    NODE = wp.constant(wp.types.matrix((4, 4), wp.int32)(*[k for r in _NODE for k in r]))
    EI = wp.constant(wp.types.vector(6, wp.int32)(*[int(e[0]) for e in EDGES])); EJ = wp.constant(wp.types.vector(6, wp.int32)(*[int(e[1]) for e in EDGES]))
    a, b = 0.58541019662496845446, 0.13819660112501051518
    CB, CM, CG = 4 * b - 1, 4 * b, 4 * (a - b)

    if node is real:
        @wp.func
        def near(a: vec3): return a
        @wp.func
        def far(a: vec3): return a
    else:                                                       # differences are formed in the nodes' precision first, then rounded
        @wp.func
        def near(a: nvec3): return vec3(R(a[0]), R(a[1]), R(a[2]))
        @wp.func
        def far(a: vec3): return nvec3(N(a[0]), N(a[1]), N(a[2]))

    @wp.func
    def rot(s: vec6, w: vec3):
        # first-order rotation of a stress xx yy zz xy yz zx
        q1 = R(2.0) * s[3] * w[2]; q2 = R(2.0) * s[5] * w[1]; q3 = R(2.0) * s[4] * w[0]
        return vec6(s[0] - q1 + q2, s[1] + q1 - q3, s[2] - q2 + q3,
                    s[3] + w[2] * (s[0] - s[1]) + w[1] * s[4] - w[0] * s[5],
                    s[4] + w[0] * (s[1] - s[2]) + w[2] * s[5] - w[1] * s[3],
                    s[5] + w[1] * (s[2] - s[0]) + w[0] * s[3] - w[2] * s[4])

    @wp.func
    def norm6(s: vec6):
        return wp.sqrt(s[0] * s[0] + s[1] * s[1] + s[2] * s[2] + R(2.0) * (s[3] * s[3] + s[4] * s[4] + s[5] * s[5]))

    @wp.func
    def inv(F: mat33):
        c0 = wp.cross(F[1], F[2]); c1 = wp.cross(F[2], F[0]); c2 = wp.cross(F[0], F[1])
        return wp.matrix_from_cols(c0, c1, c2) * (R(1.0) / wp.dot(F[0], c0))

    @wp.func
    def rates(L: mat33, dt: real, second: int):
        # strain rate (engineering shear) and rotation of the step from the velocity gradient
        h = R(0.5) * dt
        d = vec6(L[0, 0], L[1, 1], L[2, 2], L[0, 1] + L[1, 0], L[1, 2] + L[2, 1], L[2, 0] + L[0, 2])
        w = vec3(L[2, 1] - L[1, 2], L[0, 2] - L[2, 0], L[1, 0] - L[0, 1]) * h
        if second == 1:
            M = (wp.transpose(L) @ L) * h
            d = d - vec6(M[0, 0], M[1, 1], M[2, 2], R(2.0) * M[0, 1], R(2.0) * M[1, 2], R(2.0) * M[2, 0])
            w = w - vec3(M[1, 2], M[2, 0], M[0, 1]) * dt
        return d, w

    @wp.func
    def detm1(H: mat33):
        # det(I + H) - 1 without cancellation
        s = H[0, 0] + H[1, 1] + H[2, 2]
        m = H[0, 0] * H[1, 1] - H[0, 1] * H[1, 0] + H[1, 1] * H[2, 2] - H[1, 2] * H[2, 1] + H[0, 0] * H[2, 2] - H[0, 2] * H[2, 0]
        return s + m + wp.determinant(H)

    @wp.func
    def dd6(s: vec6, d: vec6):
        return s[0] * d[0] + s[1] * d[1] + s[2] * d[2] + s[3] * d[3] + s[4] * d[4] + s[5] * d[5]

    @wp.func
    def mean_dilation(s8: wp.array(dtype=vec8), k: int, m: par_t):
        # s8e_sig.F, s10sigp3.F: how much of the averaged volume change a yielding TETRA10 uses, from the plastic part of the strain
        ep = R(0.0)
        for g in range(4): ep += R(0.25) * s8[k + g][6]
        if ep <= R(0.0): return R(0.0)
        best = ep; j = 0
        for g in range(4):
            x = s8[k + g][6]
            if x > R(0.0) and x <= best: best = x; j = g
        s = s8[k + j]; q = norm6(vec6(s[0], s[1], s[2], s[3], s[4], s[5])) * R(1.224744871391589)
        return wp.min(R(0.995), wp.pow(ep / (q / m[YOUNG] + ep), R(1.0 / 15.0)))

    @wp.func
    def pull(own: real, mean: real, w: real):
        # J - 1 of a Gauss point drawn towards the average with weight w, less so if the two are far apart: see APART0
        x = wp.abs(wp.log(wp.max(R(1.0) + own, R(1e-6)) / wp.max(R(1.0) + mean, R(1e-6))))
        return own + w * wp.clamp((R(APART1) - x) / R(APART1 - APART0), R(0.0), R(1.0)) * (mean - own)

    @wp.func
    def law2(s8: vec8, d: vec6, w: vec3, dJ: real, dt: real, m: par_t):
        # state: 0-5 stress deviator, 6 plastic strain, 7 pressure. Returns state, stress, energy per volume, plastic work, tangent ratio
        old = rot(vec6(s8[0], s8[1], s8[2], s8[3], s8[4], s8[5]), w)
        g1 = m[G_] * dt; g2 = R(2.0) * g1; dav = (d[0] + d[1] + d[2]) * R(1.0 / 3.0)
        s = old + vec6(g2 * (d[0] - dav), g2 * (d[1] - dav), g2 * (d[2] - dav), g1 * d[3], g1 * d[4], g1 * d[5])
        q = norm6(s) * R(1.224744871391589)
        ep = s8[6]; epd = R(1.0); dp = R(0.0); et = R(1.0)
        if m[C_] > R(0.0):
            rate = wp.sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2] + R(0.5) * (d[3] * d[3] + d[4] * d[4] + d[5] * d[5]))
            epd = R(1.0) + m[C_] * wp.max(R(0.0), wp.log(wp.max(rate, R(1e-15)) / m[EP0]))
        if q > m[A_] * epd or ep > m[EPM] or q > m[SGM] * epd:
            ak = m[A_]; qh = R(0.0)
            if m[N_] == R(1.0):
                ak = ak + m[B_] * ep; qh = m[B_] * epd
            elif ep > R(0.0):
                h = m[B_] * wp.pow(ep, m[N_]); ak = ak + h; qh = m[N_] * h / ep * epd
            ak = ak * epd
            if m[SGM] * epd < ak: ak = m[SGM] * epd; qh = R(0.0)
            if ep > m[EPM]: ak = R(0.0); qh = R(0.0)
            if q > ak:
                dp = (q - ak) / (R(3.0) * m[G_] + qh)
                ak = ak + dp * qh
                s = s * wp.min(R(1.0), ak / q); ep = ep + dp; q = ak
                et = R(0.5) * qh / m[G_]
        p = -m[K_] * dJ / (R(1.0) + dJ)                       # K (rho/rho0 - 1)
        de = R(0.5) * dt * (dd6(old + s, d) - (s8[7] + p) * (d[0] + d[1] + d[2]))
        return vec8(s[0], s[1], s[2], s[3], s[4], s[5], ep, p), vec6(s[0] - p, s[1] - p, s[2] - p, s[3], s[4], s[5]), de, q * dp, et

    @wp.func
    def law2f(s8: vec8, d: vec6, w: vec3, dJ: real, dt: real, m: par_t, off: real, D: real):
        # law2 with OFF (1 whole, 0 gone) and fail_johnson.F after it. Also returns OFF for the next point and the damage of this one
        old = rot(vec6(s8[0], s8[1], s8[2], s8[3], s8[4], s8[5]), w); G = m[G_] * off
        g1 = G * dt; g2 = R(2.0) * g1; tr = d[0] + d[1] + d[2]; dav = tr / R(3.0)
        s = old + vec6(g2 * (d[0] - dav), g2 * (d[1] - dav), g2 * (d[2] - dav), g1 * d[3], g1 * d[4], g1 * d[5])
        q = norm6(s) * R(1.224744871391589)
        ep = s8[6]; epd = R(1.0); dp = R(0.0); et = R(1.0)
        rate = wp.sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2] + R(0.5) * (d[3] * d[3] + d[4] * d[4] + d[5] * d[5]))
        if m[C_] > R(0.0): epd = R(1.0) + m[C_] * wp.max(R(0.0), wp.log(wp.max(rate, R(1e-15)) / m[EP0]))
        if q > m[A_] * epd or ep > m[EPM] or q > m[SGM] * epd:
            ak = m[A_]; qh = R(0.0)
            if m[N_] == R(1.0):
                ak = ak + m[B_] * ep; qh = m[B_] * epd
            elif ep > R(0.0):
                h = m[B_] * wp.pow(ep, m[N_]); ak = ak + h; qh = m[N_] * h / ep * epd
            ak = ak * epd
            if m[SGM] * epd < ak: ak = m[SGM] * epd; qh = R(0.0)
            if ep > m[EPM]: ak = R(0.0); qh = R(0.0)
            if q > ak:
                dp = (q - ak) / (R(3.0) * G + qh)
                ak = ak + dp * qh
                s = s * wp.min(R(1.0), ak / q); ep = ep + dp; q = ak
                et = R(0.5) * qh / m[G_]
        p = -m[K_] * dJ / (R(1.0) + dJ) * off; s = s * off; q = q * off
        de = R(0.5) * dt * (dd6(old + s, d) - (s8[7] + p) * tr) * off; wp_ = q * dp
        so = m[FSO]; o = off
        if so == R(1.0) or so == R(4.0):
            if o < R(0.1): o = R(0.0)
            if o < R(1.0): o = o * R(0.800000011920929)        # the literal 0.8 of fail_johnson.F is single precision
        if dp != R(0.0) and (so == R(4.0) or (o == R(1.0) and (so == R(1.0) or D < R(1.0)))):
            ef = m[D1_] + m[D2_] * wp.exp(-m[D3_] * p / wp.max(R(1e-20), q))
            if m[D4_] != R(0.0): ef = ef * (R(1.0) + m[D4_] * wp.log(wp.max(R(1.0), rate / m[FE0])))
            ef = wp.max(ef, m[FMIN])
            if ef > R(0.0): D = wp.min(R(1.0), D + dp / ef)
        if D >= R(1.0) and o == R(1.0):
            if so == R(1.0): o = R(0.8)                       # the stress of this step stays
            else:
                pn = R(0.0)                                    # 4: no stress at all; 2: pressure stays; 3: only compression stays
                if so == R(2.0): pn = p
                if so == R(3.0): pn = wp.max(p, R(0.0))
                de = de - R(0.5) * dt * (dd6(s, d) + (pn - p) * tr); s = vec6(); p = pn
        return vec8(s[0], s[1], s[2], s[3], s[4], s[5], ep, p), vec6(s[0] - p, s[1] - p, s[2] - p, s[3], s[4], s[5]), de, wp_, et, o, D

    @wp.func
    def curve(tx: wp.array(dtype=F64), ty: wp.array(dtype=F64), t0: int, tn: int, x: F64):
        # linear between points, extended with the first and last slope
        lo = t0; hi = t0 + tn - 1
        for it in range(7):                                    # up to 100 points, as in the starter
            if hi - lo > 1:
                mid = (lo + hi) // 2
                if tx[mid] < x: lo = mid
                else: hi = mid
        # In this form (table_mat_vinterp.F) the rounding error near the start of the curve is that of 1 - a, up to 10,000 times that of the plain slope form.
        # It matters: E of the foam grows out of this error, see law70. With the smaller error it grew later and the foam was damped for too long.
        a = (tx[hi] - x) / (tx[hi] - tx[lo]); return a * ty[lo] + (F64(1.0) - a) * ty[hi]

    @wp.func
    def cstrain(e: vec6, c: real, m: par_t):
        a1 = c * m[A1F]; a2 = c * m[A2F]; g = c * m[GG]
        return vec6(a1 * e[0] + a2 * (e[1] + e[2]), a1 * e[1] + a2 * (e[0] + e[2]), a1 * e[2] + a2 * (e[0] + e[1]), g * e[3], g * e[4], g * e[5])

    @wp.func
    def law70(e: vec6, old: vec6, u: vec8, h: wp.vec3d, d: vec6, w: vec3, dt: real, m: par_t, c5: vec5d, tx: wp.array(dtype=F64), ty: wp.array(dtype=F64), t0: int, tn: int):
        # h, in double precision also in a single-precision run: elastic strain mark (UVAR1), E (3), last strain (4). OpenCourant's E starts to grow from
        # rounding errors already on the straight part of the curve (gain per step about 1 + Emax strain / E0) and the damping scales with 1/E. In single
        # precision the error is exactly zero, E stayed at E0 and the foam was damped far too much.
        # u: 1 largest energy (UVAR2), 4 load sign (5), 5 energy (8), 6 last curve value (9); 0, 2, 3 are copies of h for output
        e2 = wp.vec3d(F64(e[0]), F64(e[1]), F64(e[2])); g2 = wp.vec3d(F64(e[3]), F64(e[4]), F64(e[5]))
        ept = wp.sqrt(wp.dot(e2, e2) + F64(0.5) * wp.dot(g2, g2)); z = F64(0.0)
        ym = curve(tx, ty, t0, tn, wp.min(ept, c5[2])); yel = ym
        if ept >= c5[2]:
            x = c5[3] * (ept - c5[2]); ym = ym + x; yel = c5[4] + x
        delta = ept - h[2]; E = h[1]; eps = wp.max(z, ept - ym / E); de = c5[1] * (eps - h[0]); u0 = h[0]; il = R(1.0)
        if delta >= z:
            if u[4] != R(-1.0): E = E + wp.max(de, z)
            u0 = wp.max(u0, eps)
        else:
            il = R(-1.0)
            if u[4] != R(1.0): E = E + wp.min(de, z)
            u0 = wp.min(u0, eps)
        E = wp.max(wp.min(E, c5[3]), c5[0]); yl = R(yel)
        W = wp.max(R(0.0), u[5] + R(0.5) * (yl + u[6]) * R(delta)); Wm = wp.max(u[1], W)
        sv = norm6(cstrain(e, R(1.0), m)); c = R(0.0)          # stress size for a unit modulus
        if sv > R(1e-20): c = R(ym) / sv
        et = c / R(E)
        if il < R(0.0) and Wm > R(0.0):
            c = c * (R(1.0) - (R(1.0) - m[HYS]) * (R(1.0) - wp.pow(W / Wm, m[EXPO])))
        s = cstrain(e, c, m)
        return vec8(R(u0), Wm, R(E), R(ept), il, W, yl, R(0.0)), wp.vec3d(u0, E, ept), s, R(0.5) * dt * dd6(rot(old, w) + s, d), et

    @wp.func
    def visc(m: par_t, d: vec6, c: real, V: real, rho: real):
        # bulk viscosity pressure and the sound speed that goes into the time step
        tr = d[0] + d[1] + d[2]; q = R(0.0); qx = m[QB] * c
        if tr < R(0.0) and m[QB] + m[QA2] > R(0.0):
            al = wp.cbrt(wp.max(V, R(0.0))); qx = qx - m[QA2] * al * tr
            q = -rho * tr * al * qx
        cq = qx + wp.sqrt(qx * qx + c * c)
        return q, cq * cq

    @wp.func
    def maxwell(vh: wp.array(dtype=mat36), k: int, d: vec6, dt: real, et: real, m: par_t):
        # three Maxwell elements, deviator with G and volume with E (as OpenCourant does); returns their stress. Kept: xx yy xy yz zx of the deviator (zz follows), pressure
        h = vh[k]; s = vec6(); dav = (d[0] + d[1] + d[2]) * R(1.0 / 3.0); p = R(0.0)
        for j in range(3):
            x = m[DEC + j]; aa = x * x; g = dt * m[DAL + j] * m[G_] * x * et
            xx = aa * h[j, 0] + R(2.0) * g * (d[0] - dav); yy = aa * h[j, 1] + R(2.0) * g * (d[1] - dav)
            xy = aa * h[j, 2] + g * d[3]; yz = aa * h[j, 3] + g * d[4]; zx = aa * h[j, 4] + g * d[5]
            hp = aa * h[j, 5] - dt * m[DAL + j] * m[YOUNG] * x * et * R(3.0) * dav
            h[j, 0] = xx; h[j, 1] = yy; h[j, 2] = xy; h[j, 3] = yz; h[j, 4] = zx; h[j, 5] = hp; s = s + vec6(xx, yy, -xx - yy, xy, yz, zx); p = p + hp
        vh[k] = h
        return s - vec6(p, p, p, R(0.0), R(0.0), R(0.0))

    @wp.func
    def turn(q: mat33, w: vec3):
        # turns the reference shape of a small-strain element with it (s10mallb3.F): Q <- Q + w x Q, kept as q = Q - 1
        return q + wp.skew(w) @ (wp.identity(n=3, dtype=real) + q)

    @wp.func
    def shape_rate(g: mat33, gf: real):
        # time-step measure of the corner tetrahedron (s10len3/s4deri3, Iform 2) = 1 / length^2, and the largest gradient squared
        g1 = g[0]; g2 = g[1]; g3 = g[2]; g0 = -(g1 + g2 + g3)  # rows of g: gradients of corners 1, 2, 3
        S = wp.outer(g0, g0) + wp.outer(g1, g1) + wp.outer(g2, g2) + wp.outer(g3, g3)
        t = wp.trace(S)
        bb = gf * (S[0, 0] * S[1, 1] + S[0, 0] * S[2, 2] + S[1, 1] * S[2, 2] - S[0, 1] * S[0, 1] - S[0, 2] * S[0, 2] - S[1, 2] * S[1, 2])
        dd = R(2.0) * wp.sqrt(wp.max(t * t / R(3.0) - bb, R(0.0)) / R(3.0)) + t / R(3.0)
        n0 = wp.dot(g0, g0); n1 = wp.dot(g1, g1); n2 = wp.dot(g2, g2); n3 = wp.dot(g3, g3)
        return dd, wp.max(wp.max(n0, n1), wp.max(n2, n3))

    @wp.func
    def plain_rate(g: mat33):
        # the same for a TETRA10 with mass on its mid nodes
        g1 = g[0]; g2 = g[1]; g3 = g[2]; g0 = -(g1 + g2 + g3); n0 = wp.dot(g0, g0); n1 = wp.dot(g1, g1); n2 = wp.dot(g2, g2); n3 = wp.dot(g3, g3)
        big = wp.max(wp.max(n0, n1), wp.max(n2, n3))
        e = wp.max(wp.max(wp.max(n0 + n1 + wp.dot(g0, g1), n1 + n2 + wp.dot(g1, g2)), wp.max(n0 + n2 + wp.dot(g0, g2), n0 + n3 + wp.dot(g0, g3))),
                   wp.max(n1 + n3 + wp.dot(g1, g3), n2 + n3 + wp.dot(g2, g3)))
        return wp.max(R(32.0 * 0.6) * big, R(48.0 / 7.0 * 1.6) * e)

    SHORT = real is wp.float64

    def build(LAW, DAMP, FAIL):
        @wp.func
        def point(k: int, r: int, m: par_t, t0: int, tn: int, tx: wp.array(dtype=F64), ty: wp.array(dtype=F64), s8: wp.array(dtype=vec8), e6: wp.array(dtype=vec6), h3: wp.array(dtype=wp.vec3d), c5: wp.array(dtype=vec5d),
                  vh: wp.array(dtype=mat36), fs: wp.array(dtype=vec5), el: int, g: int, d: vec6, w: vec3, e: vec6, dJ: real, V0: real, dt: real):
            # one Gauss point: stress, energies (internal, plastic, viscous, damping) and rho V c^2 for the step. e, dJ: total strain (LAW70), J - 1 (LAW2)
            J = R(1.0) + dJ; V = V0 * J; en = vec4(); s = vec6(); et = R(1.0); c2 = R(0.0); rho = m[RHO] / J
            if FAIL == 1:                                      # fs: OFF of the element, damage of its points
                z = fs[el]; off = z[0]
                if off == R(0.0): return s, en, R(0.0)
                st_, s_, de, dwp, et_, o_, D_ = law2f(s8[k], d, w, dJ, dt, m, off, z[1 + g]); z[0] = o_; z[1 + g] = D_; fs[el] = z
                s8[k] = st_; s = s_; c2 = (m[K_] + R(1.333) * m[G_] * off) / m[RHO]; en = vec4(V * de, V * dwp, R(0.0), R(0.0))
                if DAMP == 1: sd = maxwell(vh, k, d * off, dt, et_, m) * off; s = s + sd; en = en + vec4(R(0.0), R(0.0), R(0.0), V * dt * dd6(sd, d))
                if off < R(1.0):                               # mqviscb.F: no bulk viscosity while the element fades out
                    c = wp.sqrt(c2); qx = m[QB] * c; x = qx + wp.sqrt(qx * qx + c2); return s, en, m[RHO] * V0 * x * x
                q, cq = visc(m, d, wp.sqrt(c2), V, rho)
                return s - vec6(q, q, q, R(0.0), R(0.0), R(0.0)), en + vec4(R(0.0), R(0.0), -V * dt * q * (d[0] + d[1] + d[2]), R(0.0)), m[RHO] * V0 * cq
            if LAW == 2:
                st_, s_, de, dwp, et_ = law2(s8[k], d, w, dJ, dt, m)
                s8[k] = st_; s = s_; et = et_; c2 = (m[K_] + R(1.333) * m[G_]) / m[RHO]                          # 1.333 as in m2law.F
                en = vec4(V * de, V * dwp, R(0.0), R(0.0))
            else:
                u_, h_, s_, de, et_ = law70(e, e6[k], s8[k], h3[k], d, w, dt, m, c5[r], tx, ty, t0, tn); h3[k] = h_
                e6[k] = s_; s8[k] = u_; s = s_; et = et_; c2 = u_[2] * m[A1F] * m[IRHO]
                en = vec4(V * de, R(0.0), R(0.0), R(0.0))
            if DAMP == 1:
                sd = maxwell(vh, k, d, dt, et, m)
                s = s + sd; en = en + vec4(R(0.0), R(0.0), R(0.0), V * dt * dd6(sd, d))
                if LAW == 70: c2 = c2 + (R(4.0 / 3.0) * m[G_] + m[YOUNG]) * m[DGV] * et * m[IRHO]
            q, cq = visc(m, d, wp.sqrt(c2), V, rho)
            en = en + vec4(R(0.0), R(0.0), -V * dt * q * (d[0] + d[1] + d[2]), R(0.0))
            return s - vec6(q, q, q, R(0.0), R(0.0), R(0.0)), en, m[RHO] * V0 * cq

        @wp.func
        def spread(b: mat43, U: mat103, g: int):
            # a nodal field (relative to node 0) at Gauss point g along the three element axes; b: its corner part. Times G: its gradient
            h0 = b[0] + U[NODE[0, g]] * R(CG)
            return wp.matrix_from_cols(b[1] + U[NODE[1, g]] * R(CG) - h0, b[2] + U[NODE[2, g]] * R(CG) - h0, b[3] + U[NODE[3, g]] * R(CG) - h0)

        @wp.func
        def grad(b: mat43, U: mat103, g: int, G: mat33):
            return spread(b, U, g) @ G

        @wp.func
        def split(A: mat33, H: mat33, Fd: mat33, dt: real, second: int):
            # A: F (LAW2) or Q (LAW70). Returns F^-1 or Q^-1, strain rate, rotation, total strain
            Ai = inv(A); d, w = rates(Fd @ Ai, dt, second); e = vec6()
            if LAW == 70: E = H @ Ai; e = vec6(E[0, 0], E[1, 1], E[2, 2], E[0, 1] + E[1, 0], E[1, 2] + E[2, 1], E[2, 0] + E[0, 2])
            return Ai, d, w, e

        @wp.kernel(module="unique", enable_backward=False)
        def t10(conn: wp.array(dtype=idx10), Gi: wp.array(dtype=mat33), Ve: wp.array(dtype=real), row: wp.array(dtype=wp.int32), par: wp.array(dtype=par_t),
                tab: wp.array(dtype=wp.vec2i), tx: wp.array(dtype=F64), ty: wp.array(dtype=F64), u: wp.array(dtype=nvec3), v: wp.array(dtype=nvec3),
                s8: wp.array(dtype=vec8), e6: wp.array(dtype=vec6), h3: wp.array(dtype=wp.vec3d), c5: wp.array(dtype=vec5d), vh: wp.array(dtype=mat36), fs: wp.array(dtype=vec5), en: wp.array(dtype=vec4), f: wp.array(dtype=nvec3),
                kn: wp.array(dtype=N), Qe: wp.array(dtype=mat33), dn: wp.array(dtype=N), hot: wp.array(dtype=wp.uint8), avg: wp.array(dtype=wp.int32), km: wp.array(dtype=N),
                of: wp.array(dtype=wp.int32), fc: wp.array(dtype=wp.int32), fF: wp.array(dtype=mat33), fR: wp.array(dtype=vec8d), del2: real,
                dt: real, wantk: int, cond: int, sq: real):
            e = wp.tid(); o_ = of[e]
            if o_ < 0: return
            n = conn[e]; G = Gi[e]; r = row[e]; m = par[r]; ti = tab[r]; V0 = R(0.25) * Ve[e]
            U = mat103(); W = mat103()
            o = n[0]; uo = u[o]; vo = v[o]
            for i in range(1, 10): U[i] = near(u[n[i]] - uo); W[i] = near(v[n[i]] - vo)
            bu = mat43(); bv = mat43()
            for i in range(4): bu[i] = U[i] * R(CB); bv[i] = W[i] * R(CB)
            for k in range(6):
                x = U[4 + k] * R(CM); y = W[4 + k] * R(CM); i = EI[k]; j = EJ[k]
                bu[i] += x; bu[j] += x; bv[i] += y; bv[j] += y
            fo = mat103(); ts = mat43(); ene = vec4(); sk = R(0.0); top = R(0.0)
            I = wp.identity(n=3, dtype=real); q = mat33(); fac = R(0.0); dm = R(0.0); wm = vec3()
            B = mat33(); X0 = mat33(); g0 = R(0.0); ex = R(0.0)  # ex: stiffness of squeezed points beyond that of the corners. B: gradients of the present shape. Double precision needs no F: B = (start axes + spread)^-1, J from its determinant
            if LAW == 70: q = Qe[e]; Qi = inv(I + q); B = G @ Qi; qi = q @ Qi
            else:
                if SHORT: X0 = inv(G); g0 = wp.determinant(G)
                if avg[e] == 1: fac = mean_dilation(s8, 4 * e, m)
                if fac > R(0.0): dm = R(N(0.25) * (dn[n[0]] + dn[n[1]] + dn[n[2]] + dn[n[3]]))
            if LAW == 2 and o_ == 0:
                bad = wp.bool(False)
                for g in range(4):
                    if SHORT:
                        if wp.determinant(X0 + spread(bu, U, g)) * g0 <= R(0.0): bad = wp.bool(True)
                    elif detm1(grad(bu, U, g, G)) <= R(-1.0): bad = wp.bool(True)
                if bad:                                    # inside out: keep the shape of the step before
                    o_ = wp.atomic_add(fc, 0, 1) + 1
                    if o_ > CAP: of[e] = -1; wp.atomic_add(fc, 1, 1); return
                    bp = bu - bv * dt; Up = U - W * dt; z = vec8d()
                    for g in range(4): h = grad(bp, Up, g, G); jf = wp.max(R(1.0) + detm1(h), R(1e-6)); fF[5 * o_ - 5 + g] = I + h; z[g] = F64(jf); z[4 + g] = F64(1.0) / F64(jf)
                    fF[5 * o_ - 1] = I + wp.matrix_from_cols(Up[1], Up[2], Up[3]) @ G; fR[o_ - 1] = z; of[e] = o_
            gr = G
            if LAW == 2 and wantk == 1:
                if o_ > 0: gr = G @ inv(fF[5 * o_ - 1])
                elif SHORT: gr = inv(X0 + wp.matrix_from_cols(U[1], U[2], U[3]))
                else: gr = G @ inv(I + wp.matrix_from_cols(U[1], U[2], U[3]) @ G)
            dd, big = shape_rate(gr, m[GF]); far_ = R(1.1) * wp.ddot(gr, gr); gp = R(0.0); thin = wp.bool(LAW == 2 and cond == 1 and wantk == 1 and sq > R(0.0) and wp.ddot(gr, gr) > R(2.0) * wp.ddot(G, G))
            for j in range(4):
                g = j
                if FAIL == 1: g = (4 - j) % 4                  # points 1, 4, 3, 2: the starter swaps corners 2 and 4 (hm_read_solid.F). The points after one that fails feel OFF at once
                dJ = R(0.0); V1 = V0; vr = R(1.0); et = vec6()
                if LAW == 2:
                    if o_ > 0: B = G @ inv(fF[5 * o_ - 5 + g])
                    else:
                        if SHORT: X = X0 + spread(bu, U, g); B = inv(X); dJ = wp.determinant(X) * g0 - R(1.0)
                        else: H = grad(bu, U, g, G); B = G @ inv(I + H); dJ = detm1(H)
                        if fac > R(0.0): dJ = pull(dJ, dm, fac)
                else: E = spread(bu, U, g) @ B - qi; et = vec6(E[0, 0], E[1, 1], E[2, 2], E[0, 1] + E[1, 0], E[1, 2] + E[2, 1], E[2, 0] + E[0, 2])
                d, w = rates(spread(bv, W, g) @ B, dt, 0); wm += w * R(0.25)
                if LAW == 2 and o_ > 0:
                    z = fR[o_ - 1]; z[4 + g] = wp.max(z[4 + g] * (F64(1.0) - F64(dt * (d[0] + d[1] + d[2]))), F64(1e-6)); fR[o_ - 1] = z; dJ = R(F64(1.0) / z[4 + g] - F64(1.0)); V1 = V0 * R(z[g] * z[4 + g]); vr = V0 / V1
                s, de, rc = point(4 * e + g, r, m, ti[0], ti[1], tx, ty, s8, e6, h3, c5, vh, fs, e, g, d, w, et, dJ, V1, dt)
                ene += de; rc = rc * vr; sk += rc; top = wp.max(top, rc)
                if LAW == 2 and cond == 1 and wantk == 1 and sq > R(0.0) and wp.ddot(B, B) > far_: dg, bg = shape_rate(B, m[GF]); ex += rc * (wp.min(dg, sq * dd) - dd)
                if thin: dg, bg = shape_rate(B, m[GF]); gp += rc * dg
                P = (mat33(s[0], s[3], s[5], s[3], s[1], s[4], s[5], s[4], s[2]) @ wp.transpose(B)) * (V1 * (R(1.0) + dJ))
                t1 = vec3(P[0, 0], P[1, 0], P[2, 0]); t2 = vec3(P[0, 1], P[1, 1], P[2, 1]); t3 = vec3(P[0, 2], P[1, 2], P[2, 2]); tt = -(t1 + t2 + t3)
                ts[0] += tt; ts[1] += t1; ts[2] += t2; ts[3] += t3
                fo[NODE[0, g]] -= tt * R(CG); fo[NODE[1, g]] -= t1 * R(CG); fo[NODE[2, g]] -= t2 * R(CG); fo[NODE[3, g]] -= t3 * R(CG)
            for i in range(4): fo[i] -= ts[i] * R(CB)
            for k in range(6): fo[4 + k] -= (ts[EI[k]] + ts[EJ[k]]) * R(CM)
            en[e] += ene
            if LAW == 70: Qe[e] = turn(q, wm)
            elif fac == R(0.0) and avg[e] == 1:                # first yielding: from the next step on dilate works out the average around these corners
                if s8[4 * e][6] + s8[4 * e + 1][6] + s8[4 * e + 2][6] + s8[4 * e + 3][6] > R(0.0):
                    for i in range(4): hot[n[i]] = wp.uint8(1)
            if LAW == 2 and o_ > 0:
                for g in range(5): fF[5 * o_ - 5 + g] = (I + wp.skew(wm)) @ fF[5 * o_ - 5 + g]
            if wantk == 1:
                gone = wp.bool(m[RHO] * V0 < del2 * top * dd)  # /DT/BRICK/DEL: no more force
                if gone and sq > R(0.0): of[e] = -1; wp.atomic_add(fc, 1, 1); return      # OpenCourant still counts its stiffness in this step (mqviscb.F), which has no upper end
                if thin: dd = wp.min(dd, R(THIN) * gp / wp.max(sk, R(1e-30)))      # its corners in one plane, its points in good shape: only the points resist
                if cond == 1:
                    kc = R(0.5) * wp.max(sk * dd, R(1.0 / 1.05) * (sk * dd + ex))       # 1.05: an element in its start shape has that much in hand
                    for i in range(4): kn[n[i]] += N(kc)
                    for i in range(4, 10): km[n[i]] += N(kc * R(RM))
                else:
                    kp = R(1.1) * sk * plain_rate(gr)                      # 1.1: covers the free single element (see tests)
                    for i in range(4): kn[n[i]] += N(kp * R(1.0 / 32.0))
                    for i in range(4, 10): kn[n[i]] += N(kp * R(7.0 / 48.0))
                if gone: of[e] = -1; wp.atomic_add(fc, 1, 1); return
            if FAIL == 1:
                if fs[e][0] == R(0.0): of[e] = -1; wp.atomic_add(fc, 1, 1)      # its last forces still count
            for i in range(10): f[n[i]] += far(fo[i])

        @wp.kernel(module="unique", enable_backward=False)
        def t4(conn: wp.array(dtype=wp.vec4i), Gi: wp.array(dtype=mat33), Ve: wp.array(dtype=real), row: wp.array(dtype=wp.int32), par: wp.array(dtype=par_t),
               tab: wp.array(dtype=wp.vec2i), tx: wp.array(dtype=F64), ty: wp.array(dtype=F64), u: wp.array(dtype=nvec3), v: wp.array(dtype=nvec3),
               s8: wp.array(dtype=vec8), e6: wp.array(dtype=vec6), h3: wp.array(dtype=wp.vec3d), c5: wp.array(dtype=vec5d), vh: wp.array(dtype=mat36), fs: wp.array(dtype=vec5), en: wp.array(dtype=vec4), f: wp.array(dtype=nvec3),
               kn: wp.array(dtype=N), Qe: wp.array(dtype=mat33),
               of: wp.array(dtype=wp.int32), fc: wp.array(dtype=wp.int32), fF: wp.array(dtype=mat33), fR: wp.array(dtype=vec8d), del2: real,
               dt: real, wantk: int, safe: int, nod: int, dn: wp.array(dtype=N), avg: wp.array(dtype=wp.int32), mu: wp.array(dtype=real)):
            e = wp.tid(); o_ = of[e]
            if o_ < 0: return
            n = conn[e]; G = Gi[e]; r = row[e]; m = par[r]; ti = tab[r]; uo = u[n[0]]; vo = v[n[0]]; I = wp.identity(n=3, dtype=real)
            H = wp.matrix_from_cols(near(u[n[1]] - uo), near(u[n[2]] - uo), near(u[n[3]] - uo)) @ G
            Fd = wp.matrix_from_cols(near(v[n[1]] - vo), near(v[n[2]] - vo), near(v[n[3]] - vo)) @ G
            dJ = R(0.0); q = mat33(); A = I; second = 0; V1 = Ve[e]
            if LAW == 70: q = Qe[e]; A = I + q
            else:
                A = I + H; dJ = detm1(H); second = 1
                if o_ == 0 and dJ <= R(-1.0):
                    o_ = wp.atomic_add(fc, 0, 1) + 1
                    if o_ > CAP: of[e] = -1; wp.atomic_add(fc, 1, 1); return
                    h = H - Fd * dt; jf = wp.max(R(1.0) + detm1(h), R(1e-6)); fF[5 * o_ - 5] = I + h; z = vec8d(); z[0] = F64(jf); z[4] = F64(1.0) / F64(jf); fR[o_ - 1] = z; of[e] = o_
                if o_ > 0: A = fF[5 * o_ - 5]
            Fi, d, w, et = split(A, H - q, Fd, dt, second)
            if LAW == 70: Qe[e] = turn(q, w)
            if LAW == 2 and o_ > 0:
                z = fR[o_ - 1]; z[4] = wp.max(z[4] * (F64(1.0) - F64(dt * (d[0] + d[1] + d[2]))), F64(1e-6)); fR[o_ - 1] = z; dJ = R(F64(1.0) / z[4] - F64(1.0)); V1 = Ve[e] * R(z[0] * z[4]); fF[5 * o_ - 5] = (I + wp.skew(w)) @ A
            if nod == 1 and o_ == 0:                           # Itetra4 = 3, s4voln_m.F: volume and volume rate from the average around the corners
                if avg[e] == 1: dJ = pull(dJ, R(N(0.25) * (dn[n[0]] + dn[n[1]] + dn[n[2]] + dn[n[3]])), R(1.0))
                x = -dJ / (R(1.0) + dJ)
                if dt > R(0.0): y = (x - mu[e] + (d[0] + d[1] + d[2]) * dt) / (R(3.0) * dt); d = d - vec6(y, y, y, R(0.0), R(0.0), R(0.0))
                mu[e] = x
            s, de, sk = point(e, r, m, ti[0], ti[1], tx, ty, s8, e6, h3, c5, vh, fs, e, 0, d, w, et, dJ, V1, dt)
            sk = sk * (Ve[e] / V1); en[e] += de; gr = G @ Fi
            P = (mat33(s[0], s[3], s[5], s[3], s[1], s[4], s[5], s[4], s[2]) @ wp.transpose(gr)) * (V1 * (R(1.0) + dJ))
            t1 = vec3(P[0, 0], P[1, 0], P[2, 0]); t2 = vec3(P[0, 1], P[1, 1], P[2, 1]); t3 = vec3(P[0, 2], P[1, 2], P[2, 2])
            if wantk == 1:
                dd, big = shape_rate(gr, m[GF]); x = R(0.5) * sk * big
                gone = wp.bool(m[RHO] * Ve[e] < del2 * sk * big)
                if safe == 1: x = R(0.5) * sk * dd
                if gone: of[e] = -1; wp.atomic_add(fc, 1, 1); return           # before its stiffness counts, see TETRA10
                for i in range(4): kn[n[i]] += N(x)
            if FAIL == 1:
                if fs[e][0] == R(0.0): of[e] = -1; wp.atomic_add(fc, 1, 1)      # its last forces still count
            f[n[0]] += far(t1 + t2 + t3); f[n[1]] -= far(t1); f[n[2]] -= far(t2); f[n[3]] -= far(t3)
        return core.NS(t10=t10, t4=t4)

    @wp.kernel(module="unique", enable_backward=False)
    def dilate(of: wp.array(dtype=wp.int32), conn: wp.array(dtype=idx10), Gi: wp.array(dtype=mat33), Ve: wp.array(dtype=real), u: wp.array(dtype=nvec3), dn: wp.array(dtype=N), hot: wp.array(dtype=wp.uint8)):
        # s4lagsfem.F: volume growth of the TETRA10 around every corner node; only nodes of an element that has yielded need it
        e = wp.tid()
        if of[e] != 0: return
        n = conn[e]
        if hot[n[0]] + hot[n[1]] + hot[n[2]] + hot[n[3]] == wp.uint8(0): return
        uo = u[n[0]]
        U = mat103(); bu = mat43(); x = R(0.0)
        for i in range(1, 10): U[i] = near(u[n[i]] - uo)
        for i in range(4): bu[i] = U[i] * R(CB)
        for k in range(6): bu[EI[k]] += U[4 + k] * R(CM); bu[EJ[k]] += U[4 + k] * R(CM)
        for g in range(4):
            h0 = bu[0] + U[NODE[0, g]] * R(CG)
            x += detm1(wp.matrix_from_cols(bu[1] + U[NODE[1, g]] * R(CG) - h0, bu[2] + U[NODE[2, g]] * R(CG) - h0, bu[3] + U[NODE[3, g]] * R(CG) - h0) @ Gi[e])
        for i in range(4): dn[n[i]] += N(x * R(0.25) * Ve[e])

    @wp.kernel(module="unique", enable_backward=False)
    def dilate4(of: wp.array(dtype=wp.int32), conn: wp.array(dtype=wp.vec4i), Gi: wp.array(dtype=mat33), Ve: wp.array(dtype=real), u: wp.array(dtype=nvec3), dn: wp.array(dtype=N)):
        e = wp.tid()
        if of[e] != 0: return
        n = conn[e]; uo = u[n[0]]; x = detm1(wp.matrix_from_cols(near(u[n[1]] - uo), near(u[n[2]] - uo), near(u[n[3]] - uo)) @ Gi[e])
        for i in range(4): dn[n[i]] += N(x * Ve[e])

    @wp.kernel(module="unique", enable_backward=False)
    def decay(par: wp.array(dtype=par_t), dt: real):
        i = wp.tid(); m = par[i]
        for j in range(3): m[DEC + j] = wp.exp(R(-0.5) * m[DBE + j] * dt)
        par[i] = m

    @wp.kernel(module="unique", enable_backward=False)
    def ratio(node: wp.array(dtype=wp.int32), vi: wp.array(dtype=N), dn: wp.array(dtype=N)):
        i = wp.tid(); dn[node[i]] = dn[node[i]] * vi[i]

    @wp.kernel(module="unique", enable_backward=False)
    def pass_on(sel: wp.array(dtype=wp.int32), mid: wp.array(dtype=wp.int32), ends: wp.array(dtype=wp.vec2i), straight: wp.array(dtype=wp.int32), f: wp.array(dtype=nvec3), k: wp.array(dtype=N),
                km: wp.array(dtype=N), fp: wp.array(dtype=nvec3), kp: wp.array(dtype=N), first: int, keep: int, wantk: int):
        # half of every NEW force and contact stiffness on a mid node goes to each end; fp, kp: what was passed on before in this step (kept if needed again)
        i = sel[wp.tid()]; n = mid[i]; c = ends[i]; df = f[n]
        if first == 0: df = df - fp[i]
        h = df * N(0.5); f[c[0]] += h; f[c[1]] += h
        if straight[i] == 1: f[n] = nvec3()
        if keep == 1: fp[i] = f[n]
        if wantk == 1:
            x = k[n]
            if first == 0: x = wp.max(N(0.0), x - kp[i])
            y = N(0.5) * x
            k[c[0]] += y; k[c[1]] += y
            if first == 1: k[n] = k[n] + km[n]
            if straight[i] == 1: k[n] = N(0.0)
            if keep == 1: kp[i] = k[n]

    @wp.kernel(module="unique", enable_backward=False)
    def follow(sel: wp.array(dtype=wp.int32), mid: wp.array(dtype=wp.int32), ends: wp.array(dtype=wp.vec2i), straight: wp.array(dtype=wp.int32), f: wp.array(dtype=nvec3), mi: wp.array(dtype=N),
               vr: wp.array(dtype=nvec3), v: wp.array(dtype=nvec3), dt: N):
        i = sel[wp.tid()]; n = mid[i]; c = ends[i]
        if straight[i] == 0 and dt > N(0.0): vr[i] = vr[i] + f[n] * (mi[n] * dt)
        v[n] = vr[i] + (v[c[0]] + v[c[1]]) * N(0.5)

    @wp.kernel(module="unique", enable_backward=False)
    def momentum(node: wp.array(dtype=wp.int32), part: wp.array(dtype=wp.int32), m: wp.array(dtype=N), v: wp.array(dtype=nvec3), out: wp.array(dtype=wp.vec3d)):
        i = wp.tid(); x = v[node[i]]; w = wp.float64(m[i])
        wp.atomic_add(out, part[i], wp.vec3d(wp.float64(x[0]) * w, wp.float64(x[1]) * w, wp.float64(x[2]) * w))

    @wp.kernel(module="unique", enable_backward=False)
    def yielded(row: wp.array(dtype=wp.int32), s8: wp.array(dtype=vec8), npt: int, out: wp.array(dtype=wp.int32)):
        k = wp.tid()
        if s8[k][6] > R(0.0): wp.atomic_add(out, row[k // npt], 1)

    @wp.kernel(module="unique", enable_backward=False)
    def by_part(row: wp.array(dtype=wp.int32), en: wp.array(dtype=vec4), n: int, c: int, out: wp.array(dtype=wp.vec4d)):
        # a thread adds up c elements in a row and hands the sum on when the part changes (core.stretch)
        a = wp.tid() * c; r = row[a]; q = wp.vec4d()
        for e in range(a, wp.min(a + c, n)):
            if row[e] != r: wp.atomic_add(out, r, q); q = wp.vec4d(); r = row[e]
            x = en[e]; q += wp.vec4d(wp.float64(x[0]), wp.float64(x[1]), wp.float64(x[2]), wp.float64(x[3]))
        wp.atomic_add(out, r, q)
    _cache[node, real] = core.NS(T=T, vec6=vec6, vec8=vec8, vec8d=vec8d, vec5d=vec5d, vec5=vec5, vec4=vec4, par_t=par_t, mat36=mat36, idx10=idx10, build=build, built={}, dilate=dilate, dilate4=dilate4, ratio=ratio, decay=decay, pass_on=pass_on, follow=follow,
                           momentum=momentum, yielded=yielded, by_part=by_part)
    return _cache[node, real]


def _law70_row(m, f):
    """Starter side of LAW70 (hm_read_mat70, law70_upd, law70_table) for one loading curve. Returns the curve and the derived constants."""
    if m.iflag != 4 or m.itens or m.nload != 1 or m.nunload: raise ValueError(f"LAW70 {m.id}: only Iflag 4 with one loading curve, no tension curve")
    y = m.load[0][2] or 1.0; P = [(float(a), float(b) * y) for a, b in f]; C = []
    for j in range(len(P) - 1):
        (s1, t1), (s2, t2) = P[j], P[j + 1]
        if s1 < 0 and s2 < 0: continue
        if (j == 0 and s1 > 0) or (s1 <= 0 < s2 and t1 != 0): s1 = t1 = 0.0
        C.append((s1, t1))
    C.append(P[-1])
    if len(C) > 100: raise ValueError(f"LAW70 {m.id}: more than 100 curve points (OpenCourant would thin them out)")
    X = np.array([c[0] for c in C]); Y = np.array([c[1] for c in C]); Y[X == 0] = 0.0; Y = np.maximum.accumulate(Y)
    sl = np.diff(Y) / np.diff(X); E, Emax = m.E, m.Emax; epsmax = m.epsmax or 1.0; esm = epsmax
    if Emax < E: Emax = 0.0
    if Emax == 0: Emax = sl.max()
    AA = (Emax - E) / epsmax; ini = sl[0]; low = E < ini
    if low: E = ini; Emax = max(Emax, E)
    hit = np.flatnonzero((sl >= Emax) & (X[:-1] > 0)); ept = 1.0
    if len(hit):
        esm = X[hit[0]]; ept = min(1.0, abs(esm - Y[hit[0]] / Emax)); E = min(E, Emax); AA = (Emax - E) / ept
    if low: E = min(E, Emax); AA = (Emax - E) / ept
    k = 1; n = len(X)                                          # curve value at the ORIGINAL epsmax, from the segment the starter picks
    while X[k - 1] < epsmax and k < n - 1: k += 1
    k = max(k, 2); yem = Y[k - 2] + (Y[k - 1] - Y[k - 2]) / (X[k - 1] - X[k - 2]) * (epsmax - X[k - 2])
    return X, Y, dict(E0=E, AA=AA, ESM=esm, EMX=Emax, YEM=yem, EXPO=m.shape or 1.0, HYS=m.hys or 1.0)


def johnson_row(f):
    """/FAIL/JOHNSON of a solid part as hm_read_fail_johnson.F reads it: D1-D4, reference rate, smallest failure strain, Ifail_so (0: solids do not fail)."""
    if f.law != "JOHNSON": raise ValueError(f"/FAIL/{f.law}: not supported, only /FAIL/JOHNSON")
    x = f.rest[0] if f.rest else ""; num = lambda a, b, t=float: t(x[a:b].strip() or 0); D = f.D
    e0, so, emin, xfem = num(0, 20), num(30, 40, int), num(40, 60), num(90, 100, int)
    if D[4]: raise ValueError("/FAIL/JOHNSON: D5 (temperature) is not supported")
    if so not in (0, 1, 2, 3, 4): raise ValueError(f"/FAIL/JOHNSON: Ifail_so {so} is not known")
    return [D[0], D[1], D[2], D[3], e0 or 1e-20, emin, 0 if xfem in (1, 2) else so or 1]


def maxwell_range(c, lo, hi):
    """Stiffness ratios and relaxation times of the three Maxwell elements of /DAMP/FREQUENCY_RANGE (damping_range_compute_param.F90)."""
    f = np.array([lo, np.sqrt(lo * hi), hi]); r = f[:, None] / f[None]; M = 4 * c * r / (2 + 2 * r ** 2)
    e = np.linalg.inv(M) @ np.array([.965, 1., .965]) * c * c
    al = 8 * e ** 2 + 4 * e * np.sqrt(4 * e ** 2 + 1)
    return al, 1 / (np.sqrt(al + 1) * 2 * np.pi * f)


class Solids(core.Part):
    name = "solids"

    def __init__(s, deck, st, mode="condensed", damping=True, tet4_step="oc", elements=None, failure=True, squeeze=SQUEEZE):
        """elements: number type inside the elements (stress, history, geometry), None: that of the nodes. wp.float32 with double-precision nodes is
        the mixed mode: differences between nodes, force sums, masses, contact and the foam's E history stay double.
        tet4_step: "oc" copies the step length of a TETRA4 (smallest height), "safe" uses one that is stable for a free single element.
        squeeze: see SQUEEZE and "Different from OpenCourant" above; 0 is what OpenCourant does.
        failure=False leaves out the /FAIL cards of the deck (`ignored_failure` tells if there were any)."""
        if mode not in ("condensed", "plain", "deck"): raise ValueError(mode)
        s.d, s.st, s.mode = deck, st, mode; s.el = elements or st.real; s.K = _make(st.real, s.el); s.damping = damping; s.squeeze = squeeze; s.safe4 = int(tet4_step == "safe")
        s.del2 = (deck.run.dtdel / deck.run.dtdelscale) ** 2 if deck.run.dtdel else 0.0
        d = deck; s.t10, s.t4 = d.t10, d.t4; s.empty = len(d.t10) + len(d.t4) == 0; s.groups = []; s.late = _Late(s); s.ncond = 0
        st.is_mid = np.zeros(st.nn, bool)
        s.ignored_failure = False; s.ignored_damping = False
        if s.empty: return
        s.pids = np.unique(np.r_[d.t10_part, d.t4_part]); s.r10 = np.searchsorted(s.pids, d.t10_part).astype(np.int32); s.r4 = np.searchsorted(s.pids, d.t4_part).astype(np.int32)
        P = np.zeros((len(s.pids), NPAR)); s.law = np.zeros(len(s.pids), int); s.cond = np.zeros(len(s.pids), bool); s.damped = np.zeros(len(s.pids), bool); s.fail = np.zeros(len(s.pids), bool); s.nod = np.zeros(len(s.pids), bool)
        tab = np.zeros((len(s.pids), 2), np.int32); tx, ty, seen = [np.zeros(1)], [np.zeros(1)], {}; nt = 1
        for r, pid in enumerate(s.pids):
            pt = d.parts[int(pid)]; m, p = d.mats[pt.mat], d.props[pt.prop]
            if p.kind != "SOLID": raise ValueError(f"part {pid}: solid elements with property {p.kind}")
            if (s.r10 == r).any() and p.itetra10 not in (0, 2, 1000): raise ValueError(f"part {pid}: Itetra10 = {p.itetra10}")
            if (s.r4 == r).any() and p.itetra4 not in (0, 1000) and (p.itetra4 != 3 or m.law != "LAW2"): raise ValueError(f"part {pid}: Itetra4 = {p.itetra4}")
            s.nod[r] = p.itetra4 == 3 and (s.r4 == r).any(); s.cond[r] = mode == "condensed" or (mode == "deck" and p.itetra10 == 2)
            G, K = m.E / 2 / (1 + m.nu), m.E / 3 / (1 - 2 * m.nu)
            qa, qb = p.qa or 1.1, p.qb or 0.05
            if m.law == "LAW70" and p.qa == 0 and p.qb == 0: qa = qb = 0.0
            P[r, [RHO, QA2, QB, GF, G_, K_, YOUNG, IRHO]] = m.rho, qa * qa, qb, 2 * G / (K + 4 / 3 * G), G, K, m.E, 1 / m.rho
            if m.law == "LAW2":
                s.law[r] = 2
                if m.C and m.vp not in (0, 2): raise ValueError(f"LAW2 {m.id}: VP = {m.vp}")
                if m.C and not m.eps0: raise ValueError(f"LAW2 {m.id}: C without a reference strain rate")
                if m.icc not in (0, 1) and m.C: raise ValueError(f"LAW2 {m.id}: ICC = {m.icc}")
                if m.A <= 0: raise ValueError(f"LAW2 {m.id}: A must be positive")
                P[r, [A_, B_, N_, EPM, SGM, C_, EP0]] = m.A, m.B, m.n or 1.0, m.epsmax or 1e20, m.sigmax or 1e20, m.C, m.eps0 or 1.0
            elif m.law == "LAW70":
                s.law[r] = 70
                if m.id not in seen:
                    x, y, q = _law70_row(m, d.funcs[m.load[0][0]]); seen[m.id] = (nt, len(x), q); tx.append(x); ty.append(y); nt += len(x)
                a, b, q = seen[m.id]; tab[r] = a, b; nu = m.nu
                P[r, [E0, AA, ESM, EXPO, HYS, EMX, YEM]] = [q[k] for k in ("E0", "AA", "ESM", "EXPO", "HYS", "EMX", "YEM")]
                a1 = (1 - nu) / (1 + nu) / (1 - 2 * nu); P[r, [A1F, A2F, GG]] = a1, a1 * nu / (1 - nu), 0.5 / (1 + nu)
            else: raise ValueError(f"part {pid}: law {m.law} for solids")
            if pt.mat in d.fails:
                if not failure: s.ignored_failure = True
                elif m.law != "LAW2": raise ValueError(f"part {pid}: /FAIL on solids of {m.law} is not supported")
                else: x = johnson_row(d.fails[pt.mat]); s.fail[r] = x[-1] > 0; P[r, D1_:D1_ + 7] = x
            for q in d.damp:
                if pid in np.atleast_1d(d.grpart[q.grpart]):
                    if not damping: s.ignored_damping = True; continue
                    if q.tstart > 0 or q.tstop < 1e29: raise ValueError("DAMP/FREQUENCY_RANGE with a start or stop time")
                    al, tau = maxwell_range(q.cdamp, q.flo, q.fhi); s.damped[r] = True
                    P[r, DGV] = al.sum(); P[r, DAL:DAL + 3] = al; P[r, DBE:DBE + 3] = 1 / tau
        s.P, s.tab, s.tx, s.ty = P, tab, np.concatenate(tx), np.concatenate(ty)
        X = st.X

        def geo(c, r):
            D = np.stack([X[c[:, i]] - X[c[:, 0]] for i in (1, 2, 3)], 2); V = np.linalg.det(D) / 6
            if len(V) and V.min() <= 0: raise ValueError("element without volume")
            return np.linalg.inv(D), V, P[r, RHO] * V
        s.G10, s.V10, s.M10 = geo(s.t10, s.r10); s.G4, s.V4, s.M4 = geo(s.t4, s.r4)
        for k, (i, j) in enumerate(EDGES):
            a, b, q = X[s.t10[:, i]], X[s.t10[:, j]], X[s.t10[:, 4 + k]]
            if (np.abs(q - 0.5 * (a + b)).max(1) > 1e-4 * np.linalg.norm(a - b, axis=1)).any(): raise ValueError("TETRA10 with curved edges is not supported")
        s.part_mass = np.bincount(np.r_[s.r10, s.r4], np.r_[s.M10, s.M4], len(s.pids))

    # ---- set-up -------------------------------------------------------------------------------------------------------------------
    def mass(s, st):
        if s.empty: return
        c10 = s.cond[s.r10]; add = lambda n, m: np.add(st.m_np, np.bincount(n.ravel(), m.ravel(), st.nn), out=st.m_np)
        w = np.where(c10[:, None], np.r_[np.full(4, .25), np.zeros(6)][None], np.r_[np.full(4, 1 / 32), np.full(6, 7 / 48)][None]) * s.M10[:, None]
        add(s.t10, w); add(s.t4, np.repeat(s.M4[:, None] / 4, 4, 1))
        # (node, part) pairs for the momentum of each part
        n = np.r_[s.t10.ravel(), s.t4.ravel()].astype(np.int64); q = np.r_[np.repeat(s.r10, 10), np.repeat(s.r4, 4)]; m = np.r_[w.ravel(), np.repeat(s.M4 / 4, 4)]
        k = m > 0; key, inv = np.unique(n[k] * len(s.pids) + q[k], return_inverse=True)
        s.pm = (key // len(s.pids), key % len(s.pids), np.bincount(inv, m[k]))
        t = s.t10[c10]; s.ncond = 0
        if not len(t): return
        n = t[:, 4:].ravel(); lo = np.minimum(t[:, EDGES[:, 0]], t[:, EDGES[:, 1]]).ravel(); hi = np.maximum(t[:, EDGES[:, 0]], t[:, EDGES[:, 1]]).ravel()
        s.mid, i0, inv = np.unique(n, return_index=True, return_inverse=True); s.ends = np.stack([lo[i0], hi[i0]], 1)
        if (s.ends[inv] != np.stack([lo, hi], 1)).any(): raise ValueError("a mid node belongs to two different edges")
        corner = np.zeros(st.nn, bool); corner[t[:, :4]] = corner[s.t4.ravel()] = corner[s.d.sh4.ravel()] = corner[s.t10[~c10].ravel()] = True
        if corner[s.mid].any(): raise ValueError("a condensed mid node is also a corner of another element")
        s.mrel = np.bincount(inv, np.repeat(s.M10[c10] / 4 * RM, 6)); s.ncond = len(s.mid)
        s.mark = 1e-9 * s.mrel; st.m_np[s.mid] += s.mark; st.is_mid[s.mid] = True; st.mid_np = np.zeros(st.nn)
        s.mid_index = np.full(st.nn, -1, np.int32); s.mid_index[s.mid] = np.arange(s.ncond)

    def link(s, st):
        if not s.ncond: return
        extra = np.maximum(st.m_np[s.mid] - s.mark, 0); extra[extra < 1e-6 * s.mark] = 0        # mass others put on mid nodes
        np.add.at(st.m_np, s.ends, 0.5 * extra[:, None]); s.mrel = s.mrel + RM * extra; st.m_np[s.mid] = s.mark; st.mid_np[s.mid] = s.mrel

    def _straight(s, st):
        """Mid nodes that OpenCourant keeps on their edge: RIGMODIF, RBE2MODIF, BCSMODIF, INT2MODIF and FIXMODIF_ND in dim_s10edg.F."""
        d = s.d; mid, ends = s.mid, s.ends
        def on(g, own=()): q = np.zeros(st.nn, bool); q[d.grnod[g]] = True; q[list(own)] = True; return q
        k = (st.m_np[mid] == 0) | st.fixed_np[mid]; code = np.zeros(st.nn, np.int64)    # code: kinds of kinematic condition of a node (IKINE)
        for b in d.bcs: q = on(b.gr); k |= q[mid] | q[ends].all(1); code[q] |= 1
        g = [(8, b) for b in d.rbody] + [(2048, b) for b in d.rbe2]                     # hundreds of small groups on a real deck: all at once, as a table node x group
        if g:
            from scipy.sparse import csr_matrix
            n = [np.unique(np.append(d.grnod[b.gr], b.master)) for _, b in g]; j = np.repeat(np.arange(len(g)), [len(x) for x in n]); n = np.concatenate(n)
            for bit in (8, 2048): code[n[np.array([x for x, _ in g])[j] == bit]] |= bit
            q = np.zeros(st.nn, bool); q[n] = True; k |= q[mid]; e = np.flatnonzero(q[ends].all(1))
            M = csr_matrix((np.ones(len(n), np.int32), (n, j)), (st.nn, len(g))); k[e] |= np.asarray(M[ends[e, 0]].multiply(M[ends[e, 1]]).sum(1)).ravel() > 0        # both ends in the same group
        code[(st.m_np == 0) & (code & 2056 == 0)] |= 2                                  # slaves of kinematic ties
        for w in d.rwall:
            h = (d.X - w.p) @ w.n; q = (h >= 0) & (h <= w.dist) if w.dist else np.zeros(st.nn, bool)
            if w.gr1: q |= on(w.gr1)
            if w.gr2: q &= ~on(w.gr2)
            code[q] |= 4
        return k | ((code[ends[:, 0]] > 0) & (code[ends[:, 0]] == code[ends[:, 1]]))

    def start(s, st):
        if s.empty: return
        K, A = s.K, st.arr; np_, T = s.K.T.np, s.K.T; f = lambda x, t: A(np.asarray(x).astype(np_), t); big = lambda x: A(np.asarray(x).astype(st.T.np), st.real)
        s.par = f(s.P, K.par_t); s.tabw = A(s.tab, wp.vec2i); s.txw, s.tyw = A(s.tx, wp.float64), A(s.ty, wp.float64); s.c5 = A(s.P[:, [E0, AA, ESM, EMX, YEM]], K.vec5d)
        s.pmw = (A(s.pm[0].astype(np.int32), wp.int32), A(s.pm[1].astype(np.int32), wp.int32), big(s.pm[2]))
        s.km = st.zeros(st.nn if s.ncond else 1, st.real); s.groups = []
        k, k4 = s.law[s.r10] == 2, s.nod[s.r4]; two = k.any() or k4.any(); s.dn = st.zeros(st.nn if two else 1, st.real); s.dtd = None; av, av4 = np.zeros(len(s.t10), np.int32), np.zeros(len(s.t4), np.int32)
        hot = np.zeros(st.nn if two else 1, np.uint8); hot[s.t4[k4]] = 1; s.hot = A(hot, wp.uint8)              # a TETRA4 with Itetra4 = 3 needs its nodes from the start
        s.fc = st.zeros(2 * 32, wp.int32)         # per group: elements at small strain, elements removed
        if two:                                                # averaged volume change: not where two materials meet
            c = np.r_[s.t10[k][:, :4], s.t4[k4]]; mat = np.array([s.d.parts[int(p)].mat for p in s.pids])[np.r_[s.r10[k], s.r4[k4]]]; lo, hi = np.full(st.nn, np.inf), np.full(st.nn, -np.inf)
            for i in range(4): np.minimum.at(lo, c[:, i], mat); np.maximum.at(hi, c[:, i], mat)
            one = (lo == hi)[c].all(1); av[k], av4[k4] = one[:k.sum()], one[k.sum():]
            v = np.bincount(c.ravel(), np.repeat(np.r_[s.V10[k], s.V4[k4]], 4), st.nn); n = np.flatnonzero(v); s.avg = (A(n.astype(np.int32), wp.int32), big(1 / v[n]))
        for ten, c, r, G, V in ((1, s.t10, s.r10, s.G10, s.V10), (0, s.t4, s.r4, s.G4, s.V4)):
            for law in (2, 70):
                for dm in (0, 1):
                    for cond, fl in ((c_, f_) for c_ in (0, 1) for f_ in ((0, 1) if law == 2 else (0,))):
                        k = np.flatnonzero((s.law[r] == law) & (s.fail[r] == bool(fl)) & (s.damped[r] == bool(dm)) & ((s.cond if ten else s.nod)[r] == bool(cond)))      # TETRA4: cond is Itetra4 = 3
                        if not len(k): continue
                        k = k[np.argsort(c[k].min(1), kind="stable")]                          # neighbours close in memory
                        npt = 4 if ten else 1; ng = npt * len(k); s8 = np.zeros((ng, 8), np_); q = np.repeat(r[k], npt)
                        if law == 70: s8[:, 2] = s.P[q, E0]; s8[:, 6] = 1.0                       # m70init.F
                        if (law, dm, fl) not in K.built: K.built[law, dm, fl] = K.build(law, dm, fl)
                        kn = K.built[law, dm, fl]; ig = len(s.groups); fs = np.zeros((len(k) if fl else 1, 5)); fs[:, 0] = 1; h3 = np.zeros((ng if law == 70 else 1, 3)); h3[:, 1] = s.P[q, E0] if law == 70 else 0
                        s.groups.append(core.NS(ten=ten, law=law, cond=cond, fail=fl, fs=f(fs, K.vec5), ids=k, n=len(k), npt=npt, kernel=kn.t10 if ten else kn.t4,
                            conn=A(c[k], K.idx10 if ten else wp.vec4i), G=f(G[k], T.mat33), V=f(V[k], s.el), row=A(r[k], wp.int32), s8=A(s8, K.vec8),
                            e6=st.zeros(ng if law == 70 else 1, K.vec6), h3=A(h3, wp.vec3d), Q=st.zeros(len(k) if law == 70 else 1, T.mat33), av=A((av if ten else av4)[k], wp.int32), mu=st.zeros(len(k) if cond and not ten else 1, s.el), vh=st.zeros(ng if dm else 1, K.mat36), en=st.zeros(len(k), K.vec4),
                            of=st.zeros(len(k), wp.int32), fc=s.fc[2 * ig:2 * ig + 2], fF=st.zeros(5 * CAP if law == 2 else 1, T.mat33), fR=st.zeros(CAP if law == 2 else 1, K.vec8d), seen=np.zeros(len(k), np.int32), told=(0, 0)))
        if s.ncond:
            s.straight = s._straight(st); mr = np.where(s.straight, 0, s.mrel)
            m, mi, v = st.m.numpy(), st.mi.numpy(), st.v.numpy(); m[s.mid] = mr; mi[s.mid] = np.where(mr > 0, 1 / np.where(mr > 0, mr, 1), 0); st.m.assign(m); st.mi.assign(mi)
            s.midw, s.endw, s.strw = A(s.mid.astype(np.int32), wp.int32), A(s.ends.astype(np.int32), wp.vec2i), A(s.straight.astype(np.int32), wp.int32)
            s.vrel = st.zeros(s.ncond, st.T.vec3); s.fp, s.kp = st.zeros(s.ncond, st.T.vec3), st.zeros(s.ncond, st.real); s._split(st); s._follow(st, 0.0)

    # ---- step ---------------------------------------------------------------------------------------------------------------------
    def forces(s, st, t, dt):
        if s.empty: return
        if s.ncond and not s.late.used: raise RuntimeError("condensed TETRA10: put solids.late at the end of the parts list")
        R = s.el; wk = int(st.want_k)
        if wk and s.ncond: s.km.zero_()
        if s.damped.any() and dt != s.dtd: s.dtd = dt; core.launch(s.K.decay, len(s.pids), [s.par, s.el(dt)], st.device)
        two = [g for g in s.groups if g.law == 2 and (g.ten or g.cond)]
        if two:
            s.dn.zero_()
            for g in two: wp.launch(s.K.dilate if g.ten else s.K.dilate4, g.n, [g.of, g.conn, g.G, g.V, st.u, s.dn] + ([s.hot] if g.ten else []), device=st.device)
            wp.launch(s.K.ratio, len(s.avg[0]), [*s.avg, s.dn], device=st.device)
        for g in s.groups:
            a = [g.conn, g.G, g.V, g.row, s.par, s.tabw, s.txw, s.tyw, st.u, st.v, g.s8, g.e6, g.h3, s.c5, g.vh, g.fs, g.en, st.f, st.k, g.Q]; b = [g.of, g.fc, g.fF, g.fR, R(s.del2), R(dt), wk]
            wp.launch(g.kernel, g.n, a + ([s.dn, s.hot, g.av, s.km, *b, g.cond, R(s.squeeze)] if g.ten else [*b, s.safe4, g.cond, s.dn, g.av, g.mu]), device=st.device)

    def _split(s, st):
        """Mid nodes that a constraint reads or loads take their turn before and after the constraints; all others once: force before, velocity after."""
        q = np.zeros(st.nn, bool)
        for p in getattr(getattr(st, "_links", None), "parts", []): g = p.graph(); q[g[2]] = q[g[4]] = True
        q = q[s.mid]; s.tw, s.on = (st.arr(np.flatnonzero(x).astype(np.int32), wp.int32) for x in (q, ~q))

    def _pass(s, st, sel, first):
        if len(sel): core.launch(s.K.pass_on, len(sel), [sel, s.midw, s.endw, s.strw, st.f, st.k, s.km, s.fp, s.kp, first, int(sel is s.tw), int(st.want_k)], st.device)

    def _follow(s, st, dt, sel=None):
        for q in () if not s.ncond else (s.tw, s.on) if sel is None else (sel,):
            if len(q): core.launch(s.K.follow, len(q), [q, s.midw, s.endw, s.strw, st.f, st.mi, s.vrel, st.v, st.real(dt)], st.device)

    def gather(s, st, t, dt):
        if s.ncond: s._pass(st, s.tw, 1); s._pass(st, s.on, 1)

    def scatter(s, st, t, dt):
        if s.ncond: s._follow(st, st.dtv, s.tw)

    # ---- results ------------------------------------------------------------------------------------------------------------------
    def _en(s):
        """(part, 4): internal incl. plastic, plastic, bulk viscosity, damping."""
        o = s.st.zeros(max(1, 0 if s.empty else len(s.pids)), wp.vec4d)
        for g in s.groups: k, c = core.stretch(s.st.device, g.n); wp.launch(s.K.by_part, k, [g.row, g.en, g.n, c, o], device=s.st.device)
        return o.numpy()

    def energy(s, st):
        if s.empty: return {}
        a = s._en(); e = a.sum(0); r = {"internal": e[0], "plastic_part_of_internal": e[1], "viscous": e[2]}
        if s.damped.any(): r["maxwell"] = e[3]; r["maxwell_foam_part"] = a[s.law == 70, 3].sum()      # OpenCourant counts only the foam's as internal energy
        return r

    def strain_energy_by_part(s):
        """part id -> internal energy, N mm (elastic + plastic work, as OpenCourant's INTERNAL ENERGY without bulk viscosity)."""
        return {} if s.empty else {int(p): float(e) for p, e in zip(s.pids, s._en()[:, 0])}

    def record(s, st, t):
        """mom<part> N s, vel<part> mm/s (mass average over the elements' own mass), yielded<part> number of yielded Gauss points."""
        if s.empty: return {}
        n = len(s.pids); o = st.zeros(n, wp.vec3d); y = st.zeros(n, wp.int32)
        wp.launch(s.K.momentum, len(s.pm[0]), [*s.pmw, st.v, o], device=st.device)
        for g in s.groups:
            if g.law == 2: wp.launch(s.K.yielded, g.n * g.npt, [g.row, g.s8, g.npt, y], device=st.device)
        o, y, r = o.numpy(), y.numpy(), {}
        for i, p in enumerate(s.pids):
            r[f"mom{p}"] = o[i]; r[f"vel{p}"] = o[i] / s.part_mass[i]
            if s.law[i] == 2: r[f"yielded{p}"] = int(y[i])
        return r

    def _element(s, fn, dtype=float):
        out = np.zeros((len(s.t10) + len(s.t4),) + np.shape(fn(s.groups[0]))[1:], dtype)
        for g in s.groups: out[g.ids + (0 if g.ten else len(s.t10))] = fn(g)
        return out

    def eps_p(s, mean=False):
        """Largest plastic strain over the Gauss points, per element: all of deck.t10, then all of deck.t4 (0 for LAW70).
        mean=True: mean over the Gauss points, which is what OpenCourant writes into its animation files."""
        fn = np.mean if mean else np.max
        return np.zeros(0) if s.empty else s._element(lambda g: fn(g.s8.numpy()[:, 6].reshape(-1, g.npt), 1).astype(float) * (g.law == 2))

    def stress(s):
        """Mean stress over the Gauss points per element (xx yy zz xy yz zx), same order as eps_p."""
        def fn(g):
            if g.law == 70: x = g.e6.numpy().astype(float)
            else: q = g.s8.numpy().astype(float); x = q[:, :6].copy(); x[:, :3] -= q[:, 7:8]
            return x.reshape(-1, g.npt, 6).mean(1)
        return np.zeros((0, 6)) if s.empty else s._element(fn)

    def kinetic(s, st):
        """Kinetic energy of ALL translating nodes of the model: mid nodes count with their relative mass and velocity, as in OpenCourant."""
        v, m = st.v.numpy().astype(float), st.m.numpy().astype(float); e = 0.5 * m * (v ** 2).sum(1)
        if s.ncond: e[s.mid] = 0.5 * m[s.mid] * (s.vrel.numpy().astype(float) ** 2).sum(1)
        return e.sum()

    def events(s):
        """Elements that were removed or went over to small strain since the last call: list of (deck element id, part id, removed or not)."""
        out = []
        if s.empty: return out
        n = s.fc.numpy()
        for i, g in enumerate(s.groups):
            c = tuple(n[2 * i:2 * i + 2])
            if c == g.told: continue
            g.told = c; o = g.of.numpy().copy(); k = np.flatnonzero((o < 0) != (g.seen < 0)); q = np.flatnonzero((o > 0) & (g.seen == 0)); g.seen = o
            ids, part = (s.d.t10_id, s.d.t10_part) if g.ten else (s.d.t4_id, s.d.t4_part); out += [(int(ids[g.ids[i]]), int(part[g.ids[i]]), rem) for w, rem in ((q, False), (k, True)) for i in w]
        return out

    def bad_elements(s):
        """Deck element ids whose corner tetrahedron is turned inside out."""
        u = s.st.u.numpy().astype(float); X = s.st.X + u; bad = []
        for c, i in ((s.t10, s.d.t10_id), (s.t4, s.d.t4_id)):
            V = np.linalg.det(np.stack([X[c[:, k]] - X[c[:, 0]] for k in (1, 2, 3)], 2)); bad.append(i[V <= 0])
        return np.concatenate(bad)


class _Late(core.Part):
    """Last word on condensed mid nodes: passes on forces that ties put on them, and sets their velocity after all constraints and walls."""
    name = "solids.late"
    def __init__(s, sol): s.sol, s.used = sol, False
    def start(s, st): s.used = True
    def gather(s, st, t, dt):
        if s.sol.ncond: s.sol._pass(st, s.sol.tw, 0)
    def scatter(s, st, t, dt):
        if s.sol.ncond: s.sol._follow(st, 0.0, s.sol.tw); s.sol._follow(st, st.dtv, s.sol.on)
