"""Nodes that start inside a face, per contact, ours against the starter listing of OpenCourant.

    python inside.py DECK_0000.rad [LISTING_0000.out]

A node counted here is ignored until it has come out. The listing says "THERE ARE n INITIAL PENETRATIONS IN THIS INTERFACE" for each contact that has any."""
import re, sys
import numpy as np, warp as wp
import core, deck
from contact import Contact


def ours(path, device="cpu"):
    d = deck.read(path); st = core.State(d.X, wp.float64, device); c = Contact(d, st); st.freeze(); c.link(st); c.start(st); c.forces(st, 0.0, 0.0)
    return d, c, np.bincount(c.np_.sk[c.face.numpy() == -2], minlength=len(c.ids))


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
    d, c, n = ours(sys.argv[1]); o = listing(sys.argv[2]) if len(sys.argv) > 2 else {}; print("contact   ours   OpenCourant")
    for i, k in zip(c.ids, n):
        if k or i in o: print(f"{i:7d} {k:6d} {o.get(i, 0 if o else '-'):>13}")
