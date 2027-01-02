"""The six locations as coloured triangles in world space, their light, and the blue wire sheet that carries one into the next."""
import numpy as np, story as S
from story import ss, fbm, vnoise, LEGS, to_world, to_local, Rz
c3 = lambda *a: np.array(a, np.float32)
# sun direction (local azimuth from the direction of travel, height), sun, ambient, sky top, haze, haze density, cloud
LOOK = dict(bike=((-38, 13), (3.1, 1.75, .78), (.30, .36, .50), (.16, .30, .58), (.95, .62, .38), 1 / 2100, .55), car=((52, 24), (2.3, 2.05, 1.75), (.40, .52, .72), (.15, .34, .70), (.62, .74, .92), 1 / 2300, .7), sled=((-58, 32), (2.5, 2.25, 1.9), (.42, .56, .80), (.08, .26, .66), (.58, .75, 1.0), 1 / 3200, .35),
            ski=((40, 24), (2.8, 2.15, 1.35), (.34, .48, .60), (.10, .33, .66), (.66, .78, .84), 1 / 2600, .65), truck=((-48, 22), (2.7, 1.95, 1.15), (.30, .36, .36), (.20, .38, .60), (.74, .72, .58), 1 / 900, .5), rv=((0, 9), (2.3, 1.08, .46), (.27, .255, .36), (.20, .24, .52), (.82, .43, .25), 1 / 2000, .85))
SNOW, ROCK, WET = c3(.78, .83, .92), c3(.17, .155, .15), c3(.05, .05, .055)
_T = np.random.default_rng(4)


def noise_tile(n=512):
    r = np.random.default_rng(8); o = 0
    f = np.fft.fftfreq(n) * n; q = np.hypot(*np.meshgrid(f, f)); q[0, 0] = 1; w = np.fft.ifft2(np.fft.fft2(r.normal(size=(n, n))) * q ** -1.15 * np.exp(-(q / (n * .36)) ** 2)).real; k = w.ravel().argsort().argsort().reshape(n, n) / (n * n - 1); return k.astype(np.float32)


def quad(f, near, cull, levels=((.8, 16), (3.2, 60), (12.8, 260), (51.2, 1100), (204.8, 4600))):
    """square cells, small beside the driven line and large far away"""
    from scipy.spatial import cKDTree
    t = cKDTree(near); lo, hi = near.min(0) - levels[-1][1], near.max(0) + levels[-1][1]; c = levels[-1][0]; n = np.ceil((hi - lo) / c).astype(int); gx, gy = np.meshgrid(np.arange(n[0]), np.arange(n[1]), indexing="ij"); cells = np.column_stack([gx.ravel(), gy.ravel()]) * c + lo; V, F, k = [], [], 0
    for i in range(len(levels) - 1, -1, -1):
        c = levels[i][0]; m = cells + c / 2; d = t.query(m)[0] - c * .7; 
        if i: sp = d < levels[i - 1][1]; keep = cells[~sp]; q = cells[sp]; r = int(round(c / levels[i - 1][0])); o = np.stack(np.meshgrid(np.arange(r), np.arange(r), indexing="ij"), -1).reshape(-1, 2) * levels[i - 1][0]; cells = (q[:, None] + o[None]).reshape(-1, 2)
        else: keep = cells
        keep = keep[cull(keep + c / 2)]
        if not len(keep): continue
        v = (keep[:, None] + np.array([[0, 0], [1, 0], [1, 1], [0, 1]]) * c).reshape(-1, 2); z = f(v[:, 0], v[:, 1]); b = np.arange(len(keep))[:, None] * 4 + k; V.append(np.column_stack([v, z])); F += [b + [0, 1, 2], b + [0, 2, 3]]; k += len(v)
    return np.concatenate(V), np.concatenate(F)


def normals(V, F): n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9; return n * np.where(n[:, 2:] < 0, -1, 1)
CONE = np.array([(np.cos(a), np.sin(a)) for a in np.arange(6) * np.pi / 3])
def trees(P, h, rng, green, snow):
    V, F, C = [], [], []; n = len(P); k = 0
    for z0, z1, r in ((.10, .55, .19), (.36, .80, .145), (.62, 1.0, .095)):
        a = rng.uniform(0, 6, n); ca, sa = np.cos(a), np.sin(a); q = np.stack([P[:, None, 0] + h[:, None] * r * (CONE[None, :, 0] * ca[:, None] - CONE[None, :, 1] * sa[:, None]), P[:, None, 1] + h[:, None] * r * (CONE[None, :, 0] * sa[:, None] + CONE[None, :, 1] * ca[:, None]), np.repeat((P[:, 2] + h * z0)[:, None], 6, 1)], -1); top = np.column_stack([P[:, :2], P[:, 2] + h * z1])[:, None]; v = np.concatenate([q, top], 1).reshape(-1, 3); b = np.arange(n)[:, None] * 7 + k
        for j in range(6): F.append(b + [j, (j + 1) % 6, 6]); C.append(green[None] * rng.uniform(.6, 1.35, (n, 1)) * (1 - snow) + SNOW[None] * snow * rng.uniform(.75, 1.05, (n, 1)))
        V.append(v); k += len(v)
    return np.concatenate(V), np.concatenate(F), np.concatenate(C)
def boxes(C, ax, size):
    """C centres (n,3), ax unit directions (n,2), size (x across, y along, z up)"""
    s = np.array([(a, b, c) for a in (-.5, .5) for b in (-.5, .5) for c in (0, 1)]) * size; r = np.column_stack([ax[:, 1], -ax[:, 0]]); v = C[:, None] + np.concatenate([(s[None, :, :1] * r[:, None] + s[None, :, 1:2] * ax[:, None]), np.repeat(s[None, :, 2:], len(C), 0)], -1); q = np.array([(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3)]); f = np.concatenate([q[:, :3], q[:, [0, 2, 3]]]); return v.reshape(-1, 3), (np.arange(len(C))[:, None, None] * 8 + f[None]).reshape(-1, 3)


class Set:
    """everything that stands still in one leg, lit once"""
    def __init__(s, k, plain=False):
        L = s.L = LEGS[k]; s.k = k; kind = L.kind; (az, el), sun, amb, sky, fog, s.dens, s.cloud = LOOK[kind]; a, e = np.radians(az) * -1 + L.ang + (S.pose(L.g0 + L.S, k).ch - L.ang if kind == "rv" else 0), np.radians(el)
        if kind == "rv": u = Rz(L.ang) @ np.r_[S.LK * .8 + S.UP * .6, 0]; a = np.arctan2(-u[0], u[1])
        s.sun = np.array([-np.sin(a) * np.cos(e), np.cos(a) * np.cos(e), np.sin(e)]); s.scol, s.amb, s.sky, s.fog = c3(*sun), c3(*amb), c3(*sky), c3(*fog); s.hz = float(L.off[2] + (L.z.min() if kind != "ski" else 0)); r = np.random.default_rng(20 + k); path = np.column_stack([L.x, L.y])[::60]
        if kind == "sled": path = np.r_[path, [[L.x[-1], S.YE]]]
        if kind == "rv": path = np.r_[path, S.CEN[:2] + 14 * np.column_stack([np.cos(np.arange(0, 6, .5)), np.sin(np.arange(0, 6, .5))])]
        if kind == "ski": path = path[L.t[::60] > S.TS - .6]
        cull = (lambda m: m[:, 1] < S.YE + 60) if kind == "sled" else (lambda m: np.ones(len(m), bool)); V, F = quad(L.ground, path, cull); N = normals(V, F); m = V[F].mean(1); x, y, z = m.T; st = N[:, 2]; n1 = fbm(x / 18 + 3, y / 18, 3)[:, None]; col = np.zeros((len(F), 4), np.float32); col[:, 3] = .55
        rocky = ss(.80, .62, st + .05 * n1[:, 0])[:, None]
        if kind == "bike": base = c3(.33, .235, .095) * (1 + .35 * n1) ; rk = c3(.30, .19, .125); top = ss(150, 260, z)[:, None]; base = base * (1 - top) + SNOW * top
        elif kind in ("car", "sled"): base = SNOW * (1 + .05 * n1); rk = ROCK * 1.1; rocky *= ss(8, 25, np.abs(L.lateral(x, y)) if L.road is not None else 99 + 0 * x)[:, None] if kind == "car" else ss(14, 30, np.abs(x - L.x[np.clip(np.searchsorted(L.y, y), 0, len(L.y) - 1)]))[:, None]; col[:, 3] = .16
        elif kind == "ski": hi = ss(26, 40, z)[:, None] * (y < 0)[:, None]; base = c3(.055, .095, .035) * (1 + .5 * n1); bch = ss(4, 1.5, z)[:, None]; base = base * (1 - bch) + c3(.34, .29, .20) * bch; base = base * (1 - hi) + SNOW * hi; rk = ROCK * 1.35
        elif kind == "truck": base = c3(.075, .10, .030) * (1 + .5 * n1); bch = ss(2.0, 1.2, z)[:, None]; base = base * (1 - bch) + c3(.30, .26, .18) * bch; rk = ROCK; rd = ss(5.2, 3.6, np.abs(L.lateral(x, y)))[:, None]; rut = np.exp(-((np.abs(L.lateral(x, y)) - 1.1) / .5) ** 2)[:, None]; base = base * (1 - rd) + c3(.30, .225, .145) * (1 - .25 * rut) * rd; rd2 = (ss(5.1, 4.4, np.abs(L.lateral(x, y))) * ss(22, 19, y))[:, None]; base = base * (1 - rd2) + c3(.33, .33, .32) * rd2; rocky = rocky * (1 - rd)
        else: q = np.hypot(x - S.CEN[0], y - S.CEN[1]); base = c3(.075, .085, .035) * (1 + .5 * n1); rd = ss(48, 36, q)[:, None]; base = base * (1 - rd) + c3(.115, .105, .10) * rd; rk = ROCK; col[:, 3] = .75
        col[:, :3] = base * (1 - rocky) + rk * (1 + .4 * n1) * rocky; P = [(V, F, col, N)]
        if L.road is not None and kind in ("bike", "car"): P += s.road(L, kind)
        if kind == "ski":     # the concrete boat ramp
            d = np.array([-np.sin(S.ce), np.cos(S.ce)]); q = np.arange(-9, 22, .9); w = np.column_stack([d[1:], -d[:1]]) if 0 else np.array([d[1], -d[0]]); E = np.array([S.xe, S.ye]); v = np.concatenate([np.column_stack([E + d * a + w * b for a in q]).T if 0 else np.column_stack([np.outer(q, d) + E + w * b, np.clip(.115 * (q + 1) - .35, -1.5, 2.3) + .05]) for b in (-4.8, 0, 4.8)]); n = len(q); i = np.arange(n - 1); f = np.concatenate([np.stack([i + a * n, i + 1 + a * n, i + 1 + (a + 1) * n], 1) for a in (0, 1)] + [np.stack([i + a * n, i + 1 + (a + 1) * n, i + (a + 1) * n], 1) for a in (0, 1)]); c = np.tile(c3(.36, .36, .35), (len(f), 1)); c *= np.where((f[:, 0] % n) % 2, .92, 1.)[:, None]; P.append((v, f, np.column_stack([c, np.full(len(f), .5)]), normals(v, f)))
        # trees
        N0 = dict(bike=900, car=3400, sled=2600, ski=9000, truck=11000, rv=6000)[kind]; c = path[r.integers(0, len(path), N0)]; rad = dict(bike=420, car=330, sled=230, ski=700, truck=190, rv=420)[kind] * r.random(N0) ** .7; an = r.uniform(0, 6.28, N0); x, y = c[:, 0] + rad * np.cos(an), c[:, 1] + rad * np.sin(an); z = L.ground(x, y); g = np.hypot(L.ground(x + 1, y) - L.ground(x - 1, y), L.ground(x, y + 1) - L.ground(x, y - 1)) / 2; from scipy.spatial import cKDTree; dp = cKDTree(np.column_stack([L.x, L.y])[::20]).query(np.column_stack([x, y]))[0]; ok = (g < 1.0) & (dp > dict(bike=13, car=10, sled=6.5, ski=30, truck=6.5, rv=40)[kind]) & (vnoise(x / 40, y / 40) > -.25)
        if L.road is not None: ok &= np.abs(L.lateral(x, y)) > dict(bike=12, car=10, truck=6.5, rv=6)[kind]
        if kind == "sled": ok &= (y < S.YE - 12) & (y > 8)
        if kind == "ski": ok &= (z > 1.8) & (y > -28)
        if kind == "truck": ok &= z > 1.6
        if kind == "rv": ok &= (np.hypot(x - S.CEN[0], y - S.CEN[1]) > 47) & (z > -.9)
        x, y, z = x[ok], y[ok], z[ok]; v, f, c = trees(np.column_stack([x, y, z - .3]), r.uniform(5, 15, len(x)) * dict(bike=.7, car=.9, sled=.8).get(kind, 1.1), r, dict(bike=c3(.10, .10, .035)).get(kind, c3(.030, .062, .028)), dict(car=.42, sled=.55).get(kind, 0)); P.append((v, f, np.column_stack([c, np.full(len(c), .5)]), normals(v, f) * [1, 1, .6] + [0, 0, .2])); s.treebase = np.column_stack([x, y, z])
        off = 0; VV, FF, CC, NN = [], [], [], []
        for v, f, c, n in P: VV.append(v); FF.append(f + off); CC.append(c); NN.append(n); off += len(v)
        V, F, C, N = np.concatenate(VV), np.concatenate(FF).astype(np.int32), np.concatenate(CC).astype(np.float32), np.concatenate(NN) @ Rz(L.ang).T; l = np.clip(N @ s.sun, 0, 1)[:, None]; up = (.55 + .45 * N[:, 2])[:, None]; snowy = (C[:, :3].min(1) > .5)[:, None]; C[:, :3] *= (s.amb * up + s.scol * l * .62) * np.where(snowy, .86, 1); s.V, s.F, s.C = to_world(L, V).astype(np.float32), F, C
        s.level = dict(ski=0.0, truck=0.0, rv=-1.3).get(kind)
        if s.level is not None or kind == "sled": s.water()
    def road(s, L, kind):
        R, T = L.road, L.rt; n = len(R); P = []; r = np.column_stack([T[:, 1], -T[:, 0]]); z = 0 * R[:, 0]; i = np.arange(n - 1)
        def strip(a, b, h, col, det, sel=None):
            v = np.concatenate([np.column_stack([R + r * a, z + h]), np.column_stack([R + r * b, z + h])]); j = i if sel is None else i[sel(i)]; f = np.concatenate([np.stack([j, j + 1, j + 1 + n], 1), np.stack([j, j + 1 + n, j + n], 1)]); c = np.tile(c3(*col, det), (len(f), 1)); P.append((v, f, c, np.tile([0, 0, 1.], (len(f), 1))))
        g = (.072, .068, .068) if kind == "bike" else (.085, .092, .105)
        for a in np.arange(-4.7, 4.69, .94): k = 1 - .18 * np.exp(-((abs(a + .47) - 1.9) / .6) ** 2); strip(a, a + .94, .0, tuple(np.array(g) * k), .8)
        w = (.78, .76, .70); strip(-4.25, -4.10, .035, w, .3); strip(4.10, 4.25, .035, w, .3); strip(-.17, -.05, .035, (.85, .52, .06), .3); strip(.05, .17, .035, (.85, .52, .06), .3)
        if kind == "bike":       # guard rail on the drop side, marker posts on the other
            j = np.arange(0, n, 3); v, f = boxes(np.column_stack([R[j] + r[j] * 5.6, z[j] - .1]), T[j], (.12, .12, .85)); P.append((v, f, np.tile(c3(.30, .29, .28, .2), (len(f), 1)), normals(v, f)))
            for h0, h1, c in ((.48, .60, .50), (.60, .68, .30), (.68, .80, .52)): v = np.concatenate([np.column_stack([R + r * 5.5, z + h0]), np.column_stack([R + r * 5.5, z + h1])]); f = np.concatenate([np.stack([i, i + 1, i + 1 + n], 1), np.stack([i, i + 1 + n, i + n], 1)]); P.append((v, f, np.tile(c3(c, c, c, .1), (len(f), 1)), np.column_stack([-r[f[:, 0] % n], np.full(len(f), .4)])))
            j = np.arange(0, n, 14); v, f = boxes(np.column_stack([R[j] - r[j] * 5.3, z[j] - .1]), T[j], (.10, .10, 1.0)); P.append((v, f, np.tile(c3(.8, .78, .74, .1), (len(f), 1)), normals(v, f)))
        else: j = np.arange(0, n, 12); j = j[np.hypot(R[j, 0] - L.x[-1], R[j, 1] - L.y[-1]) > 13]; v, f = boxes(np.concatenate([np.column_stack([R[j] + r[j] * 6.1 * q, z[j] + .9]) for q in (-1, 1)]), np.concatenate([T[j]] * 2), (.07, .07, 1.7)); P.append((v, f, np.tile(c3(.75, .16, .03, .1), (len(f), 1)), normals(v, f)))
        return P
    def water(s):
        """a sheet that ripples; fine near the action"""
        W = LEGS[3] if s.k == 2 else s.L; lv = 0.0 if s.k == 2 else s.level; near = np.column_stack([W.x, W.y])[::60] if s.k != 5 else np.array([S.CEN[:2] + S.LK * a for a in (40, 60, 90)]); near = near[W.t[::60] > S.TS - .5] if W is LEGS[3] else near[:14]; near = np.r_[near, [to_local(W, S.camera(q, q.t0 + x * q.dur, 'wide')[0])[:2] for q in S.SHOTS if q.name in ('Splash', 'Carve') for x in (0, .5, .95)]] if s.k == 3 else near; V, F = quad(lambda x, y: 0 * x + lv, near, lambda m: np.ones(len(m), bool), ((.4, 7), (.8, 16), (1.6, 42), (3.2, 100), (6.4, 210), (25.6, 800), (102.4, 5200))); g = W.ground(V[:, 0], V[:, 1]); wet = (g[F].min(1) < lv + .4) if s.k != 2 else np.ones(len(F), bool); F = F[wet]; u = np.unique(F); m = np.full(len(V), -1); m[u] = np.arange(len(u)); s.wl, s.wv, s.wf = W, V[u], m[F].astype(np.int32); from scipy.spatial import cKDTree; q = cKDTree(near).query(s.wv[:, :2])[0]; s.wa = .22 * ss(500, 60, q) + .03
        s.wd = s.wv[s.wf].mean(1); s.shallow = ss(-3.5, 0, W.ground(s.wd[:, 0], s.wd[:, 1]) - lv)[:, None] if s.k != 2 else 0 * s.wd[:, :1]
    def sea(s, q, cam):
        """water triangles for ride time q"""
        v = s.wv.copy(); x, y = v[:, 0], v[:, 1]; z = sum(a * np.sin(x * kx + y * ky + w * q + p) for a, kx, ky, w, p in ((.42, .11, .07, 1.1, 0), (.30, -.10, .21, 1.6, 1), (.22, .33, .16, 2.2, 2), (.16, -.42, .38, 2.9, 3), (.12, .75, -.52, 3.8, 4), (.10, .5, 1.1, 4.6, 5))); v[:, 2] += z * s.wa * 1.1; foam = 0 * s.wd[:, 0]
        if s.wl is LEGS[3] and q > LEGS[3].g0 + S.TS + .01: 
            L = s.wl; u = q - L.g0; i = np.arange(int(S.TS / S.DS), min(len(L.t) - 1, int(u / S.DS)) + 1, 10); p = np.column_stack([L.x[i], L.y[i]]); near = (np.abs(s.wd[:, 0] - p[-1, 0]) < 90) & (np.abs(s.wd[:, 1] - p[-1, 1]) < 110); d2 = ((s.wd[near, None, :2] - p[None]) ** 2).sum(2); j = d2.argmin(1); age = u - L.t[i][j]; d = np.sqrt(d2[np.arange(len(j)), j]); wd = .7 + 1.1 * np.sqrt(np.maximum(age, 0)); foam[near] = np.clip(np.exp(-(d / wd) ** 2) * np.exp(-age / 2.6) * 1.5, 0, 1); a = u - S.TS; r = np.hypot(s.wd[:, 0] - L.x[i[0]], s.wd[:, 1] - L.y[i[0]]); foam = np.maximum(foam, np.exp(-((r - 1.5 - 5.2 * a) / (.8 + 1.1 * a)) ** 2) * np.exp(-a / .8)); rv = np.hypot(x - L.x[i[0]], y - L.y[i[0]]); v[:, 2] += .34 * float(S.ss(0, .25, a)) * np.exp(-((rv - 1.5 - 5.2 * a) / (1.0 + .8 * a)) ** 2) * np.exp(-a / .7)
        V = to_world(s.wl, v); N = normals(V, s.wf); c = V[s.wf[:, 0]]; e = cam - c; e /= np.linalg.norm(e, axis=1, keepdims=True); cs = np.clip((e * N).sum(1), 0, 1); fr = (.03 + .97 * (1 - cs) ** 4.2)[:, None]; R = 2 * (e * N).sum(1, keepdims=True) * N - e; k = (1 - np.exp(-np.maximum(R[:, 2:], 0) * 5.2)); refl = s.fog * (1 - k) + s.sky * k; g = np.clip(R @ s.sun, 0, 1)[:, None]; glit = s.scol * (g ** 90 * 2.6 + g ** 9 * .22); deep = np.array([.010, .075, .095]) * (1 - s.shallow) + np.array([.05, .20, .18]) * s.shallow; C = deep * (s.amb + .5 * s.scol * max(s.sun[2], .2)) * (1 - fr) + refl * fr * .92 + glit; C = C * (1 - foam[:, None]) + (s.amb * .8 + s.scol * .42) * foam[:, None]; return V.astype(np.float32), s.wf, np.column_stack([C, .10 + .35 * foam]).astype(np.float32)


class Sheet:
    """one net of wire that is leg k's land, then leg k+1's"""
    def __init__(s, k):
        a, b = LEGS[k], LEGS[k + 1]; s.c = S.pose(a.g0 + a.S, k).p; r = np.random.default_rng(k); g = np.cumsum(np.r_[0, 1.15 * 1.040 ** np.arange(92)]); g = np.r_[-g[:0:-1], g]; X, Y = np.meshgrid(g, g, indexing="ij"); st = np.gradient(g); j = ss(3, 50, np.hypot(X, Y)) * .30; X = X + j * st[:, None] * r.normal(0, .6, X.shape) + s.c[0]; Y = Y + j * st[None] * r.normal(0, .6, X.shape) + s.c[1]; s.X, s.Y = X.ravel(), Y.ravel(); P = np.column_stack([s.X, s.Y, 0 * s.X])
        def land(L): q = to_local(L, P); z = L.ground(q[:, 0], q[:, 1]); lv = dict(ski=0.0, truck=0.0, rv=-1.3).get(L.kind); z = np.maximum(z, lv) if lv is not None else z; return np.clip(z, -95, 400) + L.off[2], (z <= lv + .01) if lv is not None else 0 * z > 1
        (s.a, _), (s.b, s.lake) = land(a), land(b); n = X.shape; i = np.arange(X.size).reshape(n); p, q, u, v = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel(); s.tri = np.concatenate([np.stack([p, q, u], 1), np.stack([p, u, v], 1)]).astype(np.int32); s.ed = np.concatenate([np.stack([i[:-1].ravel(), i[1:].ravel()], 1), np.stack([i[:, :-1].ravel(), i[:, 1:].ravel()], 1), np.stack([p, u], 1)[r.random(len(p)) < .55]]).astype(np.int32); s.er = r.random(len(s.ed)); s.rn = r.random(len(s.X)); s.q = np.hypot(s.X - s.c[0], s.Y - s.c[1])
    def at(s, tau, c=None):
        q = s.q; u = (tau - .30 - .115 * np.log1p(q / 9)) / .50 + .10 * (s.rn - .5); k = np.clip(u, 0, 1); e = k ** 3 * (k * (6 * k - 15) + 10); m = np.maximum(u - .8, 0); z = s.a + (s.b - s.a) * e + np.exp(-m * 3.2) * np.sin(m * 9) * (1.2 + .02 * np.minimum(q, 400)); sh = np.exp(-((q - 2 - 46 * tau) / (2.5 + 7 * tau)) ** 2) * np.exp(-tau / .5) * 2.4; return np.column_stack([s.X, s.Y, z + sh]), (np.exp(-((u - .5) / .30) ** 2) + sh * .35).astype(np.float32)
