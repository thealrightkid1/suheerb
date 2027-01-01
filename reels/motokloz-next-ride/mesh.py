"""
The mesh world: everything drawn as glowing wire, the valley rippling into a lake while the car flies apart and becomes a jet ski.
  python mesh.py MODELDIR OUTDIR frame [frame ...]       MODELDIR holds car.npz and ski.npz from export.py
Writes frame.npz files: picture (linear light, before glow) and distance.
"""
import sys, os, math, time
import numpy as np, numba as nb
import motion as M
from motion import ss, W, H
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "motokloz-road"))
ORANGE, HOT, BLUE, ICE = (np.array(c, np.float32) for c in ((1, .36, .015), (1, .80, .46), (.045, .30, .62), (.50, .95, 1.25)))


@nb.njit(cache=True, fastmath=True)
def fill(P, tri, col, Z, C):
    """solid triangles: nearest distance and a dim colour"""
    for t in range(len(tri)):
        a, b, c = tri[t]; d0, d1, d2 = P[a, 2], P[b, 2], P[c, 2]
        if d0 < .25 or d1 < .25 or d2 < .25: continue
        x0, y0, x1, y1, x2, y2 = P[a, 0], P[a, 1], P[b, 0], P[b, 1], P[c, 0], P[c, 1]; lx, hx = max(0, int(min(x0, x1, x2))), min(Z.shape[1] - 1, int(max(x0, x1, x2)) + 1); ly, hy = max(0, int(min(y0, y1, y2))), min(Z.shape[0] - 1, int(max(y0, y1, y2)) + 1)
        if lx > hx or ly > hy: continue
        D = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(D) < 1e-9: continue
        for y in range(ly, hy + 1):
            for x in range(lx, hx + 1):
                u = ((x + .5 - x0) * (y2 - y0) - (x2 - x0) * (y + .5 - y0)) / D; v = ((x1 - x0) * (y + .5 - y0) - (x + .5 - x0) * (y1 - y0)) / D
                if u < 0 or v < 0 or u + v > 1: continue
                z = 1 / ((1 - u - v) / d0 + u / d1 + v / d2)
                if z < Z[y, x]: Z[y, x] = z; C[y, x, 0] = col[t, 0]; C[y, x, 1] = col[t, 1]; C[y, x, 2] = col[t, 2]


@nb.njit(cache=True, fastmath=True)
def wires(A, B, ca, wd, Z, C, bias, rel):
    """anti-aliased glowing lines, hidden behind nearer solids. A, B: pixel x, y, depth"""
    hh, ww = Z.shape
    for i in range(len(A)):
        x0, y0, d0, x1, y1, d1 = A[i, 0], A[i, 1], A[i, 2], B[i, 0], B[i, 1], B[i, 2]
        if d0 < .25 or d1 < .25: continue
        if max(x0, x1) < -2 or max(y0, y1) < -2 or min(x0, x1) > ww + 2 or min(y0, y1) > hh + 2: continue
        L = math.sqrt((x1 - x0) ** 2 + (y1 - y0) ** 2)
        if L > 6000: continue
        n = int(L) + 1; w = wd[i]; g = L / n; fine = min(1., max(L, .6) / 1.0); rr = int(w + 1.5)
        nx, ny = (-(y1 - y0) / L, (x1 - x0) / L) if L > 1e-6 else (0., 1.); steep = abs(y1 - y0) > abs(x1 - x0); m = max(abs(x1 - x0), abs(y1 - y0)); n = int(m) + 1
        for k in range(n + 1):
            f = (k + .5) / (n + 1); x, y = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f; z = 1 / ((1 - f) / d0 + f / d1)
            for o in range(-rr, rr + 1):
                px, py = (int(math.floor(x)) + o, int(math.floor(y))) if steep else (int(math.floor(x)), int(math.floor(y)) + o)
                if px < 0 or py < 0 or px >= ww or py >= hh: continue
                e = abs((px + .5 - x) * nx + (py + .5 - y) * ny); c = w * .5 + .5 - e
                if c <= 0: continue
                if c > 1: c = 1.
                if z > Z[py, px] * (1 + rel) + bias: continue
                c *= fine; C[py, px, 0] += ca[i, 0] * c; C[py, px, 1] += ca[i, 1] * c; C[py, px, 2] += ca[i, 2] * c


def proj(P, t): x, y, d = M.project(P, t); return np.stack([x, y, d], -1).astype(np.float32)
def light(tri3, lo, hi):
    n = np.cross(tri3[:, 1] - tri3[:, 0], tri3[:, 2] - tri3[:, 0]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9; l = np.abs(n @ np.array([-.70, .30, .65])); return (np.array(lo) + (np.array(hi) - np.array(lo)) * l[:, None] ** 1.5).astype(np.float32)


class Land:
    """one sheet of wire that is the valley, then the lake"""
    def __init__(s):
        r = np.random.default_rng(1); g = lambda a, b, c: np.arange(a, b, c, float); xs = np.r_[-g(0, 1500, 1)[:0], -(np.cumsum(np.r_[0, 1.3 * 1.035 ** np.arange(104)]))[:0:-1], np.cumsum(np.r_[0, 1.3 * 1.035 ** np.arange(104)])]; ys = np.r_[g(10, 150, 1.6), 150 + np.cumsum(1.6 * 1.022 ** np.arange(165))]
        X, Y = np.meshgrid(xs, ys, indexing="ij"); s.n = X.shape; j = ss(3, 60, np.abs(X)) * .30; X = X + j * np.gradient(xs)[:, None] * r.normal(0, .6, X.shape); Y = Y + j * np.gradient(ys)[None] * r.normal(0, .6, X.shape); s.X, s.Y = X.ravel(), Y.ravel(); s.a = M.land_a(s.X, s.Y); s.b = np.maximum(M.land_b(s.X, s.Y), M.LAKE); s.lake = s.b <= M.LAKE + .01; s.rn = r.random(len(s.X)); i = np.arange(X.size).reshape(s.n)
        a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel(); s.tri = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)]).astype(np.int32); s.ed = np.concatenate([np.stack([i[:-1].ravel(), i[1:].ravel()], 1), np.stack([i[:, :-1].ravel(), i[:, 1:].ravel()], 1), np.stack([a, c], 1)[r.random(len(a)) < .55]]).astype(np.int32); s.er = r.random(len(s.ed))
        import scene as RS; X, Y, Z = RS.mountains(); k = 5; X, Y, Z = X[::k, ::k], Y[::k, ::k], Z[::k, ::k]; s.mp = np.stack([X, Y, Z], -1).reshape(-1, 3); i = np.arange(X.size).reshape(X.shape); a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel(); s.mt = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)]).astype(np.int32); s.me = np.concatenate([np.stack([a, b], 1), np.stack([a, d], 1), np.stack([a, c], 1)]).astype(np.int32)
        # trees as little wire cones: valley ones fold away, shore ones stand up
        n = 15000; y = 60 + 1100 * r.random(n) ** .9; x = r.uniform(-1, 1, n) * (190 + .5 * y); za = M.land_a(x, y); gs = np.hypot(M.land_a(x + 2, y) - M.land_a(x - 2, y), M.land_a(x, y + 2) - M.land_a(x, y - 2)) / 4; q = (gs < .95) & (np.abs(x - M.river(y)) > 26); s.ta = np.column_stack([x, y, za])[q]; n = 15000; y = 1500 * r.random(n); x = r.uniform(-1, 1, n) * (380 + .6 * y); zb = M.land_b(x, y); q = zb > M.LAKE + .8; s.tb = np.column_stack([x, y, zb])[q]; s.ha, s.hb = r.uniform(11, 23, len(s.ta)), r.uniform(11, 23, len(s.tb))
    def wave(s, x, y, t):
        """0 = valley, 1 = lake; spreads out from under the vehicle"""
        c = M.centre(t); q = np.hypot(x - 0, y - 52.0); return (t - 2.50 - .155 * np.log1p(q / 14)) / .62
    def points(s, t):
        u = s.wave(s.X, s.Y, t) + .10 * (s.rn - .5); k = np.clip(u, 0, 1); e = k * k * k * (k * (6 * k - 15) + 10); over = np.exp(-np.maximum(u - .8, 0) * 3.0) * np.sin(np.maximum(u - .8, 0) * 9) * (u > .8); q = np.hypot(s.X, s.Y - 52); z = s.a + (s.b - s.a) * e + over * (2.2 + .020 * np.minimum(q, 500)) * s.lake; w = ss(.9, 1.6, u) * s.lake * ss(160, 60, np.abs(s.X)) * ss(260, 150, s.Y)
        if w.max() > 0: import spray as SP; z = z + w * SP.water(s.X, s.Y, t)[0] * 1.3
        hot = np.exp(-((u - .5) / .30) ** 2); return np.column_stack([s.X, s.Y, z]), hot.astype(np.float32), e
CONE = [(math.cos(a), math.sin(a), .10) for a in np.arange(5) * 2 * np.pi / 5] + [(0, 0, 1.)]


class Ride:
    """car and jet ski as loose strokes, paired so each stroke of one becomes a stroke of the other"""
    def __init__(s, d, n=78000):
        r = np.random.default_rng(2); s.T = {}; S = {}; s.cy = {}
        for k, c in (("car", M.CAR_C), ("ski", M.SKI_C)):
            T = np.load(f"{d}/{k}.npz")["tri"].astype(float) - c; A = .5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1); T = T[A > 1e-7]; A = A[A > 1e-7]; s.T[k] = T; p = A ** .8; i = r.choice(len(T), n, p=p / p.sum()); j = r.integers(0, 3, n); a, b = T[i, j], T[i, (j + 1) % 3]; l = np.linalg.norm(b - a, axis=1, keepdims=True); m = (a + b) / 2; u = r.dirichlet((1, 1, 1), n); m = np.where((l > .09) | (r.random((n, 1)) < .5), (T[i] * u[..., None]).sum(1), m); h = (b - a) / (l + 1e-9) * np.minimum(l, .085) / 2
            o = np.argsort(-m[:, 1]); nbk = 90; o = np.concatenate([q[np.argsort(np.arctan2(m[q, 0], m[q, 2] - (.05 if k == "car" else .15)))] for q in np.array_split(o, nbk)]); S[k] = (m[o], h[o]); s.cy[k] = np.sort(-m[:, 1])
        s.c, s.hc = S["car"]; s.s, s.hs = S["ski"]; f = np.sum(s.hc * s.hs, 1) < 0; s.hs[f] *= -1; rk = np.arange(n) / n; s.t0 = M.MORPH[0] + .52 * rk + .09 * r.random(n); s.du = .50 + .13 * r.random(n); g = (np.arctan2(s.c[:, 0], s.c[:, 2]) / (2 * np.pi) * 15).astype(int) + 8 + 17 * (rk * 7).astype(int); gr, gp = r.choice([.10, .22, .55, .95], 200) + r.normal(0, .05, 200), r.normal(0, .30, 200); s.R = gr[g] * (1 + .07 * r.normal(0, 1, n)) + .05 * r.gamma(1.0, 1, n); s.ph = gp[g] + r.normal(0, .035, n); s.sp = .10 + 2.6 * r.random(n) ** 9; s.dr = r.uniform(.2, 1.3, n); s.br = .55 + .9 * r.random(n) ** 2
    def release(s, k, y):
        r = np.searchsorted(s.cy[k], -y) / len(s.cy[k]); return M.MORPH[0] + .52 * r + (.045 if k == "car" else .09 + .50 + .02)
    def at(s, t):
        u = np.clip((t - s.t0) / s.du, 0, 1); e = u * u * (3 - 2 * u); b = np.sin(np.pi * u); p = s.c + (s.s - s.c) * e[:, None]; a = 2 * np.pi * e + s.ph * b; ca, sa = np.cos(a), np.sin(a); k = 1 + b * s.R * 1.05; x, z = p[:, 0] * k, p[:, 2] * k; return np.column_stack([x * ca + z * sa, p[:, 1] - 1.15 * s.dr * b * b, z * ca - x * sa]), u, e, b


def frame(land, ride, t, sub=5):
    Z = np.full((H, W), 1e9, np.float32); C = np.zeros((H, W, 3), np.float32); P, hot, e = land.points(t); pp = proj(P, t); fade = np.exp(-pp[:, 2] / 1500)
    col = light(P[land.tri], (.0008, .0030, .0070), (.0035, .018, .037)); fill(pp, land.tri, col, Z, C); mp = land.mp.copy(); w = float(ss(2.7, 3.3, t)); mp[:, 2] += (M.DEEP + 40) * (1 - w) + (M.LAKE - 4) * w; pm = proj(mp, t); fill(pm, land.mt, light(mp[land.mt], (.0010, .0045, .010), (.0045, .021, .042)), Z, C); sets = []
    for base, h, k in ((land.ta, land.ha, lambda u: 1 - ss(.0, .55, u)), (land.tb, land.hb, lambda u: ss(.6, 1.1, u))):
        u = land.wave(base[:, 0], base[:, 1], t); g = h * k(u); q = g > .5
        if q.any(): b, g = base[q], g[q]; V = b[:, None] + np.array(CONE)[None] * (g[:, None, None] * [.17, .17, 1]); i = np.arange(len(b))[:, None] * 6; tr = np.concatenate([i + [a, (a + 1) % 5, 5] for a in range(5)]).astype(np.int32); E = np.concatenate([i + [a, 5] for a in range(5)] + [i + [a, (a + 1) % 5] for a in range(5)]).astype(np.int32); V = V.reshape(-1, 3); fill(proj(V, t), tr, np.full((len(tr), 3), (.002, .012, .024), np.float32), Z, C); sets.append((V, E, np.exp(-((u[q] - .25) / .25) ** 2)))
    R, o = M.place(t, np.zeros(3)); cen = o
    for k in ("car", "ski"):      # what is still, or already, solid
        T = ride.T[k]; rel = ride.release(k, T[:, :, 1].mean(1)); q = t < rel if k == "car" else t > rel
        if q.any(): V = (T[q] @ R.T + o); col = light(V, (.030, .008, .001), (.22, .062, .004)); edge = np.exp(-(np.abs(t - rel[q]) / .05) ** 2)[:, None]; fill(proj(V.reshape(-1, 3), t), np.arange(3 * q.sum(), dtype=np.int32).reshape(-1, 3), (col + edge * HOT * .22).astype(np.float32), Z, C)
    G = np.zeros_like(C)
    for j in range(sub):
        ts = t + (j / max(sub - 1, 1) - .5) * .22 / M.FPS; P, hot, e = land.points(ts); pp = proj(P, ts); E = land.ed; d = (pp[E[:, 0], 2] + pp[E[:, 1], 2]) / 2; L = np.hypot(*(pp[E[:, 0], :2] - pp[E[:, 1], :2]).T); h = hot[E].mean(1); g = np.clip(L / 9, .05, 1) * (np.exp(-d / 1100) * .80 + .20) * (.55 + .6 * land.er); c = (BLUE * g[:, None] * .62 + ICE * (h * g * .58)[:, None]).astype(np.float32); wires(pp[E[:, 0]], pp[E[:, 1]], c, (1.15 + .9 * h + 1.1 * np.exp(-d / 9)).astype(np.float32), Z, G, .05, .006)
        mp2 = mp; pm = proj(mp2, ts); E = land.me; wires(pm[E[:, 0]], pm[E[:, 1]], np.tile(BLUE * .30, (len(E), 1)).astype(np.float32), np.full(len(E), 1.1, np.float32), Z, G, .5, .004)
        for V, E, hh in sets: pv = proj(V, ts); d = pv[E[:, 0], 2]; g = np.exp(-d / 800) * .42 * np.clip(3.2e3 / d / 9, .15, 1); hx = np.tile(hh, 10); wires(pv[E[:, 0]], pv[E[:, 1]], (BLUE * g[:, None] + ICE * (hx * g * .9)[:, None]).astype(np.float32), np.full(len(E), 1.1, np.float32), Z, G, .3, .01)
        # a slow fall of code-like dashes in the air
        r = np.random.default_rng(5); q = r.random((2600, 3)); cp, CR = M.camera(ts); span = np.array([70, 90, 46]); b = q * span; b[:, 2] -= 9 * ts * (.5 + q[:, 0]); b = (b - cp + span / 2) % span - span / 2 + cp; ln = .25 + .9 * r.random(2600); a1, a2 = proj(b, ts), proj(b + np.column_stack([0 * ln, 0 * ln, ln]), ts); g = ss(3, 9, a1[:, 2]) * ss(48, 22, a1[:, 2]) * (.10 + .5 * r.random(2600) ** 3); wires(a1, a2, (ICE * g[:, None] * .55).astype(np.float32), np.full(2600, 1.2, np.float32), Z, G, 0., 0.)
        # the ride itself
        p, u, e, bb = ride.at(ts); p2 = ride.at(ts + .017)[0]; p1 = ride.at(ts - .017)[0]; h = (ride.hc * (1 - e)[:, None] + ride.hs * e[:, None]) * (1 - bb)[:, None] + (p2 - p1) * (.5 * bb)[:, None]; Rt, ot = M.place(ts, np.zeros(3)); a1, a2 = proj((p - h) @ Rt.T + ot, ts), proj((p + h) @ Rt.T + ot, ts); land_ = np.exp(-np.maximum(ts - ride.t0 - ride.du, 0) / .09) * (u >= 1); heat = np.clip(bb * (ride.sp - .45) + land_ * .55, 0, 1)
        l0 = np.linalg.norm(ride.hc, axis=1) * (1 - e) + np.linalg.norm(ride.hs, axis=1) * e; l1 = np.linalg.norm(h, axis=1); g = (ride.br * (.30 + .35 * land_) * (1 - bb) + ride.sp * .48 * bb) * np.minimum(1, (l0 + .004) / (l1 + .004)) ** .80; c = ((ORANGE * (1 - heat)[:, None] + HOT * heat[:, None]) * g[:, None]).astype(np.float32); wires(a1, a2, c, (1.25 + .45 * bb * np.minimum(ride.sp, 2)).astype(np.float32), Z, G, .035, .0)
    sky = Z > 1e8; yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]; hz = np.clip(M.project(M.camera(t)[0] + np.array([0, 1e5, 0]), t)[1] / H, .02, 1); g = np.exp(-np.maximum(hz - yy, 0) / .16)[..., None] * np.array([.004, .026, .055], np.float32) + np.array([.0006, .0022, .0060], np.float32); C = np.where(sky[..., None], g, C); hazef = 1 - np.exp(-np.minimum(Z, 9000) / 3800); C = C * (1 - hazef * ~sky)[..., None] + np.array([.0025, .018, .038], np.float32) * (hazef * ~sky)[..., None]
    p, CR = M.camera(t); xs = (np.arange(W) + .5 - W / 2) / (M.LENS / 36 * W); ys = (H / 2 - np.arange(H) - .5) / (M.LENS / 36 * W); ray = np.sqrt(1 + xs[None] ** 2 + ys[:, None] ** 2).astype(np.float32); return C + G / sub, np.where(sky, 9000, np.minimum(Z * ray, 9000)).astype(np.float32)


_S = {}
def _init(d): _S["land"], _S["ride"] = Land(), Ride(d)
def _one(a):
    out, f = a; p = f"{out}/M_{f:04d}.npz"
    if os.path.exists(p): return
    t0 = time.time(); c, d = frame(_S["land"], _S["ride"], f / M.FPS); np.savez(p + ".part.npz", c=c.astype(np.float16), d=d.astype(np.float32)); os.replace(p + ".part.npz", p); print("MESH", f, round(time.time() - t0, 1), flush=True)
if __name__ == "__main__":
    from multiprocessing import Pool
    fr = []
    for a in sys.argv[3:]: b = list(map(int, a.replace(":", "-").split("-"))); fr += list(range(b[0], b[1] + 1, b[2] if len(b) > 2 else 1)) if len(b) > 1 else b
    os.makedirs(sys.argv[2], exist_ok=True)
    with Pool(min(3, len(fr)), _init, (sys.argv[1],)) as p: list(p.imap_unordered(_one, [(sys.argv[2], f) for f in fr]))
