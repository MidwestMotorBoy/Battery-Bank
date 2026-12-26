"""Shared state, number types and the time loop of the drop solver. See CONTRACT.md for the rules every part follows."""
from types import SimpleNamespace as NS
import numpy as np, warp as wp

wp.config.quiet = True
wp.config.enable_backward = False       # no gradients: halves the code to compile
wp.init()
_types = {}
# Speed-ups that change no result, each can be switched off (run.py --plain NAMES) to see on the card what it is worth: bench.py --deck.
#   guard   contact: a step only handles the slots that can close before the next look (contact.py)
#   faces   contact: normals only of the faces those slots can meet
#   sample  contact: common motion of the surface nodes from about 6,000 of them; the largest motion against it still from all
#   blocks  small launches in small blocks of threads: 9,000 shells in blocks of 256 keep only 35 of the 128 processors of a 4090 busy
#   sums    sums over all nodes or elements for the records: every thread adds up a stretch of its own first (atomic adds to one place queue up)
FAST = dict(guard=True, faces=True, sample=True, blocks=True, sums=True)
_cuda = {}


def is_cuda(device):
    if device not in _cuda: _cuda[device] = wp.get_device(device).is_cuda
    return _cuda[device]


def launch(kernel, n, args, device, block=None):
    """wp.launch with a block size that spreads a small launch over the whole card. block: fixed size, for a kernel whose n changes (each size is compiled anew)."""
    if FAST["blocks"] and is_cuda(device):
        b = block or (32 if n <= 8192 else 64 if n <= 32768 else 128 if n <= 65536 else 256)
        if b < 256: return wp.launch(kernel, n, args, device=device, block_dim=b)
    return wp.launch(kernel, n, args, device=device)


def stretch(device, n):
    """(threads, entries each thread adds up) for a sum over n entries. One entry each on the CPU: nothing queues there and the order of the sum stays."""
    c = 256 if FAST["sums"] and is_cuda(device) else 1; return (n + c - 1) // c, c


def types(real):
    """Warp types for one precision: wp.float32 or wp.float64."""
    if real not in _types:
        _types[real] = NS(real=real, vec2=wp.types.vector(2, real), vec3=wp.types.vector(3, real), vec4=wp.types.vector(4, real),
                          mat33=wp.types.matrix((3, 3), real), np=np.float32 if real is wp.float32 else np.float64)
    return _types[real]


_k = {}


def _kernels(real):
    if real in _k: return _k[real]
    T = types(real); R = real; vec3 = T.vec3; DOUBLE = real is wp.float64

    @wp.kernel(module="unique")
    def velocity(f: wp.array(dtype=vec3), mi: wp.array(dtype=real), v: wp.array(dtype=vec3), dt: real):
        i = wp.tid(); v[i] = v[i] + f[i] * (mi[i] * dt)

    @wp.kernel(module="unique")
    def position(u: wp.array(dtype=vec3), uc: wp.array(dtype=vec3), v: wp.array(dtype=vec3), dt: real, x0: wp.array(dtype=vec3)):
        # Single precision: a compensated sum, so 50,000 steps do not drift. Double: rounded as a position is, not as a displacement (uc stays 0). OpenCourant
        # keeps positions, and the foam's E grows out of errors of this size (law70 in solids.py): with smaller ones it grows later and the foam stays damped too long.
        i = wp.tid()
        if DOUBLE: u[i] = ((x0[i] + u[i]) + v[i] * dt) - x0[i]; return
        y = v[i] * dt - uc[i]; t = u[i] + y; uc[i] = (t - u[i]) - y; u[i] = t

    @wp.kernel(module="unique")
    def some(at: wp.array(dtype=wp.int32), f: wp.array(dtype=vec3), mi: wp.array(dtype=real), v: wp.array(dtype=vec3), dt: real):
        i = at[wp.tid()]; v[i] = v[i] + f[i] * (mi[i] * dt)

    @wp.func
    def limit(i: int, m: wp.array(dtype=real), k: wp.array(dtype=real), mi: wp.array(dtype=real), out: wp.array(dtype=wp.float64), dt2: real):
        # hold a free node's own step sqrt(2 m / k) at the target by adding mass (dt2 = (target / cfl)^2, 0: off), then the smallest step of all.
        # Held nodes (1/mass = 0) do not move, so they set no limit. Returns the mass added.
        if mi[i] <= R(0.0) or k[i] <= R(0.0): return R(0.0)
        # dtnoda.F: such a node gets 1.00001 times the mass it needs, but this step is the target itself.
        a = R(0.0); q = m[i]; need = R(0.5) * k[i] * dt2
        if need > q: a = need * R(1.00001) - q; m[i] = q + a; mi[i] = R(1.0) / m[i]; q = need
        wp.atomic_min(out, 0, wp.float64(wp.sqrt(R(2.0) * q / k[i]))); return a

    @wp.kernel(module="unique")
    def limit_move(m: wp.array(dtype=real), k: wp.array(dtype=real), mi: wp.array(dtype=real), out: wp.array(dtype=wp.float64), real_mass: wp.array(dtype=real), dt2: real):
        i = wp.tid(); a = limit(i, m, k, mi, out, dt2)
        if a > R(0.0): wp.atomic_add(out, 1, wp.float64(a * real_mass[i]))

    @wp.kernel(module="unique")
    def limit_turn(at: wp.array(dtype=wp.int32), m: wp.array(dtype=real), k: wp.array(dtype=real), mi: wp.array(dtype=real), out: wp.array(dtype=wp.float64), dt2: real):
        limit(at[wp.tid()], m, k, mi, out, dt2)
    _k[real] = NS(velocity=velocity, position=position, some=some, limit_move=limit_move, limit_turn=limit_turn)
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
        s.t, s.n, s.dt, s.dtv, s.want_k, s.blind = 0.0, 0, 0.0, 0.0, True, False   # dt: last position step; dtv: velocity step (mean of old and new dt)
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
    def __init__(s, st, parts, cfl=0.9, dtmin=0.0, dtmax=None, kevery=1, ahead=0):
        """ahead: while added mass holds the step within 0.2 % of dtmin, take exactly dtmin and read the smallest step back only every `ahead` steps.
        The host can then queue steps while the card works, so a busy PC no longer leaves the card idle. 0: read it every step."""
        s.st, s.parts, s.cfl, s.dtmin, s.dtmax, s.kevery, s.ahead, s.blind, s.fresh = st, parts, cfl, dtmin, dtmax, kevery, ahead, 0, True
        s.K = _kernels(st.real); s._lim = st.zeros(2, wp.float64); s.log = []       # smallest nodal step / cfl, mass added so far
        for p in parts: p.mass(st)
        for p in parts: p.link(st)
        st.freeze()
        for p in parts: p.start(st)
        s.turns = st.arr(np.flatnonzero(st.ji.numpy()).astype(np.int32), wp.int32)            # nodes that can turn: few on a real deck
        mid = np.asarray(getattr(st, 'is_mid', np.zeros(st.nn, bool))); s.moves = st.arr(np.flatnonzero(~mid).astype(np.int32), wp.int32) if mid.any() else None   # condensed mid nodes get their velocity in the solids' scatter
        s.count = st.arr(~mid, st.real)   # relative mass of condensed mid nodes is no real mass

    def step(s):
        st, K, R = s.st, s.K, s.st.real; L = lambda k, a: wp.launch(k, st.nn, a, device=st.device)
        st.want_k = st.n % s.kevery == 0; st.blind = s.blind > 0         # blind: the host reads nothing back in this step
        st.f.zero_(); st.mo.zero_()
        if st.want_k: st.k.zero_(); st.kr.zero_()
        for p in s.parts: p.forces(st, st.t, st.dt)
        for p in s.parts: p.gather(st, st.t, st.dt)
        old = st.dt
        if st.want_k: s.pick_dt()
        st.dtv = 0.5 * (old + st.dt)              # central difference; the first velocity step is a half step
        for p in s.parts: p.accel(st, st.t, st.dt)
        if s.moves is None: L(K.velocity, [st.f, st.mi, st.v, R(st.dtv)])
        for at, a in ((s.moves, [st.f, st.mi, st.v]), (s.turns, [st.mo, st.ji, st.w])):
            if at is not None and len(at): launch(K.some, len(at), [at, *a, R(st.dtv)], st.device)
        for p in s.parts: p.scatter(st, st.t, st.dt)
        L(K.position, [st.u, st.uc, st.v, R(st.dt), st.x0])
        st.t += st.dt; st.n += 1

    def pick_dt(s):
        """Largest step the nodal masses and stiffnesses allow; below dtmin, mass is added instead (as /DT/NODA/CST does)."""
        st, K, R = s.st, s.K, s.st.real
        dt2 = R((s.dtmin / s.cfl) ** 2 if s.dtmin > 0 else 0.0)
        if s.fresh: s._lim[:1].fill_(1e30); s.fresh = False                             # smallest since the last look
        wp.launch(K.limit_move, st.nn, [st.m, st.k, st.mi, s._lim, s.count, dt2], device=st.device)
        if len(s.turns): launch(K.limit_turn, len(s.turns), [s.turns, st.j, st.kr, st.ji, s._lim, dt2], st.device)
        if s.blind > 0: s.blind -= 1; return
        q = s._lim.numpy(); s.fresh = True; st.added = float(q[1]); dt = s.cfl * float(q[0])
        st.dt = min(dt, s.dtmax or 1e30, 1.1 * st.dt if st.dt else 1e30)          # resol.F: at most 10 % longer than the last
        if s.ahead and s.dtmin * (1 - 1e-9) <= st.dt <= 1.002 * s.dtmin: st.dt = s.dtmin; s.blind = s.ahead - 1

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
