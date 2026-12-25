"""Speed test of our own drop solver's core on a real GPU.  python gpu_bench.py [cuda:0|cpu] [scale]
Same size as the flat-pack model: 1.12 M ten-node tets, 1.6-1.9 M nodes, ~400 k surface nodes in contact search.
Warm-up and compile are excluded. Everything is timed with wp.synchronize(). Needs: warp-lang numpy scipy."""
import sys, time, json, numpy as np, warp as wp
wp.config.quiet = True
from wfem import Solver, to_t10, reorder
from bench import box
import contact as ct
dev = sys.argv[1] if len(sys.argv) > 1 else "cuda:0"; q = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
R = {"warp": wp.__version__, "device": str(wp.get_device(dev).name)}
def say(k, d): R[k] = d; print(k, json.dumps(d), flush=True); json.dump(R, open("gpu_bench_results.json", "w"), indent=1)
m = dict(E=1700., nu=.4, rho=1.01e-9, A=6., B=30., n=.5)   # low yield on purpose, so the plastic branch is timed too
def v0of(X): v = np.zeros_like(X); v[:,2] = 60e3*np.sin(X[:,0]/6)*np.cos(X[:,1]/7); v[:,0] = 20e3*np.sin(X[:,2]/3); return v
def clock(f): wp.synchronize(); t = time.perf_counter(); f(); wp.synchronize(); return time.perf_counter()-t

# 1. does the GPU give the CPU's answer? (small plate, yielding, 2,000 steps)
X, c = reorder(*to_t10(*box(14, 14, 4, .8))); ref = None
for d, real in (("cpu", wp.float64), (dev, wp.float64), (dev, wp.float32)):
    s = Solver(X, c, [m], real=real, v0=v0of(X)/1.2, cure=0, device=d, dt=2e-8); s.advance(2000)
    u = s.u.numpy().astype(float); ref = u if ref is None else ref
    say(f"same_answer_{d}_{real.__name__}", dict(rel_diff=float(np.abs(u-ref).max()/np.abs(ref).max()), umax_mm=float(np.abs(ref).max()), yielded_pct=float(100*(s.st.numpy()[:,6] > 0).mean())))

# 2. element + time step cost at our size
n = max(4, int(152*q**.5)); X, c = reorder(*to_t10(*box(n, n, 8, .8))); rng = np.random.default_rng(3)
for name, real, cc, N in (("f32", wp.float32, c, 3000), ("f32_elements_shuffled", wp.float32, c[rng.permutation(len(c))], 1500), ("f64", wp.float64, c, 600)):
    if dev == "cpu": N = 6
    s = Solver(X, cc, [m], real=real, v0=v0of(X)/1.2, cure=0, device=dev, dt=2e-8); s.advance(20)
    ts = [clock(lambda: s.advance(N//3))/(N//3) for _ in range(3)]
    say(f"tet10_{name}", dict(elements=len(c), nodes=len(X), ms_per_step=[round(t*1e3, 3) for t in ts], M_elem_per_s=round(len(c)/min(ts)/1e6, 1),
        min_per_25000_steps=round(np.median(ts)*25000/60, 2), finite=bool(np.isfinite(s.u.numpy()).all()), yielded_pct=float(100*(s.st.numpy()[:,6] > 0).mean())))
    del s

# 3. contact cost: two plates, half of all surface nodes touching, double precision forces, friction
n = max(8, int(316*q**.5)); PA = dict(E=1700., nu=.4, rho=1.01e-9)
a = ct.box(n, n, 3, (n*.5, n*.5, 1.5), (0, 0, 0)); b = ct.box(n, n, 3, (n*.5, n*.5, 1.5), (.21, .13, 1.5005))
for fx in (False, True):
    M = ct.Model([dict(X=a[0], T=a[1], v=(0,0,0), **PA), dict(X=b[0], T=b[1], v=(0,0,-4430), **PA)], mu=.3, dt=5e-8, fixed=fx, margin=.12, device=dev)
    for i in range(12): M.step(vmax=4430.)
    act = int((M.fn.numpy() != 0).any(1).sum())
    k = 3 if dev == "cpu" else 200
    # changed 2026-12-25: the card idles at 210 MHz during the CPU set-up, so warm it up first, then alternate the three timings and take medians
    w0 = time.perf_counter()
    while dev != "cpu" and time.perf_counter()-w0 < 2: M.forces(contact=True); wp.synchronize()
    fs = (M.search, lambda: M.forces(contact=False), lambda: M.forces(contact=True))
    rr = np.array([[clock(lambda: [f() for _ in range(k)])/k for f in fs] for _ in range(3 if dev == "cpu" else 7)]); ts, tf, tc = np.median(rr, 0)
    say("contact_rounds_"+("fixed" if fx else "float"), dict(columns="search, forces without contact, forces with contact (ms)", ms=(rr*1e3).round(3).tolist()))
    say("contact_"+("fixed_order_free" if fx else "float"), dict(surface_nodes=M.ns, faces=len(M.S), touching=act, lost_candidates=int(M.over.numpy()[0]), search_ms=round(ts*1e3, 3),
        contact_force_ms=round((tc-tf)*1e3, 3), per_step_ms_search_every_20=round((tc-tf+ts/20)*1e3, 3)))
if dev != "cpu":
    say("gpu_memory", dict(free_gb=round(wp.get_device(dev).free_memory/2**30, 1), total_gb=round(wp.get_device(dev).total_memory/2**30, 1)))
print("DONE")
