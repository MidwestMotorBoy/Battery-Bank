"""Cracks with known depth in a plate and in a bent wall (seconds). python tests/test_cracks.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..")]
from types import SimpleNamespace as NS
import numpy as np
import cracks as K, report
from test_contact import box
bad = 0


def check(what, ok, more=""):
    global bad; bad += not ok; print(f"{'PASS' if ok else 'FAIL'}  {what} {more}", flush=True)


def model(X, T): n = len(T); none = np.zeros((0, 4), int); return NS(X=X, t10=T, t10_part=np.full(n, 1), t10_id=np.arange(n) + 11, t4=none, t4_part=none[:, 0], t4_id=none[:, 0], sh4=none, sh4_part=none[:, 0], parts={1: 0})


X, T = box((16, 16, 1.6), (20, 20, 4), quad=True)
for nm, bend in (("flat plate", None), ("bent wall, inside radius 5", 5.0)):
    Y = X.copy()
    if bend: a = (X[:, 0] - 8) / 8; r = bend + X[:, 2]; Y = np.column_stack([r * np.sin(a), X[:, 1], r * np.cos(a)])
    d = model(Y, T); c = X[T[:, :4]].mean(1); spot = (abs(c[:, 0] - 8) < 1.2) & (abs(c[:, 1] - 8) < .8); far = lambda q, w: abs(q - w) < (.06 if bend else 1e-6)
    f = lambda k: K.cracks(d, np.flatnonzero(k), (1,)); q = f(spot & (c[:, 2] > 1.2)); check(f"{nm}: a quarter deep", len(q) == 1 and q[0].kind == "part of the wall" and far(q[0].left, 1.2) and far(q[0].wall, 1.6), f"{q[0].left:.3f} of {q[0].wall:.3f} left, {q[0].kind}")
    q = f(spot & (c[:, 2] < 1.2)); check(f"{nm}: three quarters deep, from the other side", far(q[0].left, .4) and q[0].kind == "part of the wall", f"{q[0].left:.3f} left")
    q = f(spot & (abs(c[:, 2] - .8) < .4)); check(f"{nm}: hidden inside the wall", far(q[0].left, .8) and not q[0].both, f"{q[0].left:.3f} left")
    q = f(spot); check(f"{nm}: hole", q[0].kind == "through", f"{q[0].left:.3f} left, {q[0].volume:.2f} mm3")
    q = f((c[:, 0] < 1.6) & (c[:, 2] > .8)) ; check(f"{nm}: corner of the edge gone, not a hole", q[0].kind != "through" and far(q[0].left, .8), f"{q[0].kind}, {q[0].left:.3f} left")
    q = f(spot & (c[:, 2] > 1.2) | (c[:, 0] < 3.2) & (c[:, 0] > 1.6) & (c[:, 1] > 1.6) & (c[:, 1] < 3.2)); check(f"{nm}: two cracks, the deeper one first", len(q) == 2 and q[0].kind == "through" and far(q[1].left, 1.2))
    s = (abs(c[:, 0] - 6.4 - np.floor(c[:, 2] / .4) * .8) < .8) & (abs(c[:, 1] - 8) < 2); q = f(s); check(f"{nm}: slanting crack from face to face is named", len(q) == 1 and q[0].kind == "from both sides", f"{q[0].kind if q else ''}")
h = dict(t=np.array([0, 1e-3]), gone_element=np.array([15., 12.]), gone_time=np.array([2e-4, 8e-4])); e, t = K.gone_of(d, h, 5e-4); check("list of a history, cut in time", list(e) == [4] and list(t) == [2e-4])
check("same elements", "the same 1" in K.same(d, (np.array([1, 2]), np.array([0, 1e-4])), (np.array([2, 3]), np.array([2e-4, 0]))))
print("ALL PASS" if not bad else f"{bad} FAIL"); sys.exit(bad > 0)
