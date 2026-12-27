"""Lid screws that hold a preload and slide, on the mini drop against OpenCourant (about a minute on a CPU). python tests/test_screws.py [--device cuda:0]
Reference: mini deck, screws.py --preload 100 --mu 0.2 --play 0.45 --lock 5e-5, run by OpenCourant, stored with report.py --save and every 4th record."""
import gzip, os, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, ".."))
import numpy as np
import deck, report, screws
bad = 0


def check(what, ok, more=""):
    global bad; bad += not ok; print(f"{'PASS' if ok else 'FAIL'}  {what} {more}", flush=True)


src = os.path.join(H, "mini", "full_0000.rad.gz"); out = tempfile.mkdtemp(); run = lambda *a: subprocess.run([sys.executable, *a], capture_output=True, text=True, cwd=os.path.join(H, ".."))
p = run("screws.py", src, out, "--lock", "5e-5"); new = os.path.join(out, "full_0000.rad.gz"); check("both deck files written", p.returncode == 0 and os.path.exists(new.replace("_0000", "_0001")), p.stderr[-200:] if p.returncode else ""); d = deck.read(new); d0 = deck.read(src)
check("two springs per screw, nothing else changed", len(d.springs) == 2 * len(d0.springs) and (d.X == d0.X).all() and (d.t10 == d0.t10).all() and len(d.rbody) == len(d0.rbody))
check("an existing deck is not overwritten", run("screws.py", src, out).returncode != 0)
for nm, t, D in (("a deck whose screws are already changed", gzip.open(new, "rt").read(), d), ("a deck without lid screws", gzip.open(src, "rt").read().replace("lid screw", "bolt"), d0)):
    try: screws.slide(t, D); check(nm + " is refused", False)
    except ValueError as e: check(nm + " is refused", True, f"({e})")

B = {int(r.master): r.nodes if hasattr(r, "nodes") else d0.grnod[r.gr] for r in d0.rbody}; ends = [q.n for q in d0.springs]
for q in d0.springs: q.n = [next(int(x) for x in B[int(m)] if x != m) for m in q.n]
check("springs that end on another node of the washer or the thread", len(screws.slide(gzip.open(src, "rt").read(), d0)[1]) == len(ends))

END = 0.9e-3; f = os.path.join(out, "o.npz"); p = run("run.py", new, f, "--tend", str(END), "--say", "1e-3", *sys.argv[1:]); check("the run ends", p.returncode == 0, p.stderr[-300:] if p.returncode else "")
u = report.load_log(f); T = report.times(u, "spring_f"); s = u["spring_f"][:, :2] + u["spring_f"][:, 2:]; k = T > 1e-4; pull = -s[k, :, 2]; side = abs(s[k][:, :, :2]).max()
check("preload is there once the length is held", 90 < pull[0].min() and pull[0].max() < 150, np.round(pull[0], 1)); check("side force stays at mu x preload, the hole is not reached", side <= 20.01, f"{side:.1f} N")
F = [report.figures(report.cut(h, END), d) for h in (report.load_log(os.path.join(H, "mini", "ref_slide.npz")), u)]; txt, ok = report.compare(*F); print(txt.split("\nwhole curve")[0]); check("every limit against OpenCourant", ok)
print("ALL PASS" if not bad else f"{bad} FAIL"); sys.exit(bad > 0)
