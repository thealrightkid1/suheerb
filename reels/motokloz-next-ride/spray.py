"""Water thrown up by the landing and by the hull afterwards, plus tyre smoke: simple ballistics with drag, worked out per drop."""
import numpy as np
from motion import *
G = 9.81; SLOW = .86                                     # spray time runs a touch slow, for weight


def _fly(p0, v0, k, q):
    e = (1 - np.exp(-k * q)) / k; p = p0 + v0 * e[:, None]; p[:, 2] -= G / k * (q - e); v = v0 * np.exp(-k * q)[:, None]; v[:, 2] -= G * e; return p, v


def _burst(r, n, nc):
    """the crown: fingers of water, each finger a run of drops sharing a direction"""
    c = r.integers(0, nc, n); a = r.uniform(0, 2 * np.pi, nc); el = np.radians(r.uniform(24, 72, nc)); sp = np.minimum(r.gamma(7, 1.05, nc), 10.5) * (1 - .25 * np.cos(a)); sp *= 1 + .35 * np.abs(np.sin(a)); d = np.column_stack([np.sin(a) * np.cos(el), np.cos(a) * np.cos(el) * .8, np.sin(el)])
    u = r.beta(1.6, 1.1, n); v = d[c] * (sp[c] * (.25 + .85 * u))[:, None] + r.normal(0, 1, (n, 3)) * (.14 + .55 * (1 - u))[:, None]; v[:, 1] += 9.5 * r.uniform(.5, 1.0, n); p = np.column_stack([.55 * np.sin(a[c]), YS + .3 + 1.3 * np.cos(a[c]), np.full(n, LAKE)]) + r.normal(0, .12, (n, 3)) * [1, 1, .2]; return np.full(n, TS) + r.exponential(.022, n), p, v


def _hull(r, n):
    """sheets off both sides of the bow, and the jet's rooster tail"""
    b = TS + .05 + 2.3 * r.random(n); w = r.random(n) < .60; c = np.array([centre(x) for x in np.linspace(TS, TS + 2.5, 400)]); tt = np.linspace(TS, TS + 2.5, 400); y = np.interp(b, tt, c[:, 1]); vy = np.gradient(c[:, 1], tt); vy = np.interp(b, tt, vy); s = r.choice([-1, 1], n)
    pulse = .72 + .28 * np.sin(b * 31 + s) * np.sin(b * 13.7 + 2 * s) + .5 * np.exp(-3 * (b - TS)); fing = np.sin(b * 190 + s * 2) * .5 + np.sin(b * 83) * .5
    vs = np.column_stack([s * (3.6 + 1.5 * r.random(n) + .9 * fing) * pulse, vy * r.uniform(.45, .80, n), (1.5 + 2.1 * r.random(n) + .5 * fing) * pulse]); ps = np.column_stack([s * r.uniform(.40, .62, n), y + r.uniform(-.9, 1.1, n), LAKE + .05 + 0 * b])
    k = r.integers(0, 60, n); f2 = np.random.default_rng(3).normal(0, 1, (60, 2)); vj = np.column_stack([f2[k, 0] * .42, vy * .30 + r.normal(0, .6, n), (5.6 + .7 * f2[k, 1]) * r.uniform(.55, 1.04, n) * (.55 + .45 * ss(TS + .15, TS + .6, b))]); pj = np.column_stack([r.normal(0, .07, n), y - 1.75, LAKE + 0 * b])
    return b, np.where(w[:, None], ps, pj) + r.normal(0, .03, (n, 3)), np.where(w[:, None], vs, vj) + r.normal(0, .22, (n, 3))


def drops(t, kind="drop"):
    """positions, velocities, sizes of everything in the air at time t"""
    if t < TS: return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0)
    r = np.random.default_rng(8 if kind == "drop" else 9); nb, nh = (150000, 260000) if kind == "drop" else (420000, 620000); A, B = _burst(r, nb, 420), _hull(r, nh); b, p, v = (np.concatenate([x, y]) for x, y in zip(A, B)); n = len(b)
    s = (.0042 * np.exp(r.normal(0, .55, n))).clip(.0016, .020) * np.where(np.arange(n) < nb, 1.45, 1.0) if kind == "drop" else np.ones(n); k = np.clip(.0034 / s, .15, 3.0) * .9 if kind == "drop" else r.uniform(1.6, 4.2, n); q = (t - b) * SLOW; u = q > 0; P, V_ = _fly(p[u], v[u], k[u], q[u]); life = np.full(u.sum(), 9.) if kind == "drop" else r.uniform(.35, 1.5, n)[u]; ok = (P[:, 2] > LAKE - .02) & (q[u] < life)
    if kind == "mist": P[:, 0] += .35 * q[u] * np.sin(3 * P[:, 1] + 2 * P[:, 2]); return P[ok], (1 - q[u] / life)[ok], (.030 + .20 * q[u])[ok]
    return P[ok], V_[ok] * SLOW, s[u][ok]


# ------------------------------------------------------------------ the lake surface
_r = np.random.default_rng(4); _L = np.geomspace(.55, 17, 34); _A = .0068 * _L ** .92; _D = .5 + _r.normal(0, .62, 34); _F = _r.uniform(0, 6.283, 34)
def water(x, y, t):
    """height and foam"""
    z = 0 * x
    for l, a, d, f in zip(_L, _A, _D, _F): k = 2 * np.pi / l; ph = k * (x * np.sin(d) + y * np.cos(d)) - np.sqrt(G * k) * t + f; z = z + a * (np.sin(ph) + .22 * np.cos(2 * ph))
    foam = 0 * x
    if t > TS:
        a = np.maximum(y_age(y, t), 0) * ((y > YS - 1) & (y < centre(t)[1] + .6)); on = (y > YS - .8) & (a > 0); j = .5 * vnoise(x * 2.1, y * 1.6) + .3 * vnoise(x * 5.3, y * 4.7) + .2 * vnoise(x * 13, y * 11); X = np.abs(x); arm = .55 + 2.3 * a ** .75; g = np.exp(-a * .75)
        z = z + on * (-.30 * np.exp(-a * 2.2) * np.exp(-(X / .55) ** 2) + .24 * g * np.exp(-((X - arm) / (.26 + .5 * a)) ** 2) + .16 * np.exp(-a * 1.1) * np.exp(-(X / (.4 + .5 * a)) ** 2) * ss(.15, .5, a) * (1 + 1.3 * j) + .07 * j * np.exp(-a * .8) * (X < arm + .4))
        foam = on * np.maximum((1 - ss(arm * .55, arm * 1.06, X + .55 * j)) * (.42 + .58 * np.exp(-a * 1.3)), .9 * np.exp(-((X - arm - .1 * j) / (.16 + .28 * a)) ** 2) * np.exp(-a * .55))
        q = t - TS; R = np.hypot(x, (y - YS - 1.5 * (1 - np.exp(-2 * q))) * .85); R0 = .6 + 5.2 * (1 - np.exp(-1.5 * q)); z = z + .62 * np.exp(-2.1 * q) * ss(0, .06, q) * np.exp(-((R - R0) / (.35 + .5 * q)) ** 2) * (1 + .5 * j) - .55 * np.exp(-5 * q) * ss(0, .05, q) * np.exp(-(R / (R0 * .7)) ** 2)
        foam = np.maximum(foam, (1 - ss(R0 * .75, R0 * 1.12, R + 1.0 * j)) * (.40 + .6 * np.exp(-1.0 * q)) * ss(0, .05, q))
    return z, np.clip(foam, 0, 1)


def smoke(t):
    """tyre smoke behind the rear wheels, then dust off the lip of the ramp"""
    n = 52000; r = np.random.default_rng(6); b = np.sort(r.uniform(-.9, TL + .02, n)); c = ride = VY * (b - TL); s = r.choice([-1, 1], n); k = (b * 26).astype(int) + 200 * (s > 0); cl = np.random.default_rng(7).normal(0, 1, (400, 3))[k % 400]; q = t - b; u = (q > 0) & (q < 2.2); q = q[u]; cl = cl[u]; n = len(q)
    p0 = np.column_stack([s * .80, c - 1.28, ramp(c - 1.28) + .06])[u]; e = (1 - np.exp(-2.4 * q)) / 2.4; v = np.column_stack([s[u] * (.5 + .4 * np.abs(cl[:, 0])) + .35 * cl[:, 1], 9.5 + 2.2 * cl[:, 1], .95 + .55 * cl[:, 2]]); P = p0 + v * e[:, None]; g = .10 + .50 * np.sqrt(q); P = P + r.normal(0, 1, (len(b), 3))[u] * g[:, None] * [.62, 1.0, .52]
    a = P * 1.5; P = P + .30 * np.sqrt(q)[:, None] * np.column_stack([np.sin(a[:, 1] + 2.1 * a[:, 2]), np.cos(a[:, 0] + 1.3 * a[:, 2]), np.sin(a[:, 0] * 1.4 + a[:, 1])]); P[:, 2] = np.abs(P[:, 2] - ramp(P[:, 1]) * (P[:, 1] < 0)) + ramp(P[:, 1]) * (P[:, 1] < 0); return P, np.exp(-1.15 * q) * ss(0, .05, q), .05 + .22 * np.sqrt(q)
