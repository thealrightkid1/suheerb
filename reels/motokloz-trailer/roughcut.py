"""
Rough cut of the trailer: the real choreography and cameras, drawn quickly.
  python roughcut.py MODELDIR OUTDIR wide|phone frames...      frames: 0:1434  or  0:1434:12  or  single numbers
"""
import sys, os, math, time
import numpy as np, cv2, story as S, sets, fx
from draw import solids, shadow, wires, air, puffs
from story import ss, LEGS, FPS, MID, pose, camera, shot_at, JOLT
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROAD = os.path.join(HERE, "..", "motokloz-road"); SIZE = dict(wide=(1280, 536), phone=(720, 1280)); SMALL = float(os.environ.get('SMALL', 0))      # SMALL=.5: half-size pictures for quick checks
ORANGE, HOT, BLUE, ICE = (np.array(c, np.float32) for c in ((1, .36, .015), (1, .80, .46), (.045, .30, .62), (.50, .95, 1.25)))
HIT = dict(bike=(0, -.72, 0), car=(1, 0, .5), sled=(.5, 1, .1), ski=(.5, 0, 0), truck=(1, 0, .1), rv=(0, 0, .5))      # where each one is struck, from its middle
T = sets.noise_tile()


class Ride:
    def __init__(s, d, kind, file=None):
        z = np.load(f"{d}/{file or kind}.npz"); s.kind = kind; s.v = (z["tri"] - np.float32([0, MID[kind], 0])).astype(np.float32); s.col = z["col"][:, :3]; s.lamp = z["col"][:, 3] > 0; s.ro = z["col"][:, 4]; s.g = z["grp"]; s.piv = z["piv"] - np.float32([0, MID[kind], 0]) if len(z["piv"]) else z["piv"]; n = np.cross(s.v[:, 1] - s.v[:, 0], s.v[:, 2] - s.v[:, 0]); a = np.linalg.norm(n, axis=1); k = a > 1e-10; s.v, s.col, s.lamp, s.ro, s.g, n, a = (q[k] for q in (s.v, s.col, s.lamp, s.ro, s.g, n, a)); s.n = (n / a[:, None]).astype(np.float32); s.m = s.v.mean(1); h = np.linalg.norm(s.m - np.float32(HIT[kind]), axis=1); s.rank = h / h.max(); s.a = a; s.paint(kind)
    def paint(s, kind):
        """house colours: orange truck, and an RV whose roof is orange so it reads as the logo's top segment"""
        c = s.col; org = np.float32([.90, .21, .002]); m = s.v.mean(1)
        if kind == "truck": k = (np.abs(c - np.float32([.035, .035, .037])).max(1) < .0015); c[k] = org
        if kind == "rv": c[(np.abs(c - np.float32([.78, .77, .74])).max(1) < .01) & (((np.abs(s.n[:, 2]) > .42) & (m[:, 2] > 2.3)) | (m[:, 2] > 2.92))] = org
    def world(s, o, mask=None):
        """triangles and normals, wheels turning, body leaning on its springs"""
        v, n, g = (s.v, s.n, s.g) if mask is None else (s.v[mask], s.n[mask], s.g[mask]); v, n = v.copy(), n.copy(); p, r = o.sway; B = S.rot(p, r, 0).astype(np.float32); b = g == 0; c = np.float32([0, 0, .35]); v[b] = (v[b] - c) @ B.T + c; n[b] = n[b] @ B.T; w = S.WHEEL.get(s.kind)
        for i, q in enumerate(s.piv):
            a = -(o.dist + spin(o)) / w; W = S.rot(a % (2 * np.pi), 0, 0); st = float(np.clip(-o.sl * .55, -.5, .5)) if q[1] > 0 and s.kind != "bike" else 0; W = (S.Rz(st) @ W).astype(np.float32); m = g == i + 1; v[m] = (v[m] - q) @ W.T + q; n[m] = n[m] @ W.T
        R = o.R.astype(np.float32); return v.reshape(-1, 3) @ R.T, n @ R.T
def spin(o): s = o.s; return 15 * min(s, 1.8) if o.kind == "car" and o.k == 1 else 0


class Strokes:
    """two vehicles as loose strokes, paired from the point of impact outward"""
    def __init__(s, A, B, n=24000, seed=0):
        r = np.random.default_rng(seed); S_ = []
        for V in (A, B):
            p = V.a ** .6; i = r.choice(len(p), n, p=p / p.sum()); t = V.v[i]; j = r.integers(0, 3, n); e = t[np.arange(n), (j + 1) % 3] - t[np.arange(n), j]; l = np.linalg.norm(e, axis=1, keepdims=True); u = r.dirichlet((1, 1, 1), n)[..., None]; m = (t * u).sum(1); q = V.rank[i] + r.normal(0, .02, n); o = np.argsort(q); o = np.concatenate([b[np.argsort(np.arctan2(m[b, 0], m[b, 2] - .5))] for b in np.array_split(o, 60)]); S_.append((m[o], (e / (l + 1e-9) * np.clip(l, .03, .11) / 2)[o]))
        (s.a, s.ha), (s.b, s.hb) = S_; rk = np.arange(n) / n; s.t0 = .03 + .42 * rk + .06 * r.random(n); s.du = .62 + .22 * r.random(n); h = np.float64(HIT[A.kind]); d = s.a - h; d /= np.linalg.norm(d, axis=1, keepdims=True) + .25; s.bl = (d + r.normal(0, .35, (n, 3)) + [0, 0, .25]) * (r.gamma(1.6, .75, n) + .25)[:, None] * (1.25 - .5 * rk)[:, None]; s.bl[:, 2] = np.abs(s.bl[:, 2]); s.br = .5 + r.random(n) ** 2; s.hot = r.random(n) ** 5
    def at(s, t): u = np.clip((t - s.t0) / s.du, 0, 1); e = u * u * (3 - 2 * u); b = np.sin(np.pi * np.clip(u, 0, 1) ** .62); a = 2.4 * b * (1 - u); p = s.a + (s.b - s.a) * e[:, None] + s.bl * b[:, None]; return p, u, e, b


def light(V, n, c, cam, K, o, lamp=1.0, dim=1.0):
    e = cam - c; e /= np.linalg.norm(e, axis=1, keepdims=True) + 1e-9; f = (e * n).sum(1); n = np.where(f[:, None] < 0, -n, n); cs = np.abs(f); sun = K.sun.astype(np.float32); nl = np.clip(n @ sun, 0, 1)[:, None]; R = 2 * cs[:, None] * n - e; gl = (V[1] < .45)[:, None]; fr = (.05 + .95 * (1 - cs) ** 5)[:, None] * gl; k = 1 - np.exp(-np.maximum(R[:, 2:], 0) * 5); env = np.where(R[:, 2:] > 0, K.fog * (1 - k) + K.sky * k, K.fog * .18 + K.amb * .10); sp = np.clip(R @ sun, 0, 1)[:, None] ** 60 * 1.5 * gl; ao = np.clip(.45 + .55 * n[:, 2:] + .25 * np.clip((c[:, 2:] - o.p[2]) / 1.0, 0, 1), .25, 1.1); col = V[0] * (K.amb * ao + K.scol * nl) + env * fr + K.scol * sp * (nl > 0); col = col * dim; return np.column_stack([np.where(V[2][:, None], V[0] * 7.0 * lamp + .03, col), np.zeros(len(c))]).astype(np.float32)


class Film:
    def __init__(s, models):
        s.models = models; s.R = {}; s.K = {}; s.Sh = {}; s.St = {}; s.P, s.Kk = fx.build(); r = np.random.default_rng(6); n = 64; y, x = np.mgrid[0:n, 0:n] / (n - 1) * 2 - 1; q = np.hypot(x, y); s.sp = np.stack([np.clip((1 - q) * 1.5, 0, 1) ** 1.2 * np.clip(.35 + 1.15 * cv2.resize(T[i * 50:i * 50 + 40, 90:130], (n, n), interpolation=cv2.INTER_CUBIC), 0, 1) for i in range(9)]).astype(np.float32)
    def ride(s, k): return s.R.setdefault(k, None) or s.R.__setitem__(k, Ride(s.models, k)) or s.R[k]
    def set(s, k): return s.K.get(k) or s.K.setdefault(k, sets.Set(k))
    def sheet(s, k): return s.Sh.get(k) or s.Sh.setdefault(k, sets.Sheet(k))
    def strokes(s, a, b, j=None):
        """j: which hit; then riders are taken in the posture they have at that very moment"""
        f = lambda k, w: Ride(s.models, k, f"{k}_{j}{w}") if j is not None and os.path.exists(f"{s.models}/{k}_{j}{w}.npz") else s.ride(k)
        return s.St.get((a, b, j)) or s.St.setdefault((a, b, j), Strokes(f(a, "out"), f(b, "in"), seed=len(a + b)))

    def land(s, k, q, cam, W, H, casters):
        """one finished location"""
        p, R, f, cx, cy = cam; K = s.set(k); Z = np.full((H, W), 1e9, np.float32); C = np.zeros((H, W, 4), np.float32); Sd = np.zeros((H, W), np.uint8); solids(cs(K.V, cam), K.F, K.C, f, cx, cy, Z, C)
        if hasattr(K, "wv"): V, F, c = K.sea(q, p); solids(cs(V, cam), F, c, f, cx, cy, Z, C)
        for o, V in casters:       # shadows: flattened along the sunlight on to the ground under the vehicle
            L = LEGS[k]; u = S.to_local(L, o.p); e = .7; gz = lambda x, y: float(L.ground(np.array([x]), np.array([y]))[0]); z0 = gz(u[0], u[1]); z0 = max(z0, 0.0) if L.kind == "ski" else z0; h = o.p[2] - L.off[2] - z0
            if h > 9: continue
            sx, sy = ((gz(u[0] + e, u[1]) - gz(u[0] - e, u[1])) / 2 / e, (gz(u[0], u[1] + e) - gz(u[0], u[1] - e)) / 2 / e) if L.kind != "ski" else (0, 0); nn = S.Rz(L.ang) @ np.array([-sx, -sy, 1.]); base = np.array([o.p[0], o.p[1], z0 + L.off[2]]); sn = K.sun * [1, 1, max(1, .30 / max(K.sun[2], .01))]; d = ((V + o.p - base) @ nn) / (sn @ nn); G = V + o.p - d[:, None] * sn; shadow(cs(G.astype(np.float32), cam), np.arange(len(G), dtype=np.int32).reshape(-1, 3), f, cx, cy, Z, Sd, .30)
        sh = (K.amb * .85 / (K.amb + K.scol * .62 * max(K.sun[2], .12))).astype(np.float64); return Z, air(Z, C, Sd, R, p, f, cx, cy, T, K.sky.astype(float), K.sun, K.fog.astype(float), K.dens, K.cloud, K.scol.astype(float), sh, K.hz)
    def wire(s, k, tau, cam, W, H, t, base):
        """the same place as glowing wire, part-way to the next"""
        p, R, f, cx, cy = cam; N = s.sheet(k); P, hot = N.at(tau); P[:, 2] = np.minimum(P[:, 2], np.minimum(p[2] - .30 + .45 * np.hypot(P[:, 0] - p[0], P[:, 1] - p[1]), base[2] + .02 + .5 * np.maximum(np.hypot(P[:, 0] - base[0], P[:, 1] - base[1]) - 4.0, 0))); D_ = base[:2] - p[:2]; l_ = np.hypot(*D_); u_ = (P[:, :2] - p[:2]) @ D_ / l_ ** 2; w_ = np.abs((P[:, :2] - p[:2]) @ np.array([-D_[1], D_[0]]) / l_); P[:, 2] = np.where((u_ > -.1) & (u_ < 1.05), np.minimum(P[:, 2], p[2] - .45 + (base[2] - p[2] + .45) * np.clip(u_, 0, 1) + .6 * np.maximum(w_ - 3.5 - .5 * l_ * np.clip(u_, 0, 1), 0)), P[:, 2]); Q = cs(P.astype(np.float32), cam); Z = np.full((H, W), 1e9, np.float32); C = np.zeros((H, W, 4), np.float32); tr = P[N.tri]; n = np.cross(tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9; l = np.abs(n @ np.array([-.7, .3, .65]))[:, None] ** 1.5; solids(Q, N.tri, np.column_stack([np.array([.0009, .0032, .0075]) * (1 - l) + np.array([.004, .020, .042]) * l, 0 * l]).astype(np.float32), f, cx, cy, Z, C); E = N.ed; d = (Q[E[:, 0], 2] + Q[E[:, 1], 2]) / 2; Lp = np.linalg.norm(Q[E[:, 0]] - Q[E[:, 1]], axis=1) * f / np.maximum(d, .2); h = hot[E].mean(1); g = np.clip(Lp / 9, .05, 1) * (np.exp(-d / 900) * .8 + .2) * (.55 + .6 * N.er) * (d > .1); G = np.zeros((H, W, 3), np.float32); wires(Q[E[:, 0]], Q[E[:, 1]], (BLUE * g[:, None] * .75 + ICE * (h * g * .55)[:, None]).astype(np.float32), (1.1 + .8 * h + 1.0 * np.exp(-d / 8)).astype(np.float32), f, cx, cy, Z, G, .05, .006)
        r = np.random.default_rng(5); q = r.random((1800, 3)); sp = np.array([70, 70, 40]); b = q * sp; b[:, 2] -= 10 * t * (.5 + q[:, 0]); b = (b - p + sp / 2) % sp - sp / 2 + p; ln = .25 + .9 * r.random(1800); a1, a2 = cs(b.astype(np.float32), cam), cs((b + np.column_stack([0 * ln, 0 * ln, ln])).astype(np.float32), cam); g = ss(3, 9, a1[:, 2]) * ss(40, 20, a1[:, 2]) * (.10 + .5 * r.random(1800) ** 3); wires(a1, a2, (ICE * g[:, None] * .55).astype(np.float32), np.full(1800, 1.1, np.float32), f, cx, cy, Z, G, 0., 0.)
        yy = (cy - np.arange(H) - .5) / f; dz = R[2, 1] * yy - R[2, 2]; sky = np.exp(-np.maximum(dz, 0) / .12)[:, None, None] * np.array([.004, .030, .065]) + np.array([.0006, .0022, .0060]); hz = (1 - np.exp(-np.minimum(Z, 9000) / 2600))[..., None]; return Z, np.where(Z[..., None] > 1e8, sky, C[..., :3] * (1 - hz) + np.array([.0025, .020, .042]) * hz).astype(np.float32) + G

    def sub(s, sh, t, fmt, W, H, jx, jy):
        """one instant"""
        p, R, f = camera(sh, t, fmt); f = f * (SMALL or 1); cam = (p, R, f, W / 2 + jx, H / 2 + jy); cx, cy = cam[3:]; tau = t - sh.t0; q = float(sh.q(np.clip(tau, 0, sh.dur))); o = pose(q); k = o.k; J = S.jolt_at(sh, tau); rides = []; night = sh.k.get("night"); final = sh.mode == "final"
        if J and J[0] == 5: J = None
        lead = s.ride(o.kind); V, n = lead.world(o); rides.append((o, lead, V, n, None))
        if final:
            for M in S.MATES:
                x = q - LEGS[5].g0
                if x > M.t0 + .02: m = s.ride(M.kind); w = M.pose(x); u = (x - M.t0 - .10) / .42; rides.append((w, m, *m.world(w), None if u >= 1.05 else (m.rank < u)))
        cast = [(a, b) for a, c_, b, d_, e_ in rides]; L = []
        if J is None or J[1] <= 0: Z, C = s.land(k, q, cam, W, H, cast)
        else:
            i, a = J; c = S.pose(JOLT[i] - 1e-4).p; w = float(ss(.2, 1.2, a)); c = c * (1 - w) + o.p * w + [0, 0, .4]; r1 = 1.1 * math.exp(min(max(a - .02, 0) * S.WAVE, 30)); r2 = 1.0 * math.exp((a - 1.08 - S.WAIT) * 7.5) if a > 1.0 + S.WAIT else 0.0; Z = C = None; X = (np.arange(W) + .5 - cx) / f; Y = (cy - np.arange(H) - .5) / f; ray = (R[:, 0] * X[None, :, None] + R[:, 1] * Y[:, None, None] - R[:, 2]).astype(np.float32); rn = 1 / np.linalg.norm(ray, axis=-1)
            def dist(Z_): D = np.minimum(Z_, 2600.)[..., None]; w_ = ray * D + p.astype(np.float32); m = T[(ray[..., 0] * rn * 330).astype(np.int32) % 512, (ray[..., 1] * rn * 250 + ray[..., 2] * rn * 330).astype(np.int32) % 512]; return np.linalg.norm(w_ - c.astype(np.float32), axis=-1) * (.78 + .44 * m)
            glow = np.zeros((H, W, 3), np.float32); Z, C = s.wire(i, a * 1.08 / (1.08 + S.WAIT), cam, W, H, t, o.p)
            if r1 < 3200: Z1, C1 = s.land(i, q, cam, W, H, cast if a < .2 + S.WAIT else []); d = dist(Z1); m = d > r1; g_ = np.exp(-(np.log(np.maximum(d, .01) / r1) / .085) ** 2); Z = np.where(m, Z1, Z); C = np.where(m[..., None], C1, C); glow += g_[..., None] * ICE * .9
            if r2 > 0: Z2, C2 = s.land(i + 1, q, cam, W, H, cast); d = dist(Z2); m = d < r2; Z = np.where(m, Z2, Z); C = np.where(m[..., None], C2, C); g_ = np.exp(-(np.log(np.maximum(d, .01) / r2) / .085) ** 2) * (r2 < 3200); glow += g_[..., None] * ICE * .9
            C = C + glow
        K = s.set(k); lamp = 1.0; dim = 1.0
        if night: on = float(ss(.92, .96, tau) * (1 - .55 * (ss(1.0, 1.03, tau) - ss(1.06, 1.09, tau)))); C = C * np.float32([.035, .055, .10]) * (1 + 1.5 * on); dim = .085 + .05 * on; lamp = on
        Cv = np.zeros((H, W, 4), np.float32); Zv = Z.copy(); G = np.zeros((H, W, 3), np.float32)
        for (o_, m, V, n, mask) in rides:
            if J and J[1] > 0:
                a = J[1] - S.WAIT; A = s.ride(LEGS[J[0]].kind); st = s.strokes(A.kind, LEGS[J[0] + 1].kind); oA = o_; rel = .03 + .42 * A.rank; keep = a < rel
                if keep.any(): va, na = A.world(oA, keep); ca = light((A.col[keep], A.ro[keep], A.lamp[keep]), na, va.reshape(-1, 3, 3).mean(1) + oA.p, p, K, oA); ca[:, :3] += (np.exp(-(np.abs(a - rel[keep]) / .05) ** 2)[:, None] * HOT * 1.6); solids(cs(va + oA.p, cam), idx(len(va)), ca.astype(np.float32), f, cx, cy, Zv, Cv)
                arr = .03 + .42 * m.rank + .76; mask = a > arr; edge = np.exp(-np.maximum(a - arr, 0) / .10)
                x, u, e, b = st.at(a); x2 = st.at(a + .02)[0]; hh = (st.ha * (1 - e)[:, None] + st.hb * e[:, None]) * (1 - b)[:, None] + (x2 - x) * (.75 * b)[:, None]; Ro = o_.R; fade = np.exp(-np.maximum(a - st.t0 - st.du, 0) / .10); hot = np.clip(b * .25 + st.hot * .7, 0, 1); cc = (ORANGE * (1 - hot)[:, None] + HOT * hot[:, None]) * (st.br * fade * np.where(u > 0, 1, .0) * (.42 + .25 * b))[:, None]; L.append((cs(((x - hh) @ Ro.T + o_.p).astype(np.float32), cam), cs(((x + hh) @ Ro.T + o_.p).astype(np.float32), cam), cc.astype(np.float32), (1.2 + .8 * b * st.br).astype(np.float32)))
            else: edge = None
            if mask is not None:
                if not mask.any(): continue
                M3 = np.repeat(mask, 3); V, n = V[M3], n[mask]; col, ro, lm = m.col[mask], m.ro[mask], m.lamp[mask]
            else: col, ro, lm = m.col, m.ro, m.lamp
            cl = light((col, ro, lm), n, V.reshape(-1, 3, 3).mean(1) + o_.p, p, K, o_, lamp, dim)
            if edge is not None: cl[:, :3] += edge[mask][:, None] * HOT * .6
            solids(cs((V + o_.p).astype(np.float32), cam), idx(len(V)), cl, f, cx, cy, Zv, Cv)
        if final: s.formation(q, cam, Zv, Cv, G, L)
        m = Zv < Z - 1e-4; C = np.where(m[..., None], Cv[..., :3], C); Z = np.minimum(Z, Zv); dq = float(sh.q(min(tau + .01, sh.dur)) - sh.q(max(tau - .01, 0))) / .02; a1, a2, h, kd = fx.sparks_at(s.Kk, q, max(.010, .030 * dq))
        if len(h): cc = np.array([[2.6, 1.15, .28], [.55, .62, .70], [.05, .045, .04]], np.float32)[kd] * h[:, None]; L.append((cs(a1.astype(np.float32), cam), cs(a2.astype(np.float32), cam), cc.astype(np.float32), np.array([1.5, 1.3, 2.2], np.float32)[kd]))
        for a1, a2, cc, wd in L: wires(a1, a2, cc, wd, f, cx, cy, Z, G, .05, .01)
        return Z, C + G, cam, q, o
    def formation(s, q, cam, Z, C, G, L):
        """tyre-mark arc and headlight needle that complete the logo, plus the strokes that leave the RV"""
        x = q - LEGS[5].g0; F5 = LEGS[5]; B = S.BIKE; tw = np.linspace(B.t0, B.t1, 700); i = tw <= x; sf = float(ss(7.6, 9.0, x)); g5 = lambda P2, h=.05: S.to_world(F5, np.column_stack([P2, F5.ground(P2[:, 0], P2[:, 1]) + h])); a0 = np.linspace(-90, -270, 181); pt = np.array([[np.interp(t, B.t, B.x), np.interp(t, B.t, B.y)] for t in tw[i]]) if i.any() else np.zeros((0, 2))
        if len(pt):
            d = np.hypot(*(pt - S.CEN[:2]).T); e = pt[-1]; on = np.abs(d - S.RING) < .25; rel = pt[on] - S.CEN[:2]; an = np.degrees(np.arctan2(-(rel @ S.RT), rel @ S.UP)); prog = np.max(np.mod(-an - 90, 360) * (np.mod(-an - 90, 360) < 185)) if len(an) else 0; a = a0[: int(prog) + 1]
            if len(a) > 2: w0, w1 = S.RING - .16 - 2.02 * sf, S.RING + .16 + 1.74 * sf; v = g5(np.concatenate([np.array([S.polar(z, w0) for z in a]), np.array([S.polar(z, w1) for z in a])])); n = len(a); j = np.arange(n - 1); f = np.concatenate([np.stack([j, j + 1, j + 1 + n], 1), np.stack([j, j + 1 + n, j + n], 1)]).astype(np.int32); solids(cs(v.astype(np.float32), cam), f, np.tile(np.float32([1.5, 1.45, 1.4, 0]), (len(f), 1)), *cam[2:], Z, C)
        if x > B.t0 + .5:      # the bike's headlight, a needle of light
            o = B.pose(x); k = float(ss(B.t0 + .5, B.t0 + 1.0, x)); h = np.array([-np.sin(o.yaw), np.cos(o.yaw), 0]); r = np.array([h[1], -h[0], 0]); b = o.p + h * .7; ln = 9.0
            for z, al in ((1.0, .10), (.55, .16), (.25, .22)): pts = np.stack([b - r * .15 * z, b + r * .15 * z, b + h * ln + r * 1.15 * z, b + h * ln - r * 1.15 * z]); pts[:, 2] = o.p[2] + .09; Z2 = Z.copy(); C2 = np.zeros_like(C); solids(cs(pts.astype(np.float32), cam), np.int32([[0, 1, 2], [0, 2, 3]]), np.float32([[al * k] * 3 + [0]] * 2), *cam[2:], Z2, C2); G += C2[..., :3] * np.float32([2.6, 2.4, 2.0])
        rv = s.ride("rv"); o = pose(F5.g0 + min(x, S.T6)); 
        for M in S.MATES:
            u0 = (x - M.t0) / .60
            if 0 < u0 < 1.5: st = s.strokes("rv", M.kind); w = M.pose(x); u = np.clip((u0 - .45 * np.arange(len(st.a)) / len(st.a)) / .55, 0, 1)[::4]; e = u * u * (3 - 2 * u); b = np.sin(np.pi * u); A, B_ = st.a[::4] @ o.R.T + o.p, st.b[::4] @ w.R.T + w.p; P = A + (B_ - A) * e[:, None] + (st.bl[::4] * .8 + [0, 0, 1.2]) * b[:, None]; d = (B_ - A); d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-6; h = d * (.10 + .55 * b)[:, None]; cc = (ORANGE * .6 + HOT * .4) * (st.br[::4] * .26 * np.exp(-max(u0 - 1.0, 0) / .15) * (u > 0))[:, None]; L.append((cs((P - h).astype(np.float32), cam), cs((P + h).astype(np.float32), cam), cc.astype(np.float32), (1.2 + b).astype(np.float32)))

    def frame(s, i, fmt):
        W, H = SIZE[fmt]; t = i / FPS; sh = shot_at(t)
        if sh.card: return finish(None, sh, t, fmt, i)
        if SMALL: W, H = int(W * SMALL), int(H * SMALL); I = aces8(np.minimum(s.sub(sh, t, fmt, W, H, 0, 0)[1], 9)); return I
        p0, R0, f0 = camera(sh, t, fmt); p1, R1, f1 = camera(sh, min(t + .5 / FPS, sh.t1), fmt); o0, o1 = (pose(float(sh.q(np.clip(x - sh.t0, 0, sh.dur)))) for x in (t, t + .5 / FPS)); mv = 0
        for P0, P1 in ((p0 - R0[:, 2] * 12, p0 - R0[:, 2] * 12), (p0 - R0[:, 2] * 5 - [0, 0, 1], p0 - R0[:, 2] * 5 - [0, 0, 1]), (o0.p, o1.p)): a, b = (P0 - p0) @ R0, (P1 - p1) @ R1; mv = max(mv, np.hypot(*(f0 * a[:2] / max(-a[2], 1) - f1 * b[:2] / max(-b[2], 1))))
        n = int(np.clip(mv / 9, 4, 9)); ac = 0; jit = [(.0, .0), (.33, -.25), (-.3, .3), (-.12, -.38), (.4, .2), (-.42, .05), (.12, .42), (.2, -.1), (-.2, -.15)]
        for j in range(n): Z, C, cam, q, o = s.sub(sh, min(t + (j + .5) / n * .5 / FPS, sh.t1 - 1e-4), fmt, W, H, *jit[j]); ac = ac + np.minimum(C, 9); keep = (Z, cam, q, o) if j <= n // 2 else keep
        C = ac / n; Z, cam, q, o = keep; p, r, a, col, an, born = fx.puffs_at(s.P, q)
        for k, tj in sh.jolt: a = np.where(born < JOLT[k] + .07, a * (1 - float(ss(.12, .40, t - sh.t0 - tj))), a * (.5 if k == 0 else 1)) if k < 5 else a
        if len(p):
            K = s.set(o.k); Q = cs(p.astype(np.float32), cam); d = Q[:, 2]; f = cam[2] / 2; X, Y = cam[3] / 2 + f * Q[:, 0] / d, cam[4] / 2 - f * Q[:, 1] / d; rr = np.minimum(f * r / d, 230); ok = (d > .35) & (X > -rr) & (X < W / 2 + rr) & (Y > -rr) & (Y < H / 2 + rr); a = a * wirefade(sh, t) * ss(.3, 1.6, d) * np.where(f * r / d > 230, .5, 1); u = np.nonzero(ok)[0][np.argsort(-d[ok])]; z2 = cv2.resize(Z, (W // 2, H // 2), interpolation=cv2.INTER_NEAREST); base = np.zeros((H // 2, W // 2, 3), np.float32); E = base + 1; cc = (col * (K.amb * 1.0 + K.scol * .34)).astype(np.float32)[u]; args = (X[u], Y[u], d[u], rr[u], a[u]); tail = (np.maximum(r[u] * .9, .25), an[u], s.sp, z2); puffs(*args, cc, *tail, base); puffs(*args, 0 * cc, *tail, E); up = lambda x: cv2.resize(x, (W, H), interpolation=cv2.INTER_LINEAR); C = C * up(E) + up(base)
        return finish(C, sh, t, fmt, i)
def aces8(C): C = np.maximum(C * .88, 0); a = np.clip(C * (2.51 * C + .03) / (C * (2.43 * C + .59) + .14), 0, 1); a = np.where(a < .0031308, 12.92 * a, 1.055 * a ** (1 / 2.4) - .055); return np.ascontiguousarray((a * 255 + .5).astype(np.uint8))
def cs(P, cam): Q = (P - cam[0].astype(np.float32)) @ cam[1].astype(np.float32); Q[:, 2] *= -1; return Q
_I = {}
def wirefade(sh, t):
    J = S.jolt_at(sh, t - sh.t0); a = J[1] if J else -1; return 1 - float(ss(.12, .36, a) * (1 - ss(1.15 + S.WAIT, 1.6 + S.WAIT, a)))
def idx(n): return _I[n] if n in _I else _I.setdefault(n, np.arange(n, dtype=np.int32).reshape(-1, 3)) if len(_I) < 40 else np.arange(n, dtype=np.int32).reshape(-1, 3)


# ------------------------------------------------------------------ film finish, title cards, logo
def font(px): return ImageFont.truetype(os.path.join(ROAD, "VendSans-700.ttf"), px)
def words(txt, W, H, px, y=.5, track=.10):
    im = Image.new("L", (W, H)); d = ImageDraw.Draw(im); ft = font(px); w = [d.textlength(c, font=ft) for c in txt]; tot = sum(w) + px * track * (len(txt) - 1); x = (W - tot) / 2
    for c, a in zip(txt, w): d.text((x, H * y), c, font=ft, fill=255, anchor="lm"); x += a + px * track
    return np.asarray(im, np.float32) / 255
def paste(I, A, x, y, sc):
    """logo piece A (rgba 0..1) with its own centre at x, y"""
    h, w = A.shape[:2]; M = np.float32([[sc, 0, x - w / 2 * sc], [0, sc, y - h / 2 * sc]]); small = A if sc > .5 else cv2.resize(A, None, fx=sc * 1.0, fy=sc * 1.0, interpolation=cv2.INTER_AREA)
    if small is not A: h, w = small.shape[:2]; M = np.float32([[1, 0, x - w / 2], [0, 1, y - h / 2]])
    return cv2.warpAffine(small, M, (I.shape[1], I.shape[0]), flags=cv2.INTER_LINEAR)
_L = {}
def logo():
    if not _L:
        A = np.asarray(Image.open(os.path.join(ROAD, "logo_big.png")).convert("RGBA"), np.float32) / 255; A = A * [1, 1, 1, 1]; A[..., :3] = np.where(A[..., 2:3] < .5, [.96, .36, .006], [.95, .95, .95]); A = np.float32(np.dstack([A[..., :3] * A[..., 3:], A[..., 3]])); k = A.shape[1] / 1600; x0, x1 = int(238 * k), int(447 * k); g = A[:, x0:x1].copy(); rest = A.copy(); rest[:, x0:x1] = 0
        yy, xx = np.mgrid[0:g.shape[0], 0:g.shape[1]]; _L.update(A=A, g=g, rest=rest, gx=(x0 + x1) / 2 - A.shape[1] / 2, k=k, c=((341 * k - x0) - g.shape[1] / 2, (104 - 103.5) * k))
    return _L
def gauge(C, sc, x, y, al=1.0): l = logo(); G = paste(C, l["g"], x - l["c"][0] * sc, y - l["c"][1] * sc, sc) * al; return C * (1 - G[..., 3:]) + G[..., :3]


def finish(C, sh, t, fmt, i):
    W, H = SIZE[fmt]; tau = t - sh.t0; r = np.random.default_rng(i)
    if sh.card == "LOGO":
        l = logo(); C = np.zeros((H, W, 3), np.float32) + np.float32([.0035, .0036, .0042]); e = float(ss(.10, .85, tau)); pxm = S_GAUGE[fmt]; s0 = pxm * S.RAD / (76 * l["k"]); s1 = W * (.56 if fmt == "wide" else .86) / l["A"].shape[1]; sc = s0 * (s1 / s0) ** e; x = W / 2 + e * (l["gx"] + l["c"][0]) * s1; y = H / 2 + (1 - e) * pxm * .85 + e * (-.055 * H if fmt == "wide" else -.03 * H) + l["c"][1] * sc; C = gauge(C, sc, x, y); w = float(ss(.55, 1.15, tau)); R = paste(C, l["rest"], W / 2, H / 2 - (.055 * H if fmt == "wide" else .03 * H), s1); m = np.clip((w * 1.25 - np.abs(np.arange(W) - W / 2 - l["gx"] * s1) / (W * .62)) * 9, 0, 1)[None, :, None].astype(np.float32); C = C * (1 - R[..., 3:] * m) + R[..., :3] * m; a = float(ss(1.25, 1.75, tau)); C = C + words("Find your next ride.", W, H, 40 if fmt == "wide" else 46, .5 + (.13 if fmt == "wide" else .045), .01)[..., None] * a * .92; C *= float(1 - ss(3.6, 3.98, tau))
    elif sh.card: z = 1 + .035 * tau / sh.dur; M = words(sh.card, W, H, 74 if fmt == "wide" else 84, .5, .16); M = cv2.warpAffine(M, np.float32([[z, 0, W / 2 * (1 - z)], [0, z, H / 2 * (1 - z)]]), (W, H)); C = np.zeros((H, W, 3), np.float32) + M[..., None] * np.float32([.95, .95, .95]) * float(ss(0, .05, tau))
    else:
        for k, tj in sh.jolt + [(9, b[0]) for b in sh.k.get("bumps", ())]: C = C * (1 + 1.1 * math.exp(-max(tau - tj, 0) / .05) * (tau >= tj) * (k < 9))
        b = cv2.resize(np.maximum(C - .95, 0), (W // 4, H // 4), interpolation=cv2.INTER_AREA); g = sum(w * cv2.GaussianBlur(b, (0, 0), q) for q, w in ((3, .35), (10, .22), (30, .12))); st = cv2.GaussianBlur(np.maximum(b - 2.2, 0), (0, 0), sigmaX=46, sigmaY=.8) * np.float32([.35, .55, 1.0]) * .9; C = C + cv2.resize(g + st, (W, H)); x, y = np.meshgrid(np.linspace(-1, 1, W), np.linspace(-1, 1, H)); C = C * (1 - .30 * np.clip(x * x * .75 + y * y * .45, 0, 1) ** 1.3)[..., None]; C = C * .88; l = C.mean(2, keepdims=True); C = l + (C - l) * 1.10; C = C * np.where(l < .18, 1, 1) + np.float32([-.002, .001, .006]) * (1 - np.clip(l * 4, 0, 1))
        if sh.mode == "final": a = float(ss(sh.dur - .85, sh.dur - .10, tau)); C = C * (1 - a) + np.float32([.0035, .0036, .0042]) * a
    C = np.maximum(C, 0); a = C * (2.51 * C + .03) / (C * (2.43 * C + .59) + .14) if not sh.card else C; a = np.clip(a, 0, 1); a = gauge(np.float32(a), S_GAUGE[fmt] * S.RAD / (76 * logo()["k"]), W / 2, H / 2 + S_GAUGE[fmt] * .85, float(ss(sh.dur - 1.1, sh.dur - .35, tau))) if sh.mode == 'final' and tau > sh.dur - 1.1 else a; a = np.where(a < .0031308, 12.92 * a, 1.055 * a ** (1 / 2.4) - .055); a = a + r.normal(0, .010, (H, W, 1)); I = (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)
    if fmt == "wide": O = np.zeros((720, 1280, 3), np.uint8); O[92:628] = I; I = O
    I = np.ascontiguousarray(I)
    if not sh.card: im = Image.fromarray(I); ImageDraw.Draw(im).text((28, 668) if fmt == "wide" else (26, 1246), f"ROUGH CUT   Shot {sh.no}", font=font(17 if fmt == "wide" else 18), fill=(150, 150, 155) if fmt == "wide" else (225, 225, 225), anchor="lm"); I = np.asarray(im)
    return I
_f = S.SHOTS[-2] if len(S.SHOTS) > 1 else None; S_GAUGE = {f: 20.0 for f in SIZE} if _f is None else {f: camera(_f, _f.t1 - 1e-3, f)[2] / (camera(_f, _f.t1 - 1e-3, f)[0][2] - S.to_world(LEGS[5], S.CEN)[2]) for f in SIZE}


_X = {}
def _init(m): cv2.setNumThreads(1); _X["f"] = Film(m)
def _one(a):
    out, fmt, i = a; p = f"{out}/{fmt}_{i:04d}.jpg"
    if os.path.exists(p): return
    t0 = time.time(); I = _X["f"].frame(i, fmt); cv2.imwrite(p[:-4] + ".part.jpg", I[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 95]); os.replace(p[:-4] + ".part.jpg", p); print("F", fmt, i, round(time.time() - t0, 2), flush=True)
if __name__ == "__main__":
    from multiprocessing import Pool
    m, out, fmts = sys.argv[1:4]; fr = []
    for a in sys.argv[4:]: b = list(map(int, a.split(":"))); fr += list(range(b[0], min(b[1], S.NF - 1) + 1, b[2] if len(b) > 2 else 1)) if len(b) > 1 else b
    os.makedirs(out, exist_ok=True); J = [(out, f, i) for f in fmts.split("+") for i in fr]
    with Pool(min(4, len(J)), _init, (m,)) as p: list(p.imap_unordered(_one, J, chunksize=1))
