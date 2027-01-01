"""
"Next Ride" test: who is where, when. Shared by the finished worlds (world.py), the mesh world (mesh.py) and the finishing (finish.py).
Metres and seconds. y = direction of travel, z = up. The cliff edge is at y = 0, road level z = 0, the lake at z = LAKE.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator, CubicSpline
FPS, NF, W, H = 30, 192, 1080, 1920
TL, TS = 1.20, 4.30                     # launch, splash
V, RAMP_L, RAMP_H = 32.0, 12.0, 1.55
ANG = 2 * RAMP_H / RAMP_L               # slope at the lip
M_IN, M_OUT = (2.02, 2.50), (3.50, 4.02)  # finished world -> mesh, mesh -> finished world
MORPH = (2.36, 3.62)                    # car -> jet ski
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
_t = np.linspace(0, 8, 8001); _r = 1 - .42 * ss(1.55, 2.5, _t) * (1 - ss(3.45, 4.15, _t)); _tau = np.concatenate([[0], np.cumsum((_r[1:] + _r[:-1]) / 2 * np.diff(_t))]); _tau -= np.interp(TL, _t, _tau)
tau = lambda t: np.interp(t, _t, _tau)   # flight time, slowed in the middle
VY, VZ = V * np.cos(np.arctan(ANG)), V * np.sin(np.arctan(ANG)); ZC = .58
ramp = lambda y: RAMP_H * np.clip((np.asarray(y, float) + RAMP_L) / RAMP_L, 0, 1) ** 2
FT = float(tau(TS)); YS = VY * FT; LAKE = RAMP_H + ZC + VZ * FT - 4.905 * FT ** 2 - .42; VI = VZ - 9.81 * FT
ride_y = lambda q: YS + 21 * q + (VY - 21) * (1 - np.exp(-2.6 * q)) / 2.6
y_age = lambda y, t: t - TS - np.interp(y, ride_y(_t), _t)          # seconds since the ski passed y


def centre(t):
    """centre of the vehicle"""
    t = np.asarray(t, float); q = tau(t); a = np.maximum(t - TS, 0)
    y = np.where(t < TL, VY * (t - TL) * 1.0, np.where(t < TS, VY * q, ride_y(a))); zr = ramp(y) + ZC
    z = np.where(t < TL, zr, np.where(t < TS, RAMP_H + ZC + VZ * q - 4.905 * q * q, LAKE + .42 + np.exp(-5.5 * a) * np.sin(15 * a) * VI / 15 * .40 + .05 * np.sin(5.3 * a) * ss(.5, 1, a)))
    return np.stack([.28 * ss(5.0, 6.6, t) * 0 + 0 * t, y, z], -1)
def attitude(t):
    """pitch (nose up +), roll (right side down +), yaw"""
    p = PchipInterpolator([0, .84, 1.08, 1.20, 1.7, 2.3, 3.0, 3.7, 4.28, 4.42, 4.62, 4.95, 5.4, 7], [0, 0, .20, .25, .17, .02, -.10, -.20, -.27, -.10, .24, .15, .085, .07]); r = PchipInterpolator([0, 1.25, 1.9, 2.5, 3.1, 3.7, 4.3, 4.8, 5.4, 7], [0, 0, -.07, -.30, -.16, .16, .05, -.10, .05, .09]); w = PchipInterpolator([0, 1.25, 2.4, 3.2, 4.2, 5, 7], [0, 0, .05, .09, 0, .02, .04])
    return float(p(t)), float(r(t)), float(w(t))
def rot(p, r, w):
    cp, sp, cr, sr, cw, sw = np.cos(p), np.sin(p), np.cos(r), np.sin(r), np.cos(w), np.sin(w)
    return np.array([[cw, -sw, 0], [sw, cw, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]]) @ np.array([[cr, 0, sr], [0, 1, 0], [-sr, 0, cr]])
CAR_C, SKI_C = np.array([0, 2.25, ZC]), np.array([0, 1.55, .42])
def place(t, c):
    """rotation and origin for a model whose pivot is c"""
    R = rot(*attitude(t)); return R, centre(t) - R @ c


_k = np.array([ # t    camera from the vehicle    looking at, from the vehicle
    [-.30, -1.15, -6.4, .62, .00, 3.0, .55], [.50, -1.30, -6.7, .75, .00, 3.0, .50], [1.20, -1.25, -7.6, 1.55, .00, 3.2, .05], [1.75, -2.00, -7.9, 2.75, .05, 3.4, -.75], [2.20, -4.30, -6.5, 2.35, .10, 1.6, -.40], [2.70, -6.30, -4.3, 1.25, .05, .30, .10],
    [3.25, -6.50, -3.5, .85, .00, .15, .25], [3.70, -4.90, -5.6, 1.35, .00, .60, .05], [4.10, -2.70, -6.3, 1.75, .00, 1.5, -.10], [4.50, -2.10, -7.1, 1.50, .00, 1.8, .55], [5.10, -2.30, -7.0, 1.15, .00, 1.8, .95], [5.80, -3.00, -6.1, .95, .00, 1.6, 1.00], [6.60, -3.70, -5.4, .90, .00, 1.4, 1.00]])
_cam = CubicSpline(_k[:, 0], _k[:, 1:], bc_type="natural")
def _anchor(t):
    u = t + np.linspace(-.28, .28, 29); w = np.exp(-(np.linspace(-1, 1, 29) / .5) ** 2); w /= w.sum(); c = centre(t).copy(); k = float(ss(TS - .30, TS - .02, t)); s = (centre(u) * w[:, None]).sum(0); c[2] = c[2] * (1 - k) + k * (LAKE + .42 + (s[2] - LAKE - .42) * .5); return c
LENS = 35.0
def _n(t, k): return np.sin(t * k) * .6 + np.sin(t * k * 1.73 + 1.3) * .4
def camera(t):
    """position, 3x3 rotation (columns: right, up, back)"""
    q = _cam(t); c = _anchor(t); p = c + q[:3]; l = c + q[3:]; h = .6 * np.exp(-7 * max(t - TS, 0)) * (t > TS) + .25 * np.exp(-8 * abs(t - TL)) + .08 * (t < TL) + .05 * (t > TS)
    p = p + h * np.array([.10 * _n(t, 47), 0, .12 * _n(t, 61)]); f = l - p; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r); u = np.cross(r, f); a = float(np.interp(t, [0, 1.3, 2.4, 3.0, 3.8, 4.6, 7], [0, 0, -.06, -.03, .05, 0, .01])) + h * .05 * _n(t, 39); r, u = r * np.cos(a) + u * np.sin(a), u * np.cos(a) - r * np.sin(a)
    return p, np.stack([r, u, -f], 1)
def project(P, t, w=W, h=H):
    """pixel x, y and depth"""
    p, R = camera(t); q = (np.asarray(P, float) - p) @ R; d = -q[..., 2]; f = LENS / 36 * w; return w / 2 + f * q[..., 0] / d, h / 2 - f * q[..., 1] / d, d


# ------------------------------------------------------------------ the two landscapes
def _vn():
    import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "motokloz-road"))
_P = np.random.default_rng(11).random((256, 256))
def vnoise(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float); i, j = np.floor(x).astype(int), np.floor(y).astype(int); f, g = x - i, y - j; u, v = f * f * f * (f * (f * 6 - 15) + 10), g * g * g * (g * (g * 6 - 15) + 10)
    a, b, c, d = _P[i & 255, j & 255], _P[(i + 1) & 255, j & 255], _P[i & 255, (j + 1) & 255], _P[(i + 1) & 255, (j + 1) & 255]; return (a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v) * 2 - 1
def fbm(x, y, o=5, g=.5):
    s, a = 0, 1
    for k in range(o): s = s + a * vnoise(x + 17.3 * k, y - 9.1 * k); x, y = 1.98 * (.8 * x - .6 * y), 1.98 * (.6 * x + .8 * y); a *= g
    return s
DEEP = -175.0
river = lambda y: 70 + 120 * np.sin(y / 330 + .5) + 45 * np.sin(y / 140)
def land_a(x, y):
    """a shelf of road, a horseshoe of cliffs, a forested valley far below"""
    x, y = np.asarray(x, float), np.asarray(y, float); edge = 2.0 + 760 * ss(38, 330, x) + 420 * ss(70, 420, -x) + (16 * fbm(x / 46 + 3, y / 60, 4) + 5 * fbm(x / 9, y / 9, 3)) * ss(7, 26, np.abs(x)); s = y - edge
    top = fbm(x / 42, y / 42, 5) * 1.6 * ss(9, 45, np.abs(x)) + fbm(x / 7, y / 7, 3) * .13 * ss(6, 15, np.abs(x)) - .25 * ss(5, 9, np.abs(x)) + 70 * ss(60, 420, np.abs(x)) * (1 + .4 * vnoise(x / 120, y / 160)) + ss(300, 1300, np.abs(x)) * 190
    low = DEEP + 16 * fbm(x / 190, y / 190, 5) + 150 * ss(330, 1100, np.abs(x - 40)) * (1 + .4 * vnoise(x / 260, y / 300)) - 15 * np.exp(-((x - river(y)) / 34) ** 2) + 40 * ss(1500, 2600, y)
    d = ss(0, 60, s); d = d + .09 * np.sin(d * 21 + 3 * fbm(x / 60, y / 60, 2)) * np.sin(np.pi * d); scree = ss(40, 210, s)
    return top * (1 - d) + d * ((low + 62 * (1 - scree)))
def land_b(x, y):
    """a wide lake between wooded shores"""
    x, y = np.asarray(x, float), np.asarray(y, float); n = 60 * vnoise(x / 300, y / 260); l = ss(150, 520, -x + n) * (95 + 50 * vnoise(x / 210, y / 260)) + ss(210, 640, x + n) * (120 + 60 * vnoise(x / 240 + 5, y / 280)) + 190 * ss(600, 1500, np.abs(x)); r = 50 * ss(1250, 2300, y + 2 * n)
    return LAKE - 5 + np.maximum(l, r) + 7 * fbm(x / 60, y / 60, 4) * ss(4, 30, np.maximum(l, r))


if __name__ == "__main__":
    print("flight", round(FT, 2), "s; splash at y", round(YS, 1), "lake", round(LAKE, 2), "impact vz", round(VI, 1))
    for f in range(0, NF, 12):
        t = f / FPS; c = centre(t); p, R = camera(t); u, v, d = project(c, t); print(f, round(t, 2), "veh", c.round(1), "cam", p.round(1), "px", int(u), int(v), "d", round(float(d), 1))
