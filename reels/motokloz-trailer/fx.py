"""Smoke, snow, water, dust and sparks. Every puff is thrown by a wheel, a hull or a hit at a known moment of ride time."""
import numpy as np, story as S
from story import LEGS, pose, TOUCH, MID, Rz, ss, g
WHITE, DUST, GREY, SNOWC, FOAM = (.95, .95, .97), (.52, .42, .30), (.80, .79, .80), (.97, .98, 1.0), (.90, .96, 1.0)


def build():
    r = np.random.default_rng(3); P, K = [], []
    def puff(q, p, v, life, r0, r1, a, col, grav=0.0, drag=1.6): P.append((q, *p, *v, life, r0, r1, a, *col, grav, drag, r.uniform(0, 6.28)))
    def spark(q, p, v, life, hot=1.0, kind=0): K.append((q, *p, *v, life, hot, kind))
    N3 = lambda s: r.normal(0, s, 3)
    def contacts(o, only=None): C = np.array([(x, y - MID[o.kind], 0) for x, y in TOUCH[o.kind]], float); C = C if only is None else C[only]; return C @ o.R.T + o.p
    def wheels(a, b, rate, amt, col, only=None, size=1.0, life=1.5, lift=.7, back=1.0, alpha=.34):
        for q in np.arange(a, b, 1 / rate):
            m = amt(q)
            if m <= .02: continue
            o = pose(q); f = np.array([-np.sin(o.ch), np.cos(o.ch), 0])
            for c in contacts(o, only):
                if r.random() < min(1, m * 1.5): puff(q, c + N3(.07) + [0, 0, .10], f * o.v * .30 * r.random() - np.array([-np.sin(o.yaw), np.cos(o.yaw), 0]) * 2.2 * back * r.random() + N3(.5) + [0, 0, lift * r.uniform(.4, 1.6)], life * r.uniform(.6, 1.4), .14 * size, r.uniform(.8, 1.7) * size, alpha * min(1, m) * r.uniform(.6, 1.2), col, -.25)
    slip = lambda q: float(np.clip(abs(pose(q).sl) * 1.6 - .12, 0, 1)) * (pose(q).v > 1.5)
    def burst(q, p, v0, n, up, out, size, life, col, alpha=.5, grav=3.0, spread=.5):
        for _ in range(n): a = r.uniform(0, 6.28); k = r.random() ** .6; puff(q + r.uniform(0, .05), p + N3(spread) * [1, 1, .4], np.r_[v0[:2] * r.uniform(.1, .8) + out * k * np.array([np.cos(a), np.sin(a)]), up * r.random() ** .8], life * r.uniform(.5, 1.3), size * .22, size * r.uniform(.6, 1.5), alpha * r.uniform(.5, 1.2), col, grav)
    vel = lambda o: np.array([-np.sin(o.ch), np.cos(o.ch), 0]) * o.v
    def sparks(q, p, v, n, up=4.0, out=5.0, life=.5): [spark(q + r.uniform(0, .06), p + N3(.12), v * r.uniform(.3, 1.1) + np.r_[r.normal(0, out, 2), abs(r.normal(0, up))], life * r.uniform(.4, 1.5)) for _ in range(n)]
    # 1 motorbike: front tyre smokes under braking, the rear lands hard
    wheels(g("A", 5.1), g("A", 7.0), 90, lambda q: ss(g("A", 5.1), g("A", 5.5), q) * .8, GREY, [1], .7, 1.2, .5, 1.0, .17); o = pose(g("A", 6.999)); c = contacts(o)[0]; burst(g("A", 7.0), c, vel(o), 60, 1.4, 6.0, 1.1, .7, GREY, .20, .3); sparks(g("A", 7.0), c, vel(o), 260)
    # 2 car: burnout, then tyre smoke and blown snow
    wheels(g("B", .15), g("B", 2.3), 190, lambda q: 1 - ss(g("B", 1.7), g("B", 2.3), q), (.66, .66, .68), [0, 2], 1.15, 1.1, 1.7, .9, .20)      # smoke that curls up round the spinning tyres
    wheels(g("B", 0), g("B", 2.1), 150, lambda q: 1 - ss(g("B", 1.5), g("B", 2.2), q), (.58, .58, .61), [0, 2], 1.0, 1.4, .8, 3.4, .13); wheels(g("B", 0), g("B", .9), 60, lambda q: .8, (.58, .58, .61), [1, 3], .7, 1.0, .5, 1.0, .08); wheels(g("B", 2.1), g("B", 7.9), 34, lambda q: .5 + slip(q), SNOWC, [0, 2], 1.0, .9, .9, 1.4, .24); wheels(g("B", 6.5), g("B", 7.9), 120, slip, SNOWC, None, 1.3, 1.3, 1.3, 1.0, .42)
    o = pose(g("B", 7.899)); f = vel(o) / o.v; c = o.p + f * 1.2 + [0, 0, .5]; burst(g("B", 7.9), c, vel(o) * .75, 420, 9.5, 6.5, 2.6, 1.7, SNOWC, .62, 4.2, .9); burst(g("B", 7.92), c, vel(o) * .4, 160, 13, 4, 1.3, 1.9, SNOWC, .6, 7.0, .8)
    for _ in range(260): spark(g("B", 7.9) + r.uniform(0, .05), c + N3(.6), vel(o) * r.uniform(.3, .9) + np.r_[r.normal(0, 5, 2), abs(r.normal(3, 5))], r.uniform(.5, 1.3), .9, 1)
    # 3 snowmobile: a plume behind, sheets off the carving side, landings
    for q in np.arange(g("C", .0), g("C", 8.6), 1 / 95):
        o = pose(q); s = q - LEGS[2].g0; air = (s < .95) or (4.74 < s < 5.93); h = (o.R @ [0, 1, 0]); t = o.p - h * 1.15
        if air and r.random() < .75: continue
        for _ in range(2): puff(q, t + N3(.12) + [0, 0, .12], vel(o) * .25 - h * 3 * r.random() + N3(.7) + [0, 0, r.uniform(1.0, 4.2)], r.uniform(.5, 1.25), .16, r.uniform(.6, 1.35), .34 * r.uniform(.6, 1.2), SNOWC, 3.6)
        k = o.sl
        if abs(k) > .07 and not air: w = (o.R @ [1, 0, 0]) * np.sign(k); puff(q, o.p + h * r.uniform(-.6, 1.2) + w * .45, vel(o) * .5 + w * r.uniform(1, 4.5) + [0, 0, r.uniform(.5, 3.0)], r.uniform(.5, 1.0), .12, r.uniform(.5, 1.1), .40, SNOWC, 4.0)
    for s in (.95, 5.95): o = pose(g("C", s)); burst(g("C", s), o.p, vel(o) * .8, 120, 3.6, 4.5, 1.5, 1.0, SNOWC, .5, 4.0, .6)
    o = pose(g("C", 8.599)); c = o.p + o.R @ [.5, 1.0, .05]; burst(g("C", 8.6), c, vel(o) * .7, 150, 5, 4.5, 1.4, 1.3, SNOWC, .5, 4.5, .5); sparks(g("C", 8.6), c, vel(o) * .8, 320, 5, 4.5, .8)
    for _ in range(90): spark(g("C", 8.6) + r.uniform(0, .04), c + N3(.2), vel(o) * r.uniform(.3, 1) + np.r_[r.normal(0, 3.5, 2), abs(r.normal(2, 4))], r.uniform(.8, 1.8), .5, 2)
    # 4 jet ski: the landing, the wake, the wall of water in the turn
    o = pose(g("D", S.TS)); c = o.p * [1, 1, 0] + [0, 0, LEGS[3].off[2]]; q0 = g("D", S.TS)
    r_ = np.random.default_rng(8)      # the splash: separate jets that hang together as they rise and curl out, then a tall back-jet, then mist
    def jet(q, at, v, n, life, size, alpha):
        for f in np.linspace(.22, 1, n): puff(q + r_.uniform(0, .015), at + r_.normal(0, .05, 3) * [1, 1, 0], v * f + r_.normal(0, .22, 3), life * r_.uniform(.75, 1.15), size * r_.uniform(.8, 1.2), size * r_.uniform(2.0, 3.6), alpha * r_.uniform(.7, 1.1), FOAM, 9.8, .35)
    for n in range(74): a = n / 74 * 6.283 + r_.normal(0, .05); k = r_.uniform(3.2, 7.2); jet(q0 + r_.uniform(0, .05), c + [np.cos(a) * .6, np.sin(a) * 1.1, 0], np.r_[vel(o)[:2] * .30 + k * np.array([np.cos(a), np.sin(a)]), r_.uniform(7.5, 15.5) * (1.25 if n % 7 == 0 else 1)], 20, r_.uniform(1.1, 1.9), .085, .74)
    for n in range(16): jet(q0 + r_.uniform(.03, .14), c + r_.normal(0, .35, 3) * [1, 1, 0], np.r_[vel(o)[:2] * .22 + r_.normal(0, 1.3, 2), r_.uniform(12, 18.5)], 24, r_.uniform(1.5, 2.3), .10, .70)
    for _ in range(170): a = r_.uniform(0, 6.28); k = r_.uniform(2, 8); puff(q0 + r_.uniform(0, .12), c, np.r_[vel(o)[:2] * .3 + k * np.array([np.cos(a), np.sin(a)]), r_.uniform(2, 9)], r_.uniform(.7, 1.6), .2, r_.uniform(.8, 1.7), .17, FOAM, 8.0, .6)
    for _ in range(1500): a = r_.uniform(0, 6.28); k = r_.uniform(2, 12); spark(q0 + r_.uniform(0, .1), c, np.r_[vel(o)[:2] * .4 + k * np.array([np.cos(a), np.sin(a)]), r_.uniform(5, 18)], r_.uniform(.8, 2.3), 1.3, 1)
    for q in np.arange(g("D", S.TS + .25), g("D", 9.9), 1 / 120):
        o = pose(q); s = q - LEGS[3].g0; h = o.R @ [0, 1, 0]; k = min(1, o.v / 21) * ss(S.TS + .2, S.TS + .7, s); w = vel(pose(q + .05)) - vel(pose(q - .05)); w = -w / (np.linalg.norm(w) + 1e-6); turn = float(np.clip(abs(o.sl) * 2.2, 0, 1)); puff(q, o.p - h * 1.5 + N3(.1) + [0, 0, .1], vel(o) * .30 - h * 3 + N3(.5) + [0, 0, r.uniform(2.5, 6.5) * k], r.uniform(.5, 1.1), .12, r.uniform(.35, .85), .36 * k, FOAM, 7.5, .7)
        for z in (-1, 1): d = (o.R @ [1, 0, 0]) * z; puff(q, o.p + h * r.uniform(-.2, .8) + d * .5, vel(o) * .45 + d * r.uniform(1.5, 3.5) + [0, 0, r.uniform(.5, 1.8)], r.uniform(.3, .7), .08, r.uniform(.25, .6), .32 * k, FOAM, 6.0, .7)
        for _ in range(int(7 * turn + r.random())): puff(q, o.p + h * r.uniform(-1.4, 1.0) + w * .5, vel(o) * .55 + w * r.uniform(3, 8.5) + [0, 0, r.uniform(2, 6.5)], r.uniform(.6, 1.35), .14, r.uniform(.5, 1.3), .42, FOAM, 8.0, .6); spark(q, o.p + w * .5, vel(o) * .6 + w * r.uniform(3, 10) + [0, 0, r.uniform(2, 7)], r.uniform(.5, 1.1), .6, 1) if r.random() < .5 else None
    o = pose(g("D", 9.899)); f = vel(o) / o.v; c = o.p + f * .6; burst(g("D", 9.9), c, vel(o) * .9, 320, 8.5, 5.5, 1.7, 1.3, FOAM, .55, 9.0, .7); sparks(g("D", 9.9), c, vel(o), 380, 5, 5, .7)
    for _ in range(420): spark(g("D", 9.9) + r.uniform(0, .05), c, vel(o) * r.uniform(.3, 1.1) + np.r_[r.normal(0, 4.5, 2), abs(r.normal(4, 4))], r.uniform(.6, 1.4), .8, 1)
    # 5 truck: streams of water, then gravel dust
    for q in np.arange(g("E", 0), g("E", 1.7), 1 / 160): o = pose(q); k = 1 - ss(g("E", .7), g("E", 1.7), q); d = o.R @ [r.uniform(-1, 1), r.uniform(-2.6, 2.6), r.uniform(.3, 1.3)]; [puff(q, o.p + d, vel(o) * .5 + N3(.9) + [0, 0, .5], r.uniform(.4, .8), .08, r.uniform(.25, .6), .34 * k, FOAM, 8.0) for _ in range(2)]; spark(q, o.p + d, vel(o) * .6 + N3(1.2), .6, .6 * k, 1)
    wheels(g("E", 1.5), g("E", 7.7), 42, lambda q: .45 + .9 * slip(q), DUST, None, 1.5, 1.7, 1.0, 1.2, .25); wheels(g("E", 5.5), g("E", 7.7), 80, slip, DUST, [0, 1], 1.6, 1.7, 1.3, .6, .32)
    o = pose(g("E", 7.699)); c = contacts(o)[2:].mean(0); [burst(g("E", 7.7), p, vel(o), 90, 2.6, 6.5, 2.3, 1.5, DUST, .48, .6) for p in contacts(o)[2:]]; sparks(g("E", 7.7), c, vel(o), 260, 4, 5, .5)
    for _ in range(150): spark(g("E", 7.7) + r.uniform(0, .05), c + N3(.8) * [1, 1, .1], vel(o) * r.uniform(.3, .9) + np.r_[r.normal(0, 3.5, 2), abs(r.normal(1, 3))], r.uniform(.4, 1.0), .5, 2)
    # 6 motorhome: a very long slide
    wheels(g("F", 0), g("F", 4.25), 75, lambda q: slip(q), (.60, .54, .50), None, 1.9, 1.9, 1.1, .8, .34)
    for M in S.MATES:
        col = dict(car=GREY, truck=DUST, bike=GREY, sled=SNOWC, ski=FOAM)[M.kind]; n = dict(sled=110, ski=130).get(M.kind, 46)
        for q in np.arange(M.t0 + .12, M.t1 + .05, 1 / n):
            o = M.pose(q); sl = float(np.clip(abs(o.sl) * 1.4 + (.5 if M.kind in ("sled", "ski") else .05), 0, 1)) * min(1, o.v / 3)
            for c in contacts(o)[: 2 if M.kind not in ("truck", "car") else 4]:
                if r.random() < sl: puff(LEGS[5].g0 + q, c + N3(.15) + [0, 0, .1], vel(o) * .3 + N3(.7) + [0, 0, r.uniform(.3, 1.4) * (2.2 if M.kind in ("sled", "ski") else 1)], r.uniform(.7, 1.6), .2, r.uniform(.8, 1.8), .30, col, 1.6 if M.kind in ("sled", "ski") else -.15)
    o = pose(g("F", 4.299)); sparks(g("F", 4.3), o.p + [0, 0, .4], vel(o), 420, 6, 9, .9); burst(g("F", 4.3), o.p, vel(o), 90, 1.5, 10, 2.6, 1.3, (.60, .54, .50), .30, .2)
    P, K = np.array(P), np.array(K); return P[np.argsort(P[:, 0])], K[np.argsort(K[:, 0])]


def puffs_at(P, q):
    a = q - P[:, 0]; m = (a > 0) & (a < P[:, 7]); P = P[m]; a = a[m]; u = a / P[:, 7]; k = P[:, 15]; f = ((1 - np.exp(-k * a)) / k)[:, None]; p = P[:, 1:4] + P[:, 4:7] * f; p[:, 2] -= .5 * P[:, 14] * a * a; return p, P[:, 8] + (P[:, 9] - P[:, 8]) * np.sqrt(u), P[:, 10] * np.clip(u / .06, 0, 1) * (1 - u) ** 1.3, P[:, 11:14], P[:, 16] + a * .5, P[:, 0]
def sparks_at(K, q, h):
    a = q - K[:, 0]; m = (a > 0) & (a < K[:, 7]); K = K[m]; a = a[m]; w = lambda t: K[:, 1:4] + K[:, 4:7] * ((1 - np.exp(-.5 * t)) / .5)[:, None] - np.array([0, 0, 4.9]) * (t * t)[:, None]; return w(np.maximum(a - h, 0)), w(a), K[:, 8] * (1 - a / K[:, 7]), K[:, 9].astype(int)
