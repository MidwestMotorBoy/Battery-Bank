"""Lets the lid screws of a drop deck do what real ones do: they press the lid down before the drop, and under a sideways load the lid slides below the washer
until the screw reaches the wall of its hole. In the decks as they are built, every screw is a stiff bar with no preload that can't slide.

    python screws.py DECK_0000.rad NEW_FOLDER [--preload 100] [--mu 0.2] [--play 0.45] [--lock 1e-4] [--only 2120,2121]

NEW_FOLDER gets both deck files under their old names and runs in OpenCourant and here. Each /PROP/SPR_GENE whose title holds "lid screw" is changed (first node on
the washer, second on the thread), and a second spring is laid beside it on the same two nodes:
  first LOCK seconds   the screw pulls with exactly the preload, whatever its length, so the lid settles on the cup and plastic under the washer gives way as it likes
  along it, later      preload + K x stretch from the length it has then, never less than 0: a screw that has lost its preload goes slack and does not push
  across it            elastic with the old K up to mu x preload, then it slides; the second spring starts to carry with K once the lid has moved by `play`
  rocking, turning     as before
Simplified: the friction stays at mu x preload even while the lid pulls harder on the screw, so the slide comes out too large rather than too small. The two
directions across slide on their own, so at 45 degrees it takes up to 1.4 times the force. Threads don't strip and plastic under the washer doesn't creep: use the
preload that is left after months, not the one on the day of assembly. LOCK has to end before the blow reaches the lid."""
import argparse, gzip, os, shutil
import numpy as np
import deck as deckmod

g20 = lambda *a: "".join("%20.10g" % x for x in a) + "\n"
i10 = lambda *a: "".join("%10d" % x for x in a) + "\n"


def slide(text, d, N=100., mu=.2, play=.45, lock=1e-4, only=None):
    """text of the starter deck, d the same deck as deck.read gives it -> (new text, lines that say what was done)"""
    L = text.splitlines(True); at = {int(l.split("/")[3]): i for i, l in enumerate(L) if l.startswith("/PROP/SPR_GENE/")}
    todo = [p for p, i in at.items() if (p in only if only else "lid screw" in L[i + 1].lower())]
    if not todo: raise ValueError("no /PROP/SPR_GENE with 'lid screw' in its title")
    if only and set(only) - set(at): raise ValueError(f"no such spring property: {sorted(set(only) - set(at))}")
    fid = max(list(d.funcs) + [0]); pid = max(list(d.parts) + list(d.props)); eid = max(int(np.max(a)) for a in (d.t10_id, d.t4_id, d.sh4_id, [q.id for q in d.springs]) if len(a)); new, said = [], []
    odd = lambda *q: "".join(g20(-x, -y) for x, y in q[::-1]) + "".join(g20(*z) for z in q); sen = max(list(d.sensors) + [0]) + 1; new.append(f"/SENSOR/TIME/{sen}\nlid screws hold their length from here\n" + g20(lock) + g20(1e30))
    for p in todo:
        P = d.props[p]; S = [q for q in d.springs if d.parts[q.prop].prop == p]; i = at[p]
        if len(S) != 1: raise ValueError(f"spring property {p} is used by {len(S)} springs, not one")
        if any(q.fct1 or q.H for q in P.dof): raise ValueError(f"spring property {p} already has functions")
        K = np.array([q.K for q in P.dof[:3]]); ax = int(K.argmax()); side = [k for k in range(3) if k != ax]; a, b = S[0].n
        body = {int(m): q for r in d.rbody for q in [r.nodes if hasattr(r, "nodes") else d.grnod[r.gr]] for m in (r.master, *q)}          # an end may be the main node or any other node of its body
        if a not in body or b not in body: raise ValueError(f"spring {S[0].id}: its ends do not belong to two rigid bodies")
        h = d.X[body[b]][:, ax].mean() - d.X[body[a]][:, ax].mean()                          # where the thread is, seen from the washer
        if abs(h) < .5: raise ValueError(f"spring {S[0].id}: washer and thread are level along axis {'xyz'[ax]}")
        s, k, ks, F = np.sign(h), K[ax], K[side].max(), mu * N; fa, fs, ft, fg = range(fid + 1, fid + 5); fid += 4; name = f"lid screw {p}: "           # the thread lies on side s of the washer: movement that way pulls on it
        ends = [(-1., -N), (-N / k, -N), (1., k)]; ends = [(s * x, s * f) for x, f in ends][::int(s)]
        new += [f"/FUNCT/{fa}\n{name}preload\n" + g20(-1, s * N) + g20(1, s * N), f"/FUNCT/{fs}\n{name}friction under the washer\n" + odd((F / ks, F), (1, F)),
                f"/FUNCT/{ft}\n{name}stretch\n" + "".join(g20(*q) for q in ends), f"/FUNCT/{fg}\n{name}wall of its hole\n" + odd((play, 0), (1 + play, ks))]
        for q, f, H in [(ax, fa, 0)] + [(q, fs, 1) for q in side]:
            j = i + 4 + 3 * q                                                                # header, title, comment, mass card, then three cards for each direction
            if L[i + 2][0] != "#": j -= 1
            L[j + 1] = "%10d%10d" % (f, H) + L[j + 1].rstrip("\n")[20:] + "\n"
        pid += 1; eid += 1; f = [fg] * 3 + [0] * 3; f[ax] = ft
        new.append(f"/PROP/SPR_GENE/{pid}\n{name}stretch and hole\n" + g20(1e-9, 1e-9)[:-1] + i10(0, sen, 2, 0, 0, 0) + "".join(g20(0, 0, 0, 0, 0) + i10(x, 0, 0, 0, 0)[:-1] + g20(0, 0) + g20(0, 0, 0, 0) for x in f) + "%10d%20g\n" % (0, 0)
                   + f"/PART/{pid}\n{name}stretch and hole\n" + i10(pid, 0, 0) + f"/SPRING/{pid}\n" + i10(eid, d.nid[a], d.nid[b]))
        said.append(f"spring {S[0].id} (property {p}): preload {N:g} N along {'xyz'[ax]}, slides at {mu * N:g} N, hole after {play:g} mm (spring {eid}), length held from {lock * 1e3:g} ms")
    e = max(i for i, l in enumerate(L) if l.startswith("/END")); return "".join(L[:e] + new + L[e:]), said


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a = p.add_argument
    a("deck"); a("out"); a("--preload", type=float, default=100., help="N"); a("--mu", type=float, default=.2); a("--play", type=float, default=.45, help="mm, radius of the hole minus that of the screw"); a("--lock", type=float, default=1e-4, help="s"); a("--only", help="property ids")
    o = p.parse_args(); op = lambda f, m: (gzip.open if f.endswith(".gz") else open)(f, m, newline="\n" if "w" in m else None); new = os.path.join(o.out, os.path.basename(o.deck)); os.makedirs(o.out, exist_ok=True)
    if os.path.exists(new): raise SystemExit(f"{new} is already there")
    t, said = slide(op(o.deck, "rt").read(), deckmod.read(o.deck), o.preload, o.mu, o.play, o.lock, [int(x) for x in o.only.split(",")] if o.only else None)
    with op(new, "wt") as f: f.write(t)
    e = [x.replace("_0000.rad", "_0001.rad") for x in (o.deck, new)]
    if os.path.exists(e[0]): shutil.copyfile(*e)
    print("\n".join(said)); print("springs in the new deck:", len(deckmod.read(new).springs))
