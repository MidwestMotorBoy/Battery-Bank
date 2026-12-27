"""The outside of a set of parts, against a slow exact count, with node numbers up to 3 million as in the real packs (seconds). python tests/test_faces.py
Until 2026-12-27 numbers above 2,097,152 ran into each other and up to 5 % of a cell's faces were missing from its contacts."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..")]
from types import SimpleNamespace as NS
import numpy as np
import deck
from test_contact import box
bad = 0; X, T = box((30, 20, 10), (30, 20, 10)); g = np.random.default_rng(1); none = np.zeros((0, 4), int); n = len(T); part = 1 + (np.arange(n) % 7 == 0)
for top in (len(X), 1 << 21, 3042036, 1 << 24):
    new = top - len(X) + g.permutation(len(X)); t = new[T]
    for ps in ((1,), (1, 2)):
        d = NS(t10=np.zeros((0, 10), int), t10_part=none[:, 0], t4=t, t4_part=part, sh4=none, sh4_part=none[:, 0]); F = deck.outer_faces(d, ps); c = t[np.isin(part, ps)]
        u, k = np.unique(np.sort(np.concatenate([c[:, f] for f in deck.FACES]), 1), axis=0, return_counts=True); want = {tuple(x) for x in u[k == 1]}; got = [tuple(x) for x in np.sort(F.tri, 1)]; ok = len(got) == len(want) and set(got) == want; bad += not ok
        print(f"{'PASS' if ok else 'FAIL'}  parts {ps}, node numbers up to {top}: {len(got)} faces, {len(want)} counted", flush=True)
print("ALL PASS" if not bad else f"{bad} FAIL"); sys.exit(bad > 0)
