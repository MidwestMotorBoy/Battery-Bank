"""How drop.py judges limits, on made-up numbers, and how it treats runs that fail, on short runs of the mini drop (about a minute)."""
import json, os, shutil, signal, subprocess, sys, tempfile, time
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, "..")]
import drop
bad = 0


def check(what, ok, more=""):
    global bad; bad += not ok; print(f"{'PASS' if ok else 'FAIL'}  {what} {more}", flush=True)


j = lambda x, lim, acc, **k: drop.judge("x", "ue", x, lim, acc, **k)
q = j([900, 902, 898], 1000, 45); check("900 with little scatter against 1,000: safe, kept", q["safe"] and not q["broken"], f"{q['low']:.0f} to {q['high']:.0f}")
q = j([900, 960, 930], 1000, 45); check("900 to 960 against 1,000: unsafe", not q["safe"], f"{q['low']:.0f} to {q['high']:.0f}")
q = j([970, 971, 970], 1000, 48); check("970 with no scatter: unsafe, the solver itself is only good to 5 %", not q["safe"])
q = j([1200, 1201, 1199], 1000, 60); check("1,200: safe, broken", q["safe"] and q["broken"])
q = j([0.60, 0.70], 0.65, 0.001); check("runs on both sides: unsafe", not q["safe"] and q["runs_broken"] == 1)
q = j([0.3, 0.31, 0.3], 0, 0.02, over=False); check("cell gap 0.3 mm: safe, kept", q["safe"] and not q["broken"])
q = j([0.03, 0.005, 0.02], 0.01, 0.02, over=False); check("cell gap 0.005 to 0.03: unsafe", not q["safe"])
q = j([500], 1000, 25); check("one run: scatter marked as not known", not q["scatter_known"] and q["safe"])
# the 95 % range really holds one more run in 95 of 100 cases
r = np.random.default_rng(0); X = r.normal(size=(20000, 4)); from scipy.stats import t
hit = np.mean([abs(x[3] - x[:3].mean()) < drop.spread(x[:3]) for x in X]); check("range for one more run holds it in 95 % of cases", abs(hit - .95) < .005, f"{100 * hit:.1f} %")

out = tempfile.mkdtemp(); D = os.path.join(H, "mini", "mini_0000.rad.gz"); D = D if os.path.exists(D) else next(os.path.join(H, "mini", f) for f in sorted(os.listdir(os.path.join(H, "mini"))) if "_0000.rad" in f)
cmd = lambda *a: [sys.executable, os.path.join(H, "..", "drop.py"), D, out, "--tend", "2e-5", "--device", "cpu", *a]
# run 1 is killed in the middle: named, not counted; the second is
p = subprocess.Popen(cmd("--runs", "2"), stdout=subprocess.PIPE, text=True); L = []
for l in p.stdout:
    L.append(l)
    if l.strip().startswith("t 0.0000") and len([x for x in L if x.strip().startswith("t 0.0000")]) == 1:
        k = [int(x) for x in subprocess.run(["pgrep", "-P", str(p.pid)], capture_output=True, text=True).stdout.split()]; [os.kill(x, signal.SIGKILL) for x in k]
rc = p.wait(); J = json.load(open(os.path.join(out, "figures.json"))); e = [r["ended"] for r in J["runs"]]
check("a killed run is named and not counted", rc == 1 and e[0] in ("crashed", "did not start") and e[1] == "normal" and len(J["figures"]["end time"]["runs"]) == 1, str(e))
# again: run 1 is done anew, run 2 taken over
p = subprocess.run(cmd("--runs", "2"), capture_output=True, text=True); J = json.load(open(os.path.join(out, "figures.json"))); check("called again: only the failed run is done anew", p.returncode == 0 and "run 2: already there" in p.stdout and "run 1: already" not in p.stdout, str([r["ended"] for r in J["runs"]]))
p = subprocess.run(cmd("--runs", "2", "--noise", "1e-6"), capture_output=True, text=True); check("another setting in the same folder is refused", p.returncode == 1 and "Take a new folder" in p.stderr)
shutil.rmtree(out); print("ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bad)
