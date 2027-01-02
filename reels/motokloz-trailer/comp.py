"""
Puts the finished film together: ray-traced plates, haze, smoke, snow and water, the blue wire world with its strokes of light, titles, logo and grade.
  python comp.py MODELS PLATES OUTDIR wide|phone frames...      frames: a:b or a:b:step or single; plates may be rendered at any size
Motion, cameras, effects timing and title timing all come from the approved cut (story.py, fx.py, roughcut.py).
"""
import sys, os, math, time
import numpy as np, cv2, numba as nb, OpenEXR; from scipy import ndimage
import roughcut as RC, story as S, sets, fx; np.seterr(over='ignore')
from draw import solids, wires
from roughcut import ss, cs, logo, gauge, words, paste, wirefade, T, ICE, HOT, ORANGE
from story import LEGS, FPS, pose, camera, shot_at, JOLT, Rz, to_local
SIZE = dict(wide=(1920, 804), phone=(1080, 1920)); K0 = 1.5; RC.SIZE = SIZE; RC.S_GAUGE = {f: RC.S_GAUGE[f] * K0 for f in SIZE}; S_GAUGE = RC.S_GAUGE
EXPO = dict(bike=1.0, car=.80, sled=.61, ski=.92, truck=1.18, rv=.98); DENS = dict(bike=1 / 9000, car=1 / 16000, sled=1 / 26000, ski=1 / 18000, truck=1 / 15000, rv=1 / 20000)
GRADE = dict(bike=((-.012, .002, .012), (.020, .004, -.016)), car=((-.012, .004, .020), (.014, .004, -.008)), sled=((-.012, .004, .022), (.012, .004, -.006)), ski=((-.014, .006, .012), (.018, .005, -.014)), truck=((-.010, .006, .006), (.020, .006, -.016)), rv=((-.006, .003, .008), (.018, .006, -.016)))


def load(p):
    if not os.path.exists(p): raise FileNotFoundError(p)
    k = {}
    with OpenEXR.File(p) as f:
        for i in range(len(f.parts)): k.update({n: c.pixels for n, c in f.channels(i).items()})
    g = lambda s: next(v for n, v in k.items() if s in n); soft = lambda m: cv2.GaussianBlur(cv2.medianBlur(m.astype(np.float32), 5), (0, 0), .8); o = lambda v: (v[..., 0] if v.ndim == 3 else v).astype(np.float32); return np.maximum(g("Combined")[..., :3].astype(np.float32), 0), cv2.medianBlur(np.minimum(o(g("Depth")), 30000).astype(np.float32), 5), np.clip(soft(o(g("Mist"))), 0, 1), np.clip(o(g("veh")), 0, 1)


@nb.njit(cache=True, fastmath=True)
def puffs(X, Y, D, R, A, lo, hi, V, ang, SP, Z, I, sx, sy):
    """soft lit sprites, far to near: I holds colour and, in the 4th channel, how much of the picture still shows"""
    h, w = Z.shape; n = SP.shape[1]; n2 = n / 2
    for i in range(len(X)):
        r = R[i]
        if r < .35: continue
        x0, x1, y0, y1 = max(0, int(X[i] - r)), min(w - 1, int(X[i] + r) + 1), max(0, int(Y[i] - r)), min(h - 1, int(Y[i] + r) + 1); c, s = math.cos(ang[i]), math.sin(ang[i]); k = i % SP.shape[0]
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                u, v = (x + .5 - X[i]) / r, (y + .5 - Y[i]) / r; q = u * u + v * v
                if q >= 1: continue
                z = (Z[y, x] - D[i]) / V[i] + .5
                if z <= 0: continue
                a, b = (u * c - v * s) * .70, (u * s + v * c) * .70; fx_, fy_ = a * n2 + n2 - .5, b * n2 + n2 - .5; i0, j0 = int(fx_), int(fy_); f, g = fx_ - i0, fy_ - j0; i1, j1 = min(i0 + 1, n - 1), min(j0 + 1, n - 1); t = (SP[k, j0, i0] * (1 - f) + SP[k, j0, i1] * f) * (1 - g) + (SP[k, j1, i0] * (1 - f) + SP[k, j1, i1] * f) * g
                al = min(1., A[i] * t * (1 - q) ** 1.5 * 1.8 * min(1., z)); l = min(1., max(0., .52 + .46 * (u * sx - v * sy) + .55 * (t - .5)))
                for m in range(3): I[y, x, m] = I[y, x, m] * (1 - al) + (lo[i, m] * (1 - l) + hi[i, m] * l) * al
                I[y, x, 3] *= 1 - al


class Place:
    """light and haze of one leg, read from its own sky"""
    def __init__(s, d, k):
        import world_light as WL
        L = LEGS[k]; kind = L.kind; s.sun = Rz(L.ang) @ WL.sunlight(kind); e, c = WL.SUN[kind]; P = cv2.resize(RC_exr(f"{d}/sky_{kind}.exr"), (500, 250), interpolation=cv2.INTER_AREA); el = np.radians(90 - (np.arange(250) + .5) * .72); up = el > 0; w = np.sin(el[up]) * np.cos(el[up]); x = EXPO[kind]
        s.amb = (P[up] * w[:, None, None]).sum((0, 1)) / (w.sum() * 500) * x * .95; s.scol = np.array(c) * e / math.pi * x; hz = P[(el > .01) & (el < .13)].mean(0); hz = np.concatenate([hz] * 3); hz = cv2.GaussianBlur(hz[None], (0, 0), 22)[0][500:1000]; s.hz = hz * x; s.ang = L.ang; s.x = x; s.dens = DENS[kind]; s.kind = kind; s.hi = (s.amb * .75 + s.scol * .62); s.lo = s.amb * .80
    def haze(s, C, m, Z, ray):
        """m: mist pass (0 near, 1 open sky, averaged over the exposure), Z: first-hit distance. The two together say how much of each pixel is sky."""
        h, w = Z.shape; z = cv2.resize(Z, (w // 2, h // 2), interpolation=cv2.INTER_NEAREST); bad = z > 20000; sk = bad.astype(np.float32)
        if bad.any() and not bad.all(): k = ndimage.distance_transform_edt(bad, return_distances=False, return_indices=True); z = z[k[0], k[1]]
        D = cv2.resize(cv2.GaussianBlur(np.sqrt(np.clip(z / 9000, 0, 3)).astype(np.float32), (0, 0), 1.5), (w, h)); g = np.minimum(D, .95); far = ss(.74, .88, D); sk = cv2.resize(cv2.GaussianBlur(sk, (0, 0), 1.2), (w, h)); p = cv2.GaussianBlur(ss(.30, .97, (m - g) / (1 - g)).astype(np.float32), (0, 0), 1.6); p = (p * (1 - far) + sk * far)[..., None]; l = ray @ Rz(s.ang); az = np.arctan2(l[..., 0], l[..., 1]); f = s.hz[s.col(az) % 500]; cs_ = np.clip(ray @ s.sun, 0, 1)[..., None]; f = f * .92 + s.scol * (cs_ ** 8 * .05 + cs_ ** 40 * .10); e = (1 - np.exp(-9000 * D * D * s.dens))[..., None] * (1 - p) + p * .26 * np.exp(-np.maximum(ray[..., 2:], 0) / .035); f = f * np.float32([.010, .013, .020]) if getattr(s, 'night', 0) else f; s.sky = p[..., 0]; return (C * (1 - e) + f * e).astype(np.float32)
    def col(s, az): return ((.25 + az / (2 * np.pi)) * 500).astype(int)
def RC_exr(p):
    with OpenEXR.File(p) as f: c = f.channels(); v = c.get("RGB") or c.get("RGBA") or next(iter(c.values())); return v.pixels[..., :3].astype(np.float32)


class Final(RC.Film):
    def __init__(s, models, plates):
        super().__init__(models); s.md, s.pl = models, plates; s.Pl = {}; n = 128; y, x = np.mgrid[0:n, 0:n] / (n - 1) * 2 - 1; q = np.hypot(x, y); o = []
        for i in range(12): b = cv2.resize(T[(i * 41) % 420:(i * 41) % 420 + 56, (i * 97) % 420:(i * 97) % 420 + 56], (n, n), interpolation=cv2.INTER_CUBIC); f = cv2.resize(T[(i * 67) % 380:(i * 67) % 380 + 128, (i * 31) % 380:(i * 31) % 380 + 128], (n, n)); o.append(np.clip((.94 - q) * 1.25 + (b * .75 + f * .22 - .50) * 1.7, 0, 1) ** 1.25 * np.clip(.55 + .8 * (b * .7 + f * .3), 0, 1))
        s.sp = np.stack(o).astype(np.float32)
    def place(s, k): return s.Pl.get(k) or s.Pl.setdefault(k, Place(s.md, k))
    def plate(s, fmt, i, k, W, H, ray):
        s.place(k).night = bool(shot_at(i / FPS).k.get('night'))
        p = f"{s.pl}/{fmt}_{i:04d}_{k}.exr"; C, Z, d, v = load(p); up = lambda a, m: a if a.shape[:2] == (H, W) else cv2.resize(a, (W, H), interpolation=m); C = np.maximum(up(C, cv2.INTER_CUBIC), 0) * s.place(k).x; Z = up(Z, cv2.INTER_NEAREST); d = up(d, cv2.INTER_LINEAR); v = up(v, cv2.INTER_LINEAR); C = s.place(k).haze(C, d, Z, ray); return C, np.where(Z > 20000, 1e9, Z).astype(np.float32), v, s.place(k).sky.astype(np.float32)

    def frame(s, i, fmt):
        W, H = SIZE[fmt]; t = i / FPS; sh = shot_at(t)
        if sh.card: return finish(None, sh, t, fmt, i, None, None)
        tau = t - sh.t0; cam_ = lambda x: (lambda c: (c[0], c[1], c[2] * K0))(camera(sh, x, fmt)); q = float(sh.q(tau)); o = pose(q); J = S.jolt_at(sh, tau); final = sh.mode == "final"; p, R, f = cam_(t + .25 / FPS); cam = (p, R, f, W / 2, H / 2)
        X, Y = np.meshgrid((np.arange(W) + .5 - W / 2) / f, (H / 2 - np.arange(H) - .5) / f); ry = (X[..., None] * R[:, 0] + Y[..., None] * R[:, 1] - R[:, 2]).astype(np.float32); nr = np.linalg.norm(ry, axis=-1, keepdims=True); ray = ry / nr
        if J is None: C, Z, s.v, dd = s.plate(fmt, i, o.k, W, H, ray); pl = s.place(o.k)
        else: C, Z, dd, pl = s.jolt(sh, i, fmt, t, J, ry, ray, W, H, cam_, o)
        # light drawn by hand: strokes, sparks, the logo's arc and needle
        n = 10 if J else 6 if final else 1; G = np.zeros((H, W, 3), np.float32); Co = 0; Ao = 0
        for j in range(n):
            tj = min(t + (j + .5) / n * .5 / FPS, sh.t1 - 1e-4); pj, Rj, fj = cam_(tj); jx, jy = ((0, 0), (.33, -.25), (-.3, .3), (-.12, -.38), (.4, .2), (-.4, -.1))[j % 6]; cj = (pj, Rj, fj, W / 2 + jx, H / 2 + jy); x = tj - sh.t0; qj = float(sh.q(min(x, sh.dur))); oj = pose(qj); L = []; g = np.zeros((H, W, 3), np.float32)
            if J: L += s.lines(J[0], x - next(b for a, b in sh.jolt if a == J[0]), cj, oj)
            if final and qj > LEGS[5].g0: Z2 = Z.copy(); C2 = np.zeros((H, W, 4), np.float32); s.formation(qj, cj, Z2, C2, g, L); m = Z2 < Z - 1e-4; Co = Co + C2[..., :3] * m[..., None] / n; Ao = Ao + m / n
            for a1, a2, cc, wd in L: wires(a1, a2, cc, wd * 1.35, *cj[2:], Z, g, .05, .01)
            G += g / n
        # sparks: one clean streak each, from where the shutter opens to where it closes
        te = min(t + .5 / FPS, sh.t1 - 1e-4); c0, c1 = ((lambda c: (c[0], c[1], c[2], W / 2, H / 2))(cam_(y)) for y in (t, te)); q0, q1 = float(sh.q(tau)), float(sh.q(min(te - sh.t0, sh.dur))); a1, a2, h, kd = fx.sparks_at(s.Kk, q1, max(.006, q1 - q0 + .008))
        if len(h): cc = np.array([[3.4, 1.45, .34], [.26, .29, .33], [.0, .0, .0]], np.float32)[kd] * h[:, None]; cc[kd == 1] *= 0 if o.kind == "ski" else 1; k = kd < 2; wires(cs(a1[k].astype(np.float32), c0), cs(a2[k].astype(np.float32), c1), cc[k].astype(np.float32), np.array([2.3, 1.9, 0], np.float32)[kd[k]], *c1[2:], Z, G, .05, .01)
        if final: a = np.asarray(Ao, np.float32)[..., None] * np.ones((1, 1, 1), np.float32); C = C * (1 - a * .93) + Co * .93
        C = C + G; C = s.smoke(C, Z, sh, t, q, cam, W, H, pl, s.v); return finish(C, sh, t, fmt, i, pl, (ray, dd, cam))

    def lines(s, i, a, cam, o):
        a -= S.WAIT
        if a <= 0 or a > 1.75: return []
        st = s.strokes(LEGS[i].kind, LEGS[i + 1].kind, i); x, u, e, b = st.at(a); x2 = st.at(a + .02)[0]; hh = (st.ha * (1 - e)[:, None] + st.hb * e[:, None]) * (1 - b)[:, None] + (x2 - x) * (.75 * b)[:, None]; fade = np.exp(-np.maximum(a - st.t0 - st.du, 0) / .07); hot = np.clip(b * .25 + st.hot * .7, 0, 1); cc = (ORANGE * (1 - hot)[:, None] + HOT * hot[:, None]) * (st.br * fade * np.where(u > 0, 1, .0) * (.20 + .20 * b) * np.where(b > .97, .45, 1))[:, None]; return [(cs(((x - hh) @ o.R.T + o.p).astype(np.float32), cam), cs(((x + hh) @ o.R.T + o.p).astype(np.float32), cam), cc.astype(np.float32), (1.2 + .8 * b * st.br).astype(np.float32))]

    def jolt(s, sh, i, fmt, t, J, ry, ray, W, H, cam_, o):
        """old place -> wire world -> new place, spreading from the point of impact"""
        k, a = J; tj = t - sh.t0 - a; c = pose(JOLT[k] - 1e-4).p; w = float(ss(.2, 1.2, a)); c = c * (1 - w) + o.p * w + [0, 0, .4]; A = s.plate(fmt, i, k, W, H, ray) if a < S.GONE else None; B = s.plate(fmt, i, k + 1, W, H, ray) if a > .76 + S.WAIT else None; p = cam_(t + .25 / FPS)[0]
        nz = cv2.remap(np.pad(T, ((0, 1), (0, 1)), 'wrap').astype(np.float32), ((ray[..., 1] * 250 + ray[..., 2] * 330) % 512).astype(np.float32), ((ray[..., 0] * 330) % 512).astype(np.float32), cv2.INTER_LINEAR)
        def dist(Z, far=2600.): return np.linalg.norm(ry * np.minimum(Z, far)[..., None] + (p - c).astype(np.float32), axis=-1) * (.78 + .44 * nz)
        dA, dB = dist(A[1], 240.) if A else None, dist(B[1], 260.) if B else None
        if A:      # the sky goes too: the wave climbs it from the horizon up, in about a quarter of a second, instead of all at once
            up = np.clip(ray[..., 2] / np.linalg.norm(ray, axis=-1), 0, 1); dA = np.where(A[1] > 2500, np.exp(math.log(70) + (math.log(2200) - math.log(70)) * np.clip(up / max(float(up.max()), .05), 0, 1) ** .8) * (.55 + .9 * nz), dA).astype(np.float32)
        n = 16; out = 0; Zk = None
        for j in range(n):
            tt = t + (j + .5) / n * .5 / FPS; x = tt - sh.t0 - tj; cj = cam_(tt); jx, jy = (((j * 7) % 16) / 16 - .47, j / 16 - .47); r1 = 1.1 * math.exp(min(max(x - .02, 0) * S.WAVE, 30)); r2 = math.exp((x - 1.08 - S.WAIT) * 7.5) if x > 1.0 + S.WAIT else 0.0
            if r2 < 3400: Z, C = s.wire(k, x * 1.08 / (1.08 + S.WAIT), (*cj, W / 2 + jx, H / 2 + jy), W, H, tt, pose(float(sh.q(min(tt - sh.t0, sh.dur)))).p)
            else: Z, C = B[1].copy(), B[0]
            edge = lambda d, r: (np.exp(-(np.log(np.maximum(d, .01) / r) / .085) ** 2) * .9)[..., None] * ICE
            soft = lambda d, r: cv2.GaussianBlur(ss(-.03, .03, np.log(np.maximum(d, .01) / r)).astype(np.float32), (0, 0), 1.3)
            if A and r1 < 3200: m = soft(dA, r1); Z = np.where(m > .5, A[1], Z); m = m[..., None]; C = A[0] * m + C * (1 - m) + edge(dA, r1)
            if B and r2 > 0: m = 1 - soft(dB, r2); Z = np.where(m > .5, B[1], Z); m = m[..., None]; C = B[0] * m + C * (1 - m) + (edge(dB, r2) if r2 < 3200 else 0)
            out = out + C / n; Zk = Z if j == n // 2 else Zk
        s.v = np.zeros((H, W), np.float32)
        for q in (A, B):
            if q: s.v = np.maximum(s.v, q[2]); v = ss(.20, .92, q[2])[..., None].astype(np.float32); out = out * (1 - v) + q[0] * v; Zk = np.where(q[2] > .5, q[1], Zk)
        d = B[3] if B and a > 1.5 + S.WAIT else A[3] if A and a < .3 else None; return out.astype(np.float32), Zk.astype(np.float32), d, s.place(k + 1 if a > .6 + S.WAIT else k)

    def smoke(s, C, Z, sh, t, q, cam, W, H, pl, veh):
        p, r, a, col, an, born = fx.puffs_at(s.P, q); night = sh.k.get("night")
        for k, tj in sh.jolt: a = np.where(born < JOLT[k] + .07, a * (1 - float(ss(.12, .40, t - sh.t0 - tj))), a * (.5 if k == 0 else 1)) if k < 5 else a
        if not len(p) or night: return C
        hot_ = float(1 - ss(2.0, 2.8, q - LEGS[1].g0))      # the burnout makes the thickest smoke
        Q = cs(p.astype(np.float32), cam); d = Q[:, 2]; a = a * (.07 + .35 * ss(1.8, 4.2, np.linalg.norm(p - pose(q).p, axis=1))) * np.where(d < np.linalg.norm(pose(q).p - cam[0]), .35, 1) if pl.kind == 'ski' else a * np.where(d < np.linalg.norm(pose(q).p - cam[0]) + 1, .45 + .55 * hot_, .85 + .75 * hot_) if pl.kind == 'car' else a * np.where(d < np.linalg.norm(pose(q).p - cam[0]) + .8, .45, .9) if pl.kind == 'truck' else a * np.where(d < np.linalg.norm(pose(q).p - cam[0]) + .6, .30, 1) if pl.kind == 'sled' else a; f = cam[2] / 2; w, h = W // 2, H // 2; x, y = w / 2 + f * Q[:, 0] / d, h / 2 - f * Q[:, 1] / d; rr = f * r / np.maximum(d, .05); big = rr > 330; rr = np.minimum(rr, 330); ok = (d > .35) & (x > -rr) & (x < w + rr) & (y > -rr) & (y < h + rr); a = a * wirefade(sh, t) * ss(.3, 1.6, d) * np.where(big, .5 + .3 * hot_ * (pl.kind == 'car'), 1); u = np.nonzero(ok)[0][np.argsort(-d[ok])]
        if not len(u): return C
        sv = pl.sun @ cam[1]; n = math.hypot(sv[0], sv[1]) + 1e-6; fwd = max(0., -sv[2]); hi = pl.hi * (1 + .9 * fwd ** 3); z2 = cv2.resize(Z, (w, h), interpolation=cv2.INTER_NEAREST); v2 = cv2.resize(veh, (w, h), interpolation=cv2.INTER_AREA); out = 0; has = v2.max() > .6; fg = None
        if pl.kind == 'truck' and (sh.name.startswith('Two wheels') or sh.mode == 'take' and q > LEGS[4].g0 + 5.9): fg = (z2 < .9 * np.linalg.norm(pose(q).p - cam[0])) & (v2 < .05); fg = cv2.morphologyEx(fg.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)) > 0; fs = cv2.resize(cv2.GaussianBlur(fg.astype(np.float32), (0, 0), 7), (W, H), interpolation=cv2.INTER_LINEAR)[..., None]      # blurred grass in front of the dust
        for on in ((False, True) if has else (False,)):
            zz = z2; bad = (v2 < .85) if on else (cv2.dilate(v2, np.ones((5, 5), np.uint8)) > .05)
            if fg is not None and not on: bad = bad | (cv2.dilate(fg.astype(np.uint8), np.ones((25, 25), np.uint8)) > 0)
            if (has or fg is not None) and (~bad).any(): k = ndimage.distance_transform_edt(bad, return_distances=False, return_indices=True); zz = z2[k[0], k[1]]
            if on: zz = np.exp(cv2.GaussianBlur(np.log(np.clip(cv2.erode(zz.astype(np.float32), np.ones((max(3, h // 22),) * 2, np.uint8)), .05, 3e4)), (0, 0), 2.5)).astype(np.float32)      # no smoke between the spokes
            if not on: zz = np.exp(cv2.GaussianBlur(np.log(np.clip(zz, .05, 3e4)), (0, 0), 2.0)).astype(np.float32)
            I = np.zeros((h, w, 4), np.float32); I[..., 3] = 1; puffs(x[u], y[u], d[u], rr[u], a[u], col[u] * pl.lo, col[u] * hi, np.maximum(r[u] * .9, .25), an[u], s.sp, zz, I, sv[0] / n * min(1, n * 1.4), sv[1] / n * min(1, n * 1.4)); I = cv2.resize(I, (W, H), interpolation=cv2.INTER_LINEAR); I = I if fg is None else I * (1 - fs) + np.float32([0, 0, 0, 1]) * fs; out = out + I * ((veh if on else 1 - veh)[..., None] if has else 1)
        I = out; return C * I[..., 3:] + I[..., :3]


# ------------------------------------------------------------------ grade, titles, logo
def aces(C): return np.clip(C * (2.51 * C + .03) / (C * (2.43 * C + .59) + .14), 0, 1)
def srgb(a): return np.where(a < .0031308, 12.92 * a, 1.055 * np.maximum(a, 1e-9) ** (1 / 2.4) - .055)
def finish(C, sh, t, fmt, i, pl, geo):
    W, H = SIZE[fmt]; tau = t - sh.t0; r = np.random.default_rng(i); dark = np.float32([.0035, .0036, .0042])
    if sh.card == "LOGO":
        l = logo(); C = np.zeros((H, W, 3), np.float32) + dark; e = float(ss(.10, .85, tau)); pxm = S_GAUGE[fmt]; s0 = pxm * S.RAD / (76 * l["k"]); s1 = W * (.56 if fmt == "wide" else .86) / l["A"].shape[1]; sc = s0 * (s1 / s0) ** e; x = W / 2 + e * (l["gx"] + l["c"][0]) * s1; y = H / 2 + (1 - e) * pxm * .85 + e * (-.055 * H if fmt == "wide" else -.03 * H) + l["c"][1] * sc; C = gauge(C, sc, x, y); w = float(ss(.55, 1.15, tau)); R = paste(C, l["rest"], W / 2, H / 2 - (.055 * H if fmt == "wide" else .03 * H), s1); m = np.clip((w * 1.25 - np.abs(np.arange(W) - W / 2 - l["gx"] * s1) / (W * .62)) * 9, 0, 1)[None, :, None].astype(np.float32); C = C * (1 - R[..., 3:] * m) + R[..., :3] * m; a = float(ss(1.25, 1.75, tau)); C = C + words("Find your next ride.", W, H, 60 if fmt == "wide" else 69, .5 + (.13 if fmt == "wide" else .045), .01)[..., None] * a * .92; C *= float(1 - ss(3.6, 3.98, tau)); a = np.clip(C, 0, 1)
    elif sh.card:
        z = 1 + .035 * tau / sh.dur; M = words(sh.card, W, H, 111 if fmt == "wide" else 126, .5, .16); M = cv2.warpAffine(M, np.float32([[z, 0, W / 2 * (1 - z)], [0, z, H / 2 * (1 - z)]]), (W, H)); x = (np.arange(W) / W - .5)[None]; sweep = .80 + .55 * np.exp(-((x - (-.55 + 1.25 * tau / sh.dur)) / .13) ** 2); C = np.zeros((H, W, 3), np.float32) + (M * sweep)[..., None] * np.float32([.95, .95, .95]) * float(ss(0, .05, tau)); g = cv2.GaussianBlur(C, (0, 0), 16) * .14; a = np.clip(C + g * np.float32([1, .72, .45]), 0, 1)
    else:
        if sh.k.get("night"): C = C * 2.1
        for k, tj in sh.jolt + [(9, b[0]) for b in sh.k.get("bumps", ())]: C = C * (1 + 1.1 * math.exp(-max(tau - tj, 0) / .05) * (tau >= tj) * (k < 9))
        ray, dd, cam = geo; sv = pl.sun @ cam[1]
        if dd is not None and sv[2] < -.15 and not sh.k.get("night"):      # light raking out from the sun
            sx, sy = (W / 2 - cam[2] * sv[0] / sv[2]) / 4, (H / 2 + cam[2] * sv[1] / sv[2]) / 4; w, h = W // 4, H // 4; off = max(0, abs(sx - w / 2) / w - .5, abs(sy - h / 2) / h - .5); k = float(np.exp(-off / .45))
            if k > .05:
                sm = cv2.resize(np.minimum(C.mean(2), 2.5) * dd, (w, h), interpolation=cv2.INTER_AREA); acc = sm
                for j in range(6): z = 1 + .035 * 2 ** j * .5; M = np.float32([[z, 0, sx * (1 - z)], [0, z, sy * (1 - z)]]); acc = .5 * acc + .5 * cv2.warpAffine(acc, M, (w, h), borderMode=cv2.BORDER_REPLICATE)
                yy, xx = np.mgrid[0:h, 0:w]; g = np.exp(-np.hypot(xx - sx, yy - sy) / (.55 * w)); c = pl.scol / pl.scol.max(); C = C + cv2.resize((cv2.GaussianBlur(acc, (0, 0), 3) * g).astype(np.float32), (W, H))[..., None] * c.astype(np.float32) * .10 * k + cv2.resize((g ** 2.2).astype(np.float32), (W, H))[..., None] * c.astype(np.float32) * .08 * k
        Lm = C @ np.float32([.3, .5, .2]); b = cv2.resize(np.minimum(C * (np.clip(Lm - .95, 0, 12) / (Lm + 1e-4))[..., None], 12), (W // 4, H // 4), interpolation=cv2.INTER_AREA); g = sum(w * cv2.GaussianBlur(b, (0, 0), q) for q, w in ((4, .24), (15, .11), (45, .06))); st = cv2.GaussianBlur(np.maximum(b - 3.0, 0), (0, 0), sigmaX=69, sigmaY=1.1) * np.float32([.35, .55, 1.0]) * (.13 if sh.k.get('night') else .34); C = C + cv2.resize(g + st, (W, H)).astype(np.float32); x, y = np.meshgrid(np.linspace(-1, 1, W), np.linspace(-1, 1, H)); C = C * (1 - .32 * np.clip(x * x * .75 + y * y * .45, 0, 1) ** 1.3)[..., None].astype(np.float32)
        if sh.mode == "final": a = float(ss(sh.dur - .85, sh.dur - .10, tau)); C = C * (1 - a) + dark * a
        if sh.mode == "take" and sh is S.SHOTS[-1]: C = C * float(1 - ss(sh.dur - .32, sh.dur - .04, tau))
        a = aces(np.maximum(C * 1.0, 0)).astype(np.float32)
        if sh.mode == "final" and tau > sh.dur - 1.1: a = gauge(a, S_GAUGE[fmt] * S.RAD / (76 * logo()["k"]), W / 2, H / 2 + S_GAUGE[fmt] * .85, float(ss(sh.dur - 1.1, sh.dur - .35, tau)))
    a = srgb(a).astype(np.float32)
    if not sh.card:
        k = 1 - float(ss(sh.dur - .85, sh.dur - .10, tau)) if sh.mode == "final" else 1.; x = a + .11 * (a * a * (3 - 2 * a) - a) * 2; l = x.mean(2, keepdims=True); x = l + (x - l) * 1.07; lo, hi = (np.float32(v) for v in GRADE[pl.kind]); x = x + (1 - l) ** 2 * lo + l ** 2 * hi; x = x + (x - cv2.GaussianBlur(x, (0, 0), 1.2)) * .42; a = a * (1 - k) + x * k
    n = r.normal(0, 1, (H // 2 + 1, W // 2 + 1)).astype(np.float32); a = a + (cv2.resize(n, (W, H), interpolation=cv2.INTER_LINEAR) * .008 + r.normal(0, .006, (H, W)).astype(np.float32))[..., None] * (1 if not sh.card else .5); I = (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)
    if fmt == "wide": O = np.zeros((1080, 1920, 3), np.uint8); O[138:942] = I; I = O
    return np.ascontiguousarray(I)


_X = {}
def _init(m, p): cv2.setNumThreads(1); _X["f"] = Final(m, p)
def _one(a):
    out, fmt, i = a; p = f"{out}/{fmt}_{i:04d}.png"
    if os.path.exists(p): return
    t0 = time.time()
    try: I = _X["f"].frame(i, fmt)
    except FileNotFoundError as e: print("WAITING", fmt, i, e, flush=True); return
    cv2.imwrite(p[:-4] + ".part.png", I[..., ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 3]); os.replace(p[:-4] + ".part.png", p); print("F", fmt, i, round(time.time() - t0, 2), flush=True)
if __name__ == "__main__":
    from multiprocessing import Pool
    m, pl, out, fmt = sys.argv[1:5]; fr = []
    for a in sys.argv[5:]: b = list(map(int, a.split(":"))); fr += list(range(b[0], min(b[1], S.NF - 1) + 1, b[2] if len(b) > 2 else 1)) if len(b) > 1 else b
    os.makedirs(out, exist_ok=True); fr = [i for i in fr if not os.path.exists(f"{out}/{fmt}_{i:04d}.png")]
    if fr:
        with Pool(min(int(os.environ.get("N", 4)), len(fr)), _init, (m, pl)) as p: list(p.imap_unordered(_one, [(out, fmt, i) for i in fr], chunksize=1))
