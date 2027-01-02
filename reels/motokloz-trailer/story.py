"""
The trailer's story: who drives where, what hits what, and where every camera is. Nothing is drawn here.
One continuous ride in six legs. Each leg ends with a JOLT (a hit), and that hit is what turns one vehicle into the next.
Metres, seconds. Local axes of a leg: y = first direction of travel, x right, z up. Angles: yaw left +, pitch nose up +, roll right side down +.
"""
import os, sys
import numpy as np
from scipy.interpolate import PchipInterpolator, CubicSpline
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "motokloz-next-ride"))
from motion import vnoise, fbm, rot
FPS = 30; DS = 1 / 240; G = 9.81
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
Rz = lambda a: np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1.]])
def key(k): k = np.array(k, float); return (lambda s: np.interp(s, k[:, 0], k[:, 1])) if len(k) < 2 else (lambda s, f=PchipInterpolator(k[:, 0], k[:, 1]), a=k[0, 0], b=k[-1, 0]: f(np.clip(s, a, b)))
# middle of each model (y), and the points that can touch the ground
MID = dict(bike=1.05, car=2.25, sled=1.35, ski=1.60, truck=3.0, rv=4.0)
TOUCH = dict(bike=[(0, .33), (0, 1.76)], car=[(x, y) for x in (-.98, .98) for y in (.846, 3.645)], truck=[(x, y) for x in (-1.02, 1.02) for y in (1.32, 4.68)], rv=[(x, y) for x in (-.95, .95) for y in (2.54, 6.55)], sled=[(x, y) for x in (-.3, .3) for y in (.25, 2.5)], ski=[(0, 1.60)])
WHEEL = dict(bike=.300, car=.385, truck=.423, rv=.376)


class Leg:
    def __init__(s, kind, S, v, course, slip, pitch=((0, 0), (1, 0)), roll=((0, 0), (1, 0)), air=(), road=None, lean=0.0, sway=1.0, s0=0.0, tail=0.0, z=None):
        s.kind, s.S = kind, S; t = s.t = np.arange(s0, S + tail + DS / 2, DS); s.s0 = s0; i0 = int(round(-s0 / DS)); V = key(v)(t); ch = gaussian_filter1d(key(course)(t), 18); cs = lambda q: np.concatenate([[0], np.cumsum((q[1:] + q[:-1]) / 2 * DS)])
        x, y = cs(-np.sin(ch) * V), cs(np.cos(ch) * V); s.x, s.y = x - x[i0], y - y[i0]; s.ch, s.v = ch, V; s.sl = gaussian_filter1d(key(slip)(t), 6, mode="nearest"); s.dist = cs(V); s.road = None
        if road: s.make_road(*road)
        s.p, s.r = key(pitch)(t), key(roll)(t); s.air = air; s.lean, s.sway = lean, sway; s.zfix = z
    def make_road(s, leave, kb, kf, turn):
        """centre line: the driven path up to 'leave', then its own bend"""
        n = int((leave - s.s0) / DS); X, Y = list(s.x[:n:24]), list(s.y[:n:24]); c = s.ch[n]; x, y = X[-1], Y[-1]; a = 0
        for _ in range(700): a = min(abs(turn), a + abs(kf) * 1.0); q = c + np.sign(turn) * a; x -= np.sin(q); y += np.cos(q); X.append(x); Y.append(y)
        c = s.ch[0]; x, y = X[0], Y[0]; bx, by = [], []; a = 0
        for _ in range(500): a = min(1.2, a + abs(kb)); q = c - np.sign(kb) * a; x += np.sin(q); y -= np.cos(q); bx.append(x); by.append(y)
        P = np.column_stack([bx[::-1] + X, by[::-1] + Y]); d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; u = np.arange(0, d[-1], 1.0); s.road = np.column_stack([gaussian_filter1d(np.interp(u, d, P[:, k]), 3) for k in (0, 1)]); s.rt = np.gradient(s.road, axis=0); s.rt /= np.linalg.norm(s.rt, axis=1, keepdims=True); s.tree = cKDTree(s.road)
    def lateral(s, x, y):
        """signed distance to the road centre, right +"""
        q = np.column_stack([np.ravel(x), np.ravel(y)]); d, i = s.tree.query(q); w = q - s.road[i]; return (np.sign(w[:, 0] * s.rt[i, 1] - w[:, 1] * s.rt[i, 0] + 1e-9) * d).reshape(np.shape(x))
    def finish(s):
        """heights, lean, sway: needs the ground"""
        k = s.kind; g = lambda x, y: s.ground(x, y); z = g(s.x, s.y); e = .8; yaw = s.ch + s.sl; fx, fy = -np.sin(yaw), np.cos(yaw); gx, gy = (g(s.x + e, s.y) - g(s.x - e, s.y)) / (2 * e), (g(s.x, s.y + e) - g(s.x, s.y - e)) / (2 * e); up = np.ones_like(z)
        for a, b in s.air: up *= 1 - ss(a, a + .12, s.t) * (1 - ss(b - .06, b + .04, s.t))
        sm = lambda q, n: gaussian_filter1d(q, n, mode="nearest"); p = s.p + sm(np.arctan(gx * fx + gy * fy) * up, 16); r = s.r - sm(np.arctan(gx * fy - gy * fx) * up, 16); vx, vy = -np.sin(s.ch) * s.v, np.cos(s.ch) * s.v; ax, ay = np.gradient(vx, DS), np.gradient(vy, DS); aR, aF = sm(ax * fy - ay * fx, 20), sm(ax * fx + ay * fy, 20)
        if s.lean: r = r - s.lean * sm(np.arctan(s.v * np.gradient(s.ch, DS) / G), 30)
        s.sr, s.sp = s.sway * np.clip(-.010 * aR, -.09, .09) * up, s.sway * np.clip(.007 * aF, -.06, .06) * up
        if s.zfix is None:
            C = np.array(TOUCH[k], float); low = np.min([(-np.cos(p) * np.sin(r)) * c[0] + np.sin(p) * (c[1] - MID[k]) for c in C], 0); flat = np.min([gx * (c[0] * fy + (c[1] - MID[k]) * fx) + gy * (-c[0] * fx + (c[1] - MID[k]) * fy) for c in C], 0) * up; z = z + np.maximum(0, flat - low)
            for a, b in s.air: i, j = np.searchsorted(s.t, [a, b]); u = (s.t[i:j] - a) / (b - a); z[i:j] = z[i] + (z[j] - z[i]) * u + .5 * G * (s.t[i:j] - a) * (b - s.t[i:j])
        else: z = s.zfix(s.t)
        s.z, s.P, s.R_, s.yaw = z, p, r, yaw


# ------------------------------------------------------------------ the six legs
def hills(x, y, a, r0=60, r1=420, seed=0): q = np.hypot(x, y); return a * ss(r0, r1, q) * (1 + .55 * fbm(x / 210 + seed, y / 210, 4))
A = Leg("bike", 7.0, [(-9, 0), (-3, 0), (-1, 22), (0, 30), (4.9, 31), (5.6, 23), (6.5, 11), (7, 8.5)], [(-3, 0), (.6, 0), (2.2, .62), (3.0, .66), (4.2, .18), (4.9, .12), (7, .12)], [(0, 0), (5.7, 0), (6.3, .28), (6.8, .85), (7, 1.0)], [(5.0, 0), (5.35, -.10), (6.0, -.34), (6.55, -.66), (6.72, -.68), (6.9, -.36), (7.0, 0)], air=(), road=(7.0, .002, .010, -.9), lean=.74, sway=0, s0=-9)
B = Leg("car", 7.9, [(0, 8.5), (.5, 6.5), (1.1, 7), (2.0, 15), (3.4, 29), (5.5, 36), (6.5, 34), (7.3, 27), (7.9, 22)], [(0, 0), (1.8, .05), (3.2, -.42), (4.1, -.50), (5.3, .10), (6.3, .22), (7.9, .16)], [(0, 1.0), (.45, 1.28), (1.2, .95), (1.8, .42), (2.4, .08), (3.0, -.16), (3.7, -.06), (4.6, .12), (5.4, 0), (6.45, 0), (7.1, .85), (7.9, 1.50)], air=(), road=(7.22, -.002, .030, 1.9))
C = Leg("sled", 8.6, [(0, 22), (.25, 14), (.9, 15), (2, 21), (4.6, 24), (6, 24), (8.6, 25)], [(0, 0), (1.0, 0), (1.9, .34), (2.9, -.30), (3.9, .04), (4.6, 0), (6.6, 0), (7.5, .20), (8.3, -.02), (8.6, -.04)], [(0, 1.50), (.35, 1.15), (.9, .25), (1.3, 0), (1.9, .16), (2.9, -.16), (3.9, 0), (7.7, 0), (8.2, .30), (8.6, .55)], [(0, 0), (.3, .20), (.8, .10), (1.1, -.05), (1.4, 0), (4.5, 0), (4.95, .16), (5.5, -.05), (5.85, -.12), (6.1, 0)], [(0, 0), (.3, -.22), (.9, .05), (1.3, 0)], air=((0.0, .95), (4.72, 5.95)), lean=.55, sway=0)
H0, VZ = 41.0, 4.0; TS = (VZ + np.sqrt(VZ ** 2 + 2 * G * H0)) / G            # fall to the lake
def _zski(t): a = np.maximum(t - TS, 0); return np.where(t < TS, H0 + VZ * t - .5 * G * t * t, np.exp(-4.6 * a) * np.sin(11 * a) * -1.25 + .05 * np.sin(5.3 * a) * ss(.6, 1.2, a))
D = Leg("ski", 9.9, [(0, 24), (TS, 24), (TS + .25, 14), (TS + .9, 15), (5.2, 21), (7.6, 21), (8.6, 25), (9.3, 19), (9.9, 13)], [(0, 0), (TS + .7, 0), (5.0, -.10), (6.1, .95), (7.3, 2.15), (7.9, 2.30), (9.9, 2.30)], [(0, .55), (.8, .2), (2.2, -.1), (TS, 0), (5.1, 0), (5.9, .30), (7.0, .28), (7.9, 0), (8.7, 0), (9.3, .75), (9.9, 1.25)],
        [(0, .10), (.5, .40), (1.3, .15), (2.3, -.22), (TS - .05, -.40), (TS + .12, -.16), (TS + .40, .30), (TS + .85, .10), (5.2, .09), (9.9, .06)], [(0, .0), (.35, -1.0), (1.5, -5.0), (2.4, -6.28), (5.0, -6.28), (5.7, -6.90), (7.0, -6.90), (7.9, -6.28), (8.8, -6.28), (9.4, -5.98), (9.9, -6.16)], sway=0, z=_zski)
E = Leg("truck", 7.7, [(0, 13), (.5, 6), (1.1, 7), (2.2, 15), (3.6, 22), (5.6, 25), (6.5, 18), (7.3, 11), (7.7, 9.5)], [(0, 0), (1.2, 0), (2.4, .30), (3.6, .12), (4.8, -.22), (5.8, -.16), (7.7, -.16)], [(0, 1.25), (.5, 1.0), (1.2, .10), (1.8, -.30), (2.5, .20), (3.2, -.34), (4.0, .30), (4.8, -.10), (5.5, 0), (6.1, -.75), (6.7, -1.28), (7.7, -1.40)], roll=[(0, .12), (.3, -.10), (.7, .04), (1.1, 0), (6.15, 0), (6.5, -.14), (7.0, -.56), (7.25, -.63), (7.5, -.42), (7.7, 0)], road=(7.7, .0005, .008, .5))
F = Leg("rv", 4.3, [(0, 10.5), (.5, 11), (1.6, 11.5), (2.8, 8.5), (3.7, 3.4), (4.3, 0), (20, 0)], [(0, 0), (1.2, .0), (4.3, .22)], [(0, -1.40), (.5, -1.52), (1.5, -1.25), (2.5, .30), (3.3, 1.42), (4.0, 1.68), (4.3, 1.62)], roll=[(0, 0), (.16, .075), (.42, -.05), (.72, .03), (1.0, 0), (4.10, 0), (4.24, -.040), (4.5, .030), (4.8, -.015), (5.1, 0)], road=(4.3, .002, .002, .2), tail=9.0)
LEGS = [A, B, C, D, E, F]; A.cold = B.cold = False


def gA(x, y):      # a shelf road: rock wall on the left, a long drop on the right
    d = A.lateral(x, y); n = fbm(x / 26, y / 26, 4); w = ss(6.5, 14, np.abs(d)); return -.30 * ss(4.7, 6.5, np.abs(d)) * (1 - w) + w * (np.where(d < 0, 15 * ss(7, 26, -d) + 75 * ss(20, 240, -d), -60 * ss(9, 90, d) - 60 * ss(60, 300, d)) + n * (1.2 + 7 * ss(10, 70, np.abs(d)))) + hills(x, y - 120, 260, 420, 1500)
def gB(x, y):      # alpine road between snow banks, open slope beyond the hairpin
    d = B.lateral(x, y); a = np.abs(d); n = fbm(x / 24 + 7, y / 24, 4); return 1.25 * ss(4.9, 6.2, a) + ss(7, 20, a) * (np.where(d < 0, 18 * ss(8, 50, -d) + 60 * ss(30, 260, -d), -14 * ss(8, 50, d) - 70 * ss(20, 300, d)) + n * (.5 + 5 * ss(12, 80, a))) + hills(x, y - 120, 330, 420, 1500, 3)
YK = float(np.interp(4.72, C.t, C.y)); YE = float(C.y[-1]) + 2.2
def gC(x, y):      # open powder run down to a cornice
    i = np.clip(np.searchsorted(C.y, y), 0, len(C.y) - 1); xp = C.x[i]; w = np.abs(x - xp); q = np.maximum(y - 4, 0); base = -.25 * q; kick = 1.7 * ss(YK - 11, YK, y) * (y < YK) * ss(5.5, 2.5, w) + 1.1 * ss(.9, 2.2, y) * ss(5.5, 3, y); n = fbm(x / 30 + 2, y / 30, 4) * (.15 + 4.5 * ss(8, 50, w)) + 20 * ss(30, 160, w) * (1 + .4 * vnoise(x / 60, y / 60)); edge = YE + 7 * vnoise(x / 17, 3.3) * ss(3, 20, w) + 24 * ss(15, 120, w); return base + kick + n - 420 * ss(0, 46, y - edge) - 120 * ss(40, 500, y - edge) * 0
xe, ye, ce = float(D.x[-1]), float(D.y[-1]), float(D.ch[-1])
def gD(x, y):      # the lake (level 0), cliffs behind, a boat ramp on the far side of the turn
    q = -np.sin(ce) * (x - xe) + np.cos(ce) * (y - ye); w = np.cos(ce) * (x - xe) + np.sin(ce) * (y - ye); n = fbm(x / 40, y / 40, 4); sh = q - 1.5 - (6 + 10 * vnoise(w / 40, 1.1)) * ss(5, 16, np.abs(w)); land = -6 + 8.0 * ss(-14, 9, sh) + .9 * ss(8, 40, sh) + 65 * ss(40, 300, sh) * (1 + .5 * n); m = ss(4.9, 8, np.abs(w)) * ss(-16, -10, q) + (1 - ss(-16, -10, q)); land = land * m + np.clip(.115 * (q + 1) - .35, -1.5, 2.3) * (1 - m) * (q < 60) + land * (1 - m) * (q >= 60)
    cl = (H0 + 22 * fbm(x / 50, y / 50, 3)) * ss(-10 - 9 * vnoise(x / 15, 2.2), -34, y) + 160 * ss(-30, -420, y); far = 210 * ss(330, 1100, np.hypot(x, y - 60)) * (1 + .5 * n); return np.maximum(land + far, cl + np.where(y < -2, -5, -60))
def gE(x, y):      # up the ramp, then a gravel road through the woods
    d = E.lateral(x, y); a = np.abs(d); n = fbm(x / 28 + 4, y / 28, 4); r = np.clip(.115 * (y + 1) - .35, -1.6, 2.3); sh = y - 1.5 - 9 * ss(5, 16, a); side = -6 + 8.3 * ss(-14, 9, sh) + 45 * ss(70, 420, a) * (1 + .4 * n) + n * (.1 + 2.5 * ss(8, 40, a)) * ss(8, 30, sh); return r * (1 - ss(4.5, 8, a)) + side * ss(4.5, 8, a) + hills(x, y - 120, 200, 420, 1500, 9) * ss(-50, 60, y)
E.xy1 = (float(E.x[-1]), float(E.y[-1]))
def gF(x, y):      # a wide gravel point beside the lake
    cx, cy = CEN[:2]; q = np.hypot(x - cx, y - cy); n = fbm(x / 30 + 6, y / 30, 4); l = ss(34, 58, (x - cx) * LK[0] + (y - cy) * LK[1] + 10 * vnoise(x / 40, y / 40)); return n * .8 * ss(42, 90, q) - 7 * l * ss(600, 300, q) + (1 - ss(-60, 60, (x - cx) * LK[0] + (y - cy) * LK[1])) * 40 * ss(60, 300, q) * (1 + .4 * n) + hills(x - cx, y - cy, 270, 420, 1500, 5)
for L, g in zip(LEGS, (gA, gB, gC, gD, gE, gF)): L.ground = g
# the last picture: the five orange segments of the logo, seen from above, with the RV as the top one
RAD = 9.5; RING = RAD * 11.8 / 12; _y = float(F.ch[-1] + F.sl[-1]); _w = np.array([-np.sin(_y), np.cos(_y)]); _i = int(round((4.3 - F.s0) / DS)); CEN = np.array([F.x[_i], F.y[_i], 0]) + np.r_[RAD * _w, 0]; UP = -_w; RT = np.array([UP[1], -UP[0]]); LK = UP * .9 + RT * -.45; LK /= np.linalg.norm(LK)
for L in LEGS: L.finish()
# chain the legs into one world: each starts exactly where, and facing the way, the last one was hit
A.ang, A.off = 0.0, np.zeros(3); A.g0 = 0.0
for a, b in zip(LEGS, LEGS[1:]):
    i, j = int(round((a.S - a.s0) / DS)), int(round(-b.s0 / DS)); b.ang = a.ang + a.ch[i] - b.ch[j]; b.off = Rz(a.ang) @ [a.x[i], a.y[i], a.z[i]] + a.off - Rz(b.ang) @ [b.x[j], b.y[j], b.z[j]]; b.g0 = a.g0 + a.S; f = np.exp(-np.maximum(b.t, 0) / .22)
    for n in ("P", "R_"): d = getattr(a, n)[i] - getattr(b, n)[j]; d -= 2 * np.pi * np.round(d / (2 * np.pi)); setattr(b, n, getattr(b, n) + d * f)
JOLT = [L.g0 + L.S for L in LEGS]
def g(leg, s): return LEGS["ABCDEF".index(leg)].g0 + s
def leg_at(q): return max(0, min(5, int(np.searchsorted(JOLT, q, side="right"))))
def to_world(L, p): return np.asarray(p, float) @ Rz(L.ang).T + L.off
def to_local(L, p): return (np.asarray(p, float) - L.off) @ Rz(L.ang)


class Pose: pass
def pose(q, k=None):
    """everything about the lead vehicle at ride time q"""
    k = leg_at(q) if k is None else k; L = LEGS[k]; s = q - L.g0; f = lambda a: float(np.interp(s, L.t, a)); o = Pose(); o.kind, o.k, o.s, o.L = L.kind, k, s, L; o.p = to_world(L, [f(L.x), f(L.y), f(L.z)]); o.ch = f(L.ch) + L.ang; o.yaw = f(L.yaw) + L.ang; o.R = Rz(0) @ rot(f(L.P), f(L.R_), o.yaw); o.sway = (f(L.sp), f(L.sr)); o.v = f(L.v); o.sl = f(L.sl); o.dist = f(L.dist) + (min(0, 0)); return o


# ------------------------------------------------------------------ the five others skidding into place (leg F, after its last jolt)
ANG6 = dict(car=61., sled=30., truck=-30., ski=-61.)      # degrees left of the RV, seen from above
def _bez(P, n=400):
    u = np.linspace(0, 1, n)[:, None]; k = len(P) - 1; from math import comb; return sum(comb(k, i) * (1 - u) ** (k - i) * u ** i * np.array(P[i], float) for i in range(k + 1))
class Mate:
    def __init__(s, kind, path, t0, t1, face, skid, turn=0.0, stand=0.0):
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]; t = s.t = np.arange(t0, t1 + 1.6, DS); u = np.clip((t - t0) / (t1 - t0), 0, 1); e = 1 - (1 - u) ** 2.1; l = e * d[-1]; s.kind, s.t0, s.t1 = kind, t0, t1; s.x, s.y = np.interp(l, d, path[:, 0]), np.interp(l, d, path[:, 1]); h = np.unwrap(np.arctan2(-np.gradient(path[:, 0]), np.gradient(path[:, 1]))); a = np.interp(l, d, h); face = face + 2 * np.pi * np.round((a[-1] - face) / (2 * np.pi)) + turn
        w = ss(t1 - skid, t1 + .10, t); s.yaw = gaussian_filter1d(a * (1 - w) + face * w + .10 * np.exp(-np.maximum(t - t1, 0) / .2) * np.sin(np.maximum(t - t1, 0) * 16) * (t > t1), 8, mode="nearest"); s.v = np.gradient(l, DS); s.ch = a; s.dist = l; s.stand = stand
    def pose(s, t):
        f = lambda a: float(np.interp(t, s.t, a)); o = Pose(); o.kind = s.kind; x, y = f(s.x), f(s.y); z = float(F.ground(np.array([x]), np.array([y]))[0]); p = -.42 * s.stand * float(ss(s.t1 - .8, s.t1 - .3, t) * (1 - ss(s.t1 + .25, s.t1 + .42, t))); d = f(s.yaw) - f(s.ch); r = -.18 * s.stand * np.sin(d) * (f(s.v) > 3); c = min(np.sin(p) * (q[1] - MID[s.kind]) for q in TOUCH[s.kind]); o.p = to_world(F, [x, y, z - min(0, c)]); o.yaw = f(s.yaw) + F.ang; o.ch = f(s.ch) + F.ang; o.R = rot(p, r, o.yaw); o.sway = (float(-.012 * s.v.max() * np.exp(-max(t - s.t1, 0) / .2) * (t > s.t1 - .3) * .3), 0.); o.v = f(s.v); o.sl = d; o.dist = f(s.dist); o.k = 5; o.s = t; return o
T6 = F.S; P6 = CEN[:2] - _w * RAD; polar = lambda a, r: CEN[:2] + r * (UP * np.cos(np.radians(a)) + RT * -np.sin(np.radians(a)))
facing = lambda a: np.arctan2(*(lambda w: (-w[0], w[1]))(CEN[:2] - polar(a, 1.)))
MATES = []
for kind, a, t0, t1 in (("car", 61, .10, 1.75), ("truck", -30, .16, 1.95), ("sled", 30, .30, 2.15), ("ski", -61, .36, 2.35)):
    sg = np.sign(a); MATES.append(Mate(kind, _bez([P6, polar(a * .35, 22), polar(a * 1.15, 30), polar(a * 1.08, 18), polar(a, RAD)]), T6 + t0, T6 + t1, facing(a), .55))
_arc = np.array([polar(a, RING) for a in np.linspace(-90, -270, 220)]); _in = _bez([P6, polar(-30, 30), polar(-84, 27), polar(-88, 13), polar(-90, RING)], 200); _out = _bez([polar(-270, RING), polar(-284, 8.3), polar(-286, 4), polar(0, 0)], 120)
NEEDLE = -32.0; BIKE = Mate("bike", np.concatenate([_in, _arc[1:], _out[1:]]), T6 + .55, T6 + 4.0, np.arctan2(*(lambda w: (-w[0], w[1]))(polar(NEEDLE, 1.) - CEN[:2])), .95, turn=0.0, stand=1.0); MATES.append(BIKE)


# ------------------------------------------------------------------ the cut: every shot, its time map, its camera
SHOTS = []; CARDS = []
class Shot:
    def __init__(s, name, dur, tm, mode, keys, ref=None, shake=.5, ph=None, pl=.92, lag=0.0, **k):
        s.name, s.dur, s.mode, s.shake, s.lag, s.pl = name, dur, mode, shake, lag, pl; s.t0 = SHOTS[-1].t1 if SHOTS else 0.0; s.t1 = s.t0 + dur; s.k = k; s.card = k.get("card"); s.jolt = []; SHOTS.append(s); s.no = sum(1 for q in SHOTS if not q.card)
        if s.card: return
        T = np.array([(a, g(*b)) for a, b in tm]); s.q = PchipInterpolator(T[:, 0], T[:, 1]) if np.ptp(T[:, 1]) > 0 else (lambda x, c=T[0, 1]: c + 0 * np.asarray(x, float)); s.qe = (T[0, 0], T[-1, 0]); s.cam = {}
        for f, K in (("wide", keys), ("phone", ph or keys)): K = np.array([[a, *b, *c, d, *(e or [0])] for a, b, c, d, *e in K], float); s.cam[f] = CubicSpline(K[:, 0], K[:, 1:], bc_type="natural") if len(K) > 2 else PchipInterpolator(np.r_[K[:, 0], K[-1, 0] + 1], np.r_[K[:, 1:], K[-1:, 1:]]) if len(K) == 1 else (lambda x, K=K: K[0, 1:] + (K[1, 1:] - K[0, 1:]) * np.clip((x - K[0, 0]) / (K[1, 0] - K[0, 0]), 0, 1))
        s.ref = pose(g(*ref)) if ref else None; lo, hi = s.q(0), s.q(dur); s.jolt = [(k, s.when(j)) for k, j in enumerate(JOLT) if lo + 1e-6 < j < hi - 1e-6]
    def when(s, q):
        a, b = 0.0, s.dur
        for _ in range(50): m = (a + b) / 2; a, b = (m, b) if s.q(m) < q else (a, m)
        return a
def _n(t, k, h): return .55 * np.sin(t * k + h) + .30 * np.sin(t * k * 1.83 + 1.3 + 2 * h) + .15 * np.sin(t * k * 3.1 + 4 * h)
def camera(s, t, fmt):
    """position, rotation (columns right, up, back), focal length in pixels for a 1280-wide frame"""
    if hasattr(s, "view"): return s.view(t)
    tau = t - s.t0; K = s.cam[fmt](tau); q = float(s.q(np.clip(tau, 0, s.dur))); L = LEGS[leg_at(q)]; m = s.mode
    if m == "final": o = to_world(F, CEN); ax = np.stack([np.r_[RT, 0], np.r_[UP, 0], [0, 0, 1]], 1); ax = Rz(F.ang) @ ax; p = o + ax @ K[:3]; l = o + ax @ K[3:6]
    else:
        w = np.linspace(-.22, .22, 9); P = [pose(float(s.q(np.clip(tau + x - s.lag, 0, s.dur)))) for x in w * (.8 if m != "body" else .05)]; c = np.mean([u.p for u in P], 0); now = pose(q)
        if m == "body": c = now.p; a = np.mean([u.yaw for u in P])
        elif m == "chase": a = np.mean([u.ch for u in P])
        else: a = s.ref.ch
        ax = Rz(a); o = s.ref.p if m == "fix" else c; p = o + ax @ K[:3]; l = c + ax @ K[3:6]
        gL = [LEGS[leg_at(q)]]; u = to_local(gL[0], p)
        if s.k.get("floor", True): gz = float(gL[0].ground(np.array([u[0]]), np.array([u[1]]))[0]); gz = max(gz, 0.0 if gL[0] is D else -1e9); p[2] = max(p[2], gz + gL[0].off[2] + .16)
    h = s.shake
    for k, tj in s.jolt: h += 3.4 * np.exp(-(tau - tj) * 5.5) * (tau >= tj)
    for tj, a in s.k.get("bumps", ()): h += a * np.exp(-(tau - tj) * 5.5) * (tau >= tj)
    f = l - p; dist = np.linalg.norm(f); f /= dist; r = np.cross(f, [0, 0, 1]) if abs(f[2]) < .9995 else ax[:, 0]
    if m == "final": e = ss(-.93, -.985, f[2]); r = r / np.linalg.norm(r) * (1 - e) + ax[:, 0] * e
    r /= np.linalg.norm(r); u = np.cross(r, f); lens = K[6]; z = 35 / lens; ya, pi, ro = .0062 * h * z * _n(t, 23, 1), .0062 * h * z * _n(t, 27, 2), K[7] + .0055 * h * _n(t, 19, 3); f = f + r * ya + u * pi; f /= np.linalg.norm(f); r = np.cross(f, u); r /= np.linalg.norm(r); u = np.cross(r, f); r, u = r * np.cos(ro) + u * np.sin(ro), u * np.cos(ro) - r * np.sin(ro); return p, np.stack([r, u, -f], 1), lens / 36 * 1280 * (1.0 if fmt == "wide" else s.pl if isinstance(s.pl, float) else s.pl[0] + (s.pl[1] - s.pl[0]) * float(ss(.1, .9, tau / s.dur)))


X = (0, 0, 0)
Shot("Ignition", 2.1, [(0, ("A", -6)), (2.1, ("A", -6))], "chase", [(0, (1.25, 3.1, .62), (.05, .55, .84), 42), (2.1, (.72, 2.35, .80), (.0, .55, .90), 42)], shake=.15, night=True)
Shot("card", .95, None, None, None, card="ONE ROAD.")
Shot("Full lean", 1.7, [(0, ("A", .95)), (1.7, ("A", 2.65))], "chase", [(0, (-3.6, 2.5, .42), (0, .5, .72), 26), (1.0, (-2.9, .9, .36), (0, .35, .70), 26), (1.7, (-2.5, -1.2, .50), (0, .3, .72), 28)], shake=1.1, ph=[(0, (-3.9, 2.8, .42), (0, .4, .85), 30), (1.0, (-3.1, 1.3, .36), (0, .25, .80), 30), (1.7, (-2.7, -1.0, .50), (0, .2, .82), 32)])
Shot("Ground pass", 1.25, [(0, ("A", 3.05)), (1.25, ("A", 4.35))], "fix", [(0, (.95, 0, .18), (0, 0, .75), 21), (1.25, (.95, .2, .18), (0, 0, .75), 21)], ref=("A", 3.92), shake=.8, lag=.02, pl=(1.45, .92))
Shot("Stoppie. Slam.", 4.6, [(0, ("A", 4.75)), (.9, ("A", 5.95)), (1.75, ("A", 6.62)), (2.35, ("A", 6.9)), (2.5, ("A", 7.0)), (3.4, ("B", .16)), (4.0, ("B", .45)), (4.6, ("B", .95))], "chase",
     [(0, (2.2, 9.0, .55), (0, 0, .75), 44), (.9, (3.0, 5.2, .42), (0, 0, .80), 34), (1.75, (4.5, 2.2, .38), (0, 0, .85), 31), (2.5, (4.9, -.6, .36), (.1, 0, .70), 29), (3.4, (4.9, -3.6, .70), (0, 0, .65), 27), (4.6, (2.6, -7.0, 1.15), (0, .4, .60), 28)], shake=.7, lag=.03)
Shot("Burning rubber", 3.3, [(0, ("B", .95)), (1.2, ("B", 1.38)), (2.0, ("B", 1.9)), (3.3, ("B", 3.2))], "body", [(0, (-2.05, -2.15, .24), (-.80, -1.20, .34), 34), (1.1, (-1.95, -2.55, .26), (-.78, -1.15, .36), 32), (2.1, (-1.05, -6.0, .95), (0, .8, .60), 27), (3.3, (-.30, -7.6, 1.75), (0, 2.6, .60), 27)], shake=.9, pl=(.74, 1.0))
Shot("Mountain wide", 1.5, [(0, ("B", 3.5)), (1.5, ("B", 5.0))], "fix", [(0, (-19, -30, 34), (0, 7, 0), 27), (1.5, (-15, -12, 25), (0, 5, 0), 27)], ref=("B", 4.6), shake=.35, pl=.85)
Shot("Nose cam", .9, [(0, ("B", 5.35)), (.9, ("B", 6.25))], "body", [(0, (1.55, 3.3, .34), (-.35, -2, .75), 17), (.9, (1.45, 3.1, .36), (-.35, -2, .75), 17)], shake=1.7, pl=.74)
Shot("Broadside. Snow bank.", 4.5, [(0, ("B", 6.45)), (1.0, ("B", 7.42)), (1.75, ("B", 7.9)), (2.7, ("C", .12)), (3.4, ("C", .42)), (4.5, ("C", 1.45))], "fix", [(0, (-3.4, 12.5, 3.3), (0, 0, .5), 38), (1.75, (-4.5, 10.2, 3.9), (0, 0, .5), 28), (2.7, (-5.0, 9.8, 2.9), (0, 0, .8), 25), (4.5, (-5.4, 10.4, 1.6), (0, .5, .7), 26)], ref=("B", 7.9), shake=.8, lag=.03, pl=(1.25, .95))
Shot("Powder chase", 1.5, [(0, ("C", 1.95)), (1.5, ("C", 3.55))], "chase", [(0, (3.1, 4.6, .55), (0, 0, .72), 25), (.8, (1.0, 4.9, .40), (0, 0, .75), 24), (1.5, (-2.4, 3.9, .50), (0, 0, .75), 25)], shake=1.2)
Shot("Over the lens", 1.9, [(0, ("C", 4.2)), (.5, ("C", 4.72)), (1.25, ("C", 5.1)), (1.9, ("C", 5.75))], "fix", [(0, (.55, 9.4, -2.0), (0, 0, .7), 19), (1.9, (.35, 9.4, -2.0), (0, 0, .7), 19)], ref=("C", 4.72), shake=.5, lag=.02, pl=1.3)
Shot("Rock. Tumble. Dive.", 5.3, [(0, ("C", 7.45)), (.95, ("C", 8.40)), (1.2, ("C", 8.6)), (2.1, ("D", .28)), (3.3, ("D", 1.15)), (4.4, ("D", 2.25)), (5.3, ("D", 3.15))], "dir",
     [(0, (-4.6, -6.6, 2.0), (0, 1.0, .5), 27), (1.2, (-5.6, -1.6, 1.0), (0, .4, .5), 28), (2.1, (-5.9, 2.2, .3), (0, 0, .7), 28), (3.3, (-4.4, 5.0, 1.6), (0, 0, .6), 30), (4.4, (-3.4, -3.8, 5.6), (0, .8, 0), 28), (5.3, (-2.0, -5.8, 6.2), (0, 2.0, -1.5), 26)], ref=("C", 8.6), shake=.6)
Shot("Splash", 2.0, [(0, ("D", TS - .42)), (.34, ("D", TS - .06)), (.40, ("D", TS)), (1.1, ("D", TS + .36)), (2.0, ("D", TS + 1.15))], "fix", [(0, (2.4, 12.5, .40), (0, 0, .8), 24), (2.0, (2.9, 12.8, .55), (0, 0, .8), 24)], ref=("D", TS), shake=.5, pl=(1.0, .80), bumps=((.40, 3.2),), lag=.02)
Shot("Carve", 1.8, [(0, ("D", 5.25)), (.9, ("D", 6.1)), (1.8, ("D", 7.1))], "fix", [(0, (-7.4, 1.5, .38), (0, 0, .7), 27), (1.8, (-7.0, 1.0, .42), (0, 0, .7), 27)], ref=("D", 6.1), shake=.6, lag=.03)
Shot("Hits the ramp", 4.4, [(0, ("D", 8.35)), (1.0, ("D", 9.45)), (1.45, ("D", 9.9)), (2.4, ("E", .14)), (3.2, ("E", .55)), (4.4, ("E", 1.75))], "fix", [(0, (5.0, 17.5, 3.3), (0, 0, .2), 44), (.8, (5.45, 13.7, 2.85), (0, 0, .35), 34), (1.45, (5.8, 11.0, 2.5), (0, 0, .5), 27), (2.4, (6.2, 8.6, 2.1), (0, 0, .8), 24), (4.4, (5.6, 7.2, 2.3), (0, 0, .9), 24)], ref=("D", 9.9), shake=.8, lag=.03, pl=1.0, ph=[(0, (5.0, 17.5, 3.3), (0, 0, .2), 74), (.8, (5.45, 13.7, 2.85), (0, 0, .35), 50), (1.45, (5.8, 11.0, 2.5), (0, 0, .5), 33), (2.4, (6.2, 8.6, 2.1), (0, 0, .8), 24), (4.4, (5.6, 7.2, 2.3), (0, 0, .9), 18)])
Shot("Wheel cam", 1.25, [(0, ("E", 2.0)), (1.25, ("E", 3.3))], "body", [(0, (-1.95, -2.9, .80), (-.75, 3.2, .62), 19), (1.25, (-2.0, -2.6, .72), (-.75, 3.2, .62), 19)], shake=1.9, pl=.76)
Shot("Fishtail from above", 1.3, [(0, ("E", 3.4)), (1.3, ("E", 4.75))], "chase", [(0, (2.0, -6.5, 17), (0, .9, 0), 27), (1.3, (-2.0, -4.0, 24), (0, 1.2, 0), 27)], shake=.5)
Shot("card", .85, None, None, None, card="EVERY RIDE.")
Shot("Two wheels. Slam.", 4.8, [(0, ("E", 5.25)), (.9, ("E", 6.35)), (1.8, ("E", 7.10)), (2.35, ("E", 7.48)), (2.6, ("E", 7.7)), (3.5, ("F", .16)), (4.1, ("F", .42)), (4.8, ("F", 1.0))], "chase",
     [(0, (-.5, 15, .9), (0, 0, .9), 46), (.9, (3.5, 10.5, .55), (0, 0, .9), 34), (1.8, (8.6, 5.4, .50), (0, 0, 1.0), 31), (2.6, (9.6, 2.8, .50), (0, 0, 1.0), 29), (3.5, (9.6, 4.8, .70), (0, 0, 1.25), 25), (4.8, (7.0, 10.0, 1.0), (0, 0, 1.45), 25)], shake=.7, lag=.03)
Shot("House at full send", 1.5, [(0, ("F", 1.0)), (1.5, ("F", 2.45))], "fix", [(0, (3.5, 33, 1.0), (0, 0, 1.55), 88), (1.5, (3.0, 33, 1.0), (0, 0, 1.55), 62)], ref=("F", 1.0), shake=.55, lag=.04, pl=.62)
Shot("All arrive", 8.4, [(0, ("F", 2.75)), (1.1, ("F", 4.05)), (1.45, ("F", 4.3)), (2.2, ("F", 4.62)), (6.6, ("F", 8.3)), (8.4, ("F", 9.9))], "final", [(0, (2.2, -13, .8), (0, 13, 1.8), 27), (1.45, (1.2, -11, .9), (0, 12, 1.7), 27), (2.6, (.4, -12, 3.2), (0, 9, 1.2), 25), (3.6, (0, -15, 15), (0, 5.5, 0), 20), (4.6, (0, -11, 31), (0, 3.2, 0), 20), (6.3, (0, -1.6, 50), (0, .9, 0), 24), (8.4, (0, .55, 55), (0, .85, 0), 26)],
     ph=[(0, (2.2, -13, .8), (0, 13, 1.8), 31), (1.45, (1.2, -11, .9), (0, 12, 1.7), 30), (2.6, (.4, -14, 3.6), (0, 9, 1.2), 21), (3.6, (0, -16, 19), (0, 4.5, 0), 21), (4.6, (0, -12, 35), (0, 2.5, 0), 25), (6.3, (0, -1.6, 52), (0, .9, 0), 40), (8.4, (0, .55, 56), (0, .85, 0), 44)], shake=.4)
Shot("card", 4.0, None, None, None, card="LOGO")
WAIT = 0.0      # after the hit, the vehicle holds together this long while the land is already wire
if os.environ.get("CUT") != "old": import take; WAIT = .60; SHOTS[:] = take.parts(sys.modules[__name__]); Shot("card", 4.0, None, None, None, card="LOGO")
def lake_eyes():
    """where the camera is while it is close to the lake: the water is modelled finest there"""
    if os.environ.get("CUT") == "old": return [camera(q, q.t0 + x * q.dur, "wide")[0] for q in SHOTS if q.name in ("Splash", "Carve") for x in (0, .5, .95)]
    T = SHOTS[0].T; return [T.view(x)[0] for x in np.arange(T.when(g("D", TS - .4)), T.hits[3], .3)]
def jolt_at(sh, tau):
    """the hit whose change is still under way: (which, seconds since)"""
    J = [(j, tau - tj) for j, tj in sh.jolt if j < 5 and 0 < tau - tj < 2.3 + WAIT]; return J[-1] if J else None
GONE = max(.88, .54 + WAIT); WAVE = 9.5 if WAIT == 0 else 15.0      # when the old vehicle has left; how fast the land turns to wire
DUR = SHOTS[-1].t1; NF = int(round(DUR * FPS))
def shot_at(t): return next((s for s in SHOTS if s.t0 <= t + 1e-9 < s.t1), SHOTS[-1])
if __name__ == "__main__":
    print("length", round(DUR, 2), "s,", NF, "frames;", "fall", round(TS, 2)); [print(f"{s.t0:6.2f} {s.no if not s.card else '  '} {s.name if not s.card else s.card:24s} {s.dur:.2f}", "" if s.card else [(LEGS[k].kind, round(s.t0 + x, 2)) for k, x in s.jolt]) for s in SHOTS]
    for s in SHOTS:
        if s.card: continue
        for f in ("wide",):
            o = []
            for x in np.linspace(0, s.dur - .01, 5): p, R, fl = camera(s, s.t0 + x, f); c = pose(float(s.q(x))); d = (c.p + [0, 0, .7] - p) @ R; o.append(f"({640 + fl * d[0] / -d[2]:.0f},{268 - fl * d[1] / -d[2]:.0f} d{-d[2]:.1f})")
            print(f"{s.no:2d}", s.name, *o)
