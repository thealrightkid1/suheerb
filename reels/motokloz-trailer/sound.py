"""
Rough soundtrack, made from scratch (no samples, nothing to license). Every cue time is read from story.py, so picture and sound cannot drift apart.
  python sound.py OUT.wav
"""
import sys, subprocess
import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt
from scipy.ndimage import minimum_filter1d, gaussian_filter1d
import story as S
from story import ss, SHOTS, LEGS, JOLT, pose
TAKE = SHOTS[0].mode == 'take' if not SHOTS[0].card else False; FULL = TAKE and len(SHOTS) > 1; RIDES = [SHOTS[0].T.whole()] if FULL else SHOTS; W = S.WAIT; SR = 48000; DUR = S.DUR; N = int(DUR * SR); t = np.arange(N) / SR; rng = np.random.default_rng(31); TAU = 2 * np.pi
_c = {}
def filt(x, f, kind, o=2): return sosfilt(butter(o, f, kind, fs=SR, output="sos"), x)
bp = lambda x, lo, hi: filt(x, [lo, hi], "bandpass"); lp = lambda x, f: filt(x, f, "lowpass"); hp = lambda x, f: filt(x, f, "highpass")
tt = lambda d: np.arange(int(d * SR)) / SR; noise = lambda n: rng.normal(0, 1, n); unit = lambda x: x / (np.sqrt(np.mean(x ** 2)) + 1e-9)
BUS = {k: np.zeros((2, N)) for k in ("fx", "hit", "music", "send")}
def add(x, at, gain=1.0, pan=0.0, bus="fx", w=.2):
    i = int(round(at * SR)); j = max(0, -i); x = x[j:]; i = max(i, 0); x = x[:max(0, N - i)]; a = (np.clip(pan, -1, 1) + 1) * np.pi / 4
    for c, g in ((0, np.cos(a)), (1, np.sin(a))): BUS[bus][c, i:i + len(x)] += x * g * gain * 1.414; BUS["send"][c, i:i + len(x)] += x * g * gain * 1.414 * w


def engine(rpm, cyl, body, grit):
    """firing pulses, each a little different, through the resonances of an exhaust"""
    ph = np.cumsum(rpm / 120.) / SR; k = np.floor(ph * cyl).astype(int); f = ph * cyl - k; lev = 1 + .16 * rng.normal(0, 1, k.max() + 2); off = np.tile(1 + .22 * np.sin(np.arange(cyl) * 2.4), k.max() // cyl + 2); p = np.exp(-f * 7) * np.sin(TAU * f * 1.5) * lev[k] * off[k] + .35 * noise(len(rpm)) * np.exp(-f * 9); y = .55 * lp(p, 260) * 2.2 + sum(g * bp(p, c * .82, c * 1.22) for c, g in body); return np.tanh(grit * unit(y)) / np.tanh(grit)
def sweep(d, f0, f1, width=.6):
    x = tt(d); n = noise(len(x)); c = np.log2(f0) + (np.log2(f1) - np.log2(f0)) * x / d; out = 0 * x
    for lf in np.arange(np.log2(150), np.log2(11000), .5): b = bp(n, 2 ** (lf - .3), 2 ** (lf + .3)); out += b / (b.std() + 1e-9) * np.exp(-((lf - c) / width) ** 2)
    return out / 2.2
boom = lambda d, f0, f1, q, dec: (lambda x: np.tanh(2.6 * np.sin(TAU * np.cumsum(f0 + f1 * np.exp(-x / q)) / SR) * np.exp(-x / dec)) * np.clip(x / .0015, 0, 1))(tt(d))
def brass(f, d, a=.02, bright=1.0):
    x = tt(d); return sum(np.sin(TAU * f * h * c * x + h * c * 7) / h ** (1.25 / bright) for h in range(1, 12) for c in (.9965, 1.0, 1.0035)) * (1 - np.exp(-x / a)) * np.exp(-x / (d * .42)) / 3


# voice of each engine: cylinders, resonances, grit, lowest and highest revs, gears
VOICE = dict(bike=(4, [(520, 1.3), (1100, 1.5), (2300, 1.1), (4200, .6)], 1.8, 3200, 12500, (9, 17, 25, 33)), car=(8, [(330, 1.6), (760, 1.3), (1500, .9), (3000, .5)], 1.9, 1700, 7600, (10, 18, 27, 38)), sled=(2, [(420, 1.4), (900, 1.6), (1900, 1.0), (3600, .5)], 2.2, 3800, 8600, (30,)), ski=(4, [(300, 1.6), (640, 1.2), (1350, .7)], 1.5, 3500, 7800, (30,)), truck=(8, [(190, 1.9), (420, 1.4), (1000, .7), (2100, .35)], 1.7, 1100, 4800, (7, 13, 20, 27)), rv=(8, [(150, 2.0), (330, 1.3), (800, .5)], 1.5, 900, 3600, (6, 12, 18)))
def ride():
    """engine, tyres and air for every shot, following the real speed and slip of the vehicle, slow motion included"""
    for n, s in enumerate(RIDES):
        if s.card: continue
        d = s.dur + .03; x = tt(d); tg = np.linspace(0, s.dur, int(s.dur * 100) + 2); q = np.array(s.q(np.clip(tg, 0, s.dur)), float); P = [pose(float(a)) for a in q]; rate = np.clip(np.gradient(q, tg), .02, 1.3); I = lambda y: np.interp(x, tg, y); edge = np.clip(x / .008, 0, 1) * np.clip((d - x) / .03, 0, 1); close = {"Mountain wide": .45, "House at full send": .8, "All arrive": .7}.get(s.name, 1.0) * np.ones(len(tg)); close = np.where(q > S.g("F", 2.75), .7, close) if FULL else close
        for k in range(6):
            on = np.array([p.k == k for p in P], float)
            if not on.any(): continue
            kind = LEGS[k].kind; cyl, body, grit, lo, hi, gears = VOICE[kind]; v = np.array([p.v for p in P]); sl = np.array([abs(p.sl) for p in P]); gb = np.searchsorted(gears, v).clip(0, len(gears) - 1); top = np.array(gears)[gb]; base = np.r_[0, gears][gb] * .55; r = lo + (hi - lo) * np.clip((v - base) / (top - base), 0, 1) ** .8; ls = np.array([p.s for p in P])
            if kind == "car": r = np.where(ls < 1.7, hi * .93, r)
            if kind == "bike" and s.name == "Ignition": r = lo * (.42 + 1.9 * np.exp(-((tg - 1.25) / .16) ** 2) + 2.6 * np.exp(-((tg - 1.72) / .20) ** 2)) ; rate = rate * 0 + 1
            air = np.array([any(a < u < b for a, b in LEGS[k].air) for u in ls]) | ((kind == "ski") & (ls < S.TS)); r = np.where(air, np.minimum(hi, r * 1.25 + 600), r); sm = lambda a, w=5: gaussian_filter1d(a.astype(float), w, mode="nearest"); thr = np.where(np.gradient(v) < -.02, .55, 1.0); rpm = sm(r, 3) * (.34 + .66 * np.clip(sm(rate), 0, 1)); g = sm(on, 2) * sm(thr) * (.45 + .55 * np.clip(sm(rate), 0, 1)) * close; y = engine(np.maximum(I(rpm), 220), cyl, body, grit); cut = float(np.mean(np.clip(rate, .15, 1))); y = lp(y, 2200 + 9000 * cut); add(y * I(g) * edge, s.t0, dict(rv=.19, truck=.19).get(kind, .16), .15 * (-1) ** n, w=.12)
            if kind in ("bike", "car", "truck", "rv"):      # tyres: squeal on tarmac, tearing gravel, snow hiss
                e = np.clip(sl * 1.5 - .15, 0, 1) * np.clip(v / 7, 0, 1) * ~air; e = np.where((kind == "car") & (ls < 1.9), np.maximum(e, .9 * (ls < 1.7)), e); e = np.where((kind == "bike") & (ls > 5.2), np.maximum(e, .6), e); e = sm(e * on, 2); squeal = (kind in ("bike",)) or (kind == "car"); f = (1150 if kind == "bike" else 900) * (.45 + .55 * np.clip(I(sm(rate)), 0, 1)) + 70 * np.sin(TAU * 5.1 * x) + 50 * np.sin(TAU * 13.7 * x); p = TAU * np.cumsum(f) / SR
                if squeal: wob = .6 + .4 * np.abs(lp(noise(len(x)), 18)) / .03; add((np.sin(p + .8 * np.sin(p * 1.01)) + .5 * np.sin(1.51 * p) + .3 * np.sin(2.02 * p + 1)) * np.clip(wob, 0, 1.4) * I(e * np.where((kind == "car") & (ls > 6), .5, 1)) * edge, s.t0, .030, -.1, w=.3)
                lo_, hi_ = (900, 5200) if squeal else (250, 2600); add(unit(bp(noise(len(x)), lo_, hi_)) * I(e) * edge, s.t0, .055 if squeal else .085, .1, w=.15)
            if kind == "sled": add(unit(bp(noise(len(x)), 1200, 7500)) * I(sm(on * ~air * np.clip(v / 24, 0, 1) * (.6 + sl))) * edge, s.t0, .050, 0, w=.15)
            if kind == "ski": add(unit(bp(noise(len(x)), 450, 6500)) * I(sm(on * ~air * np.clip(v / 22, 0, 1) * (.5 + .9 * sl.clip(0, 1)))) * edge, s.t0, .080, 0, w=.15); add(unit(bp(noise(len(x)), 180, 1200)) * I(sm(on * air)) * edge, s.t0, .060, 0, w=.25)
            w = sm(on * np.clip(v / 30, 0, 1) ** 2); add(unit(bp(noise(len(x)), 200, 1400)) * I(w) * edge, s.t0, .030, -.3, w=.1)
    for s in SHOTS:
        if s.name == "Ground pass": tp = s.when(S.g("A", 3.92)); x = sweep(.9, 4200, 500, .8); w = np.linspace(0, 1, len(x)); add(x * np.sin(np.pi * w ** .8) ** 3, s.t0 + tp - .42, .34, .3, w=.3)
        if s.name == "Over the lens": tp = s.when(S.g("C", 5.12)); x = sweep(1.3, 300, 2600, .7); w = np.linspace(0, 1, len(x)); add(x * np.sin(np.pi * w) ** 2, s.t0 + tp - .7, .30, 0, w=.5); add(unit(bp(noise(int(.7 * SR)), 300, 5000)) * np.exp(-tt(.7) / .16), s.t0 + s.when(S.g("C", 5.74)), .14)
    if FULL:      # the ride goes past the waiting camera, or over it: everything rushes by
        whoosh = lambda m, d, f0, f1, g, p, back=.5: (lambda x: add(x * np.sin(np.pi * np.linspace(0, 1, len(x)) ** .9) ** 3, RIDES[0].when(S.g(*m)) - d * back, g, p, w=.3))(sweep(d, f0, f1, .8))
        whoosh(("A", .30), 1.1, 4200, 420, .40, .35); whoosh(("A", 3.5), 1.0, 500, 2600, .13, -.4); whoosh(("A", 5.15), 1.2, 2800, 300, .16, 0); whoosh(("B", 3.9), 1.0, 600, 2800, .13, .4); whoosh(("C", 5.1), 1.4, 300, 2600, .32, 0); whoosh(("D", 3.9), .9, 3200, 500, .22, -.3); whoosh(("E", 3.1), 1.2, 400, 2200, .14, 0); whoosh(("E", 5.2), 1.2, 2600, 300, .16, .2)
        add(unit(bp(noise(int(.7 * SR)), 300, 5000)) * np.exp(-tt(.7) / .16), RIDES[0].when(S.g("C", 5.94)), .16)
    for M in () if TAKE and not FULL else S.MATES:      # the others arriving: a short skid each, panned to where they stop
        s = SHOTS[-2]; a, b = (s.t0 + s.when(S.g("F", z)) for z in (M.t0, M.t1)); d = b - a; x = tt(d); w = x / d; c, body, grit, lo, hi, _ = VOICE[M.kind]; pan = dict(car=-.8, sled=-.4, truck=.4, ski=.8, bike=0)[M.kind]; y = engine(lo + (hi - lo) * .75 * (1 - w) ** .6 + 1, c, body, grit); add(y * np.sin(np.pi * np.clip(w, 0, 1) ** .6) ** .8, a, .10, pan, w=.25); k = unit(bp(noise(len(x)), 700, 6000)) * ss(.45, .7, w) * (1 - ss(.9, 1, w)); add(k, a, .07, pan, w=.3)


def hits():
    if not TAKE: s = SHOTS[0]; x = tt(.25); add((np.sin(TAU * 2100 * x) * np.exp(-x / .006) + .8 * hp(noise(len(x)), 3000) * np.exp(-x / .004)), s.t0 + .93, .35, .1, "hit", .5); add(boom(1.4, 32, 50, .08, .5), s.t0 + .93, .35, 0, "hit")
    WATER = {3: 1}
    for s in SHOTS:
        for k, tj in s.jolt:
            at = s.t0 + tj; kind = LEGS[k].kind; x = tt(2.6)
            pre = sweep(.85, 500, 7000, .7); w = np.linspace(0, 1, len(pre)); add(pre * w ** 4, at - .85, .30, 0, "hit", .3)                                                     # breath in
            add(boom(2.6, 30, 120, .05, .75), at, .95, 0, "hit", .12); n = noise(len(x)); crunch = unit(bp(n, 90, 900)) * np.exp(-x / .10) * 1.5 + unit(bp(n, 900, 5200)) * np.exp(-x / .07); add(crunch * np.clip(x / .001, 0, 1), at, .36, 0, "hit", .35)
            if kind in ("bike", "truck", "ski", "rv"): add(sum(np.sin(TAU * f * x + i) * np.exp(-x / q) for i, (f, q) in enumerate(((317, .25), (512, .18), (873, .14), (1391, .10), (2210, .07)))) * np.clip(x / .0008, 0, 1), at, .085, .2, "hit", .5)                                                                                     # metal
            if kind in ("car", "sled"): add(unit(lp(n, 700)) * np.exp(-x / .35) + unit(hp(n, 2500)) * np.exp(-x / .5) * .45, at, .22, 0, "hit", .3)                                # snow
            if kind == "ski": splash(at, .8)
            if k == 5: continue
            for f, a, p in ((73.42, .9, 0), (146.83, .8, -.3), (220., .6, .35), (293.66, .42, -.55), (440., .26, .2), (659.26, .18, -.7)): z = tt(1.75 + W); add(sum(np.sin(TAU * f * c * z + 3 * c) for c in (.9985, 1.0017)) * ss(.10, .4, z) * (1 - ss(1.1 + W, 1.75 + W, z)) * (1 + .25 * np.sin(TAU * (5 + f / 300) * z)), at, .034 * a, p, "hit", .8)          # the wire world hums
            scale = np.array([587.33, 659.26, 739.99, 880, 987.77, 1174.66, 1318.5, 1479.98, 1760, 2349.3, 2637])
            for _ in range(190): u = rng.beta(1.5, 1.4); f = scale[min(10, int(u * 7 + rng.integers(0, 4)))] * rng.choice([1, 2]); z = tt(.08); add((np.sin(TAU * f * z) * np.exp(-z / .015) + .5 * hp(noise(len(z)), 4500) * np.exp(-z / .003)) * np.clip(z / .0008, 0, 1), at + .12 + W + 1.15 * u, .030 * rng.uniform(.4, 1.4), rng.uniform(-.85, .85), "hit", .5)
            z = sweep(1.0, 260, 5600, .6); w = np.linspace(0, 1, len(z)); add(z * (.25 + .75 * np.sin(TAU * np.cumsum(5 + 15 * w) / SR) ** 2) * w ** 1.5 * ss(1, .94, w), at + .22 + W, .17, 0, "hit", .3); add(boom(1.0, 44, 70, .04, .28), at + 1.22 + W, .55, 0, "hit", .2)                                                              # new ride locks in
    if FULL: at = SHOTS[0].when(S.g("D", S.TS)); splash(at, 1.0); add(boom(2.0, 34, 90, .05, .5), at, .75, 0, "hit", .15)
    if TAKE: return
    s = next(q for q in SHOTS if q.name == "Splash"); splash(s.t0 + .40, 1.0); add(boom(2.0, 34, 90, .05, .5), s.t0 + .40, .75, 0, "hit", .15)
def splash(at, g):
    x = tt(1.9); n = noise(len(x)); wall = unit(bp(n, 130, 900)) * np.exp(-x / .20) * 1.2 + unit(bp(n, 700, 4200)) * np.exp(-x / .30) * .9 + unit(hp(n, 3500)) * np.exp(-x / .45) * .35; add(wall * np.clip(x / .004, 0, 1), at, .28 * g, 0, "hit", .3)
    for _ in range(150): z = tt(.05); f = rng.uniform(700, 3800); add(np.sin(TAU * (f + f * 4 * z) * z) * np.exp(-z / .008), at + .25 + rng.gamma(2.2, .22), .018 * rng.uniform(.3, 1.3) * g, rng.uniform(-.9, .9), "hit", .4)


def music():
    """trailer score in D minor: single hits on the cuts, a pulse that builds, braams on the jolts, silence before the last one, then D major"""
    add(unit(lp(noise(N), 120)) * .5 * ss(0, 1, t) * (1 - ss(2.0, 2.1, t)), 0, .05, 0, "music")
    cards = [s for s in SHOTS if s.card and s.card != "LOGO"]; J = [s.t0 + tj for s in SHOTS for k, tj in s.jolt]; roots = [36.71, 29.14, 32.70, 27.50, 36.71, 36.71]
    for s in cards: add(boom(2.4, 28, 110, .06, .8), s.t0, .85, 0, "hit", .35); add(brass(73.42, 1.6, .01, 1.2), s.t0, .10, 0, "music", .5); add(unit(hp(noise(SR), 2500)) * np.exp(-tt(1.0) / .25), s.t0, .05, 0, "hit", .8)
    for a, r in zip(J, roots):
        for m, p in ((1, 0), (2, -.35), (3, .35), (4, 0)): add(brass(r * m * 2, 2.6, .015, 1.15), a, .085 / m ** .35, p, "music", .45)
    beat = 60 / 138 / 2; sections = [(cards[0].t1, J[0], .55), (J[0] + 2.0, J[1], .75), (J[1] + 2.0, J[2], .85), (J[2] + 4.5, J[3], .95), (J[3] + 2.0, cards[1].t0, 1.0), (cards[1].t1 + .05, J[4] - .55, 1.1)]; prog = [[73.42, 73.42, 87.31, 65.41], [58.27, 58.27, 73.42, 65.41], [65.41, 65.41, 77.78, 58.27]]
    for n, (a, b, g) in enumerate(sections):
        i = 0; q = a
        while q < b - .04:
            f = prog[n % 3][(i // 8) % 4]; acc = 1.0 if i % 8 in (0, 3, 6) else .55; x = tt(beat * .95); y = sum(np.sin(TAU * f * h * x) / h for h in range(1, 9)) * np.exp(-x / .07) * np.clip(x / .002, 0, 1); add(y, q, .10 * g * acc, -.25 if i % 2 else .25, "music", .15)
            if n and i % 2 == 0: y = sum(np.sin(TAU * f * 4 * h * x) / h ** 1.3 for h in range(1, 6)) * np.exp(-x / .05) * np.clip(x / .002, 0, 1); add(y, q, .030 * g, .5 if i % 4 else -.5, "music", .5)
            if i % 8 in (0, 3): add(boom(.45, 46, 90, .03, .13), q, .42 * g, 0, "music", .1)
            if i % 8 == 4 and n: z = tt(.3); add(unit(bp(noise(len(z)), 180, 3800)) * np.exp(-z / .06), q, .085 * g, .05, "music", .4)
            if n > 1: z = tt(.05); add(hp(noise(len(z)), 7000) * np.exp(-z / .012), q, .030 * g, .3 * (-1) ** i, "music", .1)
            i += 1; q += beat
    ending(J)
def ending(J):
    a = J[5]; x = tt(SHOTS[-1].t0 - a + 4.0)      # everyone arrives: the chord opens
    for f, g, p, dl in ((36.71, 1.2, 0, .1), (73.42, 1, 0, .1), (110., .7, -.3, .4), (146.83, .8, .3, .7), (185., .6, -.5, 1.3), (220., .55, .5, 1.6), (293.66, .5, -.2, 2.2), (369.99, .36, .4, 2.9), (440., .30, -.6, 3.5), (587.33, .22, .6, 4.1)): add(sum(np.sin(TAU * f * h * c * x + c * 5) / h ** 1.6 for h in range(1, 6) for c in (.998, 1.002)) * ss(dl, dl + 1.6, x) * (1 - ss(x[-1] - 1.3, x[-1], x)), a, .038 * g, p, "music", .5)
    i = 0; q = a + 1.1
    while q < SHOTS[-1].t0 - .5: add(boom(.5, 44, 90, .03, .16), q, .22 + .05 * min(i, 7), 0, "music", .15); z = tt(.25); add(unit(bp(noise(len(z)), 200, 3500)) * np.exp(-z / .05), q + .435, .03 + .01 * min(i, 6), 0, "music", .4); i += 1; q += .87
    s = SHOTS[-1]; add(boom(3.0, 30, 120, .06, 1.0), s.t0 + .02, .9, 0, "hit", .4)
    for i, f in enumerate((293.66, 369.99, 440., 587.33, 739.99)): z = tt(1.6); add((np.sin(TAU * f * 2 * z) * np.exp(-z / .5) + .3 * np.sin(TAU * f * 4 * z) * np.exp(-z / .25)) * np.clip(z / .004, 0, 1), s.t0 + .45 + .09 * i, .06, -.5 + .25 * i, "music", .7)
    for m in (1, 2, 3, 4, 5): add(brass(73.42 * m, 3.0, .02, .9), s.t0 + 1.0, .07 / m ** .3, (-1) ** m * .2, "music", .5)


def score():
    """music for the one-take version: a pulse that climbs to the hit, nothing but air inside the wire world, then the full beat as the new ride launches"""
    J = [s.t0 + a for s in SHOTS for _, a in s.jolt]; beat = 60 / 138 / 2; ends = J[1:] + ([] if FULL else [DUR - .25]); parts = [(0.0, J[0] - .9, .62, 1)] + [(a + 2.02 + W, b - (.9 if b in J else 0), .80 + .07 * k, 2) for k, (a, b) in enumerate(zip(J, ends))]; progs = [[73.42, 73.42, 87.31, 65.41], [73.42, 73.42, 87.31, 65.41], [58.27, 58.27, 73.42, 65.41], [65.41, 65.41, 77.78, 58.27], [73.42, 87.31, 98.00, 65.41], [55.00, 55.00, 61.74, 65.41]]; roots = [36.71, 29.14, 32.70, 27.50, 36.71, 36.71]
    for a, r in zip(J, roots):
        for m, p in ((1, 0), (2, -.35), (3, .35), (4, 0)): add(brass(r * m * 2, 2.6, .015, 1.15), a, .085 / m ** .35, p, "music", .45)
    if FULL: ending(J)
    for leg, (a, b, g, n) in enumerate(parts):
        prog = progs[leg % 6]
        if n > 1: add(boom(1.6, 32, 110, .05, .5), a - .02, .7, 0, "hit", .2); [add(brass(36.71 * m * 2, 1.8, .012, 1.2), a - .02, .07 / m ** .35, p, "music", .45) for m, p in ((1, 0), (2, -.3), (3, .3))]
        i = 0; q = a
        while q < b - .04:
            f = prog[(i // 8) % 4]; up = g * (.55 + .45 * (q - a) / max(b - a, .1)) if n == 1 else g; acc = 1.0 if i % 8 in (0, 3, 6) else .55; x = tt(beat * .95); y = sum(np.sin(TAU * f * h * x) / h for h in range(1, 9)) * np.exp(-x / .07) * np.clip(x / .002, 0, 1); add(y, q, .10 * up * acc, -.25 if i % 2 else .25, "music", .15)
            if i % 2 == 0: y = sum(np.sin(TAU * f * 4 * h * x) / h ** 1.3 for h in range(1, 6)) * np.exp(-x / .05) * np.clip(x / .002, 0, 1); add(y, q, .030 * up, .5 if i % 4 else -.5, "music", .5)
            if i % 8 in (0, 3): add(boom(.45, 46, 90, .03, .13), q, .42 * up, 0, "music", .1)
            if i % 8 == 4 and (n > 1 or q - a > 1.7): z = tt(.3); add(unit(bp(noise(len(z)), 180, 3800)) * np.exp(-z / .06), q, .085 * up, .05, "music", .4)
            if n > 1: z = tt(.05); add(hp(noise(len(z)), 7000) * np.exp(-z / .012), q, .030 * up, .3 * (-1) ** i, "music", .1)
            i += 1; q += beat


def main(out):
    ride(); hits(); score() if TAKE else music(); J = [s.t0 + tj for s in SHOTS for k, tj in s.jolt]; duck = np.ones(N)
    for a in J: duck *= 1 - .75 * ss(a + .02, a + .25, t) * (1 - ss(a + 1.0 + W, a + 1.5 + W, t)) if a < J[-1] or TAKE and not FULL else 1                # engines drop out inside the wire world
    hush = 1 - .9 * ss(J[4] - .50, J[4] - .30, t) * (1 - ss(J[4] - .02, J[4], t)) if len(J) > 4 else np.ones(N); md = np.ones(N)
    for s in SHOTS:
        if s.card and s.card != "LOGO": duck *= 1 - ss(s.t0 - .01, s.t0 + .02, t) * (1 - ss(s.t1 - .02, s.t1, t))
    duck *= 1 if TAKE and not FULL else 1 - ss(SHOTS[-1].t0 - .6, SHOTS[-1].t0, t); BUS["fx"] *= duck * (.25 + .75 * hush); BUS["music"] *= hush * md; x = tt(2.6); ir = []
    for _ in (0, 1): n = noise(len(x)); i = (lp(n, 900) * 1.5 * np.exp(-x / .60) + bp(n, 900, 3500) * np.exp(-x / .40) + hp(n, 3500) * .5 * np.exp(-x / .18)) * np.clip((x - .010) / .02, 0, 1); ir.append(i / np.sqrt((i ** 2).sum()))
    L = N + len(x); hall = np.stack([np.fft.irfft(np.fft.rfft(BUS["send"][c] * (.3 + .7 * hush), L) * np.fft.rfft(ir[c], L), L)[:N] for c in (0, 1)]); mix = BUS["fx"] * 1.45 + BUS["hit"] * .72 + BUS["music"] * 1.55 + hall * .85; mix = sosfiltfilt(butter(2, 28, "highpass", fs=SR, output="sos"), mix); mix = np.tanh(mix * 1.1) / 1.1 * np.clip(t / .006, 0, 1) * (1 - ss(DUR - .5, DUR - .03, t)); ceil = 10 ** (-1.5 / 20); gain = .8
    def limit(m): pk = np.abs(m).max(0); g = gaussian_filter1d(minimum_filter1d(np.minimum(1, ceil / np.maximum(pk, 1e-9)), 480), 90); return np.clip(m * g, -ceil, ceil)
    for _ in range(6):
        o = limit(mix * gain); subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-", out], input=(o.T * 32767).round().astype("<i2").tobytes(), check=True); log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", out, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr; lufs = float(log.split("Integrated loudness:")[1].split("I:")[1].split("LUFS")[0])
        if abs(lufs + 14) < .3: break
        gain *= 10 ** ((-14 - lufs) / 20)
    r = lambda a, b: round(20 * np.log10(np.sqrt(np.mean(o[:, int(a * SR):int(b * SR)] ** 2)) + 1e-9), 1); print("loudness", lufs, "peak", round(20 * np.log10(np.abs(o).max()), 1), "length", round(N / SR, 2))
    for s in SHOTS: print(f"{s.t0:6.2f} {s.card or s.name:24s}", r(s.t0, s.t1), *[f"| hit {s.t0 + a:.2f}: before {r(s.t0 + a - .25, s.t0 + a - .02)} at {r(s.t0 + a, s.t0 + a + .25)}" for k, a in s.jolt])
    for k in ("fx", "hit", "music"): print(k, round(20 * np.log10(np.sqrt(np.mean(BUS[k] ** 2)) + 1e-9), 1), end="  ")


if __name__ == "__main__": main(sys.argv[1])
