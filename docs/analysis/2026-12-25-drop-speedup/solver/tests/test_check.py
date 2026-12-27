"""check.py finds the mistakes it is made for, on the mini drop with one thing spoiled at a time (seconds). python tests/test_check.py"""
import gzip, os, re, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, ".."))
import check as K
bad = 0; M = os.path.join(H, "mini"); T = tempfile.mkdtemp(); K.STILL = 0; S, E = (gzip.open(f"{M}/full_000{i}.rad.gz", "rt").read() for i in (0, 1))


def test(what, word, find, s=S, e=E):
    global bad; p = os.path.join(T, re.sub(r"\W+", "_", what)); os.makedirs(p); f = os.path.join(p, "mini_0000.rad"); open(f, "w").write(s)
    if e is not None: open(os.path.join(p, "mini_0001.rad"), "w").write(e)
    L = K.check(f)[0]; ok = any(w == word and find in t for w, t in L) if word else not any(w == "STOP" for w, _ in L); bad += not ok; print(f"{'PASS' if ok else 'FAIL'}  {what}: " + "; ".join(f"{w} {t[:110]}" for w, t in L if w != "ok" and (not ok or find in t)), flush=True)


def swap(s, a, b, n=1): assert a in s, a; return s.replace(a, b, n)


part = lambda s, k: re.sub(k, "", s, count=1, flags=re.S)
test("the deck as it is", None, ""); test("no engine deck", "STOP", "no engine deck", e=None); test("cut off", "STOP", "half written", s=S[:len(S) // 2]); test("engine deck cut off", "STOP", "half written", e=E[:-6])
test("another run name", "STOP", "/RUN/other", e=swap(E, "/RUN/mini", "/RUN/other")); m = re.search(r"/MAT/PLAS_JOHNS/(\d+)", S)[1]; test("no element removal", "LOOK", "no /DT/BRICK/DEL", s=S[:S.rindex("/END")] + f"/FAIL/JOHNSON/{m}\n" + "%20g" * 5 % (.1, 0, 0, 0, 0) + "\n" + "%20g%20d%10s%10d\n" % (1, 1, "", 1) + S[S.rindex("/END"):], e=part(E, r"/DT/BRICK/DEL.*?(?=/TFILE)")); test("no floor", "STOP", "no floor", s=part(S, r"/RWALL/PLANE.*?(?=\n/)"))
test("screws", "LOOK", "can't slip"); n = int(re.search(r"/NODE\n(?:#.*\n)*\s*(\d+)", S)[1]); i = max(map(int, re.findall(r"^\s*(\d+)(?=\s+\S+\s+\S+\s+\S+\s*$)", S[S.index("/NODE"):S.index("\n/", S.index("/NODE") + 6)], re.M)))
body = f"/NODE\n" + "".join("%10d%20g%20g%20g\n" % (i + 1 + k, *q) for k, q in enumerate(((0, 0, 200), (1, 0, 200), (0, 1, 200), (0, 0, 201)))) + "/TETRA4/%s\n%10d" % (re.search(r"/TETRA4/(\d+)", S)[1], 99999999) + "".join("%10d" % (i + 1 + k) for k in range(4)) + "\n"
test("a body beside the pack, of a part that has a contact", None, "", s=S[:S.rindex("/END")] + body + S[S.rindex("/END"):])
pp = re.search(r"/PART/\d+\n.*\n(?:#.*\n)*(.*)\n", S); new = f"/PART/77777\nforgotten\n{pp[1]}\n" + re.sub(r"/TETRA4/\d+", "/TETRA4/77777", body); test("a body with no contact", "STOP", "part 77777", s=S[:S.rindex("/END")] + new + S[S.rindex("/END"):])
import deck, test_edge
for cap in (0, .01):
    q = K.strips(deck.read(test_edge.case(1.3, cap, 0)[0])); ok = bool(q) == (cap == 0); bad += not ok; print(f"{'PASS' if ok else 'FAIL'}  thin strip on the edge of a thick plate, Gap_max {cap}: {q}")
print("ALL PASS" if not bad else f"{bad} FAIL"); sys.exit(bad > 0)
