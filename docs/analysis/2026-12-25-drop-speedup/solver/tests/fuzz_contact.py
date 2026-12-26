"""Random small decks of solid bodies in contact, contact.py against OpenCourant (differential test).

    python tests/fuzz_contact.py build            engine that also writes positions, speeds, masses and every contact of every step (needs OpenCourant's build tree)
    python tests/fuzz_contact.py replay 0 100     seeds 0..99: contact.py is given OpenCourant's own motion, step by step, and every node, face, depth and force is compared.
                                                  No chaos can build up, so each difference is a difference of the rules (or a tie that rounding decides)
    python tests/fuzz_contact.py run 0 20         both solvers run by themselves; the difference next to that of OpenCourant with nodes moved by 1e-9 and 1e-7 mm
                                                  (always with the fixed step of the drop: left free, the two step lengths differ by 3e-5, and that decides when a contact starts)

Kinds of decks: seat (faces flush up to a given noise), edge (slides off a convex edge), corner (into a concave corner), curved (over a bumpy surface), wall (thin, hit from both sides)."""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, warp as wp
import test_contact as tc
import core, deck
from contact import Contact

SRC = os.environ.get("OC_SOURCE", "/tmp/w/1/oc"); BUILD = f"{SRC}/engine/cbuild_engine_linux64_gf_ompi"; ENGINE = f"{tc.TMP}/engine_dump"
KINDS = ("seat", "edge", "corner", "curved", "wall")


# ------------------------------------------------------------------------------------------------ random decks
def cut(X, T, keep):
    """Drops the elements whose middle does not pass keep, and the nodes only they had."""
    T = T[keep(X[T[:, :4]].mean(1))]; n, i = np.unique(T, return_inverse=True); return X[n], i.reshape(T.shape)


def draw(seed, kind=None, **fix):
    """Writes the deck of this seed. Returns its path and a line that describes it."""
    r = np.random.default_rng(seed); kind = kind or KINDS[seed % len(KINDS)]; pick = lambda *a: a[r.integers(len(a))]; o = dict(
        noise=pick(0, 1e-9, 1e-8, 1e-7, 1e-5, 1e-3), h1=r.uniform(0.5, 1.2), ratio=pick(0.2, 0.4, 0.7, 1.0, 1.5), q1=pick(0, 1), q2=pick(0, 1), soft=pick(1, 1, 30), mu=pick(0, 0.2, 0.5), tilted=pick(0, 1), fixed=pick(1, 1, 0),
        press=pick(0, 0, 1), speed=pick(300, 1500, 6000)); o.update(fix); s = tc.NS(**o); L = 5.0
    h2 = max(s.h1 * s.ratio, 0.25); L2 = min(3.0, 9 * h2); n = lambda l, h: max(int(round(l / h)), 1); t1, t2 = r.uniform(0.2, 0.8, 2) if r.random() < 0.5 else (2.0, 2.0)
    a = r.uniform(0.3, 1.7, 2); org = np.array([a[0], a[1], 0.0]); v = np.array([*r.uniform(-1, 1, 2), -r.uniform(0.1, 1)]) * s.speed; m1 = dict(E=tc.E1 * s.soft, nu=tc.NU, rho=tc.RHO); m2 = dict(E=tc.E1, nu=tc.NU, rho=tc.RHO)
    low = lambda t, w=None: tc.box((L, L, t), (n(L, s.h1), n(L, s.h1), n(t, s.h1)), (0, 0, -t), bool(s.q1), w)
    top = lambda gap=0.0, w=None: tc.box((L2, L2, t2), (n(L2, h2), n(L2, h2), n(t2, h2)), org + [0, 0, gap], bool(s.q2), w)
    third = []; X1, T1 = low(t1)
    if kind == "seat": X2, T2 = top()
    elif kind == "edge": org[0] = L - r.uniform(0.2, 0.8) * L2; X2, T2 = top(r.choice([0.0, 0.01])); v = np.array([r.uniform(0.5, 2) * 6000, r.uniform(-1, 1) * 1000, -r.uniform(0.2, 1) * 3000])
    elif kind == "corner":                                                   # a step in the lower body; the upper one slides into it
        t1 = 2.0; k = n(L, s.h1); m = 2 * n(1.0, s.h1); X1, T1 = tc.box((L, L, 2.0), (k, k, m), (0, 0, -1.0), bool(s.q1)); e = round(0.8 * k) / k * L; X1, T1 = cut(X1, T1, lambda c: (c[:, 0] > e) | (c[:, 2] < 0))
        org[0] = e - L2 - r.choice([0.0, 0.02]); X2, T2 = top(r.choice([0.0, 0.01])); v = np.array([r.uniform(0.2, 1), r.uniform(-0.5, 0.5), -r.uniform(0, 0.5)]) * 6000
    elif kind == "curved":
        w = r.uniform(1, 3); b = r.uniform(0.05, 0.3); f = lambda X: b * np.sin(w * X[:, 0]) * np.cos(w * X[:, 1] + 1)
        def bump(X): X = X.copy(); X[:, 2] += f(X) * (1 + X[:, 2] / t1); return X
        X1, T1 = low(t1, bump); R = tc.tilt(*r.uniform(-25, 25, 2), org + [L2 / 2, L2 / 2, t2 / 2]); X2, T2 = top(0, R); X2[:, 2] += 0.003 - (X2[:, 2] - f(X2)).min(); v = v * 2 - [0, 0, 1000]
    else:
        X2, T2 = top(r.choice([0.0, 0.02])); X3, T3 = tc.box((L2, L2, 1.0), (n(L2, h2), n(L2, h2), n(1.0, h2)), (a[0] + 0.2, a[1] - 0.1, -t1 - 1.0 - r.choice([0.0, 0.02])), bool(s.q2)); third = [(X3, T3, -v * [1, 1, r.uniform(0.3, 1.5)])]
    B = [(X1, T1, np.zeros(3)), (X2, T2, v)] + third; P = tc.tilt(*r.uniform(-60, 60, 2), np.zeros(3)) if s.tilted else (lambda X: X); shift = r.uniform(20, 80, 3).round(1); rim = (X1[:, 0] < 1e-9) | (X1[:, 2] < X1[:, 2].min() + 1e-9) * (r.random() < 0.5); out = []
    for k, (X, T, w) in enumerate(B):
        X = P(X) + shift + r.uniform(-1, 1, X.shape) * s.noise
        if T.shape[1] == 10:                                                 # solids.py takes straight edges only
            for j, (a_, b_) in enumerate(((0, 1), (1, 2), (0, 2), (0, 3), (1, 3), (2, 3))): X[T[:, 4 + j]] = (X[T[:, a_]] + X[T[:, b_]]) / 2 + r.uniform(-1, 1, (1, 3)) * min(s.noise, 1e-8)
        out.append(dict(X=X, T=T, v=tuple(P(w[None])[0]), **(m2 if k else m1)))
    out[0]["held"] = np.flatnonzero(rim); load = []
    if s.press: k = np.flatnonzero(X2[:, 2] > X2[:, 2].max() - 1e-9); load = [(2, k, tuple(P(np.array([[r.uniform(-0.3, 0.3), 0, -1.0]]))[0] * r.uniform(2, 20) / len(k)))]
    pairs = [(1, 2, s.mu)] + ([(3, 1, s.mu)] if third else []); t = r.choice([6e-5, 1.2e-4]); dt = 1e-7 if s.fixed else 1e-9
    return tc.write(f"fuzz{seed}", out, pairs, t, 1e-6, dtmin=dt, loads=load), f"{kind} " + " ".join(f"{k}={v:.3g}" for k, v in o.items()) + f" thick={t1:.2f},{t2:.2f} v={np.round(v)} nodes={sum(len(b['X']) for b in out)}"


# ------------------------------------------------------------------------------------------------ OpenCourant with its contacts written out
DUMP = {"i24main.F": ("IF(TT>STOPT)  RETURN", """      IF (JTASK==1 .AND. TT/=TFUZZ) THEN
        IF (NFUZZ==0) THEN
          OPEN(NEWUNIT=IFUZZ,FILE='x24.bin',ACCESS='STREAM',FORM='UNFORMATTED',STATUS='REPLACE')
          WRITE(IFUZZ) DBLE(NUMNOD),(DBLE(ITAB(NFUZZ)),NFUZZ=1,NUMNOD)
          NFUZZ = 1
        END IF
        WRITE(IFUZZ) TT,DT1,DT12,X(1:3*NUMNOD),V(1:3,1:NUMNOD),MS(1:NUMNOD)
        TFUZZ = TT
      END IF"""), "i24for3.F": ("ENDIF    !ifq", """      IF (NFUZZ==0) OPEN(NEWUNIT=IFUZZ,FILE='c24.bin',ACCESS='STREAM',FORM='UNFORMATTED',STATUS='REPLACE')
      NFUZZ = 1
      DO I=1,JLT
        IF(PENE(I) /= ZERO) WRITE(IFUZZ) TT,DBLE(NIN),DBLE(ITAB(NSVG(I))),DBLE(ITAB(IX1(I))),DBLE(ITAB(IX2(I))),DBLE(ITAB(IX3(I))),DBLE(ITAB(IX4(I))),
     .    PENE(I),STIF_OLD(1,CAND_N_N(I)),FNI(I),FXT(I),FYT(I),FZT(I),N1(I),N2(I),N3(I),H1(I),H2(I),H3(I),H4(I),VN(I)
      END DO""")}


def build():
    """Compiles the two changed files and links them with the objects of an existing build. Nothing in the build tree is changed."""
    w = f"{tc.TMP}/build"; os.makedirs(w, exist_ok=True); rsp = [open(f"{BUILD}/CMakeFiles/engine_linux64_gf_ompi.dir/objects{k}.rsp").read() for k in (1, 2, 3)]
    mk = open(f"{BUILD}/CMakeFiles/engine_linux64_gf_ompi.dir/build.make").read().split("\n"); inc = [l.split("=", 1)[1] for l in open(f"{BUILD}/CMakeFiles/engine_linux64_gf_ompi.dir/flags.make") if l.startswith("Fortran_INCLUDES")][0].strip()
    for f, (at, new) in DUMP.items():
        L = open(f"{SRC}/engine/source/interfaces/int24/{f}").read().split("\n"); L[[i for i, l in enumerate(L) if at in l][0]] += "\n" + new
        L[[i for i, l in enumerate(L) if l.strip().startswith("my_real") and i > 100][0]] = "      INTEGER, SAVE :: NFUZZ = 0, IFUZZ\n      REAL(8), SAVE :: TFUZZ = -1.D0\n" + L[[i for i, l in enumerate(L) if l.strip().startswith("my_real") and i > 100][0]]
        open(f"{w}/{f}", "w").write("\n".join(L)); c = [l for l in mk if f"int24/{f} -o" in l][0].strip().split(" -c ")[0]
        c = c.replace("$(Fortran_DEFINES)", "").replace("$(Fortran_INCLUDES)", f"{inc} -I{SRC}/engine/source/interfaces/int24 -I{BUILD}/CMakeFiles/modules").replace("$(Fortran_FLAGS)", f"-J{w}")
        subprocess.run(f"{c} -c {w}/{f} -o {w}/{f}.o", shell=True, check=True, cwd=BUILD); rsp = [" ".join(f"{w}/{f}.o" if x.endswith(f"int24/{f}.o") else x for x in q.split()) for q in rsp]
    for k, q in enumerate(rsp): open(f"{w}/{k}.rsp", "w").write(q)
    c = open(f"{BUILD}/CMakeFiles/engine_linux64_gf_ompi.dir/link.txt").read().strip()
    for k in (1, 2, 3): c = c.replace(f"@CMakeFiles/engine_linux64_gf_ompi.dir/objects{k}.rsp", f"@{w}/{k - 1}.rsp")
    subprocess.run(c.replace("-o engine_linux64_gf_ompi", f"-o {ENGINE}"), shell=True, check=True, cwd=BUILD)


def dumped(path):
    """Runs the deck on that engine: node ids, one row per step (t, dt, mean dt, x, v, m of all nodes), one row per contact and step (see DUMP)."""
    n = os.path.basename(path)[:-9]; dr = os.path.dirname(path); env = dict(os.environ, RAD_CFG_PATH=f"{tc.OC}/hm_cfg_files", RAD_H3D_PATH=f"{tc.OC}/extlib/h3d/lib/linux64", OMP_NUM_THREADS="1", OMP_STACKSIZE="400m",
        LD_LIBRARY_PATH=f"{tc.OC}/extlib/hm_reader/linux64:{tc.OC}/extlib/h3d/lib/linux64", OMPI_ALLOW_RUN_AS_ROOT="1", OMPI_ALLOW_RUN_AS_ROOT_CONFIRM="1")
    sh = lambda c: subprocess.run(f"ulimit -s unlimited; cd {dr} && {c}", shell=True, env=env, capture_output=True, text=True, timeout=500).stdout
    a = sh(f"rm -f c24.bin x24.bin; {tc.OC}/exec/starter_linux64_gf -i {n}_0000.rad -np 1"); b = sh(f"{ENGINE} -i {n}_0001.rad -nt 1; rm -f *.rst")
    if "NORMAL TERMINATION" not in b: raise RuntimeError("OpenCourant failed\n" + a[-1500:] + b[-1500:])
    x, c = (np.fromfile(f"{dr}/{f}") if os.path.exists(f"{dr}/{f}") else np.zeros(0) for f in ("x24.bin", "c24.bin")); sh("rm -f c24.bin x24.bin")
    m = int(x[0]); return x[1:1 + m].astype(int), x[1 + m:].reshape(-1, 3 + 7 * m), c.reshape(-1, 21)


def replay(path, show=3, real=wp.float64):
    """Gives contact.py the motion of OpenCourant. Returns the number of contacts compared and a list of (step, node, interface, error N, largest force N)."""
    ids, x, c = dumped(path); d = deck.read(path); m = len(ids); i = np.argsort(ids); pm = i[np.searchsorted(ids[i], d.nid)]; X, V = (x[:, a:a + 3 * m].reshape(-1, m, 3)[:, pm] for a in (3, 3 + 3 * m)); M = x[:, 3 + 6 * m:][:, pm]
    d.X = X[0].copy(); st = core.State(d.X, real, "cpu"); k = Contact(d, st); st.m_np[:] = M[0]; k.link(st); st.freeze(); k.start(st); q = k.np_; bad = []; seen = set()
    n = np.sort([t.id for t in (*d.type2, *d.type24)]); c[:, 1] = [k.ids.index(n[int(a) - 1]) + 1 for a in c[:, 1]]      # OpenCourant numbers all interfaces, ties too, in the order of their ids
    key = q.sn.astype(np.int64) * 1000 + q.sk; o = np.argsort(key); a, b = np.searchsorted(c[:, 0], x[:, 0], "left"), np.searchsorted(c[:, 0], x[:, 0], "right"); by = np.argsort(d.nid); nid = np.asarray(d.nid)
    for s in range(len(x)):
        st.u.assign((X[s] - X[0]).astype(st.T.np)); st.v.assign(V[s].astype(st.T.np)); st.m.assign(M[s].astype(st.T.np)); st.f.zero_(); st.want_k = False; k.forces(st, x[s, 0], x[s, 1])
        if np.abs(V[s]).max() > 2e5: print(f"  OpenCourant itself blows up at {x[s, 0] * 1e6:.1f} us"); c = c[:a[s]]; break
        r = c[a[s]:b[s]]; kk = by[np.searchsorted(nid[by], r[:, 2].astype(int))] * 1000 + r[:, 1].astype(int) - 1; j = o[np.searchsorted(key[o], kk)]
        F, P, G = np.zeros((k.ns, 6)), np.zeros(k.ns), k.face.numpy().copy(); np.add.at(F, j, np.c_[-r[:, 13:16] * r[:, 9:10], -r[:, 10:13]]); np.maximum.at(P, j, r[:, 7]); many = np.bincount(j, minlength=k.ns) > 1
        e = np.abs(F - np.c_[k.fn.numpy(), k.fr.numpy()] * (G >= 0)[:, None]); e[many, 3:] = 0; e = e.max(1); big = np.abs(F[:, :3]).max(initial=0)     # several faces in the first step: their friction is not kept one by one
        if s == 0: e[:] = 0; G[:] = -1; P[:] = 0                             # the first step only gives forces, no history: compared at the nodes below
        for n in np.flatnonzero((e > 1e-6 * big + 1e-9) | (((G >= 0) != (P > 0)) & (np.where(G >= 0, k.pen.numpy(), P) > 1.1e-15))):
            bad.append((s, int(nid[q.sn[n]]), k.ids[q.sk[n]], e[n], big))
            if n in seen or len(seen) >= show: continue
            seen.add(n); print(f"  step {s}, {x[s, 0] * 1e6:.3f} us, node {bad[-1][1]}, contact {bad[-1][2]}: off by {e[n]:.3g} N, largest force {big:.3g} N")
            for w in r[j == n]: print(f"    OpenCourant face {sorted(set(w[3:7].astype(int).tolist()))} depth {w[7]:.6e} K {w[8]:.6g} normal {-w[9]:.6g} n {np.round(w[13:16], 5)} friction {-w[10:13]}")
            if G[n] >= 0: f = k.fn.numpy()[n]; l = np.linalg.norm(f); print(f"    here        face {sorted(nid[k.np_.tri[G[n]]].tolist())} depth {k.pen.numpy()[n]:.6e} K {k.Kl.numpy()[n]:.6g} normal {l:.6g} n {np.round(f / max(l, 1e-30), 5)} friction {k.fr.numpy()[n]}")
            else: print("    here        no contact")
        W = np.zeros((m, 3)); f = r[:, 13:16] * r[:, 9:10] + r[:, 10:13]; at = lambda col: by[np.searchsorted(nid[by], r[:, col].astype(int))]; np.add.at(W, at(2), -f)      # and the sums at the nodes, for the weights
        for a_ in range(4): np.add.at(W, at(3 + a_), f * r[:, 16 + a_:17 + a_])
        e = np.abs(W - st.f.numpy()).max(1)
        if e.max() > 1e-6 * big + 1e-9 and not (bad and bad[-1][0] == s):
            n = int(e.argmax()); bad.append((s, int(nid[n]), 0, e[n], big))
            if ("f", n) not in seen and len(seen) < show: seen.add(("f", n)); print(f"  step {s}, node {nid[n]}: sum of all contact forces {W[n]}, here {st.f.numpy()[n]}")
    return len(c), bad


# ------------------------------------------------------------------------------------------------ both by themselves
class Watch(core.Part):
    """Applies /CLOAD and keeps all displacements and speeds at every record."""
    def __init__(s, d, st):
        s.name = "watch"; f = np.zeros((st.nn, 3)); s.k = tc._add64
        for q in d.cload: np.add.at(f, (d.grnod[q.gr], "XYZ".index(q.dir)), q.fscale)
        s.f = st.arr(f, st.T.vec3)
    def forces(s, st, t, dt): wp.launch(s.k, st.nn, [st.f, s.f], device=st.device)
    def record(s, st, t): return {"u": st.u.numpy().astype(float), "vel": st.v.numpy().astype(float)}


def nudged(path, size, seed=0):
    """The same deck with every node moved by up to `size` in each direction."""
    q = path.replace(".rad", "").replace("_0000", ""); n = os.path.basename(q); dr = f"{os.path.dirname(q)}n"; os.makedirs(dr, exist_ok=True); r = np.random.default_rng(seed); on = False
    with open(path) as f, open(f"{dr}/{n}n_0000.rad", "w") as g:
        for l in f:
            if l[0] == "/": on = l.startswith("/NODE")
            elif on: x = np.array([float(l[10 + 20 * k:30 + 20 * k]) for k in range(3)]) + r.uniform(-size, size, 3); l = l[:10] + "".join(f"{a:20.12f}" for a in x) + "\n"
            g.write(l)
    with open(path.replace("_0000", "_0001")) as f, open(f"{dr}/{n}n_0001.rad", "w") as g: g.write(f.read().replace(f"/RUN/{n}/", f"/RUN/{n}n/"))
    return f"{dr}/{n}n_0000.rad"


def free(path):
    """Largest difference over the run from OpenCourant, for this solver and for OpenCourant with moved nodes. Per run: momentum of body 2 over its largest change,
    displacement of the nodes (root mean square over the surface nodes in contact range) over their motion."""
    from solids import Solids
    r = tc.run(path, solid=Solids, extra=(tc.Start, Watch)); t = r.t; b = r.d.part_nodes([2]); n = np.unique(r.c.np_.sn); o = []
    for size in (0, 1e-9, 1e-7):
        p = nudged(path, size) if size else path; ids, x, _ = dumped(p); m = len(ids); i = np.argsort(ids); pm = i[np.searchsorted(ids[i], r.d.nid)]; X, V = (x[:, a:a + 3 * m].reshape(-1, m, 3)[:, pm] for a in (3, 3 + 3 * m)); M = x[0, 3 + 6 * m:][pm]
        if np.abs(V).max() > 2e5: return None
        k = np.clip(np.searchsorted(x[:, 0], t), 1, len(x) - 1); f = np.clip((t - x[k - 1, 0]) / (x[k, 0] - x[k - 1, 0]), 0, 1)[:, None, None]; g = lambda A: A[k - 1] * (1 - f) + A[k] * f
        o.append(((M[b, None] * g(V)[:, b]).sum(1), (g(X) - X[0])[:, n]))
    P, U = o[0]; q = (M[b, None] * np.stack(r.g("vel"))[:, b]).sum(1); u = np.stack(r.g("u"))[:, n]; rms = lambda A: np.sqrt((A * A).sum(2).mean(1)).max()
    a = np.abs(P - P[0]).max() + 1e-30; d = rms(U - U.mean(1, keepdims=True)); return [(np.abs(x - P).max() / a, rms(y - U) / d) for x, y in ((q, u), *o[1:])]


if __name__ == "__main__":
    a = sys.argv[1:]; good = 0
    if a[0] == "build": build(); sys.exit()
    for seed in range(int(a[1]), int(a[2])):
        p, text = draw(seed, *a[3:4], **({"fixed": 1} if a[0] == "run" else {})); print(f"{seed}: {text}", flush=True)
        if a[0] == "run":
            o = free(p)
            if o is None: print("   OpenCourant itself blows up"); continue
            f = [max(o[1][k], o[2][k]) for k in (0, 1)]; ok = all(o[0][k] <= max(2 * f[k], 1e-3) for k in (0, 1)); good += ok
            print(f"   {'ok  ' if ok else 'OFF '} momentum {o[0][0]:.1e} (moved nodes {o[1][0]:.1e} {o[2][0]:.1e})   nodes {o[0][1]:.1e} (moved nodes {o[1][1]:.1e} {o[2][1]:.1e})", flush=True); continue
        n, bad = replay(p); good += not bad; print(f"   {n} contacts compared, {len(bad)} differ, at {len({b[1:3] for b in bad})} nodes", flush=True)
    print(f"{good} of {int(a[2]) - int(a[1])} decks {'within twice the scatter of OpenCourant or 0.1 %' if a[0] == 'run' else 'without any difference'}")
