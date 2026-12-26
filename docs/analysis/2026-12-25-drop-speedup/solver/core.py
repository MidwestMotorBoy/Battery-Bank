"""Shared state, number types and the time loop of the drop solver. See CONTRACT.md for the rules every part follows."""
from types import SimpleNamespace as NS
import numpy as np, warp as wp

wp.config.quiet = True
wp.config.enable_backward = False       # no gradients: halves the code to compile
wp.init()
_types = {}


def types(real):
    """Warp types for one precision: wp.float32 or wp.float64."""
    if real not in _types:
        _types[real] = NS(real=real, vec2=wp.types.vector(2, real), vec3=wp.types.vector(3, real), vec4=wp.types.vector(4, real),
                          mat33=wp.types.matrix((3, 3), real), np=np.float32 if real is wp.float32 else np.float64)
    return _types[real]


_k = {}


def _kernels(real):
    if real in _k: return _k[real]
    T = types(real); R = real; vec3 = T.vec3

    @wp.kernel(module="unique")
    def velocity(f: wp.array(dtype=vec3), mi: wp.array(dtype=real), v: wp.array(dtype=vec3), dt: real):
        i = wp.tid(); v[i] = v[i] + f[i] * (mi[i] * dt)

    @wp.kernel(module="unique")
    def position(u: wp.array(dtype=vec3), uc: wp.array(dtype=vec3), v: wp.array(dtype=vec3), dt: real):
        # compensated sum, so 50,000 single-precision steps do not drift
        i = wp.tid(); y = v[i] * dt - uc[i]; t = u[i] + y; uc[i] = (t - u[i]) - y; u[i] = t

    @wp.kernel(module="unique")
    def nodal_dt(m: wp.array(dtype=real), k: wp.array(dtype=real), mi: wp.array(dtype=real), out: wp.array(dtype=real)):
        i = wp.tid()                                         # held nodes (1/mass = 0) do not move, so they set no limit
        if k[i] > R(0.0) and mi[i] > R(0.0): wp.atomic_min(out, 0, wp.sqrt(R(2.0) * m[i] / k[i]))

    @wp.kernel(module="unique")
    def scale_mass(m: wp.array(dtype=real), k: wp.array(dtype=real), mi: wp.array(dtype=real), added: wp.array(dtype=wp.float64), real_mass: wp.array(dtype=real), dt2: real):
        # hold every free node's own step sqrt(2 m / k) at the target by adding mass (dt2 = (target / cfl)^2)
        i = wp.tid()
        if mi[i] > R(0.0):
            need = R(0.5) * k[i] * dt2
            if need > m[i]:
                wp.atomic_add(added, 0, wp.float64((need - m[i]) * real_mass[i])); m[i] = need; mi[i] = R(1.0) / need
    _k[real] = NS(velocity=velocity, position=position, nodal_dt=nodal_dt, scale_mass=scale_mass)
    return _k[real]


class State:
    """All nodal arrays. Every array has one entry per node of the deck, also for nodes without rotation."""

    def __init__(s, X, real=wp.float32, device="cpu"):
        s.T = T = types(real); s.real, s.device, s.nn = real, device, len(X); s.X = np.asarray(X, float)
        s.m_np = np.zeros(s.nn); s.j_np = np.zeros(s.nn)          # lumped mass and (isotropic) rotary inertia, filled by the parts
        s.v_np = np.zeros((s.nn, 3)); s.fixed_np = np.zeros(s.nn, bool)   # fixed: held completely, never moves
        z = lambda t, n=s.nn: wp.zeros(n, dtype=t, device=device)
        s.x0 = s.arr(s.X, T.vec3)
        s.u, s.uc, s.v, s.f = z(T.vec3), z(T.vec3), z(T.vec3), z(T.vec3)      # displacement (+ compensation), velocity at t-dt/2, force at t
        s.w, s.mo = z(T.vec3), z(T.vec3)                                      # spin rate and moment, in global axes
        s.m, s.mi, s.j, s.ji = z(real), z(real), z(real), z(real)             # mass, 1/mass (0 = held), inertia, 1/inertia
        s.k, s.kr = z(real), z(real)                                          # nodal stiffness sums, only filled on want_k steps
        s.t, s.n, s.dt, s.dtv, s.want_k = 0.0, 0, 0.0, 0.0, True   # dt: last position step; dtv: velocity step (mean of old and new dt)
        s.added = 0.0

    def arr(s, a, dtype, **kw):
        return wp.array(np.asarray(a), dtype=dtype, device=s.device, **kw)

    def zeros(s, n, dtype):
        return wp.zeros(n, dtype=dtype, device=s.device)

    def freeze(s):
        """Copies the start mass, inertia, velocity and held nodes to the device. Called once, after every part has added its share."""
        T = s.T; free = ~s.fixed_np
        inv = lambda a: np.where((a > 0) & free, 1 / np.where(a > 0, a, 1), 0)
        s.m.assign(s.m_np.astype(T.np)); s.mi.assign(inv(s.m_np).astype(T.np)); s.j.assign(s.j_np.astype(T.np)); s.ji.assign(inv(s.j_np).astype(T.np))
        s.v.assign((s.v_np * free[:, None]).astype(T.np)); s.mass0 = s.m_np.sum()


class Part:
    """Base class: each piece of physics overrides what it needs. Order of calls is in Sim.step."""
    name = "part"
    def mass(s, st): pass                       # add to st.m_np / st.j_np / st.v_np / st.fixed_np (numpy, before the run)
    def link(s, st): pass                       # constraints only, after every mass(): move slave mass and inertia to masters, zero the slaves
    def start(s, st): pass                      # after st.freeze(): build device arrays that need the final masses
    def forces(s, st, t, dt): pass              # add to st.f / st.mo; if st.want_k also to st.k / st.kr
    def gather(s, st, t, dt): pass              # constraints: slave f, mo (and k, kr if st.want_k) onto masters
    def accel(s, st, t, dt): pass               # after forces are complete, before velocities change (damping that acts on accelerations)
    def scatter(s, st, t, dt): pass             # after the velocity update: walls, held nodes, slave velocities from masters
    def energy(s, st): return {}                # name -> N mm, for the balance
    def record(s, st, t): return {}             # name -> float or 1-D array, called at output times


class Sim:
    def __init__(s, st, parts, cfl=0.9, dtmin=0.0, dtmax=None, kevery=1):
        s.st, s.parts, s.cfl, s.dtmin, s.dtmax, s.kevery = st, parts, cfl, dtmin, dtmax, kevery
        s.K = _kernels(st.real); s._dtb = st.zeros(1, st.real); s._add = st.zeros(1, wp.float64); s.log = []
        for p in parts: p.mass(st)
        for p in parts: p.link(st)
        st.freeze()
        for p in parts: p.start(st)
        s.count = st.arr(~np.asarray(getattr(st, 'is_mid', np.zeros(st.nn, bool))), st.real)   # relative mass of condensed mid nodes is no real mass

    def step(s):
        st, K, R = s.st, s.K, s.st.real; L = lambda k, a: wp.launch(k, st.nn, a, device=st.device)
        st.want_k = st.n % s.kevery == 0
        st.f.zero_(); st.mo.zero_()
        if st.want_k: st.k.zero_(); st.kr.zero_()
        for p in s.parts: p.forces(st, st.t, st.dt)
        for p in s.parts: p.gather(st, st.t, st.dt)
        old = st.dt
        if st.want_k: s.pick_dt()
        st.dtv = 0.5 * (old + st.dt)              # central difference; the first velocity step is a half step
        for p in s.parts: p.accel(st, st.t, st.dt)
        L(K.velocity, [st.f, st.mi, st.v, R(st.dtv)]); L(K.velocity, [st.mo, st.ji, st.w, R(st.dtv)])
        for p in s.parts: p.scatter(st, st.t, st.dt)
        L(K.position, [st.u, st.uc, st.v, R(st.dt)])
        st.t += st.dt; st.n += 1

    def pick_dt(s):
        """Largest step the nodal masses and stiffnesses allow; below dtmin, mass is added instead (as /DT/NODA/CST does)."""
        st, K, R = s.st, s.K, s.st.real
        for m, k, mi, trans in ((st.m, st.k, st.mi, 1), (st.j, st.kr, st.ji, 0)):
            if s.dtmin > 0:
                s._add.zero_(); wp.launch(K.scale_mass, st.nn, [m, k, mi, s._add, s.count, R((s.dtmin / s.cfl) ** 2)], device=st.device)
                if trans: st.added += float(s._add.numpy()[0])
        s._dtb.fill_(1e30)
        wp.launch(K.nodal_dt, st.nn, [st.m, st.k, st.mi, s._dtb], device=st.device); wp.launch(K.nodal_dt, st.nn, [st.j, st.kr, st.ji, s._dtb], device=st.device)
        dt = s.cfl * float(s._dtb.numpy()[0])
        st.dt = min(dt, s.dtmax or 1e30, 1.05 * st.dt if st.dt else 1e30)

    def run(s, tend, every=None, progress=None):
        nxt = s.st.t
        while s.st.t < tend:
            if every and s.st.t >= nxt:
                r = {"t": s.st.t, "dt": s.st.dt, "added": s.st.added / s.st.mass0}
                for p in s.parts:
                    r.update(p.record(s.st, s.st.t)); r.update({"E_" + k: v for k, v in p.energy(s.st).items()})
                s.log.append(r); nxt += every
                if progress: progress(r)
            s.step()
        return s.log
