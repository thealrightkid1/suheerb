"""
Motokloz - "Five Gears": a looping 9:16 particle reel.

The logo's first O is a speedometer with five orange segments. Each gear lights
one segment and morphs the specks into another kind of vehicle. Then silence,
two headlights, and the logo.

  python vehicles.py vehicles.npz          build the 3D speck models (once)
  python render.py video silent.mp4
  python render.py stills outdir 0 2.2 ...
"""
import os, sys, math, subprocess
from multiprocessing import Pool
import numpy as np, cv2
from numba import njit
from PIL import Image, ImageDraw, ImageFont
import vehicles as VH

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, T = 1080, 1920, 30, 16.0
NF = int(T * FPS); SHUT = .5 / FPS
WHITE = np.array([1, 1, 1], np.float32)
ORANGE = np.array([255, 150, 6], np.float32) / 255      # site orange #FF9D00 / #F98E00
BG = np.array([10, 10, 11], np.float32) / 255

ROWS = ["Autos", "Motorcycles / Powersports", "Snowmobiles / Snowsports", "RVs / Motorhomes", "Heavy Truck / Commercial"]
TAG = "Find your next ride."
SUB = ["Cars, motorcycles, snowmobiles, RVs and trucks.", "Buy and sell in Canada."]
URL = "motokloz.com"

# ---- timeline: 120 bpm, so everything lands on a beat
TG = np.array([1.0, 2.5, 4.0, 5.0, 6.0])       # gear shifts
TC, TH, TB, TL = 7.0, 7.5, 8.0, 14.5           # collapse, hush, burst, letting go
VTOP = np.array([0, 30., 55., 80., 100., 110.])  # km/h: tops out at Alberta's highway limit
GX, GY, GR = 540.0, 745.0, 430.0               # big gauge
SEG = np.array([151.5, 121.2, 90.6, 60.6, 29.4])   # segment centres, measured from the logo
REST, POSE = 168.0, 58.4                       # needle at zero / in the logo
LS, LX, LY = 2.0, 540 - 232.8 * 2.0, 600 - 31 * 2.0  # logo scale and origin
LG = (LX + 102.35 * LS, LY + 30.8 * LS, 27.3 * LS)   # the gauge O inside the logo
HX, HY = 540.0, 700.0
SCALE = np.array([196., 385., 262., 130., 76.]); BASE = np.array([905., 930., 920., 925., 925.])
MID = np.array([0., 0., -.1, 0., -1.3]); DIST = np.array([13., 6.5, 9., 21., 38.])
SQUAT = np.array([.022, .13, .06, .014, .012]); PIV = np.array([-1.4, -.72, -1.3, -1.95, -1.0])

F = lambda w, s: ImageFont.truetype(os.path.join(HERE, "fonts", f"VendSans-{w}.ttf"), s)


# =====================================================================  curves
def ss(x):
    x = np.clip(x, 0, 1); return x * x * x * (x * (6 * x - 15) + 10)
def eout(x): return 1 - (1 - np.clip(x, 0, 1)) ** 4
def fade(t, a, b, c, d): return float(ss((t - a) / (b - a)) * (1 - ss((t - c) / (d - c))))


def speed(t):
    """km/h on the dial"""
    v = 0.0
    for k in range(5):
        e = (TG[k + 1] if k < 4 else TC) - TG[k]
        v += (VTOP[k + 1] - VTOP[k]) * float(eout((t - TG[k] - .05) / (e * .95)))
    return v if t < TH else 0.0


_tt = np.linspace(0, T, 3201)
_d = np.r_[0, np.cumsum([speed(x) / 3.6 for x in _tt[:-1]]) * (_tt[1] - _tt[0])]
metres = lambda t: float(np.interp(t, _tt, _d))
_yk = ([0, 1.0, 2.5, 4.0, 5.0, 6.0, 7.0, 16.0], [.30, .34, .98, .42, .88, .66, .86, .86])
def yaw(t):
    i = int(np.searchsorted(_yk[0], t, "right")) - 1; i = min(max(i, 0), 6)
    a, b = _yk[0][i], _yk[0][i + 1]; u = (t - a) / (b - a); u = .5 - .5 * math.cos(math.pi * u)
    return _yk[1][i] + (_yk[1][i + 1] - _yk[1][i]) * u


def needle(t):
    """degrees on the dial"""
    if t < 1.0:                       # ignition sweep, like a real cluster
        return REST - 146 * float(ss((t - .10) / .34) * (1 - ss((t - .50) / .36)))
    if t < TH:
        v = speed(t); a = float(np.interp(v, VTOP, np.r_[REST, SEG]))
        k = int(np.searchsorted(TG, t, "right")) - 1; q = t - TG[k]
        return a + 9 * math.exp(-7 * q) * math.sin(22 * q) + .7 * math.sin(61 * t) * v / 110
    if t < 9.2: return REST
    if t < TL:
        q = t - 9.25; a = POSE + (REST - POSE) * math.exp(-5.2 * max(q, 0)) * math.cos(8.5 * max(q, 0))
        for b, amp in ((12.0, 26), (12.5, 40)):          # two blips of the throttle
            a -= amp * float(ss((t - b) / .10) * (1 - ss((t - b - .12) / .42)))
        return a
    return POSE + (REST - POSE) * float(ss((t - TL - .15) / 1.0))


def lit(s, t):
    a = 0.0
    if t < 1.0: a = .85 * float(ss((SEG[s] + 13 - needle(t)) / 14))
    elif t < TH: a = float(eout((t - TG[s]) / .12)) * (.80 + .9 * math.exp(-5 * max(t - TG[s], 0))) if t >= TG[s] else 0.0
    elif t < TL: a = 1.0
    else: a = 1 - float(ss((t - TL - .35 - .08 * (4 - s)) / .55))
    return a


def gauge_at(t):
    if t < TL: return GX, GY, GR
    e = float(ss((t - TL - .05) / 1.15)); r = math.exp(math.log(LG[2]) * (1 - e) + math.log(GR) * e)
    g = (r - LG[2]) / (GR - LG[2]); return LG[0] + (GX - LG[0]) * g, LG[1] + (GY - LG[1]) * g, r


# =====================================================================  kernels
@njit(cache=True, fastmath=True)
def splat(buf, x, y, w):
    if not (0 <= x < buf.shape[1] - 1 and 0 <= y < buf.shape[0] - 1): return
    ix, iy = int(x), int(y); fx, fy = x - ix, y - iy
    buf[iy, ix] += w * (1 - fx) * (1 - fy); buf[iy, ix + 1] += w * fx * (1 - fy)
    buf[iy + 1, ix] += w * (1 - fx) * fy; buf[iy + 1, ix + 1] += w * fx * fy


@njit(cache=True, fastmath=True)
def splats(bw, bo, x, y, w, o):
    for i in range(len(x)):
        if w[i] > 0: splat(bw, x[i], y[i], w[i])
        if o[i] > 0: splat(bo, x[i], y[i], o[i])


@njit(cache=True, fastmath=True)
def place(p, n, w, kind, hub, hubs, trk, jit, S, cx, base, mid, D, a, pit, dist, vel, tilt, piv, q, X, Y, Bw, Bo, zb):
    """project one vehicle; fills screen x,y and white/orange brightness with hidden specks removed"""
    ca, sa, cp, sp = math.cos(a), math.sin(a), math.cos(pit), math.sin(pit)
    ct, st = math.cos(tilt), math.sin(tilt); zb[:] = -1e9
    N = len(X); dep = np.empty(N, np.float32); nd = np.empty(N, np.float32); ny = np.empty(N, np.float32)
    M = trk.shape[0]
    for i in range(N):
        x, y, z = p[i, 0], p[i, 1], p[i, 2]; nx, n_y, nz = n[i, 0], n[i, 1], n[i, 2]; k = kind[i]
        s = dist + vel * jit[i]
        if k == 1:
            h = hub[i]; r = hubs[h, 2]; th = -s / r; c, si = math.cos(th), math.sin(th)
            x, y = c * x - si * y + hubs[h, 0], si * x + c * y + hubs[h, 1]
            nx, n_y = c * nx - si * n_y, si * nx + c * n_y
        elif k == 4:
            u = x
            if y > .0061: u = math.floor(x * 44) / 44 + .16 / 44 + ((x * 977.0) % 1.0 - .5) * .008
            u = (u - s / 4.05) % 1.0; f = u * (M - 1); j = int(f); g = f - j; j2 = min(j + 1, M - 1)
            tx = trk[j, 0] * (1 - g) + trk[j2, 0] * g; ty = trk[j, 1] * (1 - g) + trk[j2, 1] * g
            x = tx + trk[j, 2] * y; y = ty + trk[j, 3] * y
        if tilt != 0:
            dx = x - piv; x = piv + ct * dx - st * y; y = st * dx + ct * y
        x -= mid
        sx = x * ca - z * sa; d = x * sa + z * ca; yy = y * cp - d * sp; d = d * cp + y * sp
        P = D / (D - d); X[i] = cx + sx * P * S; Y[i] = base - yy * P * S; dep[i] = d
        nd[i] = (nx * sa + nz * ca) * cp + n_y * sp; ny[i] = n_y
        iu, iv = int(X[i] / q) + 1, int(Y[i] / q) + 1
        if 0 < iu < zb.shape[1] - 1 and 0 < iv < zb.shape[0] - 1 and k != 2 and k != 3:
            for dv in range(-1, 2):
                for du in range(-1, 2):
                    if d > zb[iv + dv, iu + du]: zb[iv + dv, iu + du] = d
    eps = .030 * D ** .72 + 3.2 * q / S
    for i in range(N):
        iu, iv = int(X[i] / q) + 1, int(Y[i] / q) + 1; Bw[i] = 0; Bo[i] = 0
        if not (0 < iu < zb.shape[1] - 1 and 0 < iv < zb.shape[0] - 1): continue
        k = kind[i]; has = n[i, 0] != 0 or n[i, 1] != 0 or n[i, 2] != 0
        if dep[i] < zb[iv, iu] - eps or (has and nd[i] < -.02): continue
        if k >= 5: b = .85 * w[i]
        elif k == 4: b = .55 * w[i]
        elif k == 2 or k == 3: b = 1.5
        else:
            e = 1 - min(1.0, abs(nd[i])); b = .085 + .85 * e ** 2.4 + .50 * w[i] * (1 if k == 0 else 0)
            if k == 1: b *= .30 + .70 * w[i]
        o = 0.0
        if k == 5: o = b * 1.5; b = 0.0
        elif k == 3: o = b; b = 0.0
        elif k == 0: o = .42 * max(0.0, ny[i]) ** 1.5       # the lit gauge overhead warms the upper surfaces
        Bw[i] = b; Bo[i] = o


@njit(cache=True, fastmath=True)
def draw_ground(bw, bo, rnd, t0, dist, vel, a, pit, level, warm):
    """light streaks on the road, sliding under the vehicle"""
    if level <= 0: return
    ca, sa, cp, sp = math.cos(a), math.sin(a), math.cos(pit), math.sin(pit); D = 17.0
    for i in range(1150):
        r = rnd[i * 7 + 3]; r2 = rnd[i * 11 + 9]
        lane = i % 19
        if lane == 0: z, wdt, L0, b, org = 2.5, .05, 1.4, 2.6, 1.0
        elif lane == 1: z, wdt, L0, b, org = -2.7, .05, 1.4, 1.9, 0.0
        else: z, wdt, L0, b, org = -9 + 15.5 * r[0], .012, .25 + r2[1], .34 + 1.9 * r[1] ** 4, 1.0 if r2[0] < .34 else 0.0
        L = L0 + vel * .085 * (.6 + .8 * r2[2])
        x0 = (r[2] * 40 - dist * 1.0) % 40.0 - 24.0
        n = 150 if lane < 2 else 80
        for j in range(n):
            v = rnd[(i * 97 + j) % rnd.shape[0]]
            x = x0 + v[0] * L; zz = z + (v[1] - .5) * wdt
            sx = x * ca - zz * sa; d = x * sa + zz * ca; y = -d * sp; d = d * cp
            if d > D - 2.5: continue
            P = D / (D - d); X = CXG + sx * P * 128; Y = 922 - y * P * 128
            f = math.exp(-((X - 540) / 520) ** 4) * math.exp(-max(0.0, Y - 1010) / 60) * min(1.0, P * P)
            w = b * f * level * (1 - .6 * v[0]) * L * .42 * P
            splat(bo if org > 0 else bw, X, Y, min(w, 2.2))


CXG = 540.0


@njit(cache=True, fastmath=True)
def draw_city(bw, bo, rnd, dist, a, level):
    """far lights, out of focus"""
    if level <= 0: return
    for i in range(54):
        r = rnd[i * 31 + 77]; v = rnd[i * 17 + 5]
        X = (r[0] * 1500 - dist * (5 + 5 * v[0]) - a * 420) % 1500.0 - 210; Y = 872 - 430 * r[1] ** 2.0 - 20
        R = 7 + 17 * r[2]
        for j in range(260):
            q = rnd[(i * 260 + j) % rnd.shape[0]]
            rr = R * q[0] ** .36; th = 6.2832 * q[1]
            splat(bo if v[1] < .6 else bw, X + rr * math.cos(th), Y + rr * math.sin(th), .115 * level * (.4 + v[2]) * 190 / (R * R + 60))


@njit(cache=True, fastmath=True)
def draw_snow(bw, rnd, t, dist, level):
    if level <= 0: return
    for i in range(2300):
        r = rnd[i * 5 + 1]; v = rnd[i * 3 + 400]; z = .35 + 1.5 * r[2] ** 2
        x = (r[0] * 1500 - (dist * 34 + t * 120) * z + 24 * math.sin(3 * t + 9 * v[0])) % 1300.0 - 110
        y = 260 + (r[1] * 900 + t * 150 * z) % 860.0; R = .5 + 4.5 * max(0.0, z - .9)
        n = 5 if R < 1 else 26
        f = level * min(1.0, (y - 260) / 120) * min(1.0, (1120 - y) / 160)
        for j in range(n):
            q = rnd[(i * 26 + j) % rnd.shape[0]]
            rr = R * math.sqrt(q[0]); th = 6.2832 * q[1]
            splat(bw, x + rr * math.cos(th) + q[2] * 20 * z, y + rr * math.sin(th) - q[2] * 4, f * (.55 if R < 1 else .10))


@njit(cache=True, fastmath=True)
def draw_spray(bw, rnd, t, level, S, cx, base, mid, D, a, pit):
    """snow thrown up by the track"""
    if level <= 0: return
    ca, sa, cp, sp = math.cos(a), math.sin(a), math.cos(pit), math.sin(pit)
    for i in range(15000):
        r = rnd[i + 50]; v = rnd[i + 30000]; g = (t * 1.9 + r[0]) % 1.0
        x = -1.45 - 3.2 * g * (.35 + r[1]) - mid; y = .06 + (2.6 * v[0] ** 1.6) * g - 1.7 * g * g + .05 * v[1]
        z = (v[2] - .5) * (.4 + 1.5 * g)
        if y < 0: continue
        sx = x * ca - z * sa; d = x * sa + z * ca; yy = y * cp - d * sp; P = D / (D - d)
        splat(bw, cx + sx * P * S, base - yy * P * S, .62 * level * (1 - g) ** 1.4)


@njit(cache=True, fastmath=True)
def draw_gauge(bw, bo, rnd, t, cx, cy, R, L5, ring, ndl, nw, cr):
    """the logo's speedometer: five segments, half ring, teardrop needle"""
    sc = min(1.0, R / 230); n = int(9500 * max(.35, sc))
    for s in range(5):
        c = SEGR[s]
        for i in range(n):
            r = rnd[(i + s * 9500) % rnd.shape[0]]; v = rnd[(i * 3 + 7 + s) % rnd.shape[0]]
            hw = .181; ro, ri = 1.0, .635
            if v[0] < .46:         # edges
                e = r[0] * 4
                if e < 1.25: rr, th = ro, (r[1] * 2 - 1) * hw
                elif e < 2.05: rr, th = ri, (r[1] * 2 - 1) * hw
                else: rr, th = ri + (ro - ri) * r[1], hw if e < 3.02 else -hw
                w = .20 + .70 * L5[s]
            else: rr, th = math.sqrt(ri * ri + (ro * ro - ri * ri) * r[0]), (r[1] * 2 - 1) * hw; w = .022 + 1.0 * L5[s]
            k = 1 + (v[1] - .5) * .006
            splat(bo, cx + R * rr * k * math.cos(c + th), cy - R * rr * k * math.sin(c + th), w * (.5 + v[2]) * cr)
    if ring > 0:
        for i in range(int(26000 * max(.3, sc))):
            r = rnd[i]; v = rnd[i + 40000]; th = -math.pi * r[1]
            if v[0] < .40:
                e = r[0] * 5
                if e < 2.6: rr = 1.0
                elif e < 4.2: rr = .635
                else: rr = .635 + .365 * v[1]; th = 0.0 if e < 4.6 else -math.pi
                w = .80
            else: rr = math.sqrt(.403 + .597 * r[0]); w = .26
            splat(bw, cx + R * rr * math.cos(th), cy - R * rr * math.sin(th) + 1.2 * (v[2] - .5), w * ring * cr * (.5 + v[2]))
    if nw > 0:
        px, py = cx - .0604 * R, cy - .0037 * R; c, s = math.cos(ndl), math.sin(ndl)
        for i in range(int(12000 * max(.3, sc))):
            r = rnd[i + 90000]; v = rnd[i + 120000]
            l = -.13 + .875 * r[0]; hw = .132 * math.sqrt(max(0.0, 1 - (l / .132) ** 2)) if l < 0.02 else .132 * (1 - (l - .02) / .735) + .012
            if l < -.13: continue
            u = (r[1] * 2 - 1); u = (1 if u > 0 else -1) * abs(u) ** (.25 if v[0] < .4 else 1.0) * hw
            splat(bw, px + R * (l * c - u * s), py - R * (l * s + u * c), (.72 + .5 * v[1]) * nw * cr * hw / .10)


SEGR = np.radians(SEG)


@njit(cache=True, fastmath=True)
def draw_warp(bw, bo, rnd, q0, shut):
    """headlight glare breaking into speed lines"""
    if q0 < 0 or q0 > 2.6: return
    for i in range(1000):
        r = rnd[i * 13 + 2]; v = rnd[i * 7 + 60]; a = 6.28318 * r[0]
        flat = .42 + .58 * r[1]
        org = v[0] < .40; vmax = 420 + 2300 * r[2] ** 1.6
        for n in range(170):
            u = rnd[(i * 170 + n) % rnd.shape[0]]
            q = q0 - .02 * v[2] + (u[2] - .5) * shut - u[0] * (.05 + .09 * math.exp(-2 * q0))
            if q < 0: continue
            d = 60 * u[1] * u[2] + vmax * (1 - math.exp(-2.3 * q)) * (.35 + .65 * min(1.0, q * 3))
            x = HX + d * math.cos(a) + (u[1] - .5) * 1.6; y = HY + d * math.sin(a) * flat + (u[1] - .5) * 1.6
            splat(bo if org else bw, x, y, 2.0 * math.exp(-3.1 * q0) * (.25 + u[0]) * (.35 + r[1]))


@njit(cache=True, fastmath=True)
def draw_logo(bw, bo, P, t, wt):
    """specks land as the logo, then the letters pull away like traffic"""
    q0 = t - TB
    if q0 < .1 or wt <= 0: return
    for i in range(P.shape[0]):
        tx, ty, o, r1, r2, r3 = P[i, 0], P[i, 1], P[i, 2], P[i, 3], P[i, 4], P[i, 5]
        q = q0 + (r3 - .5) * SHUT; u = (tx - 89) / 902
        a = 6.28318 * r1; R = 800 * r2 ** 1.2 * (1 - math.exp(-5 * q))
        x0, y0 = HX + R * math.cos(a), HY + R * math.sin(a) * .7
        s = (q - .28 - .38 * u - .10 * r3) / .62; s = 0.0 if s < 0 else (1.0 if s > 1 else s); s = 1 - (1 - s) ** 4
        x = x0 + (tx - x0) * s - 330 * (1 - s) * s * 2; y = y0 + (ty - y0) * s
        w = .12 + .55 * s
        if t > TL:
            if o > .5: continue                       # the gauge is drawn separately and grows
            e = (t - TL - .02 - .34 * (1 - u) * .8 - .05 * r3) / .85; e = 0.0 if e < 0 else e
            x += 1900 * e * e * (.75 + .5 * r2); w *= max(0.0, 1 - 1.1 * e)
        splat(bo if o > .5 else bw, x, y, w * wt)


@njit(cache=True, fastmath=True)
def draw_dust(bw, rnd, t, level):
    for n in range(4200):
        r = rnd[n]; v = rnd[n + 9000]; a = 6.28318 * t / T
        x = r[0] * W + 40 * math.sin(a * (1 + int(3 * v[0])) + 6.28 * v[1]); y = r[1] * 1560 + 30 * math.sin(a * (1 + int(3 * v[1])) + 6.28 * v[2])
        splat(bw, x, y, (.03 + .42 * v[2] ** 6) * level)


# =====================================================================  set-up
def logo_masks():
    im = Image.open(os.path.join(HERE, "logo.png")).convert("RGBA"); a = np.asarray(im, np.float32)
    al = a[..., 3].copy(); al[:, 74:131] = 0                       # letters only; the O is redrawn as geometry
    up = cv2.resize(al, None, fx=8, fy=8, interpolation=cv2.INTER_CUBIC); up = cv2.GaussianBlur(up, (0, 0), 3.0)
    up = np.clip((up - 127) / 34 + .5, 0, 1)
    M = np.float32([[LS / 8, 0, LX + (LS / 8 - LS / 1) * 0], [0, LS / 8, LY]])
    big = np.zeros((H, W), np.float32); s = 4                       # area-average down for clean edges
    M4 = np.float32([[LS / 8 * s, 0, LX * s], [0, LS / 8 * s, (LY - 500) * s]])
    crop = cv2.warpAffine(up, M4, (W * s, 200 * s), flags=cv2.INTER_LINEAR)
    big[500:700] = cv2.resize(crop, (W, 200), interpolation=cv2.INTER_AREA)
    return big


def gauge_vector(ndl):
    """crisp gauge at logo size: white mask, orange mask"""
    s = 8; cx, cy, R = LG; x0, y0 = int(cx - R - 12), int(cy - R - 12); n = int(2 * R + 24)
    w, o = Image.new("L", (n * s, n * s), 0), Image.new("L", (n * s, n * s), 0); dw, do = ImageDraw.Draw(w), ImageDraw.Draw(o)
    P = lambda r, a: ((cx - x0 + r * math.cos(a)) * s, (cy - y0 - r * math.sin(a)) * s)
    for c in SEGR:
        th = np.linspace(c - .181, c + .181, 12); do.polygon([P(R, a) for a in th] + [P(R * .635, a) for a in th[::-1]], fill=255)
    th = np.linspace(-math.pi, 0, 60); dw.polygon([P(R, a) for a in th] + [P(R * .635, a) for a in th[::-1]], fill=255)
    px, py = (cx - x0 - .0604 * R) * s, (cy - y0 - .0037 * R) * s; c, si = math.cos(ndl), math.sin(ndl); r = .132 * R * s; L = .742 * R * s
    ed = [(px + r * math.cos(b), py - r * math.sin(b)) for b in np.linspace(ndl + math.pi / 2, ndl + 3 * math.pi / 2, 24)]
    tip = [(px + L * c + .012 * R * s * si, py - L * si + .012 * R * s * c), (px + L * c - .012 * R * s * si, py - L * si - .012 * R * s * c)]
    cut = Image.new("L", w.size, 0); ImageDraw.Draw(cut).polygon(ed + tip, fill=255)
    o.paste(0, mask=cut); w.paste(255, mask=cut)
    f = lambda m: np.asarray(m.resize((n, n), Image.BOX), np.float32) / 255
    return x0, y0, n, f(w), f(o)


def setup():
    global G, fonts
    rng = np.random.default_rng(8); Z = np.load(os.path.join(HERE, "vehicles.npz"))
    cars = [{k: Z[f"{k}{i}"] for k in ("p", "n", "w", "k", "h", "hubs")} for i in range(5)]
    for c in cars: c["hubs"] = c["hubs"].astype(np.float32)
    u = np.linspace(0, 1, 2049); trk = np.column_stack(VH.track_xy(np.clip(u, 0, .99999))).astype(np.float32)
    lm = logo_masks(); x0, y0, n, gw, go = gauge_vector(math.radians(POSE))
    full = np.zeros((H, W), np.float32); fo = np.zeros((H, W), np.float32)
    th = gauge_vector(math.radians(POSE)); full += lm; ring = gw.copy(); ring[: n // 2 - 1] = 0
    full[y0:y0 + n, x0:x0 + n] += ring; fo[y0:y0 + n, x0:x0 + n] = go
    def pick(m, k, o):
        i = rng.choice(m.size, k, p=(m / m.sum()).ravel().astype(np.float64) / (m / m.sum()).ravel().astype(np.float64).sum()); y, x = np.divmod(i, W)
        return np.column_stack([x + rng.random(k), y + rng.random(k), np.full(k, o), rng.random((k, 3))])
    a, b = full.sum(), fo.sum(); LP = np.concatenate([pick(full, int(120000 * a / (a + b)), 0), pick(fo, int(120000 * b / (a + b)), 1)]).astype(np.float32)
    lp_ring = (LP[:, 0] < x0 + n) & (LP[:, 0] > x0) & (LP[:, 2] < .5); LP[lp_ring, 2] = .4   # ring specks: white, but leave with the gauge
    fonts = {"row": F(500, 36), "num": F(600, 26), "tag": F(700, 88), "sub": F(400, 37), "url": F(600, 44), "rpm": F(500, 27), "unit": F(500, 34)}
    G = dict(cars=cars, trk=trk, rnd=rng.random((260000, 3)).astype(np.float32), jit=((rng.random(VH.NP) - .5) * 1.0).astype(np.float32),
             r=rng.random((3, VH.NP)).astype(np.float32), logo=lm, LP=LP, order=[rng.permutation(VH.NP) for _ in range(5)])
    # the first car condenses out of the dial's lower ring
    a = -np.pi * G["r"][0]; q = np.sqrt(.403 + .597 * G["r"][1]); G["ring"] = (GX + GR * q * np.cos(a), GY - GR * q * np.sin(a))


# =====================================================================  text
def text_layer(t):
    w, o, k = (Image.new("L", (W, H), 0) for _ in range(3)); dw, do, dk = map(ImageDraw.Draw, (w, o, k))   # k: dark text on orange
    A = lambda v: int(round(255 * min(1, max(0, v)))); f = fonts
    # ---- speed: starts inside the dial, parks top left once moving
    a = 1.0 if t < TC else 1 - float(ss((t - TC) / .2))
    if t >= TH: a = float(ss((t - (T - .75)) / .55))
    if a > 0:
        m = float(ss((t - .92) / .42)) if t < TH else 0.0; v = speed(t) if t < TH else 0
        size = 150 - 34 * m; fn = F(700, size); s = f"{v:.0f}"; wd = fn.getlength(s); uw = f["unit"].getlength("km/h")
        x = (540 - wd / 2) * (1 - m) + 62 * m; y = 950 * (1 - m) + 338 * m
        dw.text((x, y), s, font=fn, fill=A(a), anchor="ls")
        dw.text(((540 - uw / 2) * (1 - m) + (62 + wd + 14) * m, (y + 46) * (1 - m) + y * m), "km/h", font=f["unit"], fill=A(.62 * a), anchor="ls")
    # ---- the gear list: site categories, a pill that shifts between them
    if .25 < t < TH:
        out = 1 - float(ss((t - TC) / .22)); y0, lh = 1268, 60
        g = int(np.searchsorted(TG, t, "right")) - 1
        if g >= 0:
            q = t - TG[g]; e = 1 - math.exp(-13 * q) * math.cos(15 * q) if g else 1.0
            wid = [56 + f["row"].getlength(r) + 34 for r in ROWS]; pg = max(g - 1, 0)
            yy = y0 + lh * (pg + (g - pg) * e); ww = wid[pg] + (wid[g] - wid[pg]) * min(1, e); pa = float(ss(q / .12)) if g == 0 else 1.0
            do.rounded_rectangle((62, yy - 40, 62 + ww + 14, yy + 14), 27, fill=A(pa * out))
        for i, r in enumerate(ROWS):
            en = float(eout((t - .30 - .07 * i) / .45)); y = y0 + i * lh; x = 120 - 26 * (1 - en)
            on = float(ss((t - TG[i] - .04) / .10)) * (1 - (float(ss((t - TG[i + 1]) / .10)) if i < 4 else 0))
            lum = (.40 if t < TG[i] else .72) * en * out * (1 - on)
            for d, l in ((dw, lum), (dk, on * out)):
                if l > .01: d.text((x, y), r, font=f["row"], fill=A(l), anchor="ls"); d.text((82, y - 2), str(i + 1), font=f["num"], fill=A(l), anchor="ls")
    # ---- end card
    X = 89
    for s, fn, y, l, t0 in ((TAG, "tag", 806, 1, 9.35), (SUB[0], "sub", 880, .85, 9.60), (SUB[1], "sub", 930, .85, 9.72)):
        a = fade(t, t0, t0 + .4, TL - .1, TL + .2)
        if a > 0: dw.text((X - 2, y + 20 * (1 - float(eout((t - t0) / .5)))), s, font=f[fn], fill=A(a * l), anchor="ls")
    a = fade(t, 10.0, 10.3, TL - .1, TL + .2)
    if a > 0:
        g = float(eout((t - 10.0) / .5)); ww = f["url"].getlength(URL) + 84; y = 984
        do.rounded_rectangle((X, y, X + ww * (.55 + .45 * g), y + 84), 42, fill=A(a)); dk.text((X + 42, y + 57), URL, font=f["url"], fill=A(a * float(ss((t - 10.12) / .25))), anchor="ls")
    return [np.asarray(m, np.float32) / 255 for m in (w, o, k)]


# =====================================================================  frame
def view(k, t):
    q = t - TG[k]; tilt = SQUAT[k] * math.exp(-3.4 * q) * math.sin(min(1.0, max(q, 0) / .16) * math.pi / 2) if q > 0 else 0.0
    return dict(S=SCALE[k], cx=540., base=BASE[k] + 1.6 * math.sin(23 * t) * min(1, speed(t) / 60), mid=MID[k], D=DIST[k], a=yaw(t), pit=.13, dist=metres(t),
                vel=speed(t) / 3.6 * SHUT, tilt=tilt, piv=PIV[k])


def veh(k, v, sub=slice(None), q=3.0):
    c = G["cars"][k]; n = len(c["w"][sub]); X, Y, B, O = (np.zeros(n, np.float32) for _ in range(4)); zb = np.empty((int(H / q) + 3, int(W / q) + 3), np.float32)
    place(c["p"][sub], c["n"][sub], c["w"][sub], c["k"][sub], c["h"][sub], c["hubs"], G["trk"], G["jit"][sub], v["S"], v["cx"], v["base"], v["mid"], v["D"], v["a"], v["pit"],
          v["dist"], v["vel"], v["tilt"], v["piv"], q, X, Y, B, O, zb)
    return X, Y, B, O, zb


def screen(v, x, y, z):
    ca, sa, cp, sp = math.cos(v["a"]), math.sin(v["a"]), math.cos(v["pit"]), math.sin(v["pit"]); x = x - v["mid"]
    sx, d = x * ca - z * sa, x * sa + z * ca; yy, d = y * cp - d * sp, d * cp + y * sp; P = v["D"] / (v["D"] - d)
    return v["cx"] + sx * P * v["S"], v["base"] - yy * P * v["S"]


def crt(X, Y, t):
    """everything folds into the horizon, then into two headlights"""
    q = (t - TC) / (TH - TC)
    if q <= 0: return X, Y, 1.0
    ky = 1 - float(ss(q / .62)); kx = 1 - float(ss((q - .30) / .70)); dx = X - HX
    return HX + dx * kx + np.where(dx > 0, 20, -20) * (1 - kx), HY + (Y - HY) * ky, .16 + .84 * max(ky, .0) ** .7


def light(img, x, y, r, a, flare=0.0):
    x0, x1, y0, y1 = [int(v) for v in (max(0, x - 5 * r - 700 * (flare > 0)), min(W, x + 5 * r + 700 * (flare > 0)), max(0, y - 5 * r), min(H, y + 5 * r))]
    if x1 <= x0 or y1 <= y0: return
    yy, xx = np.ogrid[y0:y1, x0:x1]; d2 = (xx - x) ** 2 + (yy - y) ** 2
    g = a * np.exp(-d2 / (2 * r * r)) + a * .22 / (1 + d2 / (r * r * 1.2)) ** 1.6
    if flare: g = g + flare * np.exp(-((yy - y) / (1.2 + r * .10)) ** 2) * np.exp(-np.abs(xx - x) / (r * 9 + 30))
    img[y0:y1, x0:x1] += g.astype(np.float32)


def frame(fi):
    t = fi / FPS; g = G; r = g["r"]
    bw, bo = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)
    drive = float(ss((t - .85) / .6)) if t < TH else 0.0
    folding = TC <= t < TH
    layer = [np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)] if folding else [bw, bo]
    draw_dust(bw, g["rnd"], t, 1.0 if t < TC else (.25 if t < TB else 1.0))
    v5 = np.array([lit(s, t) for s in range(5)], np.float32); fold = 1.0
    if t < TH:
        vv = metres(t) * 1.25; vel = speed(t) / 3.6
        draw_city(*layer, g["rnd"], vv, yaw(t), drive); draw_ground(*layer, g["rnd"], t, vv, vel, yaw(t), .13, drive, 0.0)
        cx, cy, R = gauge_at(t); draw_gauge(*layer, g["rnd"], t, cx, cy, R, v5 * (1 - .28 * drive), 1 - float(ss((t - .92) / .45)), math.radians(needle(t)), 1 - .35 * drive, 1.0)
    elif t >= TL:
        cx, cy, R = gauge_at(t); cr = min(1.0, .35 + (R / GR)) * float(ss((t - TL) / .1))
        draw_gauge(bw, bo, g["rnd"], t, cx, cy, R, v5, 1.0, math.radians(needle(t)), 1.0, cr)

    k = int(np.searchsorted(TG, t, "right")) - 1
    tags = None
    if k >= 0 and t < TH:
        v = view(k, t); X, Y, B, O, zb = veh(k, v); q = t - TG[k]
        s = np.clip((q - .17 * r[0]) / .30, 0, 1); s = s * s * (3 - 2 * s); mor = q < .50
        solid = float(ss((q - .16) / .3))
        if mor:                                    # old shape is blown back along the road and re-forms as the new one
            if k == 0: Xa, Ya = g["ring"]; Ba, Oa = np.full(len(X), .16, np.float32), np.zeros(len(X), np.float32)
            else:
                va = view(k - 1, t); Xa, Ya, Ba, Oa, _ = veh(k - 1, va); i = g["order"][k]; Xa, Ya, Ba, Oa = Xa[i], Ya[i], Ba[i], Oa[i]
            wd = np.sin(np.pi * s); n = r[1]
            X = Xa + (X - Xa) * s - wd * (60 + 430 * n ** 2) ; Y = Ya + (Y - Ya) * s + wd * (r[2] - .5) * 70
            B = Ba + (B - Ba) * s; O = Oa + (O - Oa) * s + .30 * wd * (r[2] < .3)
        # hide the road and dial behind the solid body
        m = (zb > -1e8).astype(np.uint8); m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
        m = cv2.GaussianBlur(cv2.resize(m[1:, 1:].astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR), (0, 0), 1.6)
        for b in layer: b *= 1 - .93 * m * solid
        if k == 2 or (k == 3 and q < .5):
            sn = float(ss((t - TG[2]) / .3) * (1 - ss((t - TG[3]) / .35))); vs = view(2, t)
            draw_snow(layer[0], g["rnd"], t, metres(t), sn); draw_spray(layer[0], g["rnd"], t, sn, vs["S"], 540., vs["base"], vs["mid"], vs["D"], vs["a"], .13)
        gain = (1.55, 1.45, 1.35, 1.50, 1.45)[k]
        B = B * gain; O = O * gain * (.25 + .75 * v5.max())
        if folding: X, Y, fk = crt(X, Y, t); B = B * fk; O = O * fk
        splats(bw, bo, X.astype(np.float32), Y.astype(np.float32), B.astype(np.float32), O.astype(np.float32))
        # lamps
        on = solid * (1 - float(ss((t - TC) / .3)))
        lp = {0: [(2.36, .64, .64)], 1: [(.64, .93, 0)], 2: [(1.22, .55, .13), (1.22, .55, -.13)], 3: [(3.72, .86, .76)], 4: [(5.6, 1.12, .98)]}[k]
        if k in (0, 3, 4): lp = lp + [(lp[0][0], lp[0][1], -lp[0][2])]
        for p in lp:
            x, y = screen(v, *p); x, y, _ = crt(np.float64(x), np.float64(y), t); light(bw, x, y, .075 * v["S"] + 2, 1.0 * on * (.35 + math.sin(v["a"])), .10 * on)
        end = TG[k + 1] if k < 4 else TC
        hb = g["cars"][k]["hubs"]; tags = (v, k, fade(t, TG[k] + .38, TG[k] + .52, end - .10, end), hb)
    if folding:      # squash the road and dial with everything else
        qf = (t - TC) / (TH - TC); ky = max(1 - float(ss(qf / .62)), .004); kx = max(1 - float(ss((qf - .30) / .70)), .02)
        M = np.float32([[kx, 0, HX * (1 - kx)], [0, ky, HY * (1 - ky)]]); gn = (.25 + .75 * ky ** .6) * min(1.0, .4 / max(1 - kx, .4)) * min(1.0, ky * 6 + .25)
        for a, b in zip((bw, bo), layer): a += cv2.warpAffine(cv2.GaussianBlur(b, (0, 0), .6 + 5 * (1 - ky)), M, (W, H), flags=cv2.INTER_AREA) * gn
        light(bw, HX, HY, 5 + 7 * qf, 1.6 * float(ss((qf - .35) / .4)) * (1 - float(ss((qf - .82) / .18))), 1.5 * float(ss(qf / .5)) * (1 - float(ss((qf - .72) / .28))))

    # ---- two headlights in the dark, then right past us
    if TH - .12 <= t < TB + .34:
        q = max(0.0, t - TB); far = (t - TH) / (TB - TH)
        sep = 20 + 6 * max(0, min(far, 1)); a = 2.2 * float(ss((t - TH + .12) / .12))
        if q > 0: sep = 26 / max(.018, 1 - q / .235) ** 1.25 if q < .235 else 3000
        for sg in (-1, 1):
            if sep < 1400: light(bw, HX + sg * sep, HY + (sep - 26) * .16, 4.0 + (sep - 20) * .30, a, .5 * a if q == 0 else 1.1)
        if q > 0: light(bw, HX, HY, 250, .85 * math.exp(-((q - .2) / .08) ** 2)); light(bo, HX, HY, 330, .50 * math.exp(-((q - .25) / .12) ** 2))
    draw_warp(bw, bo, g["rnd"], t - TB, SHUT)

    # ---- logo
    crisp = fade(t, 9.12, 9.42, TL, TL + .12)
    draw_logo(bw, bo, g["LP"], t, 1 - .86 * crisp)

    # ---- the whole line-up rolls through under the sign-off
    if 9.5 < t < TL + .6:
        q = t - 9.55; S, base, a, pit = 62.0, 1392.0, .30, .10; lead = -150 + 700 * q + 6 * q * q
        dim = fade(t, 9.5, 9.8, TL, TL + .55)
        L = [4.8, 2.2, 3.6, 7.5, 14.4]; x = lead / S
        for i in range(5):
            c = x - L[i] / 2; x -= L[i] + 2.3; sx = c * S
            if -700 < sx < W + 700:
                v = dict(S=S, cx=sx, base=base, mid=(0, 0, 0, 0, -1.4)[i], D=60., a=a, pit=pit, dist=q * 11.3, vel=11.3 * SHUT, tilt=0.0, piv=0.0)
                sb = slice(0, [60000, 34000, 40000, 80000, 110000][i]); X, Y, B, O, zb = veh(i, v, sb, 2.0)
                gn = [.80, .85, .75, .85, 1.0][i] * dim; splats(bw, bo, X, Y, B * gn, O * gn)
        rn = g["rnd"][:26000]; xx = rn[:, 0] * W; e = np.exp(-((xx - 540) / 470) ** 4)
        yy = base + 3 + (rn[:, 1] ** 3) * 34; st = (np.sin(xx * .021 + yy * 3 + q * 9) > .2)
        splats(bw, bo, xx.astype(np.float32), yy.astype(np.float32), (.16 * e * dim * (yy < base + 6)).astype(np.float32), (.13 * e * dim * st).astype(np.float32))

    # ---- compose
    w, o, kt = text_layer(t)
    def tone(b, glow):
        s = cv2.resize(b, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        bl = cv2.GaussianBlur(s, (0, 0), 2.6) * .26 + cv2.GaussianBlur(s, (0, 0), 12) * .26
        return 1 - np.exp(-(b * 1.12 + cv2.resize(bl, (W, H), interpolation=cv2.INTER_LINEAR) * glow))
    tw, to = tone(bw, 1.0)[..., None], tone(bo + o * .30, 1.15)[..., None]
    img = BG + (1 - BG) * (1 - (1 - tw * WHITE) * (1 - to * ORANGE))
    over = lambda im, m, c: im * (1 - m[..., None]) + c * m[..., None]
    if crisp > 0:
        img = over(img, g["logo"] * crisp, WHITE); x0, y0, n, mw, mo = gauge_vector(math.radians(needle(t)))
        c = img[y0:y0 + n, x0:x0 + n]; c = over(over(c, mo * crisp, ORANGE), mw * crisp, WHITE); img[y0:y0 + n, x0:x0 + n] = c
    img = over(over(img, w, WHITE), o, ORANGE); img = over(img, kt, np.array([.05, .045, .04], np.float32))
    img = (np.clip(img, 0, 1) * 255).astype(np.float32)
    # ---- tracking boxes: wheel speed worked out from road speed and tyre size
    if tags and tags[2] > .01:
        v, k, a, hb = tags; ov = Image.new("L", (W, H), 0); d = ImageDraw.Draw(ov); A = lambda z: int(255 * a * z)
        pts = {0: [0 + 1, 2 + 1], 1: [0, 1], 2: [], 3: [1, 3], 4: [1, 5]}[k]
        cz = {0: .93, 1: .08, 3: 1.06, 4: 1.15}
        for j, h in enumerate(pts):
            x, y = screen(v, hb[h][0], hb[h][1], cz[k]); d.rectangle((x - 9, y - 9, x + 9, y + 9), outline=A(.95), width=2)
            rpm = speed(t) / 3.6 / (2 * math.pi * hb[h][2]) * 60; d.line((x, y + 9, x, 1100), fill=A(.38), width=1); d.text((x + 9, 1100), f"{rpm:,.0f} rpm", font=fonts["rpm"], fill=A(.85), anchor="ls")
        img = over(img, np.asarray(ov, np.float32) / 255, 255.0)
    n = np.random.default_rng(fi).random((H, W, 1), np.float32) - .5
    return np.clip(img + n * 1.6 + .5, 0, 255).astype(np.uint8)


def work(fi): return frame(fi).tobytes()


if __name__ == "__main__":
    cv2.setNumThreads(1); setup()
    if sys.argv[1] == "stills":
        out = sys.argv[2]; os.makedirs(out, exist_ok=True)
        def job(t): Image.fromarray(frame(int(round(t * FPS)))).save(f"{out}/s_{t:05.2f}.png")
        frame(66); frame(330)
        with Pool(4) as p: p.map(job, [float(x) for x in sys.argv[3:]], chunksize=1)
    else:
        frame(66); frame(330)
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-maxrate", "14M", "-bufsize", "28M", "-pix_fmt", "yuv420p", "-colorspace", "bt709",
                               "-color_primaries", "bt709", "-color_trc", "bt709", "-vf", "scale=out_color_matrix=bt709", "-movflags", "+faststart", sys.argv[2]], stdin=subprocess.PIPE)
        with Pool(4) as p:
            for b in p.imap(work, range(NF)): ff.stdin.write(b)
        ff.stdin.close(); ff.wait()
