"""Tests of report.py: known answers, the stored mini references, and (if the OpenCourant release is there) the binary readers against its own converters.
Run: OC=<OpenCourant release folder> python tests/test_report.py [folder of a finished OpenCourant mini run]"""
import json, os, subprocess, sys, tempfile
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); M = os.path.join(H, "mini"); sys.path[:0] = [os.path.join(H, ".."), M]
import deck, make_mini, report as r
bad = 0


def check(name, err, lim):
    global bad
    ok = bool(err <= lim); bad += not ok; print(f"{'PASS' if ok else 'FAIL'}  {name:78s} {err:.3g} (limit {lim:g})")


# ---- known answers
t = np.arange(0, 2e-3, 1.01e-6); T = .8e-3; s = (t > .4e-3) & (t < .4e-3 + T); F = np.where(s, 1000 * np.sin(np.pi * (t - .4e-3) / T), 0)
P = np.cumsum(np.r_[0, (F[1:] + F[:-1]) / 2 * np.diff(t)]); n = np.array([0, 0, 1.])
f = r.floor_force(t, np.outer(P, n), n, None); check("half sine push: force from the impulse, no filter, %", abs(f.peak / 1000 - 1) * 100, .1)
f = r.floor_force(t, np.outer(P, n), n); check("half sine push, 0.8 ms: peak kept by the filter, %", abs(f.peak / 1000 - 1) * 100, 3); check("  time of the peak, us", abs(f.tpeak - .8e-3) * 1e6, 5)
y = np.sin(2 * np.pi * r.FC * t) * 1e-3; q = r.lowpass(t, y)[1][600:-600]; check("sine at the cut-off frequency comes out at half size (two passes), %", abs(np.ptp(q) / 2e-3 - .5) * 100, .5)
a = r.accel_g(t, np.outer(P / .02, [.6, 0, .8]) - [0, 0, 4430], None); check("acceleration = force / mass, any direction, %", abs(a.peak / (1000 / .02 / r.G) - 1) * 100, .1)
e = np.array([[1e-3, 0, 0], [0, -2e-3, 0], [0, 0, 5e-4], [1e-3, 1e-3, 0]]); check("largest principal strain", abs(r.principal(e) - [1e-3, 2e-3, 5e-4, 1e-3]).max(), 1e-12)
th = .7; R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]]); E = np.array([[2e-3, 3e-4], [3e-4, -1e-3]]); G = R @ E @ R.T
check("  does not depend on the shell's axes", abs(r.principal(np.array([G[0, 0], G[1, 1], G[0, 1]])) - r.principal(np.array([2e-3, -1e-3, 3e-4]))), 1e-12)
b = np.zeros((3, 2, 200)); b[1, 0] = np.arange(200) * 1e-5; b[2, 1, 0] = 5e-3; env = r.envelope_ue(b); check("envelope and worst 1 %", abs(env[0] - 5000) + abs(r.worst1(env) - np.percentile(np.r_[5000, np.arange(1, 200) * 10], 99)), 1e-6)
c = np.array([[0, 1, 2, 3], [2, 3, 4, 5], [6, 7, 8, 9]]); k = r.ceramics_ue(np.array([1., 7., 3.]), c, {"C1": np.array([0, 1, 2, 3]), "C2": np.array([4])}); check("ceramic: whole shells of its patch, else touching shells", abs(k["C1"] - 1) + abs(k["C2"] - 7), 0)
check("distance of a curve to itself, and to one 10 % higher", abs(r.curve_distance(t, F, t[::3], F[::3])) + abs(r.curve_distance(t, F, t, 1.1 * F) - 10), .05)

# ---- decks and the seal line
with tempfile.TemporaryDirectory() as tmp:
    for v in ("full", "noties", "solids", "shell"):
        make_mini.make(tmp, [] if v == "full" else [v]); d2 = deck.read(tmp + "/mini_0000.rad"); d1 = deck.read(os.path.join(M, v + "_0000.rad.gz"))
        check(f"deck {v}: generator and stored file agree, mm", abs(d1.X - d2.X).max() + 1e9 * (len(d1.t10) != len(d2.t10)), 1e-9)
D = os.path.join(M, "full_0000.rad.gz"); d = deck.read(D); caps = r.lumped(D); sp = r.seal_pairs(d); w = r.watch_nodes(d)
print(f"      seal line: {len(sp.node)} rim nodes, {len(w)} nodes to watch; lumped parts {len(caps)}")
v = np.array([.3, -.5, .4]); th = np.linalg.norm(v); K = np.cross(np.eye(3), v / th); R = np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K
u = (d.X @ R.T - d.X + [3, 4, 5])[w]; check("lid opening: rigid turn of the pack by 40 degrees gives 0, mm", abs(r.lid_opening(u[None], d.X, w, sp)).max(), 1e-9)
lid = np.isin(w, d.part_nodes([5])); u[lid] += .25 * R @ sp.axis; check("  lid lifted 0.25 mm in the turned pack, mm", abs(r.lid_opening(u[None], d.X, w, sp) - .25).max(), 1e-9)

# ---- log of our solver: store and read back, with a value that is only there every 10th record
log = [{"t": i * 1e-6, "added": 0., "floor_p": np.arange(3.) * i, "part_v": np.arange(6.) + i, **({"watch_u": np.arange(12.) * i, "board_eps": np.ones(8) * i} if i % 10 == 0 else {})} for i in range(31)]
with tempfile.TemporaryDirectory() as tmp:
    r.save_log(tmp + "/x.npz", log, part_ids=[1, 5]); h = r.load_log(tmp + "/x.npz")
check("log round trip", abs(h["floor_p"][7] - [0, 7, 14]).max() + abs(h["part_v"][3, 1] - [6, 7, 8]).max() + abs(r.times(h, "watch_u") - np.arange(4) * 1e-5).max() + 9 * (h["watch_u"].shape != (4, 4, 3)) + 9 * (h["board_eps"].shape != (4, 2, 4)), 1e-6)

# ---- stored references
ref = r.load_log(os.path.join(M, "ref_full.npz")); pr = ref["th_node_ids"]; A = r.figures(ref, d, caps, probes=pr); txt, ok = r.compare(A, A); check("reference against itself keeps every limit", int(not ok), 0)
imp = (ref["part_v"][-1, :, 2] - ref["part_v"][0, :, 2]) @ ref["part_m"]; F = ref["floor_p"][-1, 2]; print(f"      floor impulse {F:.4f} N s, momentum change of the parts {imp:.4f} N s (the rest is in the lumped masses)")
sc = json.load(open(os.path.join(M, "scatter.json"))); S = r.figures(ref, d, caps, probes=pr, fc=2400.0)            # stored when the filter was 2.4 kHz
for k, q in sc.items(): check(f"{k}: stored figures are those of the reference, relative", max(abs(x[0] - S.values[n][0]) / max(abs(x[0]), 1e-9) for n, x in q["values"].items() if n in S.values and "lid" not in n and "ceramic" not in n), 1e-3)
for v in ("nofric", "nodamp", "noties", "noscrews", "solids", "shell"):
    f = os.path.join(M, v + "_0000.rad.gz"); f = f if os.path.exists(f) else D; dv = deck.read(f); B = r.figures(r.load_log(os.path.join(M, f"ref_{v}.npz")), dv, r.lumped(f))
    text, ok = r.compare(A, B); broken = [l.split(",")[0] + "," + l.split(",")[1][:9] for l in text.split("\n") if l.endswith("FAIL")]; check(f"leaving out '{v}' is noticed ({len(broken)} limits broken)", int(ok), 0)

# ---- binary readers against th_to_csv and anim_to_vtk
import run_ref
run = sys.argv[1] if len(sys.argv) > 1 else None
if run_ref.OC and os.path.exists(run_ref.OC + "/exec/engine_linux64_gf"):
    with tempfile.TemporaryDirectory() as tmp:
        if not run: run = tmp; make_mini.make(run, ["shell"], tend=6e-5, anim=2e-5); run_ref.run(run)
        ex = run_ref.OC + "/exec/"; env = dict(os.environ, LD_LIBRARY_PATH=run_ref.OC + "/extlib/h3d/lib/linux64")
        os.symlink(os.path.abspath(run) + "/miniT01", tmp + "/xT01"); subprocess.run([ex + "th_to_csv_linux64_gf", "xT01"], cwd=tmp, env=env, capture_output=True)
        N, C = r.read_t01_csv(tmp + "/xT01.csv"); T = r.read_t01(run + "/miniT01"); cols = [T.t[:, None]] + [np.stack(list(T.glob.values()), 1)] + [q.data for q in T.parts.values()] + [g.data.reshape(len(T.t), -1) for g in T.groups]
        B = np.concatenate(cols, 1); check(f"T01 reader, {B.shape[1]} columns, {len(B)} times, against th_to_csv, relative", (abs(B - C) / np.maximum(abs(C).max(0), 1e-30)).max() if B.shape == C.shape else 9, 1e-5)
        an = run + "/miniA003"; S = r.read_anim(an, solids=True); L = subprocess.run([ex + "anim_to_vtk_linux64_gf", an], env=env, capture_output=True).stdout.decode("latin1").split("\n")
        dr = deck.read(run + "/mini_0000.rad"); i, j, wt, ids, m = r.part_weights(dr); o = np.argsort(S.nid); vel = S.vect["Velocity"][o[np.searchsorted(S.nid, dr.nid, sorter=o)]]; pv = np.zeros((len(ids), 3)); np.add.at(pv, j, wt[:, None] * vel[i])
        hh = r.oc_history(dr, run, frames=False); k = [list(hh["part_ids"]).index(p) for p in ids]; near = np.stack([np.interp(S.t, hh["t"], hh["part_v"][:, q, c]) for q in k for c in range(3)]).reshape(-1, 3)
        check("part_weights: part velocities from nodal velocities against T01, all but LAW70", abs(pv - near)[[dr.mats[dr.parts[p].mat].law != "LAW70" for p in ids]].max() / 4430, 1e-4); check("  part masses, relative", abs(m / hh["part_m"][k] - 1).max(), 1e-5)
        def grab(key, m):
            i = next(i for i, l in enumerate(L) if l.startswith(key)); i += 1 + L[i + 1].startswith("LOOKUP"); o = []
            while len(o) < m: o += L[i].split(); i += 1
            return np.array(o[:m], float)
        nn, ns, n3 = len(S.x), len(S.shell.id), len(S.solid.id); nc = int(next(l for l in L if l.startswith("CELL_DATA")).split()[1]); part = grab("SCALARS PART_ID", nc)
        x = grab("POINTS", 3 * nn).reshape(-1, 3); check("animation reader: node positions against anim_to_vtk, mm", abs(x - S.x).max(), 1e-3)
        o = grab("SCALARS ELEMENT_ID", nc).astype(int); up = grab("TENSORS 2DELEM_Strain_(upper)", 9 * nc).reshape(-1, 9)[:, [0, 4, 1]]; k = np.flatnonzero(S.shell.part == 71); j = [int(np.flatnonzero((o == i) & (part == 71))[0]) for i in S.shell.id[k]]
        q = S.shell.tens["Strain (upper)"][k]; check(f"  strain of {len(k)} board shells, largest {abs(q).max() * 1e6:.0f} ue, relative", abs(up[j] - q).max() / abs(q).max(), 1e-4)
        vm = grab("SCALARS 3DELEM_Von_Mises", nc); k = np.arange(0, n3, 37); j = [int(np.flatnonzero((o == i) & (part == p))[0]) for i, p in zip(S.solid.id[k], S.solid.part[k])]; q = S.solid.scal["Von Mises"]; check("  von Mises of solids, relative", abs(vm[j] - q[k]).max() / q.max(), 1e-4)
else: print("SKIP  binary readers not checked: set OC=<OpenCourant release folder> (see CONTRACT.md)")
print("ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bad > 0)
