#!/usr/bin/env python3
"""Runs OpenCourant on the mini decks and stores what the tests compare with.

    run_ref.py WORKDIR [variant ...]        needs the environment variable OC=<folder of the OpenCourant release>
Writes next to this file: <variant>_0000.rad.gz and _0001.rad.gz (deck, only STORE), ref_<variant>.npz (history, format of report.py) and, for the noise runs, scatter.json.
A run that has already ended in WORKDIR/<variant> is not repeated."""
import gzip, json, os, shutil, subprocess, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..", "..")]
import make_mini, deck, report
sys.dont_write_bytecode = True
OC = os.environ.get("OC", "")
VARIANTS = {"full": {}, "nofric": {"sw": ["nofric"]}, "nodamp": {"sw": ["nodamp"]}, "noties": {"sw": ["noties"]}, "noscrews": {"sw": ["noscrews"]}, "solids": {"sw": ["solids"]}, "shell": {"sw": ["shell"]},
            "noise": {"noise": 1e-6, "seed": 1}, "noise2": {"noise": 1e-6, "seed": 2}}

STORE = ("full", "noties", "solids", "shell")          # decks kept here; the others differ from full by a few cards, make_mini.py writes them


def ended(f): return os.path.exists(f) and "NORMAL TERMINATION" in open(f, errors="replace").read()


def run(folder, root="mini"):
    env = dict(os.environ, RAD_CFG_PATH=OC + "/hm_cfg_files", RAD_H3D_PATH=OC + "/extlib/h3d/lib/linux64", LD_LIBRARY_PATH=f"{OC}/extlib/hm_reader/linux64:{OC}/extlib/h3d/lib/linux64", OMP_STACKSIZE="400m", OMP_NUM_THREADS="1")
    for a, log in ((["starter_linux64_gf", "-i", root + "_0000.rad", "-np", "1"], "starter.log"), (["engine_linux64_gf", "-i", root + "_0001.rad", "-nt", "1"], "engine.log")):
        subprocess.run(["bash", "-c", "ulimit -s unlimited; exec nice -n 15 \"$0\" \"$@\"", OC + "/exec/" + a[0], *a[1:]], cwd=folder, env=env, stdout=open(os.path.join(folder, log), "w"), stderr=subprocess.STDOUT)
    for f in os.listdir(folder):
        if f.endswith(".rst"): os.remove(os.path.join(folder, f))


if __name__ == "__main__":
    if not OC: print("OC is not set: only runs that have already ended can be read")
    work = sys.argv[1]; sc = {}; base = None
    for v in sys.argv[2:] or VARIANTS:
        w = os.path.join(work, v); f = os.path.join(w, "mini_0000.rad")
        if not ended(os.path.join(w, "engine.log")): shutil.rmtree(w, True); make_mini.make(w, **VARIANTS[v]); t = time.time(); run(w); print(v, f"{time.time() - t:.0f} s", "ended" if ended(os.path.join(w, "engine.log")) else "FAILED", flush=True)
        d = deck.read(f); caps = report.lumped(f); pr = None; h = report.oc_history(d, w); g = report.figures(h, d, caps, probes=h.get("th_node_ids", ()))
        if v == "full": base = g
        if v.startswith("noise") and base:
            sc[v] = {"values": {k: [x[0], g.values[k][0]] for k, x in base.values.items()}, "curves": {k: report.curve_distance(*c, *g.curves[k]) for k, c in base.curves.items()}}
        else:
            report.save_history(os.path.join(HERE, f"ref_{v}.npz"), h, every=1 if v == "full" else 2)
            for n in ("_0000.rad", "_0001.rad") if v in STORE else ():
                with open(os.path.join(w, "mini" + n), "rb") as a, open(os.path.join(HERE, v + n + ".gz"), "wb") as c, gzip.GzipFile("", "wb", 9, c, 0) as b: shutil.copyfileobj(a, b)
        print(v, {k: float(f"{x[0]:.5g}") for k, x in g.values.items()}, flush=True)
    if sc: json.dump(sc, open(os.path.join(HERE, "scatter.json"), "w"), indent=1)
