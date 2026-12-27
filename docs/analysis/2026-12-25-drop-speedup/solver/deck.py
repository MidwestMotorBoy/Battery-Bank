"""Reads an OpenCourant (Radioss) starter deck, *_0000.rad or .rad.gz, plus its engine file *_0001.rad.

Only the blocks the drop models use are understood; an unknown block raises, so nothing is dropped silently.
Everything that names a node is returned as a 0-based index into X, not as the deck's node id.
Units are the deck's: t, mm, s (so N, MPa, N mm).
"""
import gzip, os, re
from types import SimpleNamespace as NS
import numpy as np

SKIP = {"BEGIN", "END", "TITLE", "TH", "ANALY", "DEF_SOLID"}


def _f(s):
    s = s.strip()
    return float(s) if s else 0.0


def _i(s):
    s = s.strip()
    return int(float(s)) if s else 0


def cut(line, *w):
    """Fixed-width fields. A positive width is a real, a negative one an integer, a string 'n' skips n columns."""
    out, p = [], 0
    for k in w:
        if isinstance(k, str):
            p += int(k); continue
        s = line[p:p + abs(k)]; p += abs(k)
        out.append(_f(s) if k > 0 else _i(s))
    return out


def blocks(path):
    op = gzip.open if str(path).endswith(".gz") else open
    with op(path, "rt", errors="replace") as fh:
        key, body = None, []
        for ln in fh:
            if ln[0] == "#":
                continue
            if ln[0] == "/":
                if key is not None:
                    yield key, body
                key, body = ln.strip().split("/")[1:], []
            else:
                body.append(ln)
        if key is not None:
            yield key, body


def _ints(body):
    return np.array("".join(re.sub(r"(.{10})", r"\1 ", b.rstrip("\n")) + " " for b in body).split(), dtype=np.int64)


def _table(body, ncol):
    """Integer table with 10-character columns."""
    a = np.array("".join(body).split(), dtype=np.int64)
    if a.size % ncol:
        raise ValueError("ragged table")
    return a.reshape(-1, ncol)


def read(path, engine=None):
    d = NS(title="", X=None, nid=None, mats={}, fails={}, props={}, parts={}, funcs={}, sensors={}, grnod={}, grpart={},
           surf={}, admas=[], rbe2=[], rbody=[], rbe3=[], type2=[], type24=[], springs=[], bcs=[], cload=[], inivel=[],
           rwall=[], damp=[], th=[], run=NS(tend=None, dtscale=0.9, dtmin=0.0, dtdel=0.0, dtdelscale=0.9, tfile=None, root=None, animdt=None, anim=[]))
    nid, X, t10, t4, sh4 = [], [], [], [], []
    raw_gr, raw_surf, raw_grpart_nodes = {}, {}, {}
    for key, b in blocks(path):
        k = key[0]; k2 = key[1] if len(key) > 1 else ""; id_ = int(key[-1]) if key[-1].isdigit() else 0
        if k in SKIP:
            if k == "BEGIN": d.title = b[0].strip()
            elif k == "TH": d.th.append(NS(kind=k2, id=id_, title=b[0].strip(), rows=b[1:]))       # what the time history file holds, for frames.py
        elif k == "NODE":
            a = np.array("".join(b).split(), dtype=object).reshape(-1, 4)
            nid.append(a[:, 0].astype(np.int64)); X.append(a[:, 1:].astype(float))
        elif k == "MAT":
            m = NS(id=id_, title=b[0].strip(), law=k2, rho=_f(b[1][:20]))
            if k2 in ("PLAS_JOHNS", "LAW2"):
                m.law = "LAW2"; m.E, m.nu, m.iflag, m.vp, m.pmin = cut(b[2], 20, 20, -10, -10, 20)
                m.A, m.B, m.n, m.epsmax, m.sigmax = cut(b[3], 20, 20, 20, 20, 20)
                m.C, m.eps0, m.icc = cut(b[4], 20, 20, -10)
                if m.iflag: raise ValueError("LAW2 Iflag 1 not read")
            elif k2 == "LAW70":
                m.E, m.nu, m.Emax, m.epsmax, m.itens = cut(b[2], 20, 20, 20, 20, -10)
                m.fcut, m.fsmooth, m.nload, m.nunload, m.iflag, m.shape, m.hys = cut(b[3], 20, -10, -10, -10, -10, 20, 20)
                rows = [[_i(x[:10]), _f(x[10:30]), _f(x[30:50])] for x in b[4:4 + m.nload + m.nunload]]
                m.load = rows[:m.nload]; m.unload = rows[m.nload:]          # [function id, strain rate, y scale]
            elif k2 in ("PLAS_BRIT", "LAW27"):
                m.law = "LAW27"; m.E, m.nu = cut(b[2], 20, 20); m.A, m.B, m.n, m.epsmax, m.sigmax = cut(b[3], 20, 20, 20, 20, 20)
                m.C, m.eps0, m.icc = cut(b[4], 20, 20, -10); m.tens = [cut(x, 20, 20, 20, 20) for x in b[5:7]]
            else:
                raise ValueError("material " + "/".join(key))
            d.mats[id_] = m
        elif k == "FAIL":
            if id_ in d.fails: raise ValueError(f"two /FAIL cards for material {id_}")
            d.fails[id_] = NS(law=k2, D=cut(b[0], 20, 20, 20, 20, 20), rest=b[1:])
        elif k == "PROP":
            p = NS(id=id_, title=b[0].strip(), kind=k2)
            if k2 == "SOLID":
                p.itetra10 = _i(b[1][40:50]); p.itetra4 = _i(b[1][60:70]); p.qa, p.qb, p.h = cut(b[2], 20, 20, 20)
            elif k2 == "SH_SANDW":
                p.ishell, p.ismstr = cut(b[1], -10, -10); p.hm, p.hf, p.hr, p.dm, p.dn = cut(b[2], 20, 20, 20, 20, 20)
                n, p.istrain, p.thick, p.ashear, p.ithick, p.iplas = cut(b[3], -10, -10, 20, 20, "10", -10, -10)
                rows = [cut(x, 20, 20, 20, -10, "10", 20) for x in b[5:5 + n]]
                p.layers = [NS(phi=r[0], t=r[1], z=r[2], mat=r[3]) for r in rows]
            elif k2 == "SHELL":
                p.ishell, p.ismstr = cut(b[1], -10, -10); p.hm, p.hf, p.hr, p.dm, p.dn = cut(b[2], 20, 20, 20, 20, 20)
                p.nip, p.istrain, p.thick, p.ashear = cut(b[3], -10, -10, 20, 20)
            elif k2 == "SPR_GENE":
                p.mass, p.inertia, p.skew, p.sensor, p.isflag, p.ifail, p.ifail2, p.iequil = cut(b[1], 20, 20, -10, -10, -10, -10, -10, -10)
                p.dof = []                                                  # x (axis), y, z, rx, ry, rz
                for j in range(6):
                    r = b[2 + 3 * j:5 + 3 * j]
                    s = NS(); s.K, s.C, s.A, s.B, s.D = cut(r[0], 20, 20, 20, 20, 20)
                    s.fct1, s.H, s.fct2, s.fct3, s.fct4 = cut(r[1], -10, -10, -10, -10, -10); s.dmin, s.dmax = cut(r[1][60:], 20, 20)
                    s.F, s.E, s.ascale, s.hscale = cut(r[2], 20, 20, 20, 20); p.dof.append(s)
                p.tail = b[20:]
            else:
                raise ValueError("property " + "/".join(key))
            d.props[id_] = p
        elif k == "PART":
            pr, mt = cut(b[1], -10, -10); d.parts[id_] = NS(id=id_, title=b[0].strip(), prop=pr, mat=mt)
        elif k == "FUNCT":
            d.funcs[id_] = np.array("".join(b[1:]).split(), float).reshape(-1, 2)
        elif k == "SENSOR":
            if k2 != "TIME": raise ValueError("sensor " + k2)
            d.sensors[id_] = NS(tdelay=_f(b[1][:20]), tstop=_f(b[2][:20]) if len(b) > 2 else 1e30)
        elif k == "TETRA10": t10.append((id_, _table(b, 11)))
        elif k == "TETRA4": t4.append((id_, _table(b, 5)))
        elif k == "SHELL": sh4.append((id_, _table(b, 5)))
        elif k == "GRNOD": raw_gr[id_] = (k2, _ints(b[1:]))
        elif k == "GRPART": d.grpart[id_] = _ints(b[1:])
        elif k == "SURF": raw_surf[id_] = (k2, "EXT" in key, _ints(b[1:]), b[0].strip())
        elif k == "ADMAS":
            m, g = cut(b[1], 20, -10); d.admas.append(NS(type=int(k2), mass=m, gr=g))
        elif k == "RBE2":
            r = b[1]; d.rbe2.append(NS(id=id_, master=_i(r[:10]), tr=r[13:16].strip().zfill(3), rot=r[17:20].strip().zfill(3), skew=_i(r[20:30]), gr=_i(r[30:40])))
        elif k == "RBODY":
            r = b[1]; mst, sens, skew, isph, mass, gr, ikrem, icog = cut(r, -10, -10, -10, -10, 20, -10, -10, -10)
            d.rbody.append(NS(id=id_, master=mst, sensor=sens, ispher=isph, mass=mass, gr=gr, icog=icog, J=cut(b[2], 20, 20, 20), Jx=cut(b[3], 20, 20, 20)))
        elif k == "RBE3":
            r = b[1]; n = _i(r[20:30]); q = NS(id=id_, ref=_i(r[:10]), ref_tr=r[13:16].strip(), ref_rot=r[17:20].strip(), imod=_i(r[30:40]), sets=[])
            for x in b[2:2 + n]:
                q.sets.append(NS(w=_f(x[:20]), tr=x[23:26].strip(), rot=x[27:30].strip(), skew=_i(x[30:40]), gr=_i(x[40:50])))
            d.rbe3.append(q)
        elif k == "INTER" and k2 == "TYPE2":
            g, s, ign, spot, lev, isr, idel, sid, ds = cut(b[1], -10, -10, -10, -10, -10, -10, -10, -10, 20)
            sf, visc, istf = cut(b[2], 20, 20, "20", -10) if len(b) > 2 else (0., 0., 0)
            d.type2.append(NS(id=id_, title=b[0].strip(), gr=g, surf=s, ignore=ign, spotflag=spot, dsearch=ds, stfac=sf, visc=visc, istf=istf, idel=idel))
        elif k == "INTER" and k2 == "TYPE24":
            q = NS(id=id_, title=b[0].strip()); q.surf1, q.surf2, q.istf = cut(b[1], -10, -10, -10); q.idel = _i(b[1][70:80])
            q.grnd, q.iedge = cut(b[2], -10, "20", -10); q.gapmax_s, q.gapmax_m = cut(b[2][60:], 20, 20)
            q.stmin, q.stmax, q.igap0, q.ipen0, q.ipenmax = cut(b[3], 20, 20, -10, -10, 20)
            q.stfac, q.fric = cut(b[4], 20, 20); q.inacti = _i(b[5][30:40]); q.viss = _f(b[5][40:60]); q.ifric, q.ifiltr = cut(b[6], -10, -10)
            d.type24.append(q)
        elif k == "SPRING": d.springs.append((id_, _table(b, 3)))
        elif k == "BCS":
            r = b[1]; d.bcs.append(NS(tr=r[3:6].strip().zfill(3), rot=r[7:10].strip().zfill(3), skew=_i(r[10:20]), gr=_i(r[20:30])))
        elif k == "CLOAD":
            r = b[1]; d.cload.append(NS(fct=_i(r[:10]), dir=r[10:20].strip(), skew=_i(r[20:30]), sensor=_i(r[30:40]), gr=_i(r[40:50]), ascale=_f(r[60:80]) or 1.0, fscale=_f(r[80:100]) or 1.0))
        elif k == "INIVEL":
            if k2 != "TRA": raise ValueError("INIVEL " + k2)
            v = cut(b[1], 20, 20, 20, -10, -10); d.inivel.append(NS(v=np.array(v[:3]), gr=v[3]))
        elif k == "RWALL":
            n, sl, g1, g2 = cut(b[1], -10, -10, -10, -10); ds, fr, dia = cut(b[2], 20, 20, 20)
            p, q = np.array(cut(b[3], 20, 20, 20)), np.array(cut(b[4], 20, 20, 20))
            d.rwall.append(NS(id=id_, title=b[0].strip(), node=n, slide=sl, gr1=g1, gr2=g2, dist=ds, fric=fr, ifq=_i(b[2][90:100]), p=p, n=(q - p) / np.linalg.norm(q - p)))
        elif k == "DAMP":
            if k2 != "FREQUENCY_RANGE": raise ValueError("DAMP " + k2)
            c, g, t0, t1 = cut(b[1], 20, -30, 30, 20); lo, hi = cut(b[2], 20, 20)
            d.damp.append(NS(id=id_, cdamp=c, grpart=g, tstart=t0, tstop=t1, flo=lo, fhi=hi))
        else:
            raise ValueError("block /" + "/".join(key) + " not read")

    d.nid = np.concatenate(nid); d.X = np.concatenate(X)
    mp = np.full(d.nid.max() + 1, -1, np.int64); mp[d.nid] = np.arange(len(d.nid))

    def ix(a):
        r = mp[a]
        if (np.asarray(r) < 0).any(): raise ValueError("a block names a node that is not in /NODE")
        return r

    def join(l, n):
        if not l: return np.zeros((0, n), np.int32), np.zeros(0, np.int32), np.zeros(0, np.int64)
        return (ix(np.concatenate([a[:, 1:] for _, a in l])).astype(np.int32), np.concatenate([np.full(len(a), p, np.int32) for p, a in l]),
                np.concatenate([a[:, 0] for _, a in l]))
    d.t10, d.t10_part, d.t10_id = join(t10, 10); d.t4, d.t4_part, d.t4_id = join(t4, 4); d.sh4, d.sh4_part, d.sh4_id = join(sh4, 4)
    for c in (d.t10, d.t4):
        if len(c):
            P = d.X[c[:, :4]]; neg = np.einsum("ij,ij->i", np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), P[:, 3] - P[:, 0]) < 0
            if neg.any():                                                   # swap corners 1 and 2, and the mid nodes with them
                o = [0, 2, 1, 3] if c.shape[1] == 4 else [0, 2, 1, 3, 6, 5, 4, 7, 9, 8]
                c[neg] = c[neg][:, o]
    d.springs = [NS(prop=p, id=int(r[0]), n=ix(r[1:]).astype(np.int32)) for p, a in d.springs for r in a]
    for r in d.rbe2: r.master = int(ix(r.master))
    for r in d.rbody: r.master = int(ix(r.master))
    for r in d.rbe3: r.ref = int(ix(r.ref))

    def part_nodes(ps):
        return np.unique(np.concatenate([c[np.isin(q, ps)].ravel() for c, q in ((d.t10, d.t10_part), (d.t4, d.t4_part), (d.sh4, d.sh4_part))]))
    d.part_nodes = part_nodes
    for g, (kind, a) in raw_gr.items():
        if kind == "NODE": d.grnod[g] = ix(a).astype(np.int32)
        elif kind == "PART": d.grnod[g] = part_nodes(a).astype(np.int32)
        else: raise ValueError("GRNOD " + kind)

    def expand(s, seen=()):
        kind, ext, a, title = raw_surf[s]
        if kind == "PART": return [int(p) for p in a]
        if kind == "SURF": return [p for q in a for p in expand(int(q))]
        raise ValueError("SURF " + kind)
    for s in raw_surf: d.surf[s] = NS(id=s, title=raw_surf[s][3], parts=expand(s))

    if engine is None:
        e = re.sub(r"_0000\.rad", "_0001.rad", str(path)); engine = e if os.path.exists(e) else None
    if engine:
        for key, b in blocks(engine):
            if key[0] == "RUN": d.run.tend, d.run.root = _f(b[0]), key[1]
            elif key[:2] == ["ANIM", "DT"]: d.run.animdt = _f(b[0][20:40])
            elif key[0] == "ANIM": d.run.anim.append("/".join(key[1:]))
            elif key[:3] == ["DT", "NODA", "CST"]: d.run.dtscale, d.run.dtmin = cut(b[0], 20, 20)
            elif key[:3] == ["DT", "BRICK", "DEL"]: d.run.dtdelscale, d.run.dtdel = cut(b[0], 20, 20)
            elif key[0] == "TFILE": d.run.tfile = _f(b[0])
    return d


FACES = ((0, 2, 1), (0, 1, 3), (1, 2, 3), (0, 3, 2))                          # outward corner triangles of a tet
MIDS = {(0, 1): 4, (1, 2): 5, (0, 2): 6, (0, 3): 7, (1, 3): 8, (2, 3): 9}     # mid node of each edge, same order as the deck


def outer_faces(d, parts):
    """Outside of a set of parts. Solids: corner triangles used once within the set, outward, with their mid nodes
    (-1 for TETRA4). Shells: their quads as given. Returns tri (n,3), mid (n,3) for edges 01 12 20, tpart, telem; quad (m,4), qpart, qelem.
    telem indexes d.t10, or len(d.t10) + index into d.t4; qelem indexes d.sh4. Each set of parts is worked out once per deck; the arrays are read-only."""
    memo = d.__dict__.setdefault("_faces", {}); name = tuple(sorted({int(p) for p in np.atleast_1d(parts)})); src = d.t10, d.t4, d.sh4
    if name in memo and all(a is b for a, b in zip(memo[name][0], src)): return NS(**vars(memo[name][1]))                     # a deck whose elements were replaced is worked out anew
    T, M, P, E = [], [], [], []
    for c, q, o in ((d.t10, d.t10_part, 0), (d.t4, d.t4_part, len(d.t10))):
        s = np.flatnonzero(np.isin(q, parts))
        for f in FACES:
            T.append(c[s][:, f]); P.append(q[s]); E.append(s + o)
            M.append(np.stack([c[s][:, MIDS[tuple(sorted((f[i], f[(i + 1) % 3])))]] for i in range(3)], 1) if c.shape[1] == 10 else np.full((len(s), 3), -1, np.int32))
    T, M, P, E = map(np.concatenate, (T, M, P, E))
    srt = np.sort(T, 1).astype(np.int64)
    if len(srt) and srt.max() >= 1 << 21: used = np.zeros(srt.max() + 1, bool); used[srt.ravel()] = True; srt = (np.cumsum(used) - 1)[srt]          # 21 bits a node: big decks count only the corner nodes of this set
    if len(srt) and srt.max() >= 1 << 21: raise ValueError(f"{srt.max() + 1} corner nodes in one surface, more than outer_faces can tell apart")
    key = (srt[:, 0] << 42) | (srt[:, 1] << 21) | srt[:, 2]
    _, first, cnt = np.unique(key, return_index=True, return_counts=True); k = np.sort(first[cnt == 1])
    s = np.flatnonzero(np.isin(d.sh4_part, parts))
    r = NS(tri=T[k], mid=M[k], tpart=P[k], telem=E[k], quad=d.sh4[s], qpart=d.sh4_part[s], qelem=s)
    for a in vars(r).values(): a.setflags(write=False)
    memo[name] = src, r; return NS(**vars(r))


if __name__ == "__main__":
    import sys, time
    t = time.time(); d = read(sys.argv[1])
    print(d.title, len(d.X), "nodes", len(d.t10), "TETRA10", len(d.t4), "TETRA4", len(d.sh4), "shells", len(d.springs), "springs", f"{time.time() - t:.1f} s")
    for n in "mats fails props parts funcs sensors grnod grpart surf admas rbe2 rbody rbe3 type2 type24 bcs cload inivel rwall damp".split():
        v = getattr(d, n)
        if len(v): print(f"  {n:8s} {len(v)}")
    print("  run", d.run)
