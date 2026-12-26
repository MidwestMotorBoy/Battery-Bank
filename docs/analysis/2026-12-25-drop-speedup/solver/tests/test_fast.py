"""The speed-ups of core.FAST change no result: the small drop with and without them, compared bit by bit. Run: python tests/test_fast.py [steps]    (3 min)

plain    all switched off
fast     all switched on, and before every step the normals of all contact faces are overwritten with NaN, so that a normal that was not worked out shows
tight    as fast, but the short list is made for almost no motion: many steps must fall back to all slots and faces
sample   common motion of the surface nodes from 200 of them: searches fall on other steps, so sums may come in another order"""
import os, sys, time
import numpy as np, warp as wp
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import core, deck, run

DEV = os.environ.get("FAST_DEVICE", "cpu"); OK = []


def check(name, ok, note=""): OK.append(bool(ok)); print(f"  {'PASS' if ok else 'FAIL'} {name}{note}", flush=True)


def go(n, fast, poison=False, tight=False, sample=None):
    core.FAST.update(dict.fromkeys(core.FAST, fast)); s = run.Drop(deck.read(os.path.join(HERE, "mini", "full_0000.rad.gz")), DEV, wp.float64); c = s.contact; short = []
    if sample: c.sample = sample
    if poison:
        f = c.normals
        def normals(*a, **k): c.G.A.fill_(float("nan")); c.G.M.fill_(float("nan")); f(*a, **k)
        c.normals = normals
    if tight:
        g = c.shorten
        def shorten(st, dt): v = c.speed; c.speed = 0.35 * v; g(st, dt); c.speed = v
        c.shorten = shorten
    t = time.time(); L = []
    for i in range(n):
        if i % 100 == 0: L.append(s.record(False)["E_parts"])
        s.sim.step()
        if i % 50 == 25: short.append((int(c.nrun.numpy()[0]) if fast else c.nact, c.nact, int((c.lev.numpy() > 0).sum())))
    q = np.mean(short, 0); print(f" {time.time() - t:.0f} s, {n} steps, {c.searches} searches, slots handled {q[0]:.0f} of {q[1]:.0f}, faces with normals {q[2] if fast else c.nt:.0f} of {c.nt}, steps with all slots {int(c.full.numpy()[0])}", flush=True)
    r = {k: getattr(s.st, k).numpy().copy() for k in ("u", "v", "w", "f", "m")}; r.update({k: getattr(c, k).numpy().copy() for k in ("face", "pen", "Kl", "fr", "fn")}); r["impulse"] = c.collect(s.st).copy(); r["energies"] = np.array(L); return r


def same(a, b): return [k for k in a if a[k].tobytes() != b[k].tobytes()]


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
    print("plain", end=""); a = go(n, False); print(f"  {(a['face'] >= 0).sum()} slots touch at the end")
    for lab, k in (("fast", dict(poison=True)), ("tight", dict(poison=True, tight=True))):
        print(lab, end=""); b = go(n, True, **k); d = same(a, b)
        if DEV == "cpu": check("bit by bit the same", not d, f" {d or ''}")
        else: print(f"  displacement off by {np.abs(a['u'] - b['u']).max():.1e} mm (sums on the card come in any order)")
    print("sample", end=""); b = go(n, True, sample=200); x = np.abs(a["u"] - b["u"]).max(); check("displacement", x < 1e-4, f" off by {x:.1e} mm")
    print("ALL PASS" if all(OK) else "FAILED"); sys.exit(not all(OK))
