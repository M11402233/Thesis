import sys, os, numpy as np, collections
sys.path.insert(0, os.getcwd())
import e39_L2 as L
L.winit(sys.argv[1])
G = L._G; P, M = G["P"], G["M"]
ds = P._W["ds"]; seed = "4208"; sd = ds.get(seed, None); D = sd.clean.D; t0 = sd.t0
for name, spec in L.SCEN:
    if name not in ("clean", "step_x0.6", "drift_1pct"): continue
    cells = sd.cells_all if spec else [None]
    st = collections.Counter(); dz = collections.defaultdict(list)
    for cell in cells:
        cm = {} if spec is None else {cell: L.mult_fn(spec, t0)}
        _, drop = M.xa_flags(seed, cm)
        for k in range(t0, len(D["si"])):
            si = D["si"][k]
            for c, uu in si.items():
                u = {x: v * (cm[c](k) if c in cm else 1.0) for x, v in uu.items() if v is not None}
                if not u: continue
                dr = drop.get((k, c), set()) & set(u)
                tag = "atk" if c == cell else "oth"
                st[tag + "_rec"] += len(u); st[tag + "_drop"] += len(dr)
                if dr:
                    m0 = np.mean(list(u.values())); m1 = np.mean([v for x, v in u.items() if x not in dr]) if len(dr) < len(u) else np.nan
                    dz[tag].append(m1 / m0 - 1)
                    st[tag + "_drop_above_mean"] += sum(u[x] > m0 for x in dr)
    print(name, dict(st))
    for t, v in dz.items():
        v = np.array(v); v = v[~np.isnan(v)]
        print(f"  {t}: windows with drops {len(v)}, mean rel change of cell mean after drop {v.mean():+.3f}, median {np.median(v):+.3f}")
