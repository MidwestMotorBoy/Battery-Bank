"""Looks at a deck before a drop is started, for the mistakes that have cost whole runs here. Seconds, no graphics card.

    python check.py DECK_0000.rad [another_0000.rad ...]          exit code 1 if a deck has a line marked STOP

STOP   the run would be wrong or would fail: the file is still being written or has no /END, names don't fit, no engine deck or end time, a thin strip on the edge of a thick
       shell without Gap_max (../decks/README.md), a body that nothing holds or touches, no floor.
LOOK   may be meant that way: breaking material without /DT/BRICK/DEL, no seal line, lid screws that can't slip.
drop.py does this first and does not start on a STOP (--unchecked skips it)."""
import gzip, os, re, sys, time
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import deck as deckmod, report

STILL = 10.0                                       # s: a file changed less long ago is watched for a second


def last_card(f):
    with (gzip.open if f.endswith(".gz") else open)(f, "rb") as h:
        if f.endswith(".gz"): b = h.read()[-4000:]
        else: h.seek(max(0, os.path.getsize(f) - 4000)); b = h.read()
    return next((l.strip() for l in b.decode("latin1").split("\n")[::-1] if l.strip() and l[0] != "#"), "")


def loose(d):
    """Bodies (sets of parts) that hang on nothing and are in no contact. The floor holds every node, so it does not count."""
    n = len(d.X); I, J = [], []; link = lambda a, b: (I.append(np.asarray(a).ravel()), J.append(np.asarray(b).ravel())); C = [(c, p) for c, p in ((d.t10, d.t10_part), (d.t4, d.t4_part), (d.sh4, d.sh4_part)) if len(c)]
    for c, _ in C: link(np.repeat(c[:, :1], c.shape[1], 1), c)
    for r in d.rbe2 + d.rbody: g = d.grnod[r.gr]; link(np.full(len(g), r.master), g)
    for r in d.rbe3:
        for s in r.sets: g = d.grnod[s.gr]; link(np.full(len(g), r.ref), g)
    for s in d.springs: link(s.n[0], s.n[1])
    part = lambda ps: np.concatenate([np.unique(c[np.isin(p, list(ps))]) for c, p in C])
    for q in d.type2: g = np.r_[d.grnod[q.gr], part(d.surf[q.surf].parts)]; link(np.full(len(g), g[0]), g)
    I, J = np.concatenate(I).astype(int), np.concatenate(J).astype(int); lab = connected_components(coo_matrix((np.ones(len(I)), (I, J)), (n, n)), False)[1]
    hit = np.zeros(n, bool)
    for q in d.type24: hit[part({*d.surf[q.surf1].parts, *d.surf[q.surf2].parts})] = True
    good = np.unique(lab[hit]); out = {}
    for c, p in C:
        for l in np.setdiff1d(np.unique(lab[c[:, 0]]), good): out.setdefault(int(l), set()).update(np.unique(p[lab[c[:, 0]] == l]).tolist())
    return list(out.values())


def strips(d):
    """Thin shells that share nodes with thicker ones, in contacts that let them stand off by the thick one: (contact, part, stand-off, own half thickness)"""
    half = np.zeros(len(d.X)); own = {}; out = []; P = {int(p): np.unique(d.sh4[d.sh4_part == p]) for p in np.unique(d.sh4_part)}
    for p, n in P.items(): own[p] = .5 * d.props[d.parts[p].prop].thick; half[n] = np.maximum(half[n], own[p])
    thin = {p: half[n].max() for p, n in P.items() if half[n].max() > own[p] + .05}
    for q in d.type24:
        for p in {*d.surf[q.surf1].parts, *d.surf[q.surf2].parts} & thin.keys():
            g = min(thin[p], max(q.gapmax_s or np.inf, q.gapmax_m or np.inf))
            if g > max(own[p], .02): out.append((q.id, p, g, own[p]))
    return out


def check(path, wait=1.0):
    """-> [(word, text)], word 'STOP', 'LOOK' or 'ok'; the deck, or None if it can't be read"""
    L = []; stop, look, ok = (lambda t, w=w: L.append((w, t)) for w in ("STOP", "LOOK", "ok")); eng = path.replace("_0000.rad", "_0001.rad")
    if not os.path.exists(path): stop("there is no such file"); return L, None
    if "_0000.rad" not in os.path.basename(path): stop("the name must end with _0000.rad"); return L, None
    if not os.path.exists(eng): stop(f"no engine deck {os.path.basename(eng)} beside it")
    F = [f for f in (path, eng) if os.path.exists(f)]; look_at = lambda: [(os.path.getsize(f), os.path.getmtime(f)) for f in F]; a = look_at()
    if any(abs(time.time() - t) < STILL for _, t in a):
        time.sleep(wait)
        if look_at() != a: stop("the file is being written right now"); return L, None
    for f in F:
        if last_card(f) != "/END": stop(f"{os.path.basename(f)} does not end with /END: half written, or cut off ('{last_card(f)[:40]}')")
    if L and L[-1][1].startswith(os.path.basename(path)): return L, None
    try: d = deckmod.read(path)
    except Exception as e: stop(f"can't be read: {type(e).__name__}: {e}"); return L, None
    root = re.sub(r"_0000\.rad(\.gz)?$", "", os.path.basename(path)); r = d.run
    if d.title != root: look(f"/BEGIN says '{d.title}', the file is called '{root}'. OpenCourant names its results after /BEGIN")
    if r.root and r.root != d.title: stop(f"/RUN/{r.root} in the engine deck, but /BEGIN says '{d.title}'")
    if os.path.exists(eng) and not r.tend: stop("no end time (/RUN) in the engine deck")
    if d.fails and not r.dtdel: look("material that breaks, but no /DT/BRICK/DEL in the engine deck: a crushed element can slow the run down or end it")
    if not d.rwall: stop("no floor (/RWALL)")
    if not d.inivel: look("nothing moves at the start (/INIVEL)")
    for i, p, g, o in strips(d): stop(f"contact {i} ({next(q.title for q in d.type24 if q.id == i)}): part {p} is {2 * o:g} mm thin but stands off by {g:g} mm, because it shares nodes with a thicker shell. Set Gap_max_s and Gap_max_m on this contact, below the smallest real gap")
    for b in loose(d): stop(f"nothing holds part {', '.join(map(str, sorted(b)))} and no contact has it: it would fall through everything")
    screws = [s for s in d.springs if "lid screw" in d.parts[s.prop].title.lower() + d.props[d.parts[s.prop].prop].title.lower()]
    if screws and not any(q.fct1 for s in screws for q in d.props[d.parts[s.prop].prop].dof): look(f"{len(screws)} lid screws without preload that can't slip; screws.py changes that")
    if report.seal_of(d) is None: look(f"no seal line: {getattr(d, 'no_seal', 'not found')}. The lid's opening is then judged along the whole rim")
    else: ok("seal line found")
    ok(f"{len(d.X)} nodes, {len(d.t10) + len(d.t4)} solids, {len(d.sh4)} shells, {len(d.type24)} contacts, {(r.tend or 0) * 1e3:g} ms")
    return L, d


if __name__ == "__main__":
    bad = 0
    for f in sys.argv[1:] or sys.exit(__doc__):
        L = check(f)[0]; bad |= any(w == "STOP" for w, _ in L); print(f + "\n" + "\n".join(f"  {w:4s} {t}" for w, t in L))
    sys.exit(bad)
