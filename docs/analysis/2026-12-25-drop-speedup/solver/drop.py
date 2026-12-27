"""One drop from one command, in place of an OpenCourant run: the results folder, every figure with its scatter, and which limits can be judged.

    python drop.py DECK_0000.rad OUTDIR [--runs 3]                       a queue would call it like this
    python drop.py DECK_0000.rad OUTDIR --runs 5                         later: adds two runs, the finished ones are kept

Run 1 is the deck as it is, the others have every node moved by up to --noise (1e-9 mm, far below anything real) with another seed. So their spread is what the drop itself
does with the smallest nudge, for instance when an edge catches another one or just misses it. Every run is a process of its own: if one crashes, the others go on.

OUTDIR then holds
  <root>A001..., <root>T01, <root>_0001.out     run 1 as OpenCourant writes it (frames.py), for the present post-processing and the replay page. --no-frames leaves them out
  <root>_0000.rad, <root>_0001.rad              the deck, if it was not there yet
  replay_<root>.npz                             the data for the replay page, made by replay.py from run 1 (needs pip install fast-simplification)
  runs/run1.npz, run1.log ...                   the log of every run, for report.py and trace.py
  figures.json, figures.md                      what is printed at the end

How the limits are judged. For every figure with a limit: `where a run lies` = mean +- the root of the sum of squares of
  - the scatter: 95 % range for one more run, t(0.975, n - 1) x standard deviation x sqrt(1 + 1/n). With two or three runs that is wide on purpose,
  - how closely this solver has been held to OpenCourant (report.LIMITS: strain 5 %, lid opening 0.03 mm; cell gap 0.02 mm).
`safe` when that range lies on one side of the limit, `UNSAFE` when the limit is inside it or the runs themselves lie on both sides. An unsafe figure can't be called passed or
failed: change the part, or do more runs. Cells that touch in every run (gap up to 0.01 mm) count as broken for sure. One run alone says nothing about scatter, and the table says so. None of this covers what the model itself leaves out.
A run that crashed, ran away, turned not finite or hit --wall is named and is in no mean.
Exit code: 0 all runs finished, 1 some did not, 2 none did."""
import argparse, glob, hashlib, json, os, re, shutil, signal, subprocess, sys, time
import numpy as np
import deck as deckmod, report, sealline

HERE = os.path.dirname(os.path.abspath(__file__))
CERAMICS, LID, GAP = (1000, 2000), 0.65, 0.01                       # microstrain, mm, mm (cells that touch read 0.00 to -0.01)
GAP_ACC = 0.02
FINISHED = ("normal", "early stop")


def key(o):
    """Same key: the runs belong together (deck, solver files and every setting that changes the result)."""
    h = hashlib.sha1()
    for f in [o.deck, o.deck.replace("_0000.rad", "_0001.rad"), *sorted(glob.glob(os.path.join(HERE, "*.py")))]:
        if os.path.basename(f) not in ("drop.py", "report.py", "frames.py", "spy.py", "trace.py", "replay.py", "cracks.py", "check.py", "screws.py") and os.path.exists(f): h.update(open(f, "rb").read())
    h.update(json.dumps([o.noise, o.real, o.tend, o.early_stop, o.margin, o.cfl, o.elements, o.ahead]).encode()); return h.hexdigest()[:12]


def results(out): return [f for f in os.listdir(out) if re.search(r"(A\d{3,}|T01|_0001\.out)$", f)]


def go(o, k, out, ky):
    """Does run k, or takes it over if it is there. -> dict(run, seed, ended, ...)"""
    f = os.path.join(out, "runs", f"run{k}"); meta = f + ".json"
    if os.path.exists(meta):
        r = json.load(open(meta))
        if r["key"] == ky and r["ended"] in FINISHED and os.path.exists(f + ".npz"): print(f"run {k}: already there, {r['ended']}"); return r
    a = [sys.executable, os.path.join(HERE, "run.py"), o.deck, f + ".npz", "--real", str(o.real), "--margin", str(o.margin)]
    for nm in ("device", "tend", "cfl", "wall", "seal", "elements", "ahead"):
        if getattr(o, nm) is not None: a += ["--" + nm, str(getattr(o, nm))]
    if o.early_stop: a += ["--early-stop", str(o.early_stop)]
    if k > 1: a += ["--noise", str(o.noise), "--seed", str(k - 1)]
    elif o.frames: a += ["--frames", out] + (["--every", str(o.every)] if o.every else [])
    for x in (f + ".npz", meta):
        if os.path.exists(x): os.remove(x)
    if k == 1 and o.frames and results(out):                                  # left by a run of ours that did not finish: put aside, frames.py wants an empty place
        q = next(x for i in range(1, 1000) for x in [os.path.join(out, "runs", f"run1_failed_{i}")] if not os.path.exists(x)); os.makedirs(q); [shutil.move(os.path.join(out, x), q) for x in results(out)]; print(f"the frames of the failed run 1 are now in {q}")
    print(f"run {k} of {o.runs}: {'the deck as it is' if k == 1 else f'nodes moved by up to {o.noise:g} mm, seed {k - 1}'}", flush=True); T = time.time(); last = []; n = 0
    with open(f + ".log", "w") as log, subprocess.Popen(a, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", bufsize=1) as p:
        signal.signal(signal.SIGTERM, lambda *_: (p.kill(), sys.exit(143)))                    # a queue that stops us must not leave the run on the card
        for l in p.stdout:
            log.write(l); log.flush()
            if l.startswith(("Module ", "Warp ", "   ")) or not l.strip(): continue
            last = [*last[-4:], l.strip()]; prog = l.startswith("t "); n += prog
            if not prog or n % 10 == 1: print("   ", l.strip()[:150], flush=True)
    r = dict(run=k, seed=k - 1 if k > 1 else None, noise=o.noise if k > 1 else 0.0, key=ky, exit=p.returncode, seconds=round(time.time() - T, 1), ended="did not start", t_end_ms=None)
    if os.path.exists(f + ".npz"): z = np.load(f + ".npz"); r["ended"] = str(z["ended"]); r["t_end_ms"] = float(z["t"][-1]) * 1e3
    if r["ended"] == "running" or (p.returncode and r["ended"] not in FINISHED + ("runaway", "not finite", "wall time")): r["ended"] = "crashed" if r["t_end_ms"] is not None else r["ended"]
    if r["ended"] not in FINISHED: r["last_lines"] = last
    json.dump(r, open(meta, "w"), indent=1); return r


def spread(x):
    """95 % range for one more run, half of it. nan with one run."""
    from scipy.stats import t
    n = len(x); return float(t.ppf(.975, n - 1) * np.std(x, ddof=1) * np.sqrt(1 + 1 / n)) if n > 1 else float("nan")


def judge(what, unit, x, limit, acc, over=True):
    """over: the limit is broken above it, else below."""
    x = np.asarray(x, float); m = x.mean(); s = spread(x); w = float(np.hypot(np.nan_to_num(s), acc)); bad = x > limit if over else x <= limit; lo, hi = m - w, m + w
    ok = not (lo <= limit <= hi) and (bad.all() or not bad.any())
    return dict(what=what, unit=unit, limit=limit, mean=float(m), least=float(x.min()), most=float(x.max()), low=float(lo), high=float(hi), broken=bool(bad.mean() > .5), runs_broken=int(bad.sum()), safe=bool(ok), scatter_known=len(x) > 1)


def collect(o, R):
    """All figures of the finished runs. -> (figures {name: ...}, verdicts [..], ceramics {name: [ue per run]})"""
    d = deckmod.read(o.deck); caps = {k: v for k, v in report.lumped(o.deck).items() if k not in report.TANTALUM and k[0] == "C" and k[1:].isdigit()}; con = d.sh4[d.sh4_part == 71]; V, C, U = {}, {}, {}
    pairs = report.seal_pairs(d); pts = report.mounts(d)
    for r in R:
        h = report.load_log(os.path.join(o.out, "runs", f"run{r['run']}.npz")); v = dict(report.figures(h, d, caps, points=pts, pairs=pairs, seal=o.seal).values)
        if any(k.startswith("seal line, most open") for k in v):
            try: q = report.seal_line(h, d, o.seal); v.update({f"seal line, share past {o.lid:g} mm" + (", " + nm if len(q.names) > 1 else ""): (float(100 * (q.open[:, :, k].max(0) > o.lid).mean()), "%", None) for k, nm in enumerate(q.names)})
            except KeyError: pass
        for k, (x, u, _) in v.items(): V.setdefault(k, []).append(x); U[k] = u
        if "board_eps" in h:
            for k, x in report.ceramics_ue(report.envelope_ue(h["board_eps"]), con, caps).items(): C.setdefault(k, []).append(x)
    F = {k: dict(unit=U[k], mean=float(np.mean(x)), least=float(min(x)), most=float(max(x)), one_more_run=None if len(x) < 2 else spread(x), runs=x) for k, x in V.items()}; J = []; acc = report.LIMITS["strain"][0] / 100
    for lim in CERAMICS: J += [judge(f"ceramic {k}", "ue", x, lim, acc * np.mean(x)) for k, x in sorted(C.items())]
    k = next(k for k in ("seal line, better lip", "seal line, most open", "lid opening, most") if k in V or k == "lid opening, most")                 # sealed for sure while one lip is closed all round
    if k in V: J.append(judge(k, "mm", V[k], o.lid, report.LIMITS["lid opening"][0]))
    if k == "seal line, better lip": J.append(judge(k + ", aged lips", "mm", V[k], sealline.AGED, report.LIMITS["lid opening"][0]))
    if "cell gap, least" in V:
        J.append(judge("cell gap, least", "mm", V["cell gap, least"], GAP, GAP_ACC, over=False))
        if J[-1]["runs_broken"] == len(R): J[-1]["safe"] = True
    return F, J, C


def text(o, R, good, F, J, C):
    """The markdown page, which is also what is printed."""
    n = len(good); L = [f"# {os.path.basename(o.deck).replace('_0000.rad', '')}: {n} of {len(R)} runs finished", ""]; num = lambda x: "" if x is None else f"{x:.0f}" if abs(x) >= 1000 else f"{x:.4g}"
    L += ["| Run | Nodes moved by | Ended | At, ms | Time, s |", "|---|---|---|---|---|"] + [f"| {r['run']} | {'0' if not r['noise'] else '{:g} mm, seed {}'.format(r['noise'], r['seed'])} | {r['ended'] if r['ended'] in FINISHED else '**' + r['ended'] + '**, not counted'} | {num(r['t_end_ms'])} | {r['seconds']:.0f} |" for r in R] + [""]
    for r in R:
        if r["ended"] not in FINISHED: L += [f"Run {r['run']}: {r['ended']}. Last lines (all in runs/run{r['run']}.log):", "```", *[x[:200] for x in r.get("last_lines", [])], "```", ""]
    if o.frames and R[0]["ended"] not in FINISHED: L += ["**The frames for the replay are from run 1, which did not finish.**", ""]
    if not good: return "\n".join(L)
    if n == 1: L += ["**Only one finished run: nothing is known about the scatter,** so `safe` below only means clear of the limit by more than the solver's own accuracy.", ""]
    bad = [j for j in J if not j["safe"]]; sure = [j for j in J if j["safe"]]; f = lambda j: f"{num(j['low'])} to {num(j['high'])}"
    L += ["## Limits", "", "| Figure | Limit | Mean | Where a run lies | Verdict |", "|---|---|---|---|---|"]
    for lim in CERAMICS:
        q = [j for j in J if j["what"].startswith("ceramic") and j["limit"] == lim]
        if q: over = [j for j in q if j["safe"] and j["broken"]]; open_ = [j for j in q if not j["safe"]]; w = max(q, key=lambda j: j["mean"]); L.append(f"| Ceramics over {lim} ue, of {len(q)} (highest: {w['what'][8:]}) | {lim} ue | {num(w['mean'])} | {f(w)} | {len(over)} over for sure, {len(open_)} {'**UNSAFE**' if open_ else 'unsafe'}, {len(q) - len(over) - len(open_)} below |")
    for j in J:
        if not j["what"].startswith("ceramic"): L.append(f"| {j['what'].capitalize()} | {j['limit']:g} {j['unit']} | {num(j['mean'])} | {f(j)} | {('**broken**' if j['broken'] else 'kept') if j['safe'] else '**UNSAFE**'} |")
    q = [j for j in bad if j["what"].startswith("ceramic")]
    if q: L += ["", "Ceramics that can't be judged: " + ", ".join(f"{j['what'][8:]} ({num(j['mean'])}, {f(j)}, limit {j['limit']})" for j in sorted(q, key=lambda j: (j["limit"], -j["mean"])))]
    q = [j for j in sure if j["what"].startswith("ceramic") and j["broken"]]
    if q: L += ["", "Ceramics over a limit for sure: " + ", ".join(f"{j['what'][8:]} ({num(j['mean'])}, limit {j['limit']})" for j in sorted(q, key=lambda j: (j["limit"], -j["mean"])))]
    L += ["", "## All figures", "", "| Figure | Mean | Smallest | Largest | Spread | One more run, 95 % |", "|---|---|---|---|---|---|"]
    for k, v in F.items():
        w = v["most"] - v["least"]; pc = f"{100 * w / abs(v['mean']):.2g} %" if v["unit"] in ("N", "g", "ue") and v["mean"] else num(w)
        L.append(f"| {k + (', ' + v['unit'] if v['unit'] else '')} | {num(v['mean'])} | {num(v['least'])} | {num(v['most'])} | {pc if n > 1 else ''} | {'+- ' + num(v['one_more_run']) if n > 1 else ''} |")
    return "\n".join(L + [""])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a = p.add_argument
    a("deck"); a("out"); a("--runs", type=int, default=3); a("--noise", type=float, default=1e-9, help="mm"); a("--no-frames", dest="frames", action="store_false"); a("--every", type=float, help="seconds between frames, default /ANIM/DT of the deck")
    a("--unchecked", action="store_true", help="start even if check.py says STOP"); a("--early-stop", type=float, nargs="?", const=0.6e-3, metavar="HOLD", help="see stop.py; off by default"); a("--seal", help="json with the seal line's nodes, default: found in the deck (sealline.py)"); a("--lid", type=float, default=LID, help="mm the lid may open")
    a("--device"); a("--real", type=int, default=64); a("--elements", type=int, choices=(32, 64)); a("--ahead", type=int); a("--tend", type=float); a("--cfl", type=float); a("--margin", type=float, default=0.12); a("--wall", type=float, help="longest time for one run, s")
    o = p.parse_args(); os.makedirs(o.out, exist_ok=True); o.deck = os.path.abspath(o.deck); o.out = os.path.abspath(o.out); ky = key(o)
    old = [json.load(open(f)) for f in glob.glob(os.path.join(o.out, "runs", "run*.json"))]
    if any(r["key"] != ky and r["ended"] in FINISHED for r in old): sys.exit(f"{o.out} holds runs of another deck, solver version or setting. Take a new folder.")
    if results(o.out) and not any(r["run"] == 1 for r in old): sys.exit(f"{o.out} already holds results that are not from this program. Take a new folder.")
    os.makedirs(os.path.join(o.out, "runs"), exist_ok=True)
    for f in (o.deck, o.deck.replace("_0000.rad", "_0001.rad")):
        if os.path.exists(f) and not os.path.exists(os.path.join(o.out, os.path.basename(f))): shutil.copy(f, o.out)
    if not o.unchecked:
        import check
        L = check.check(o.deck)[0]; print("the deck:\n" + "\n".join(f"  {w:4s} {t}" for w, t in L), flush=True)
        if any(w == "STOP" for w, _ in L): print("not started (check.py). --unchecked starts anyway"); return 2
    R = []
    for k in range(1, o.runs + 1):
        R.append(go(o, k, o.out, ky)); good = [r for r in R if r["ended"] in FINISHED]
        F, J, C = collect(o, good) if good else ({}, [], {}); md = text(o, R, good, F, J, C)               # after every run, so there is something to read early
        json.dump(dict(deck=os.path.basename(o.deck), key=ky, settings={k: getattr(o, k) for k in ("noise", "real", "tend", "early_stop", "margin", "cfl", "lid")}, runs=R, limits=J, figures=F, ceramics_ue=C), open(os.path.join(o.out, "figures.json"), "w"), indent=1)
        open(os.path.join(o.out, "figures.md"), "w", encoding="utf-8").write(md)
    if o.frames and R[0]["ended"] in FINISHED:
        try:
            import replay
            root = re.sub(r"T01$", "", next(f for f in os.listdir(o.out) if f.endswith("T01"))); print(replay.export(o.deck, o.out, os.path.join(o.out, f"replay_{root}.npz")))
        except Exception as e: print(f"no replay file: {type(e).__name__}: {e}. The frames are there; try again with replay.py")
    print("\n" + md); return 0 if len(good) == len(R) else 1 if good else 2


if __name__ == "__main__": sys.exit(main())
