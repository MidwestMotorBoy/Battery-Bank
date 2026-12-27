"""Runs a whole deck: python run.py DECK_0000.rad[.gz] OUT.npz [--device cuda:0] [--real 32|64] [--tend 0.0025] [--ref OC_FOLDER|ref.npz] ...

Puts the parts together in the order they need (CONTRACT.md), records what report.py wants, prints progress with an energy balance, and
with --ref prints the comparison table at the end. --profile N prints where the time goes over N steps and stops."""
import argparse, os, sys, time
from types import SimpleNamespace as NS
import numpy as np, warp as wp
import core, deck as deckmod, report, solids
from solids import Solids
from shells import Shells
from links import Rbe2, Rbody, Rbe3, Tied
from loads import AddedMass, InitialVelocity, Held, PointLoads, Springs, Floor
from contact import Contact
from erosion import Erosion

_k = {}


def _kernels(real):
    if real in _k: return _k[real]
    T = core.types(real); vec3 = T.vec3; f8 = wp.float64

    @wp.kernel(module="unique")
    def means(node: wp.array(dtype=wp.int32), col: wp.array(dtype=wp.int32), w: wp.array(dtype=f8), v: wp.array(dtype=vec3), n: int, c: int, out: wp.array(dtype=wp.vec3d)):
        # in this and the sums below a thread first adds up c entries of its own (core.stretch), here as long as they are of one part
        b = wp.tid() * c; r = col[b]; q = wp.vec3d()
        for i in range(b, wp.min(b + c, n)):
            if col[i] != r: out[r] += q; q = wp.vec3d(); r = col[i]
            a = v[node[i]]; q += wp.vec3d(f8(a[0]), f8(a[1]), f8(a[2])) * w[i]
        out[r] += q

    @wp.kernel(module="unique")
    def fastest(v: wp.array(dtype=vec3), skip: wp.array(dtype=wp.uint8), out: wp.array(dtype=f8)):
        i = wp.tid()
        if skip[i] == wp.uint8(0): wp.atomic_max(out, 0, f8(wp.dot(v[i], v[i])))

    @wp.kernel(module="unique")
    def pick(node: wp.array(dtype=wp.int32), u: wp.array(dtype=vec3), out: wp.array(dtype=vec3)):
        i = wp.tid(); out[i] = u[node[i]]

    @wp.kernel(module="unique")
    def spin_energy(j: wp.array(dtype=real), w: wp.array(dtype=vec3), out: wp.array(dtype=f8)):
        i = wp.tid()
        if j[i] > real(0.0): wp.atomic_add(out, 0, f8(real(0.5) * j[i] * wp.dot(w[i], w[i])))

    @wp.kernel(module="unique")
    def move_energy(m: wp.array(dtype=real), v: wp.array(dtype=vec3), skip: wp.array(dtype=wp.uint8), n: int, c: int, out: wp.array(dtype=f8)):
        b = wp.tid() * c; q = f8(0.0)
        for i in range(b, wp.min(b + c, n)):
            if skip[i] == wp.uint8(0): q += f8(real(0.5) * m[i] * wp.dot(v[i], v[i]))
        wp.atomic_add(out, 0, q)

    @wp.kernel(module="unique")
    def mid_energy(mid: wp.array(dtype=wp.int32), m: wp.array(dtype=real), r: wp.array(dtype=vec3), n: int, c: int, out: wp.array(dtype=f8)):
        b = wp.tid() * c; q = f8(0.0)
        for i in range(b, wp.min(b + c, n)): q += f8(real(0.5) * m[mid[i]] * wp.dot(r[i], r[i]))
        wp.atomic_add(out, 0, q)
    _k[real] = NS(means=means, pick=pick, fastest=fastest, spin_energy=spin_energy, move_energy=move_energy, mid_energy=mid_energy)
    return _k[real]


class Drop:
    """All parts of one deck, ready to step."""

    def __init__(s, d, device="cpu", real=wp.float32, cfl=None, kevery=1, probes=(), board=71, margin=0.12, mode="condensed", dtmin=None, elements=None, ahead=0, failure=True, squeeze=solids.SQUEEZE):
        s.d, s.board = d, board; s.st = st = core.State(d.X, real, device)
        s.loads = PointLoads(d, st); s.floor = Floor(d, st); s.held = Held(d, st); s.solids = Solids(d, st, mode=mode, elements=elements, failure=failure, squeeze=squeeze); s.shells = Shells(d, st, failure=failure)
        s.springs = Springs(d, st); s.contact = Contact(d, st, margin=margin)
        s.links = [Rbe2(d, st), Rbody(d, st), Rbe3(d, st), Tied(d, st)]
        s.erosion = Erosion(d, st, s.solids, s.contact, s.links[3])
        parts = [AddedMass(d, st), InitialVelocity(d, st), s.loads, s.floor, s.held, s.solids, s.shells, s.springs, s.contact, s.erosion, *s.links, s.solids.late]
        s.sim = core.Sim(st, parts, cfl=cfl or d.run.dtscale, dtmin=d.run.dtmin if dtmin is None else dtmin, kevery=kevery, ahead=ahead)
        s.K = _kernels(real); A = st.arr
        n, c, w, s.part_ids, s.part_m = report.part_weights(d); s.pw = [A(n.astype(np.int32), wp.int32), A(c.astype(np.int32), wp.int32), A(w, wp.float64)]
        s.pv = st.zeros(len(s.part_ids), wp.vec3d); s.watch = report.watch_nodes(d, extra=probes)
        s.gap = report.CellGap(d); s.gn, s.gu = A(s.gap.nodes.astype(np.int32), wp.int32), st.zeros(max(len(s.gap.nodes), 1), st.T.vec3)
        s.wn = A(s.watch.astype(np.int32), wp.int32); s.wu = st.zeros(len(s.watch), st.T.vec3); s.e, s.er = st.zeros(1, wp.float64), st.zeros(1, wp.float64); s.fast = st.zeros(1, wp.float64); s.vmax = max([float(np.linalg.norm(q.v)) for q in d.inivel], default=0.0)
        s.frames = None; s.ended = "running"; s.about = {}; s.skip = A(np.asarray(getattr(st, "is_mid", np.zeros(st.nn, bool))).astype(np.uint8), wp.uint8); s.log = []; s.seen = -1; s.named = 0

    def kinetic(s):
        st = s.st
        def L(k, n, *a): m, c = core.stretch(st.device, n); wp.launch(k, m, [*a, n, c, s.e], device=st.device)
        s.e.zero_(); s.er.zero_(); L(s.K.move_energy, st.nn, st.m, st.v, s.skip); wp.launch(s.K.spin_energy, st.nn, [st.j, st.w, s.er], device=st.device)
        if s.solids.ncond: L(s.K.mid_energy, len(s.solids.mid), s.solids.midw, st.m, s.solids.vrel)
        return float(s.e.numpy()[0]), float(s.er.numpy()[0])

    def record(s, slow):
        """One record in the names of report.py. slow: also the board strain and the watched nodes."""
        st = s.st; s.pv.zero_(); n = len(s.pw[0]); m, c = core.stretch(st.device, n); wp.launch(s.K.means, m, [*s.pw, st.v, n, c, s.pv], device=st.device)
        r = {"t": st.t, "added": st.added / st.mass0, "part_v": s.pv.numpy().ravel().copy(), "dt": st.dt, "steps": st.n}
        if s.d.rwall: f = s.floor.record(st, st.t); r["floor_n"] = f["floor_impulse"].copy(); r["floor_p"] = -(f["floor_impulse"] + f["floor_impulse_t"])
        if s.d.type24: c = s.contact.record(st, st.t); r["contact_n"] = np.concatenate([c[f"PN{i}"] for i in s.contact.ids]); r["contact_p"] = r["contact_n"] + np.concatenate([c[f"PF{i}"] for i in s.contact.ids])
        if s.d.springs: r.update({k: v.copy() for k, v in s.springs.record(st, st.t).items()})
        E = {}
        for p in s.sim.parts: E.update({f"{p.name}_{k}": v for k, v in p.energy(st).items()})
        k, r["E_rot"] = s.kinetic(); r["E_kin"] = k + r["E_rot"]; r["E_parts"] = np.array(list(E.values())); s.E_names = list(E); r["E_int"] = sum(E.get(k, 0.0) for k in ("solids_internal", "solids_viscous", "solids_maxwell_foam_part", "shells_internal", "springs_springs"))      # what OpenCourant calls I-ENERGY
        if slow:
            if len(s.watch): wp.launch(s.K.pick, len(s.watch), [s.wn, st.u, s.wu], device=st.device); r["watch_u"] = s.wu.numpy().ravel().copy()
            if s.gap.pairs: wp.launch(s.K.pick, len(s.gn), [s.gn, st.u, s.gu], device=st.device); r["cell_gap"] = s.gap(st.X[s.gap.nodes] + s.gu.numpy())
            if s.shells.n:
                q = s.shells.surface_strain(); k = q.part == s.board
                if k.any(): r["board_eps"] = np.concatenate([np.abs(q.prin_upper[k]).max(1), np.abs(q.prin_lower[k]).max(1)])
        if s.erosion.on:
            if s.erosion.looks != s.seen: s.seen = s.erosion.looks; q = s.erosion.by_part(); s.gone = np.array([q.get(int(p), (0, 0.0)) for p in s.solids.pids], float)
            r["gone"], r["gone_mass"] = s.gone.T.copy()                                         # per part of gone_ids: elements removed so far and their mass, t
        s.log.append(r); return r

    def run(s, tend, fast=2e-6, slow=1e-5, say=2e-5, out=None, wall=None, early=None):
        """Steps to tend. fast: seconds between records, which cost time on the card. 5e-6 leaves the g of board and cells alone (0.01 %) but moves the floor force by 0.4 %. Stops early when a value is not finite, a node runs away or after `wall` seconds; `ended` says how it went.
        early: hold time of the rule in stop.py, which then may end the run once every peak is past."""
        st, T0 = s.st, time.time(); i = j = k = 0; saved = T0; cost = 0.0; due = early or 0.0; pairs = report.seal_pairs(s.d) if early else None
        while True:
            t = st.t * (1 + 1e-9)
            if t >= i * fast or st.t >= tend:
                r = s.record(t >= j * slow or st.t >= tend); i = int(t / fast) + 1
                if t >= j * slow: j = int(t / slow) + 1
                if not np.isfinite(r["part_v"]).all(): print("NOT FINITE at", st.t); s.ended = "not finite"; break
                over = False
                if early and "watch_u" in r and t >= due:
                    import stop
                    q = stop.check(report.shape_log(report.pack_log(s.log, **s.const())), s.d, early, tend, pairs); over = q.stop and st.t < tend; due = max(st.t + 5e-5, q.turn + early)
                    if over: print(f"EARLY STOP at {st.t * 1e3:.4f} ms: the pack turned round at {q.turn * 1e3:.3f} ms and no watched peak has grown for {early * 1e3:.2f} ms", flush=True)
                    elif st.t >= q.turn + early: print(f"  t {st.t * 1e3:.4f} ms: goes on, still changing: {', '.join(q.wait)}", flush=True)
                if s.frames:
                    s.frames.th(r)
                    if t >= s.frames.due * s.frames.every or st.t >= tend or over: s.frames.take(); s.frames.due = int(t / s.frames.every) + 1
                ev = s.solids.events()
                q = max(0, 40 - s.named); s.named += len(ev)                                        # the first 40 by name, after that only how many
                for n, p, gone in ev[:q]: print(f"  t {st.t * 1e3:.4f} ms: element {n} of part {p} " + ("broken or crushed, removed" if gone else "turned inside out, goes on at small strain"), flush=True)
                if len(ev) > q: print(f"  t {st.t * 1e3:.4f} ms: {len(ev) - q} more elements removed or at small strain, {s.named} so far", flush=True)
                if s.vmax > 0:
                    s.fast.zero_(); wp.launch(s.K.fastest, st.nn, [st.v, s.erosion.free if s.erosion.on else s.skip, s.fast], device=st.device)
                    if s.fast.numpy()[0] > (100 * s.vmax) ** 2:
                        v = np.linalg.norm(st.v.numpy(), axis=1) * (s.erosion.free.numpy() == 0 if s.erosion.on else 1); n = int(np.argmax(v)); print(f"STOPPED at {st.t * 1e3:.4f} ms: node {s.d.nid[n]} at {np.round(st.X[n] + st.u.numpy()[n], 2)} runs away with {v[n] / 1e3:.0f} m/s", flush=True); s.ended = "runaway"; break
                if t >= k * say or st.t >= tend or over:
                    k = int(t / say) + 1; el = time.time() - T0; e = dict(zip(s.E_names, r["E_parts"]))
                    print(f"t {st.t * 1e3:.4f} ms  step {st.n}  dt {st.dt * 1e6:.4f} us  added {r['added'] * 100:.3f} %  Ekin {r['E_kin']:.1f}  " + "  ".join(f"{a} {b:.2f}" for a, b in e.items() if abs(b) > 1e-3) + f"  [{el:.0f} s, {el / max(st.n, 1) * 1e3:.2f} ms/step]", flush=True)
                    if s.frames: s.frames.say(r, e)
                    if out and time.time() - saved > max(20 * cost, 5): saved = time.time(); s.save(out, False); cost = time.time() - saved; saved += cost      # at most 5 % of the time
                if over: s.ended = "early stop"; break
                if st.t >= tend: s.ended = "normal"; break
                if wall and time.time() - T0 > wall: s.ended = "wall time"; break
            s.sim.step()
            if s.frames: s.frames.finish()
        s.seconds = time.time() - T0
        if s.frames: print(s.frames.close(s.ended), flush=True)
        if out: s.save(out)
        return s.log

    def const(s):
        e = dict(zip(("gone_element", "gone_part", "gone_time", "gone_element_mass"), s.erosion.removed()), gone_ids=np.asarray(s.solids.pids)) if s.erosion.on else {}
        return dict(**e, **s.about, part_ids=s.part_ids, part_m=s.part_m, ended=np.array(s.ended), contact_ids=np.array(getattr(s.contact, "ids", [])), spring_ids=np.array([q.id for q in s.d.springs]), watch=s.watch, cell_pairs=np.array(s.gap.pairs), E_names=np.array(getattr(s, "E_names", [])))

    def save(s, path, last=True):
        """Windows refuses to replace a file that another program is just reading. A save on the way is then left out; the last one is tried for a minute, after that it stays under the name PATH.part.npz."""
        for k in range(60 if last else 1):
            try: return report.save_log(path, s.log, **s.const())
            except PermissionError:
                if last: time.sleep(1)
        print(f"{path} is held by another program" + (f", the results are in {path}.part.npz" if last else ", saved again later"), flush=True)

    def profile(s, n):
        """Time of each part's hooks over n steps, with the device brought to rest after each call (so the sum is an upper bound)."""
        T = {}; dev = s.st.device
        def wrap(o, f, nm):
            g = getattr(o, f)
            def h(*a):
                wp.synchronize_device(dev); t = time.perf_counter(); r = g(*a); wp.synchronize_device(dev); T[nm] = T.get(nm, 0) + time.perf_counter() - t; return r
            setattr(o, f, h); return lambda: delattr(o, f)
        undo = [wrap(p, f, f"{p.name if p.name != 'part' else type(p).__name__}.{f}") for p in s.sim.parts for f in ("forces", "gather", "accel", "scatter") if getattr(type(p), f) is not getattr(core.Part, f)] + [wrap(s.sim, "pick_dt", "pick_dt")]
        t = time.perf_counter()
        for _ in range(n): s.sim.step()
        wp.synchronize_device(dev); total = time.perf_counter() - t
        for u in undo: u()
        for k, v in sorted(T.items(), key=lambda x: -x[1]): print(f"  {k:28s}{v / n * 1e3:9.3f} ms/step")
        print(f"  {'rest':28s}{(total - sum(T.values())) / n * 1e3:9.3f} ms/step\n  {'total':28s}{total / n * 1e3:9.3f} ms/step", flush=True)
        print("  " + s.contact.tell(), flush=True)
        if not wp.get_device(dev).is_cuda: return
        # what the card itself spends in every kernel (its own clock), without waiting in between: wall time minus this sum is idle time
        for _ in range(n): s.sim.step()
        wp.synchronize_device(dev); t = time.perf_counter()
        for _ in range(n): s.sim.step()
        wp.synchronize_device(dev); wall = time.perf_counter() - t; wp.timing_begin(cuda_filter=wp.TIMING_ALL)
        for _ in range(n): s.sim.step()
        K = {}
        for r in wp.timing_end(): a = K.setdefault(r.name, [0, 0.0]); a[0] += 1; a[1] += r.elapsed
        print(f"  on the card, by kernel (calls and ms per step); wall time without waiting {wall / n * 1e3:.3f} ms/step")
        for k, (c, v) in sorted(K.items(), key=lambda x: -x[1][1])[:30]: print(f"  {k[:70]:70s}{c / n:7.1f}{v / n:9.3f}")
        print(f"  {'sum on the card':77s}{sum(v for _, v in K.values()) / n:9.3f}")
        for g in s.solids.groups: print(f"  solids group: {'TETRA10' if g.ten else 'TETRA4'} LAW{g.law} damped {int(g.vh.shape[0] > 1)} {g.n} elements", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(); a = p.add_argument
    a("deck"); a("out"); a("--device", default="cuda:0" if wp.is_cuda_available() else "cpu"); a("--real", type=int, default=64); a("--elements", type=int, choices=(32, 64), help="precision inside the solid elements, default: --real"); a("--ahead", type=int, default=0, help="steps between two looks at the step length while added mass holds it at the target, see core.Sim"); a("--tend", type=float); a("--cfl", type=float); a("--kevery", type=int, default=1)
    a("--margin", type=float, default=0.12); a("--mode", default="condensed"); a("--dtmin", type=float); a("--ref"); a("--seal"); a("--noise", type=float, default=0.0); a("--seed", type=int, default=1); a("--profile", type=int, default=0); a("--warm", type=int, default=200); a("--wall", type=float); a("--say", type=float, default=2e-5); a("--plain", nargs="?", const="all", default="", metavar="NAMES", help="switch speed-ups off that change no result, all or a list such as guard,faces (names: core.FAST)"); a("--no-failure", action="store_true", help="leave out the /FAIL cards"); a("--squeeze", type=float, default=solids.SQUEEZE, help="see solids.py, 0: step length as OpenCourant takes it, not safe with squeezed elements")
    a("--frames", metavar="FOLDER", help="write OpenCourant's animation files, time history and listing there (frames.py)"); a("--every", type=float, help="seconds between frames, default /ANIM/DT of the deck")
    a("--early-stop", type=float, nargs="?", const=0.6e-3, metavar="HOLD", help="end the run once the pack has turned round and no watched peak has grown for HOLD seconds (0.6e-3); rule in stop.py. Off by default")
    o = p.parse_args()
    for k in list(core.FAST) if o.plain == "all" else filter(None, o.plain.split(",")):
        if k not in core.FAST: p.error(f"--plain {k}: choose from {', '.join(core.FAST)}")
        core.FAST[k] = False
    o.out += "" if o.out.endswith(".npz") else ".npz"; t = time.time(); d = deckmod.read(o.deck); X0 = d.X; pi = list(report.watch_nodes(d)); d.X = X0 + (np.random.default_rng(o.seed).uniform(-o.noise, o.noise, X0.shape) if o.noise else 0); print(f"read {len(d.X)} nodes, {len(d.t10)} TETRA10, {len(d.t4)} TETRA4, {len(d.sh4)} shells in {time.time() - t:.1f} s", flush=True)
    ref = report.history(d, o.ref) if o.ref else None; pr = ref.get("th_node_ids", np.zeros(0, int)) if ref else np.zeros(0, int); ix = {int(n): i for i, n in enumerate(d.nid)} if len(pr) else {}
    pi += [ix[int(n)] for n in pr]                                       # the pairs of the unmoved deck, so both histories are compared at the same places
    if o.seal:
        pi += report.seal_nodes(d, o.seal).tolist()
    t = time.time(); s = Drop(d, o.device, wp.float32 if o.real == 32 else wp.float64, o.cfl, o.kevery, probes=pi, margin=o.margin, mode=o.mode, dtmin=o.dtmin, elements={32: wp.float32, 64: wp.float64, None: None}[o.elements], ahead=o.ahead, failure=not o.no_failure, squeeze=o.squeeze); print(f"set up in {time.time() - t:.1f} s, {o.device}, float{o.real}, elements float{o.elements or o.real}", flush=True)
    import hashlib, glob
    h = hashlib.sha1(b"".join(open(f, "rb").read() for f in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "*.py"))))).hexdigest()[:10]
    s.about = dict(solver=np.array(h), settings=np.array(" ".join(f"{k}={v}" for k, v in vars(o).items() if k not in ("deck", "out", "ref", "seal", "frames"))), deck=np.array(os.path.basename(o.deck)))
    if o.profile:
        for _ in range(o.warm): s.sim.step()
        s.profile(o.profile); sys.exit()
    if o.frames:
        from frames import Frames
        s.frames = Frames(s, o.frames, o.every)
    s.run(o.tend or d.run.tend, out=o.out, wall=o.wall, say=o.say, early=o.early_stop); print(f"{s.st.n} steps in {s.seconds:.1f} s = {s.seconds / s.st.n * 1e3:.3f} ms/step")
    d.X = X0
    try: print(report.seal_line(report.load_log(o.out), d, o.seal).text)
    except KeyError as e: print(e.args[0])
    if ref:
        caps = report.lumped(o.deck); F = [report.figures(h, d, caps, probes=pr, seal=o.seal) for h in (ref, report.load_log(o.out))]
        txt, ok = report.compare(*F); print(txt); print("ALL LIMITS KEPT" if ok else "LIMIT BROKEN")
