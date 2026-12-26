"""frames.py: a short run of the mini drop with frames, read back with the reader made for OpenCourant's files and compared with what the solver had in memory.
With OC = OpenCourant's release folder also through its own converters. Under a minute."""
import glob, os, subprocess, sys, tempfile
import numpy as np, warp as wp
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, "..")]
import deck, report as r
from run import Drop
from frames import Frames
bad = 0


def check(what, x, lim):
    global bad; ok = bool(x <= lim); bad += not ok; print(f"{'PASS' if ok else 'FAIL'}  {what:88s} {x:.3g} (limit {lim:g})", flush=True)


d = deck.read(os.path.join(H, "mini", "full_0000.rad.gz")); out = tempfile.mkdtemp(); s = Drop(d, "cpu", wp.float64); s.frames = f = Frames(s, out); keep = []; take = f.take
def spy():
    if len(keep) == 2: g = s.solids.groups[0]; o = g.of.numpy(); o[7] = -1; g.of.assign(o); c = g.fc.numpy(); c[1] += 1; g.fc.assign(c); spy.gone = int((d.t10_id if g.ten else d.t4_id)[g.ids[7]])      # one element taken out by hand
    take(); q = s.shells.surface_strain(); keep.append((s.st.t, d.X + s.st.u.numpy(), s.st.v.numpy().copy(), q.prin_upper[q.part == 71].copy()))
f.take = spy; s.run(4e-5, say=1e-5); h = r.pack_log(s.log, **s.const()); h = r.shape_log(h)
A = sorted(glob.glob(out + "/*A0*")); check("number of files, difference", abs(len(A) - len(keep)), 0); R = [r.read_anim(a, solids=True) for a in A]; at = np.argsort(R[0].nid)[np.searchsorted(np.sort(R[0].nid), d.nid)]
check("moved nodes, mm", max(np.abs(q.x[at] - k[1]).max() for q, k in zip(R, keep)), 5e-6); check("times, relative", max(abs(q.t / k[0] - 1) for q, k in zip(R[1:], keep[1:])), 1e-6)
m = R[-1].shell; b = np.flatnonzero(m.part == 71); o = b[np.argsort(m.id[b])]; o = o[np.searchsorted(m.id[o], d.sh4_id[d.sh4_part == 71])]; e = r.principal(m.tens[next(k for k in m.tens if "upper" in k)][o]); w = np.abs(keep[-1][3]).max(1); check("board strain, relative", np.abs(e - w).max() / w.max(), 1e-5)
check("nodes of every solid, those that differ", sum(int((np.sort(np.unique(R[0].nid[a])) != np.sort(d.nid[c[:4]])).any()) for a, i in list(zip(R[0].solid.conn, R[0].solid.id))[::500] for c in [np.r_[d.t10[:, :4], d.t4[:, :4]][list(np.r_[d.t10_id, d.t4_id]).index(i)]]), 0)
off = [list(q.solid.id[~q.solid.on]) for q in R]; check("the element taken out after frame 2 is off from then on, nothing else", int(off != [[], []] + [[spy.gone]] * (len(R) - 2)), 0)
o = r.oc_history(d, out); pid = list(o["part_ids"]); check("part velocities, time history against the log, relative", max(np.abs(o["part_v"][-1, pid.index(p)] - h["part_v"][-1, i]).max() for i, p in enumerate(h["part_ids"]) if p in pid) / 4430, 1e-5)
check("floor impulse, relative", np.abs(o["floor_p"][-1] - h["floor_p"][-1]).max() / np.abs(h["floor_p"][-1]).max(), 1e-5); check("cell gap, files against log, mm", np.abs(o["cell_gap"] - h["cell_gap"]).max(), 5e-5)
L = open(glob.glob(out + "/*_0001.out")[0]).read(); check("listing ends with NORMAL TERMINATION", int("NORMAL TERMINATION" not in L), 0)
try: Frames(s, out); x = 1
except FileExistsError: x = 0
check("a folder that holds results is refused", x, 0)
if os.environ.get("OC"):
    E = dict(os.environ, LD_LIBRARY_PATH=os.path.join(os.environ["OC"], "extlib/h3d/lib/linux64")); x = lambda n: os.path.join(os.environ["OC"], "exec", n)
    V = subprocess.run([x("anim_to_vtk_linux64_gf"), A[-1]], capture_output=True, text=True, env=E).stdout.split("\n"); i = next(i for i, l in enumerate(V) if l.startswith("POINTS")); n = int(V[i].split()[1]); P = np.array(" ".join(V[i + 1:i + 1 + n]).split(), float).reshape(-1, 3); check("anim_to_vtk: nodes against the file, mm", np.abs(P - R[-1].x).max(), 1e-3)
    T = glob.glob(out + "/*T01")[0]; subprocess.run([x("th_to_csv_linux64_gf"), T], capture_output=True, env=E, cwd=out); names, c = r.read_t01_csv(T + ".csv"); check("th_to_csv: rows, difference", abs(len(c) - len(o["t"])), 0)
print("ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bad)
