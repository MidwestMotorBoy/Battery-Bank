"""Nodes that start inside a face, per contact, ours against the starter listing of OpenCourant.

    python inside.py DECK_0000.rad [LISTING_0000.out]

A node counted as "inside" is ignored until it has come out; "touching" (less than 1e-8 mm off the face) pushes from the first step. The listing says "THERE ARE n INITIAL PENETRATIONS IN THIS INTERFACE" for each contact that has any."""
import re, sys
import numpy as np, warp as wp
import core, deck
from contact import Contact


def ours(path, device="cpu"):
    d = deck.read(path); st = core.State(d.X, wp.float64, device); c = Contact(d, st); st.freeze(); c.link(st); c.start(st); c.forces(st, 0.0, 0.0)
    f = c.face.numpy(); n = lambda q: np.bincount(c.np_.sk[q], minlength=len(c.ids)); return d, c, n(f == -2), n(f >= 0)


def listing(path):
    n, now = {}, None
    for l in open(path, errors="replace"):
        m = re.search(r"INITIAL PENETRATIONS IN INTERFACE TYPE 24", l)
        if m: now = None
        m = re.search(r"INTERFACE (?:ID|NUMBER)[ .:]*(\d+)", l)
        if m: now = int(m[1])
        m = re.search(r"THERE ARE\s+(\d+)\s+INITIAL PENETRATIONS IN THIS INTERFACE", l)
        if m: n[now] = int(m[1])
    return n


if __name__ == "__main__":
    d, c, n, w = ours(sys.argv[1]); o = listing(sys.argv[2]) if len(sys.argv) > 2 else {}; print("contact  inside, ours  OpenCourant  touching, ours")
    for i, k, q in zip(c.ids, n, w):
        if k or q or i in o: print(f"{i:7d} {k:13d} {o.get(i, 0 if o else '-'):>12} {q:15d}")
