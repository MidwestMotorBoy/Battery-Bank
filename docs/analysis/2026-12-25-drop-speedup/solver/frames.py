"""Writes the files of an OpenCourant run from a run of our solver, so that scripts made for OpenCourant's results read ours unchanged.

    fr = Frames(drop, FOLDER)             run.py does this with --frames FOLDER; every= seconds, default the deck's /ANIM/DT
    <root>A001, A002 ...                  animation files: moved nodes, von Mises stress, plastic strain, board strain, displacement, velocity,
                                          contact force, removed elements. What is in them follows the /ANIM lines of the engine deck
    <root>T01                             time history of the /TH blocks, at the /TFILE step. th_to_csv turns it into the usual csv
    <root>_0001.out                       short listing in OpenCourant's columns; NORMAL TERMINATION only after a run that ended as planned

Same as OpenCourant's: the byte layout, names, part titles, units, the ids of nodes and elements.
Different, and allowed by the format: nodes and elements stand in the order of the deck (OpenCourant's own order changes with the number of processors, so
readers have to go by the ids anyway); the lines it draws for rigid bodies and the tree of subsets are left out; the floor is drawn as big as the pack is long.
Stress and plastic strain are those of the step before (0.1 us). Time history values we do not have are NaN, which th_to_csv
prints as inf: impulses of ties (/INTER/TYPE2) and rotations of screws. `HISTORY` below lists what is filled.

Speed: the card packs a frame into one block, already in the file's byte order; it is copied out once, and a thread writes the file while the next
steps run. If the disk is slower than the drop, the run waits (`waited`, printed at the end) instead of piling up memory."""
import os, queue, re, struct, threading, time
from types import SimpleNamespace as NS
import numpy as np, warp as wp
import core

BUFFERS = 3
HISTORY = {"global": "ie ke px py pz mass dt re wext spring contact hourglass e_contact f_contact d_contact plastic added_mass added_pct",
           "PART": "IE KE XMOM YMOM ZMOM MASS HE(0) ERODED(0) HEAT(0)", "INTER": "FNX FNY FNZ FTX FTY FTZ (impulses)", "RWALL": "FNX FNY FNZ FTX FTY FTZ (impulses)",
           "SPRING": "OFF FX FY FZ MX MY MZ LX LY LZ", "NODE": "DX DY DZ VX VY VZ"}
VARS = {"PART": "IE KE XMOM YMOM ZMOM MASS HE TURBKE XCG YCG ZCG XXMOM YYMOM ZZMOM IXX IYY IZZ IXY IYZ IZX RIE KERB RKERB RKE ERODED UNUSED UNUSED HEAT VX VY VZ PW".split(),
        "SPRING": "OFF FX FY FZ MX MY MZ LX LY LZ RX RY RZ IE".split(), "RWALL": "FNX FNY FNZ FTX FTY FTZ".split(),
        "INTER": "FNX FNY FNZ FTX FTY FTZ SFW |FNX| |FNY| |FNZ| ||FN|| |FX| |FY| |FZ| ||F||".split(), "NODE": "DX DY DZ VX VY VZ AX AY AZ VRX VRY VRZ ARX ARY ARZ X Y Z".split()}
DEF = {"PART": [1, 2, 3, 4, 5, 6, 7, 25, 28], "SPRING": list(range(1, 15)), "RWALL": list(range(1, 7)), "INTER": list(range(1, 7)), "NODE": list(range(1, 7))}
TYPE = {"INTER": 101, "RWALL": 102, "SPRING": 6, "NODE": 0}
_k = {}


def _kernels(real):
    if real in _k: return _k[real]
    T = core.types(real); vec3 = T.vec3; f4 = wp.float32; v6 = wp.types.vector(6, real); v8 = wp.types.vector(8, real); f8 = wp.float64; opt = dict(module="unique", enable_backward=False)

    @wp.kernel(**opt)
    def place(x0: wp.array(dtype=vec3), u: wp.array(dtype=vec3), at: int, out: wp.array(dtype=f4)):
        i = wp.tid(); p = x0[i] + u[i]
        for j in range(3): out[at + 3 * i + j] = f4(p[j])

    @wp.kernel(**opt)
    def vector(v: wp.array(dtype=vec3), at: int, out: wp.array(dtype=f4)):
        i = wp.tid(); p = v[i]
        for j in range(3): out[at + 3 * i + j] = f4(p[j])

    @wp.kernel(**opt)
    def minus(v: wp.array(dtype=vec3), w: wp.array(dtype=vec3), at: int, out: wp.array(dtype=f4)):
        i = wp.tid(); p = v[i] - w[i]
        for j in range(3): out[at + 3 * i + j] = f4(p[j])

    @wp.kernel(**opt)
    def element(ids: wp.array(dtype=wp.int32), npt: int, law: int, s8: wp.array(dtype=v8), e6: wp.array(dtype=v6), ep_at: int, vm_at: int, out: wp.array(dtype=f4)):
        # as OpenCourant: mean plastic strain of the Gauss points, von Mises of their mean stress
        i = wp.tid(); s = v6(); ep = real(0.0); w = real(1.0) / real(npt)
        for g in range(npt):
            k = npt * i + g
            if law == 2:
                q = s8[k]; ep += w * q[6]
                for j in range(6): s[j] += w * q[j]
            else: s += e6[k] * w
        p = (s[0] + s[1] + s[2]) / real(3.0); a = s[0] - p; b = s[1] - p; c = s[2] - p
        if ep_at >= 0: out[ep_at + ids[i]] = f4(ep)
        if vm_at >= 0: out[vm_at + ids[i]] = f4(wp.sqrt(real(1.5) * (a * a + b * b + c * c) + real(3.0) * (s[3] * s[3] + s[4] * s[4] + s[5] * s[5])))

    @wp.kernel(**opt)
    def part_ke(node: wp.array(dtype=wp.int32), col: wp.array(dtype=wp.int32), w: wp.array(dtype=f8), v: wp.array(dtype=vec3), out: wp.array(dtype=f8)):
        i = wp.tid(); a = v[node[i]]; out[col[i]] += f8(wp.dot(a, a)) * w[i]

    @wp.kernel(**opt)
    def total(m: wp.array(dtype=real), v: wp.array(dtype=vec3), skip: wp.array(dtype=wp.uint8), out: wp.array(dtype=wp.vec4d)):
        i = wp.tid()
        if skip[i] == wp.uint8(0): out[0] += wp.vec4d(f8(v[i][0]), f8(v[i][1]), f8(v[i][2]), f8(1.0)) * f8(m[i])

    @wp.kernel(**opt)
    def swap(a: wp.array(dtype=wp.uint32)):
        i = wp.tid(); x = a[i]
        a[i] = (x >> wp.uint32(24)) | ((x >> wp.uint32(8)) & wp.uint32(0xFF00)) | ((x << wp.uint32(8)) & wp.uint32(0xFF0000)) | (x << wp.uint32(24))
    _k[real] = NS(place=place, vector=vector, minus=minus, element=element, part_ke=part_ke, total=total, swap=swap); return _k[real]


def _text(s, w): return s.encode("latin1", "replace")[:w - 1].ljust(w, b"\0")
def _name(i, t): return _text(f"{i:9d}:{t[:40]}", 50)


class Frames:
    """Animation files and time history of one run. take() and th() are called by run.py's loop, finish() after the step that follows, close() at the end."""

    def __init__(s, drop, folder, every=None, root=None, th=True):
        d, st = drop.d, drop.st; s.drop, s.d, s.st = drop, d, st; os.makedirs(folder, exist_ok=True); s.folder = folder
        s.root = root or d.run.root or "drop"; s.every = every or d.run.animdt or 1e-5; s.n = 0; s.due = 0; s.pending = None; s.waited = s.busy = 0.0; s.error = None; s.bytes = 0
        old = [f for f in os.listdir(folder) if re.fullmatch(re.escape(s.root) + r"(A\d+|T01|_0001\.out)", f)]
        if old: raise FileExistsError(f"{folder} already holds {len(old)} result files of {s.root}; give an empty folder")
        opt = d.run.anim or ["ELEM/VONM", "ELEM/EPSP", "VECT/DISP", "VECT/CONT", "SHELL/TENS/STRAIN/UPPER", "SHELL/TENS/STRAIN/LOWER"]
        know = ["ELEM/EPSP", "ELEM/VONM", "VECT/VEL", "VECT/DISP", "VECT/CONT", "SHELL/TENS/STRAIN/UPPER", "SHELL/TENS/STRAIN/LOWER"]; s.opt = [k for k in know if k in opt]
        lost = [k for k in opt if k not in know]
        if lost: print("frames: not written, our solver has no such output: /ANIM/" + ", /ANIM/".join(lost), flush=True)
        s.K = _kernels(st.real); s.layout()
        if "VECT/CONT" in s.opt and getattr(drop.contact, "on", False):          # the contact force of a node is what the contact part adds to the nodal force
            s.f0 = wp.zeros_like(st.f); s.want = False; run = drop.contact.forces
            def forces(st, t, dt):
                if not s.want: return run(st, t, dt)
                wp.copy(s.f0, st.f); run(st, t, dt); wp.launch(s.K.minus, st.nn, [st.f, s.f0, s.at["VECT/CONT"], s.out], device=st.device); s.want = False
            drop.contact.forces = forces
        s.todo = queue.Queue(); s.free = queue.Queue(); pin = wp.get_device(st.device).is_cuda
        for _ in range(BUFFERS): s.free.put(wp.zeros(len(s.out), dtype=wp.uint32, device="cpu", pinned=pin))
        s.hist = _History(drop, os.path.join(folder, s.root + "T01"), s.K) if th else None
        s.list = open(os.path.join(folder, s.root + "_0001.out"), "w"); s.lines = 0
        s.list.write(f" {s.root}_0001.out\n ** Written by the GPU drop solver in OpenCourant's columns, not by OpenCourant **\n\n")
        s.thread = threading.Thread(target=s.work, daemon=True); s.thread.start()

    # ---- the file, cut into fixed blocks and blocks that change
    def layout(s):
        d, st = s.d, s.st; nn, i4 = st.nn, lambda *a: b"".join(np.asarray(x).astype(">i4").tobytes() for x in a); wall = d.rwall; nw = 5 * len(wall); fw = 2 * len(wall)
        o = np.argsort(d.sh4_part, kind="stable"); s.sh = o; ns = len(o); e10, e4 = len(d.t10), len(d.t4); ne = e10 + e4
        c3 = np.concatenate([d.t10[:, :4], d.t4[:, :4]]); p3 = np.concatenate([d.t10_part, d.t4_part]); i3 = np.concatenate([d.t10_id, d.t4_id]); o3 = np.argsort(p3, kind="stable"); s.so = np.empty(ne, np.int64); s.so[o3] = np.arange(ne)
        L = 0.5 * (d.X.max(0) - d.X.min(0)).max(); wx, wc, wt = [], [], []
        for j, w in enumerate(wall):                                          # a square around the foot of the pack, as two facets like OpenCourant's
            mid = d.X.mean(0); c = mid - ((mid - w.p) @ w.n) * w.n; a = np.cross(w.n, np.eye(3)[abs(w.n).argmin()]); a /= np.linalg.norm(a); b = np.cross(w.n, a); q = nn + 5 * j
            wx += [c, c - L * a - L * b, c + L * a - L * b, c + L * a + L * b, c - L * a + L * b]; wc += [[q] * 4, [q + 1, q + 4, q + 3, q + 2]]; wt.append(_name(w.id, " " + w.title))
        ends = lambda p: (np.unique(p), np.searchsorted(np.sort(p), np.unique(p), side="right")); ps, es = ends(d.sh4_part); p3u, e3 = ends(p3)
        title = lambda p: _name(int(p), d.parts[int(p)].title)
        elem = [k for k in ("ELEM/EPSP", "ELEM/VONM") if k in s.opt]; vect = [k for k in s.opt if k.startswith("VECT")]; tens = [k for k in s.opt if "TENS" in k]
        label = {"ELEM/EPSP": "Plastic Strain", "ELEM/VONM": "Von Mises", "VECT/VEL": "Velocity", "VECT/DISP": "Displacement", "VECT/CONT": "Contact Forces", "SHELL/TENS/STRAIN/UPPER": "Strain (upper)", "SHELL/TENS/STRAIN/LOWER": "Strain (lower)"}
        names = lambda K: b"".join(_text(label[k], 81) for k in K); f4 = lambda a: np.asarray(a, float).astype(">f4").tobytes(); spr = d.springs; n1 = len(spr)
        # blocks: bytes stay as they are, ("card", key) comes from the packed block, ("host", key) from the shells
        s.at = {}; at = 0
        for k, n in [("x", 3 * nn)] + [(k, 3 * nn) for k in vect] + [(k, ne) for k in elem]: s.at[k] = at; at += n
        s.len = {k: n for k, n in [("x", 3 * nn)] + [(k, 3 * nn) for k in vect] + [(k, ne) for k in elem]}
        s.out = wp.zeros(at, dtype=wp.float32, device=st.device); s.raw = wp.array(ptr=s.out.ptr, dtype=wp.uint32, shape=(at,), device=st.device, copy=False)
        F = [("host", "time"), _text("Time=", 81) + _text("ModAnim", 81) + _text("Radioss Run=", 81), i4([0, 1, int(ne > 0), int(n1 > 0), 0, 0, 0, 0, 0, 0], [nn + nw, ns + fw, len(ps) + len(wall), 0, len(elem), len(vect), len(tens), 0]),
             ("card", "x"), f4(wx), i4(d.sh4[o], wc), np.ones(ns + fw, np.uint8).tobytes(), i4(es, ns + 2 + 2 * np.arange(len(wall))), b"".join([title(p) for p in ps] + wt),
             ("host", "normals"), bytes(6 * nw), names(elem)]
        for k in elem: F += [("host", k), bytes(4 * fw)]
        F += [names(vect)] + [x for k in vect for x in (("card", k), bytes(12 * nw))] + [names(tens)] + [x for k in tens for x in (("host", k), bytes(12 * fw))]
        F += [i4(d.nid, np.zeros(nw), d.sh4_id[o], np.zeros(fw))]
        if ne: F += [i4([ne, len(p3u), len(elem), 0], c3[o3][:, [0, 0, 1, 1, 2, 3, 3, 2]]), ("host", "alive"), i4(e3), b"".join(title(p) for p in p3u), names(elem), *[("card", k) for k in elem], i4(i3[o3])]
        if n1:
            q = np.argsort([x.prop for x in spr], kind="stable"); pp, e1 = ends(np.array([x.prop for x in spr]))
            F += [i4([n1, len(pp), len(elem), 0, 1], np.array([spr[j].n for j in q])), np.ones(n1, np.uint8).tobytes(), i4(e1), b"".join(title(p) for p in pp), names(elem), bytes(4 * n1 * len(elem)), bytes(4 * n1), i4([spr[j].id for j in q])]
        s.file = [F[0]]                                                       # join neighbours that do not change
        for b in F[1:]:
            if isinstance(b, bytes) and isinstance(s.file[-1], bytes): s.file[-1] += b
            else: s.file.append(b)
        s.alive = np.ones(ne, np.uint8); s.gone = 0
        s.g = [(st.arr(s.so[g.ids + (0 if g.ten else e10)].astype(np.int32), wp.int32), g) for g in s.drop.solids.groups]
        s.sn = np.unique(d.sh4) if ns else np.zeros(0, int); s.sc = np.searchsorted(s.sn, d.sh4) if ns else np.zeros((0, 4), int); s.snw = st.arr(s.sn.astype(np.int32), wp.int32); s.su = st.zeros(max(len(s.sn), 1), st.T.vec3)

    # ---- on the way through the run
    def take(s):
        """Packs the frame of this moment on the card. The contact force follows in the next step, then finish() sends it off."""
        t0 = time.perf_counter(); st, K, L = s.st, s.K, lambda k, n, a: wp.launch(k, n, a, device=s.st.device); sol, sh = s.drop.solids, s.drop.shells
        L(K.place, st.nn, [st.x0, st.u, s.at["x"], s.out])
        for k, a in (("VECT/VEL", st.v), ("VECT/DISP", st.u)):
            if k in s.at: L(K.vector, st.nn, [a, s.at[k], s.out])
        ep, vm = s.at.get("ELEM/EPSP", -1), s.at.get("ELEM/VONM", -1)
        for ids, g in s.g: L(K.element, g.n, [ids, g.npt, g.law, g.s8, g.e6, ep, vm, s.out])
        gone = sum(int(g.fc.numpy()[1]) for _, g in s.g)
        if gone != s.gone:
            s.gone = gone; s.alive = np.ones(len(s.alive), np.uint8)
            for ids, g in s.g: s.alive[ids.numpy()[g.of.numpy() < 0]] = 0
        q = NS(t=st.t, alive=s.alive, shell=None)
        if sh.n:
            wp.launch(s.drop.K.pick, len(s.sn), [s.snw, st.u, s.su], device=st.device)
            e = sh.surface_strain(); q.shell = NS(u=s.su.numpy().copy(), up=e.upper, lo=e.lower, f=sh.fo.numpy().astype(float), pl=sh.pla.numpy().astype(float))
        s.pending = q; s.want = True; s.busy += time.perf_counter() - t0

    def finish(s):
        if s.pending is None: return
        t0 = time.perf_counter(); q, s.pending = s.pending, None; wp.launch(s.K.swap, len(s.raw), [s.raw], device=s.st.device)
        t1 = time.perf_counter(); q.buf = s.free.get(); s.waited += time.perf_counter() - t1
        wp.copy(q.buf, s.raw); q.ready = wp.get_stream(s.st.device).record_event() if wp.get_device(s.st.device).is_cuda else None
        s.n += 1; q.path = os.path.join(s.folder, f"{s.root}A{s.n:03d}"); s.todo.put(q); s.busy += time.perf_counter() - t0
        s.list.write(f"     ANIMATION FILE: {s.root}A{s.n:03d} WRITTEN\n")

    def th(s, r): s.hist and s.hist.add(r)

    def say(s, r, e):
        """One line of the listing per progress line of the run."""
        if s.lines % 20 == 0: s.list.write("   CYCLE    TIME      TIME-STEP  ELEMENT          ERROR  I-ENERGY    K-ENERGY T  K-ENERGY R  EXT-WORK     MAS.ERR     TOTAL MASS  MASS ADDED\n")
        m0 = s.st.mass0; s.lines += 1; rot, w, i = r.get("E_rot", 0.0), e.get("cload_loads", 0.0) - e.get("floor_floor_normal", 0.0) - e.get("floor_floor_friction", 0.0), sum(s.hist.inner().values()); k = r["E_kin"] - rot; s.k0 = getattr(s, "k0", k + rot + i); err = 100 * ((k + rot + i) / (s.k0 + w) - 1)
        s.list.write(f"{s.st.n:8d}  {s.st.t:.4E}  {s.st.dt:.4E} NODE           0{err:6.1f}%  {i:.4g}       {k:.4g}       {rot:.4g}       {w:.4g}      {r['added']:.4E}  {m0 * (1 + r['added']):.4E}  {m0 * r['added']:.4E}\n"); s.list.flush()

    def close(s, ended="normal"):
        """Sends the last frame off, waits for the files and ends the listing. Returns one line for the user."""
        if s.pending is not None:
            if getattr(s, "want", False) and hasattr(s, "f0"): s.drop.contact.forces(s.st, s.st.t, s.st.dt)
            s.finish()
        s.todo.put(None); s.thread.join(); s.hist and s.hist.close()
        s.list.write(f"\n     {'NORMAL TERMINATION' if ended in ('normal', 'early stop') else 'STOPPED: ' + ended}\n     TOTAL NUMBER OF CYCLES  :{s.st.n:8d}\n"); s.list.close()
        return f"frames: {s.n} files, {s.bytes / 1e9:.2f} GB in {s.folder}; the run spent {s.busy:.1f} s on them, {s.waited:.1f} s of it waiting for the disk" + (f"\nFRAMES INCOMPLETE: {s.error}" if s.error else "")

    # ---- the writing thread
    def work(s):
        while True:
            q = s.todo.get()
            if q is None: return
            try:
                if s.error is None: s.write(q)
            except Exception as e:
                s.error = f"{os.path.basename(q.path)}: {e}"; print("frames: could not write", s.error, "- the drop goes on without further frames", flush=True)
            s.free.put(q.buf)

    def write(s, q):
        if q.ready is not None: wp.synchronize_event(q.ready)
        B = memoryview(q.buf.numpy()).cast("B"); H = {"time": struct.pack(">if", 21548, q.t), "alive": q.alive.tobytes(), "normals": bytes(6 * s.st.nn), "ELEM/EPSP": b"", "ELEM/VONM": b"", "SHELL/TENS/STRAIN/UPPER": b"", "SHELL/TENS/STRAIN/LOWER": b""}
        if q.shell is not None:
            h, o = q.shell, s.sh; f4 = lambda a: a[o].astype(">f4").tobytes(); a, b, c = h.f[:, 0], h.f[:, 1], h.f[:, 2]
            H.update({"ELEM/EPSP": f4(h.pl.mean(1)), "ELEM/VONM": f4(np.sqrt(np.maximum(a * a + b * b - a * b + 3 * c * c, 0))), "SHELL/TENS/STRAIN/UPPER": f4(h.up), "SHELL/TENS/STRAIN/LOWER": f4(h.lo)})
            x = (s.st.X[s.sn] + h.u)[s.sc]; n = np.cross(x[:, 2] - x[:, 0], x[:, 3] - x[:, 1]); N = np.zeros((len(s.sn), 3))
            for j in range(3): N[:, j] = np.bincount(s.sc.ravel(), np.repeat(n[:, j], 4), len(s.sn))
            v = np.zeros((s.st.nn, 3), ">i2"); v[s.sn] = np.trunc(3000 * N / np.maximum(np.linalg.norm(N, axis=1), 1e-30)[:, None]); H["normals"] = v.tobytes()
        with open(q.path + ".part", "wb", buffering=0) as f:
            for b in s.file:
                b = b if isinstance(b, bytes) else H[b[1]] if b[0] == "host" else B[4 * s.at[b[1]]:4 * (s.at[b[1]] + s.len[b[1]])]
                p = 0
                while p < len(b): p += f.write(memoryview(b)[p:])
            s.bytes += f.tell()
        os.replace(q.path + ".part", q.path)


class _History:
    """The T01 file: big-endian Fortran records, layout of version 3040 (titles of 40 letters)."""

    def __init__(s, drop, path, K):
        d, st = drop.d, drop.st; s.drop, s.K, s.f = drop, K, open(path, "wb"); i4 = lambda *a: np.asarray(a).astype(">i4").tobytes(); tx = lambda t, w=40: t.encode("latin1", "replace")[:w].ljust(w)
        rec = lambda b: s.f.write(i4(len(b)) + b + i4(len(b))); by = lambda x: sorted(x)
        num = lambda t: np.array([int(x) for r in t.rows for x in re.findall(r".{1,10}", r.rstrip("\n")) if x.strip()], int)
        def split(t):                                                         # the line of variable names, then ids (nodes: id, skew, name)
            v = t.rows[0].split(); q = NS(kind=t.kind, id=t.id, title=t.title); code = []
            for x in v:
                if x == "DEF": code += DEF[t.kind]
                elif x in VARS[t.kind]: code.append(VARS[t.kind].index(x) + 1)
                elif len(x) == 1 and t.kind == "NODE" and x in "DV": code += [1, 2, 3] if x == "D" else [4, 5, 6]
                elif x in ("FN", "FT"): code += [1, 2, 3] if x == "FN" else [4, 5, 6]
                else: raise ValueError(f"/TH/{t.kind}/{t.id}: variable {x} not known")
            q.vars = sorted(set(code)); t.rows = t.rows[1:]
            if t.kind == "NODE": q.items = sorted((int(r[:10]), r[20:].strip()) for r in t.rows)
            else: q.items = [(int(i), "") for i in num(t)]
            return q
        T = []
        for t in d.th:
            if t.kind not in VARS: print(f"frames: /TH/{t.kind}/{t.id} is not written", flush=True); continue
            T.append(split(NS(**vars(t))))
        tp = [i for t in T if t.kind == "PART" for i, _ in t.items]; pv = next((t.vars for t in T if t.kind == "PART"), DEF["PART"])
        s.g = sorted((t for t in T if t.kind != "PART"), key=lambda t: "INTER RWALL SPRING NODE".split().index(t.kind)); s.parts = by(d.parts); mats, props = by(d.mats), [0] + by(d.props)
        tt = {"INTER": {q.id: q.title for q in d.type24 + d.type2}, "RWALL": {w.id: w.title for w in d.rwall}}
        for q in s.g:
            q.items = sorted((i, n or tt.get(q.kind, {}).get(i, "")) for i, n in q.items if q.kind not in tt or i in tt[q.kind])
        rec(i4(3040) + tx("", 80)); rec(tx(time.strftime("%a %b %d %H:%M:%S %Y") + " RADIOSS GPU drop solver", 80)); rec(i4(len(s.parts), len(mats), len(props), 1, len(s.g), 23)); rec(i4(*range(1, 24)))
        for p in s.parts:
            q = d.parts[p]; v = pv if p in tp else []; rec(i4(p) + tx(q.title) + i4(0, mats.index(q.mat) + 1 if q.mat in mats else 0, props.index(q.prop) if q.prop in props else 0, len(v)))
            if v: rec(i4(*v))
        for m in mats: rec(i4(m) + tx(d.mats[m].title))
        for p in props: rec(i4(p) + tx(d.props[p].title if p else "no_title"))
        rec(i4(0, 0, 0, len(s.parts), 0) + tx("GLOBAL MODEL")); rec(i4(*range(1, len(s.parts) + 1)))
        for q in s.g:
            rec(i4(q.id, TYPE[q.kind], 0, len(q.items), len(q.vars)) + tx(q.title))
            for i, n in q.items: rec(i4(i) + tx(n))
            rec(i4(*q.vars))
        s.pv = [(p, pv) for p in s.parts if p in tp]; s.col = {int(p): i for i, p in enumerate(drop.part_ids)}
        n = [int(i) for q in s.g if q.kind == "NODE" for i, _ in q.items]; ix = {int(a): i for i, a in enumerate(d.nid)} if n else {}; s.nodes = {i: k for k, i in enumerate(n)}
        s.nw = st.arr(np.array([ix[i] for i in n] or [0], np.int32), wp.int32); s.nu, s.nv = st.zeros(len(s.nw), st.T.vec3), st.zeros(len(s.nw), st.T.vec3)
        s.ke = st.zeros(len(drop.part_ids), wp.float64); s.tot = st.zeros(1, wp.vec4d)

    def inner(s):
        """Internal energy of every part as OpenCourant counts it: with the bulk viscosity, and with the damping only for LAW70."""
        q = s.drop.solids; o = {}
        if not q.empty: e = q._en(); o = {int(p): float(e[i, 0] + e[i, 2] + (e[i, 3] if q.law[i] == 70 else 0)) for i, p in enumerate(q.pids)}
        q = s.drop.shells
        if q.n: e = q.en.numpy().sum(1); o.update({int(p): float(e[q.part == p].sum()) for p in q.ids})
        return o

    def add(s, r):
        d, st = s.drop.d, s.drop.st; L = lambda k, n, a: wp.launch(k, n, a, device=st.device); nan = np.nan; e = dict(zip(s.drop.E_names, r["E_parts"])); m0 = st.mass0
        s.tot.zero_(); L(s.K.total, st.nn, [st.m, st.v, s.drop.skip, s.tot]); P = s.tot.numpy()[0]
        cn = {k: e.get("contact_" + k, 0.0) for k in ("contact", "contact_friction", "contact_damping")}; c = sum(cn.values()); rot = r.get("E_rot", 0.0)
        ie = sum(s.inner().values()); w = e.get("cload_loads", 0.0) - e.get("floor_floor_normal", 0.0) - e.get("floor_floor_friction", 0.0)
        glob = [ie, r["E_kin"] - rot, *P[:3], m0 * (1 + r["added"]), r["dt"], rot, w, e.get("springs_springs", e.get("part_springs", 0.0)), c, 0.0, cn["contact"], cn["contact_friction"], cn["contact_damping"],
                e.get("solids_plastic_part_of_internal", nan), m0 * r["added"], 100 * r["added"], 0, 0, 0, 0, ie + r["E_kin"] + c - w]
        row = [np.array(glob)]
        if s.pv:
            s.ke.zero_(); L(s.K.part_ke, len(s.drop.pw[0]), [*s.drop.pw, st.v, s.ke]); ke = s.ke.numpy(); ie = s.inner()
            v = r["part_v"].reshape(-1, 3); X = []
            for p, pv in s.pv:
                i = s.col.get(p); f = {}
                if i is not None: m = s.drop.part_m[i]; f = {1: ie.get(p, nan), 2: 0.5 * m * ke[i], 3: m * v[i, 0], 4: m * v[i, 1], 5: m * v[i, 2], 6: m, 7: 0.0, 25: 0.0, 28: 0.0, 29: v[i, 0], 30: v[i, 1], 31: v[i, 2]}
                X += [f.get(k, nan) for k in pv]
            row.append(np.array(X))
        for q in s.g:
            n = len(q.items); A = np.full((n, max(VARS_N[q.kind], max(q.vars)) + 1), nan)
            if q.kind == "INTER" and "contact_n" in r:
                ids = list(s.drop.contact.ids); N, F = r["contact_n"].reshape(-1, 3), r["contact_p"].reshape(-1, 3)
                for j, (i, _) in enumerate(q.items):
                    if i in ids: k = ids.index(i); A[j, 1:4] = N[k]; A[j, 4:7] = F[k] - N[k]
            elif q.kind == "RWALL" and "floor_n" in r: A[:, 1:4] = r["floor_n"]; A[:, 4:7] = -r["floor_p"] - r["floor_n"]
            elif q.kind == "SPRING" and "spring_f" in r:
                ids = [int(x.id) for x in d.springs]; F, M, D = (r[k].reshape(-1, 3) for k in ("spring_f", "spring_m", "spring_d"))
                for j, (i, _) in enumerate(q.items): k = ids.index(i); A[j, 1] = 1; A[j, 2:5], A[j, 5:8], A[j, 8:11] = F[k], M[k], D[k]
            elif q.kind == "NODE":
                L(s.drop.K.pick, len(s.nw), [s.nw, st.u, s.nu]); L(s.drop.K.pick, len(s.nw), [s.nw, st.v, s.nv]); k = [s.nodes[i] for i, _ in q.items]; A[:, 1:4] = s.nu.numpy()[k]; A[:, 4:7] = s.nv.numpy()[k]
                if max(q.vars) >= 16: A[:, 16:19] = st.X[s.nw.numpy()[k]] + A[:, 1:4]
            row.append(A[:, q.vars].ravel())
        out = b""
        for a in [np.array([r["t"]])] + row: b = a.astype(">f4").tobytes(); h = struct.pack(">i", len(b)); out += h + b + h
        s.f.write(out)

    def close(s): s.f.close()


VARS_N = {k: len(v) for k, v in VARS.items()}
