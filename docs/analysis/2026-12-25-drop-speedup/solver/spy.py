"""Finds out why a node runs away: runs a drop until some node is faster than --speed, goes back --back steps and repeats them with a full log of that node.

    python spy.py DECK_0000.rad [--noise 1e-9 --seed 2 --from 1.69e-3 --speed 40 --back 150]

Printed per step: time, speed, force, stiffness and mass of the node, and every contact it is in or holds a corner of: interface, own or face side, depth, stiffness, normal and
friction force, nodes of the face. Then the elements at the node with their volume ratio, plastic strain and stress."""
import argparse, time
from types import SimpleNamespace as NS
import numpy as np, warp as wp
import core, deck as deckmod
from run import Drop


def graph(root):
    """All warp arrays and all plain values reachable from an object: [(array)], [(object, name, value)]."""
    A, P, seen, todo = {}, [], set(), [root]
    while todo:
        o = todo.pop()
        if id(o) in seen or o is None: continue
        seen.add(id(o))
        if isinstance(o, wp.array):
            if o.size: A[id(o)] = o
            continue
        if isinstance(o, (list, tuple)): todo += [x for x in o if not isinstance(x, (int, float, str, np.ndarray))]; continue
        if isinstance(o, dict): todo += [x for x in o.values() if not isinstance(x, (int, float, str, np.ndarray))]; continue
        if isinstance(o, (core.Part, core.State, core.Sim, NS, Drop)):
            for k, v in vars(o).items():
                if isinstance(v, (bool, int, float, tuple)): P.append((o, k, v))
                elif isinstance(v, np.ndarray) and v.size < 10000: P.append((o, k, v.copy()))
                elif k not in ("d", "log", "deck"): todo.append(v)
    return list(A.values()), P


def snap(s):
    A, P = graph(s); return [(a, a.numpy().copy()) for a in A], P


def back(s, q):
    for a, v in q[0]: a.assign(v)
    for o, k, v in q[1]: setattr(o, k, v.copy() if isinstance(v, np.ndarray) else v)
    s.contact.wait = 0; s.contact.left = 0.0


def fastest(s): s.fast.zero_(); wp.launch(s.K.fastest, s.st.nn, [s.st.v, s.skip, s.fast], device=s.st.device); return float(s.fast.numpy()[0]) ** 0.5 / 1e3


def show(s, n, brief=False):
    st, c, d = s.st, s.contact, s.d; g = lambda a: a.numpy()[n]
    print(f"{st.t * 1e3:.5f} ms  v {np.round(g(st.v) / 1e3, 3)} m/s  u {np.round(g(st.u), 4)}  f {np.round(g(st.f), 3)} N  k {g(st.k):.4g}  m {g(st.m):.4g}")
    face = c.face.numpy(); on = np.flatnonzero(face >= 0); T = c.tri.numpy(); f = face[on]; q = c.np_; quad = np.asarray(s.d.sh4) if len(s.d.sh4) else None
    full = lambda t: [int(x) for x in T[t] if x >= 0]
    mine = on[q.sn[on] == n]; held = on[(T[f] == n).any(1)]; free = np.flatnonzero((q.sn == n) & (face < 0))
    for side, S in (("node", mine), ("face", held)):
        for j in S:
            t = face[j]; print(f"      contact {c.ids[q.sk[j]]} as {side}: node {d.nid[q.sn[j]]} (part {s.contact.part_of(q.sn[j])}) depth {c.pen.numpy()[j]:.3e} K {c.Kl.numpy()[j]:.4g} fn {np.round(c.fn.numpy()[j], 3)} fr {np.round(c.fr.numpy()[j], 3)} face of nodes {[int(d.nid[x]) for x in full(t)]} (part {c.part_of(full(t)[0]) if full(t) else '-'})")
    return on


def elements(s, n):
    d, st = s.d, s.st; u, v = st.u.numpy(), st.v.numpy()
    for c, i, p, nm in ((d.t10, d.t10_id, d.t10_part, "TETRA10"), (d.t4, d.t4_id, d.t4_part, "TETRA4")):
        if not len(c): continue
        for e in np.flatnonzero((c == n).any(1)):
            a = c[e][:4]; X = d.X[a]; x = X + u[a]; V = lambda y: np.linalg.det(y[1:] - y[0]) / 6
            print(f"   {nm} {i[e]} part {p[e]}: nodes {[int(d.nid[k]) for k in c[e]]}  volume {V(X):.4e} x {V(x) / V(X):.4f}  speeds {np.round(np.linalg.norm(v[c[e]], axis=1) / 1e3, 1)}  mass {st.m.numpy()[c[e]]}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(); a = p.add_argument; a("deck"); a("--noise", type=float, default=0.0); a("--seed", type=int, default=1); a("--from", dest="t0", type=float, default=0.0); a("--speed", type=float, default=40.0)
    a("--back", type=int, default=150); a("--tend", type=float); a("--device", default="cuda:0" if wp.is_cuda_available() else "cpu"); a("--margin", type=float, default=0.12)
    o = p.parse_args(); d = deckmod.read(o.deck); X0 = d.X; d.X = X0 + (np.random.default_rng(o.seed).uniform(-o.noise, o.noise, X0.shape) if o.noise else 0)
    s = Drop(d, o.device, wp.float64, margin=o.margin); st = s.st; T = time.time(); old = new = None; tend = o.tend or d.run.tend
    while st.t < tend:
        if st.t >= o.t0 and (new is None or st.n - new[2] >= o.back): old, new = new, (*snap(s), st.n); print(f"{st.t * 1e3:.4f} ms, fastest node {fastest(s):.1f} m/s  [{time.time() - T:.0f} s]", flush=True)
        s.sim.step()
        if st.t >= o.t0 and st.n % 5 == 0 and fastest(s) > o.speed:
            n = int(np.argmax(np.linalg.norm(st.v.numpy(), axis=1) * (s.skip.numpy() == 0))); end = st.n; q = old or new
            print(f"\nnode {d.nid[n]} at {np.round(d.X[n], 2)}, part {s.contact.part_of(n)}: {fastest(s):.1f} m/s at step {end}. Its elements now:"); elements(s, n)
            back(s, q); print(f"back to step {st.n}. Its elements then:"); elements(s, n); print(flush=True)
            prev = 0.0
            while st.n < end + 10:
                s.sim.step(); v = float(np.linalg.norm(st.v.numpy()[n]))
                if abs(v - prev) > 300 or st.n % 25 == 0 or (s.contact.face.numpy()[s.contact.np_.sn == n] >= 0).any(): show(s, n)
                prev = v
            print("\nAfter:"); elements(s, n); break
    else: print("no node was faster than", o.speed, "m/s")
