"""Flat pack (four cells in a row, P0 board over the middle two, 2026-12-22) in the pack3d thermal model.
Same board, losses, policy and material data as run_cmp.py board 'fix'; only the cells, holders, cup and gel change.
python flat3d.py <variant,..> <kind,..>   variants: today, flat_air, flat_mid, flat_back, flat_both, flat_both_al
kinds: std (h 10 W/m2K, 25 C), bag (h 4), chg (one 100 W charger, h 10)  -> results/fp/<variant>_<kind>.npz"""
import os, sys, time, json
import numpy as np
from scipy.spatial import ConvexHull
from matplotlib.path import Path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *['..']*4, 'hardware', 'Production', 'groundup', 'compare', 'thermal'))
import run_cmp as RC
P, S, N, C = RC.P, RC.S, RC.N, RC.C
HERE = os.path.dirname(os.path.abspath(__file__))
PITCH, CX = float(os.environ.get('FP_PITCH','22.35')), P.PR + 0.6                      # board 0.6 mm closer to the cells than today
YC = [-1.5*PITCH, -0.5*PITCH, 0.5*PITCH, 1.5*PITCH]
RCAV, XF, YB, WALL, BUMP = 11.425, 30.6, 22.3, 1.7, 2.0
Z = dict(slab_b=-3.3, cup0=-0.3, floor=1.5, pad1=5.0, top0=79.0, top1=80.6, slab_t=86.6)
GEL = dict(mid=False, back=False, al=0.0)
def hull_pts(off):
    a = np.linspace(0, 2*np.pi, 181); p = [np.c_[CX + (RCAV+off)*np.cos(a), y + (RCAV+off)*np.sin(a)] for y in YC]
    r = 2.5
    p += [np.c_[XF - r + (r+off)*np.cos(a), s*(YB - r) + (r+off)*np.sin(a)] for s in (-1, 1)]
    p = np.vstack(p); return p[ConvexHull(p).vertices]
_mask = {}
def prof(X, Y, off):
    k = (off, X.size, Y.size)
    if k not in _mask:
        xx, yy = np.meshgrid(X.ravel(), Y.ravel(), indexing='ij')
        _mask[k] = Path(hull_pts(off)).contains_points(np.c_[xx.ravel(), yy.ravel()]).reshape(xx.shape)[:, :, None]
    return _mask[k]
P.K_ISO[17] = 200.0; P.RHOC[17] = 2.43e6
KMID = {}      # insulating strip between neighbouring cans: gel there gets the strip's share of the heat path (from the gap profile over the 8 mm wide gel line)
def materials(X, Y, Zz):
    Z_ = Zz; shp = np.broadcast_shapes(X.shape, Y.shape, Z_.shape)
    m = np.full(shp, P.OUT, np.uint8); ci = np.full(shp, -1, np.int8)
    def put(mask, v): m[np.broadcast_to(mask, shp)] = v
    p32, p12, p0 = prof(X, Y, WALL+BUMP), prof(X, Y, WALL), prof(X, Y, 0.0)
    put(p32 & (((Z_ >= Z['slab_b']) & (Z_ < Z['cup0'])) | ((Z_ >= Z['top1']) & (Z_ <= Z['slab_t']))), P.LAT)
    put((Z_ >= Z['top1']) & (X >= P.WELL[0]) & (X <= P.WELL[1]) & (np.abs(Y) <= P.WELL[2]), P.OUT)
    put(p32 & ~p12 & (((Z_ >= Z['cup0']) & (Z_ < Z['cup0']+7)) | ((Z_ >= Z['top1']-7) & (Z_ < Z['top1']))), P.TPU)
    put(p12 & (Z_ >= Z['cup0']) & (Z_ < Z['top1']), P.PA12)
    cav = p0 & (Z_ >= Z['floor']) & (Z_ < Z['top0']); put(cav, P.AIR)
    put(cav & (Z_ < Z['pad1']) & (X < 20.0), P.LAT)
    r = [np.hypot(X - CX, Y - y) for y in YC]; rmin = np.minimum.reduce(r)
    belt = (np.abs(X - CX) <= P.R_CELL) & (np.abs(Y) <= YC[3]) | (rmin < P.R_CELL)            # hull of the four cans
    ends = ((Z_ >= P.Z_C0-1.2) & (Z_ < P.Z_C0)) | ((Z_ >= P.Z_C1) & (Z_ < P.Z_C1+1.2))
    put(cav & ends & belt & (rmin >= 7.6), P.PA12)                                             # holder plates
    put(cav & belt & (((Z_ >= P.Z_C0) & (Z_ < P.Z_C0+7)) | ((Z_ >= P.Z_C1-7) & (Z_ < P.Z_C1))), P.PA12)   # skirts in the valleys
    for y in (-PITCH, PITCH):                                                                  # cup ribs beside the board
        put(cav & (np.abs(Y - y - np.sign(y)*0.75) <= 0.9) & (X >= 18.0) & (Z_ < 78.0), P.PA12)
        put(cav & (np.abs(Y - y) <= 2.5) & (X >= 18.0) & (X < 21.0) & (Z_ < 78.0) & (rmin >= P.R_CELL+0.4), P.PA12)
    rail = (X >= CX+10) & (X < P.BOARD_X[0]) & (np.abs(Y) >= P.RAIL_Y[0]) & (np.abs(Y) <= P.RAIL_Y[1])
    put(rail & (((Z_ >= 7.6) & (Z_ < 24.0)) | ((Z_ >= 57.0) & (Z_ < 78.5))), P.PA12)
    for x0, x1, y0, y1, z0, z1 in P.FILL_ZONES:
        put((X >= x0) & (X < x1) & (np.abs(Y) >= y0) & (np.abs(Y) <= y1) & (Z_ >= z0) & (Z_ <= z1) & (m == P.AIR), P.FILL)
    if GEL['al']:
        put(cav & (X < CX - RCAV + 0.45) & (np.abs(Y) <= YC[3]) & (Z_ >= 9) & (Z_ <= 74.5), 17)
    if GEL['back']:
        for y in YC: put((np.abs(Y - y) <= 5.0) & (X < CX) & (Z_ >= 12) & (Z_ <= 71.5) & (m == P.AIR), P.FILL)
    if GEL['mid']:
        if GEL.get('wall'):      # printed walls between the cells near both ends, gel only in the 22 mm between them
            for y in (-PITCH, 0.0, PITCH): put((np.abs(Y - y) <= 2.0) & (np.abs(X - CX) <= 3.0) & (Z_ >= 6.6) & (Z_ <= 77.1) & (m == P.AIR) & ~((Z_ >= 31.) & (Z_ <= 53.)), 17)
        z_ = (31., 53.) if GEL.get('wall') else (13.4, 70.3)
        for y in (-PITCH, 0.0, PITCH): put((np.abs(Y - y) <= 2.0) & (np.abs(X - CX) <= 4.0) & (Z_ >= z_[0]) & (Z_ <= z_[1]) & (m == P.AIR), 18 if KMID.get('s') else P.FILL)
    zone = (np.abs(Y) >= P.FILL_Y[0]) & (np.abs(Y) <= P.FILL_Y[1]) & (Z_ >= P.FILL_Z[0]) & (Z_ <= P.FILL_Z[1])
    brd = (X >= P.BOARD_X[0]) & (X < P.BOARD_X[1]) & (np.abs(Y) <= P.BOARD_HW) & (Z_ >= P.BOARD_Z[0]) & (Z_ < P.BOARD_Z[1])
    brd &= ~((np.abs(Y) > 16.6) & (Z_ < 9.1))
    for py in P.PORT_Y.values(): brd &= ~((np.abs(Y - py) <= 5.1) & (Z_ > 73.15))
    put(brd, P.BOARD); put(brd & zone, P.VIAS)
    for name, boxes in P.src_boxes().items():
        mat = P.IND if name.startswith('ind') else P.USBC if name.startswith('conn') else P.PART if name.startswith(P.PART_BOXES) else None
        if mat is None: continue
        for b in boxes:
            x0, x1, y0, y1, z0, z1 = b[:6]
            if mat == P.USBC: z0, z1 = P.USB_Z
            put((X >= x0) & (X < x1) & (Y >= y0) & (Y < y1) & (Z_ >= z0) & (Z_ < z1), mat)
    for k, (_, cx, cy, pend) in enumerate(P.CELLS):
        rr = r[k]; inc = (rr < P.R_CELL) & (Z_ >= P.Z_C0) & (Z_ < P.Z_C1)
        hz0, hz1 = (P.Z_C1-P.END_STEEL-P.HEADER, P.Z_C1-P.END_STEEL) if pend == 'top' else (P.Z_C0+P.END_STEEL, P.Z_C0+P.END_STEEL+P.HEADER)
        mat = np.where(rr >= P.R_WRAP_IN, P.WRAP, np.where((rr >= P.R_CAN_IN) | (Z_ < P.Z_C0+P.END_STEEL) | (Z_ >= P.Z_C1-P.END_STEEL), P.CAN,
              np.where((Z_ >= hz0) & (Z_ < hz1), P.HEAD, np.where(rr < P.R_CORE, P.CORE, P.JELLY))))
        mask = np.broadcast_to(inc, shp); m[mask] = np.broadcast_to(mat, shp)[mask]; ci[mask] = k
    top, bot = (Z_ >= P.Z_C1) & (Z_ < P.Z_C1+0.4), (Z_ >= P.Z_C0-0.4) & (Z_ < P.Z_C0)
    sx = np.abs(X - CX) <= 5
    for a, b, zm in ((0, 1, top), (2, 3, top), (1, 2, bot)): put(zm & sx & (Y >= YC[a]-4) & (Y <= YC[b]+4), P.NI)
    for a in (0, 3): put(bot & (np.abs(X - CX) <= 3.5) & (np.abs(Y - YC[a]) <= 5), P.NI)
    return m, ci
_orig = dict(materials=P.materials, CELLS=P.CELLS, FRONT=P.FRONT, BOX=P.BOX, defaults=P.Grid.__init__.__defaults__, ntc=P.ntc_points)
VAR = {'flat_wall': dict(mid=1, wall=1, share=.65), 'flat_paper': dict(mid=1, share=.19), 'flat_paper4': dict(mid=1, share=.42), 'flat_pad': dict(mid=1, share=.74), 'flat_air': {}, 'flat_mid': dict(mid=1), 'flat_back': dict(back=1), 'flat_both': dict(mid=1, back=1), 'flat_both_al': dict(mid=1, back=1, al=1)}
def setup(v):
    RC.setup('fix'); P.OUT_DIR = os.path.join(HERE, 'results', 'fp'); P.GRID_TAG = '_' + v; C.ON[0] = True
    if v == 'today': return
    GEL.update(mid=False, back=False, al=0, wall=0); GEL.update(VAR[v]); KMID['s'] = VAR[v].get('share')
    if KMID['s']: P.K_ISO[18] = P.K_ISO[P.FILL]*KMID['s']; P.RHOC[18] = P.RHOC[P.FILL]
    if GEL.get('wall'): P.K_ISO[17] = P.K_ISO[P.FILL]*.05; P.RHOC[17] = P.RHOC[P.FILL]
    P.materials = materials
    P.CELLS = [(n, CX, y, e) for n, y, e in zip(('C1', 'C2', 'C3', 'C4'), YC, ('top', 'bottom', 'top', 'bottom'))]
    # same voxel size AND same grid lines as today's box, so the board and its loss boxes are cut identically in both
    (x0, x1), (y0, y1), (z0, z1) = _orig['BOX']; nx, ny, nz = _orig['defaults'][0]; hx, hy, hz = (x1-x0)/nx, (y1-y0)/ny, (z1-z0)/nz
    P.FRONT = (1, 2); P.BOX = ((x0+38*hx, x0+101*hx), (y0-39*hy, y1+39*hy), (z0+3*hz, z0+63*hz))
    P.Grid.__init__.__defaults__ = ((63, 165, 60),)
def points(g, ntc_front=None):
    pts = [None]*4
    for k in (1, 2): x, y, z = S.SPOTS['out29']; pts[k] = P.vox(g, (x, np.sign(P.CELLS[k][2])*y, z))      # TH101 / TH104 on the board
    for k in (0, 3): pts[k] = P.vox(g, (CX + 9.95*np.cos(np.radians(52)), YC[k] - np.sign(YC[k])*9.95*np.sin(np.radians(52)), 41.5))                                         # beads on the outer cells
    alt = [P.vox(g, (cx + P.R_CELL - 0.3, cy, 56.5)) for _, cx, cy, _ in P.CELLS]
    return pts, alt
def grid_job(v):
    setup(v); g = P.get_grid(); return v, round(g.fill_cc*3.1, 2), int(g.dom.sum())
def job(spec):
    v, kind = spec; setup(v)
    P.DERATE, P.DERATE_HOT, P.CHG_HOT = S.POLICIES['d44']
    g = P.get_grid()
    if v == 'today': S.use_spot('out29')
    else: P.ntc_points = points
    P.run_case(g, 'chg1' if kind == 'chg' else 'dis100', h_ext=4.0 if kind == 'bag' else 10.0, verbose=False, tag=f'_{v}_{kind}', ntc_front=N.SPOT)
    return spec
def summary():
    import glob
    out = {}
    for v in ['today', *VAR]:
        for kind in ('std', 'bag', 'chg'):
            f = os.path.join(HERE, 'results', 'fp', f"{'chg1' if kind == 'chg' else 'dis100'}_{v}_{kind}.npz")
            if not os.path.exists(f): continue
            z = np.load(f); t = z['rec_t']; p = z['rec_p_out']; dt = t[1]-t[0]; k = t <= 40; r = dict(t_end=t[-1])
            if kind != 'chg':
                full = t[p >= 99]; r.update(burst=full.max()+dt, Wh40=np.trapezoid(p[k], t[k])/60, Wh=np.trapezoid(p, t)/60)
            i4 = np.searchsorted(t, 4.0)
            r.update(can_max=z['rec_cell_max'].max(), part_max=z['rec_part_max'].max(), skin_max=z['rec_skin_max'].max(), part4=z['rec_part_max'][i4], can4=z['rec_cell_max'][i4].max(),
                     spread=(z['rec_cell_mean'].max(1)-z['rec_cell_mean'].min(1)).max(), means_end=[round(float(x), 1) for x in z['rec_cell_mean'][min(len(t)-1, np.searchsorted(t, 40))]])
            gf = os.path.join(HERE, 'results', 'fp', f'grid_{v}.npz')
            if os.path.exists(gf): r['gel_g'] = float(np.load(gf, allow_pickle=True)['fill_cc'])*3.1
            out[f'{v}/{kind}'] = {a: (round(float(b), 2) if not isinstance(b, list) else b) for a, b in r.items()}
            print('RESULT', f'{v}/{kind}', json.dumps(out[f'{v}/{kind}']), flush=True)
    json.dump(out, open(os.path.join(HERE, 'results', 'fp', 'summary.json'), 'w'), indent=1)
if __name__ == '__main__':
    if sys.argv[1] == 'summary': summary(); sys.exit()
    vs, kinds = sys.argv[1].split(','), sys.argv[2].split(',')
    import multiprocessing as mp
    ctx = mp.get_context('spawn'); n = int(os.environ.get('NPROC', '4'))
    with ctx.Pool(min(n, 6), maxtasksperchild=1) as pl:
        for r in pl.imap_unordered(grid_job, vs): print('grid', r, time.strftime('%H:%M:%S'), flush=True)
    with ctx.Pool(n, maxtasksperchild=1) as pl:
        for r in pl.imap_unordered(job, [(v, k) for v in vs for k in kinds]): print(r, 'done', time.strftime('%H:%M:%S'), flush=True)
    summary()
