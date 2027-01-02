"""
The camera: one unbroken flight through the whole film, no cuts. A chase craft on springs follows the ride; speed ramps, never jumps.
Three things are written down: how fast ride time runs (RATE), where the craft is around the vehicle (PATH), and the few moments when it
leaves the vehicle and waits for it, or looks down on everything (HOLD). Lag, bank, lens kick and soft shake follow from the motion.
Moments are ("A", 4.2) = second 4.2 of leg A's ride, or (2, .8) = .8 film seconds after hit number 2 (0 = the motorbike's).
"""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
HZ = 240; PAD = 1.2
# ride time -> how fast it runs (1 = real speed)
RATE = [("A", -.90, 1.35), ("A", -.25, 1.10), ("A", .10, .42), ("A", .55, .50), ("A", .95, 1.20), ("A", 2.5, 1.15), ("A", 3.2, .98), ("A", 4.1, .98), ("A", 4.6, 1.20), ("A", 5.15, .95), ("A", 5.6, .78), ("A", 6.3, .60), ("A", 6.9, .36), ("A", 7.0, .14),
        ("B", .09, .11), ("B", .24, .20), ("B", .50, .60), ("B", 1.0, .85), ("B", 1.9, 1.0), ("B", 2.6, 1.45), ("B", 5.9, 1.50), ("B", 6.6, 1.05), ("B", 7.6, .75), ("B", 7.9, .18),
        ("C", .09, .12), ("C", .26, .24), ("C", .55, .60), ("C", 1.1, 1.1), ("C", 1.8, 1.30), ("C", 3.1, 1.45), ("C", 4.25, 1.75), ("C", 4.62, .85), ("C", 4.95, .40), ("C", 5.35, .50), ("C", 5.9, 1.10), ("C", 6.5, 1.65), ("C", 7.9, 1.50), ("C", 8.4, .75), ("C", 8.6, .18),
        ("D", .09, .12), ("D", .28, .26), ("D", .8, .95), ("D", 1.6, 1.30), ("D", 2.9, 1.15), ("D", 3.22, .44), ("D", 3.70, .44), ("D", 4.4, 1.25), ("D", 5.4, 1.55), ("D", 8.5, 1.75), ("D", 9.35, 1.0), ("D", 9.75, .55), ("D", 9.9, .18),
        ("E", .09, .12), ("E", .26, .24), ("E", .6, .70), ("E", 1.3, 1.1), ("E", 2.2, 1.30), ("E", 3.2, 1.08), ("E", 4.4, 1.08), ("E", 5.2, 1.40), ("E", 6.0, .95), ("E", 7.2, .62), ("E", 7.6, .42), ("E", 7.7, .18),
        ("F", .09, .12), ("F", .26, .24), ("F", .6, .65), ("F", 1.2, 1.1), ("F", 2.75, 1.05), ("F", 3.9, .90), ("F", 4.25, .55), ("F", 4.45, .45), ("F", 5.0, .88), ("F", 9.9, .90)]
# when; bearing around the vehicle (0 ahead, 90 its right, 180 behind, -90 its left), distance, height; what it looks at: height, ahead of the vehicle; lens mm; tilt in degrees; and a point on the body (right, forward)
PATH = [
    # the motorbike: it comes at the lens, the craft is dragged along behind, slips inside the lean, crosses the nose, goes up and over, then dives on the front brake
    (("A", -.90), -182, 6.0, 1.2, .75, .5, 46, 0), (("A", -.1), -182, 5.0, .9, .75, .3, 30, 0), (("A", .40), -180, 3.0, .50, .75, .3, 20, 0), (("A", 1.05), -174, 2.5, .40, .82, .8, 17, -10), (("A", 1.75), -146, 2.5, .40, .74, .5, 18, -16),
    (("A", 2.40), -92, 2.3, .46, .70, .2, 19, -6), (("A", 2.95), -36, 3.1, .36, .74, 0, 21, 8), (("A", 3.45), 22, 3.2, .42, .74, 0, 20, 14), (("A", 3.95), 96, 4.9, 3.2, .60, .6, 20, 8), (("A", 4.50), 166, 7.6, 7.2, .2, 6.0, 20, 0), (("A", 4.95), 182, 6.8, 6.0, .3, 5.0, 20, -4),
    (("A", 5.45), 196, 3.1, .80, .70, .4, 18, -12), (("A", 5.90), 218, 2.7, .42, .82, .1, 19, -10), (("A", 6.35), 262, 3.5, .36, .86, 0, 22, 4), (("A", 6.75), 288, 4.3, .44, .80, 0, 25, 6), ((0, 0), 298, 4.6, .48, .74, 0, 25, 0),
    # the car: assembled face on, then the burning tyre, then the launch
    ((0, .75), 322, 4.5, .62, .78, 0, 26, -3), ((0, 1.45), 356, 5.4, .72, .62, 0, 27, 0), ((0, 2.15), 392, 5.6, .66, .52, 0, 27, 3), (("B", .85), 424, 3.3, .36, .40, 0, 24, 6, .55, -1.15), (("B", 1.45), 446, 3.0, .34, .40, 0, 22, 8, .55, -1.25),
    (("B", 2.05), 505, 4.6, .50, .55, .4, 19, 0), (("B", 2.75), 540, 5.6, .95, .60, 1.4, 17, -5), (("B", 3.45), 582, 4.7, .55, .60, .6, 18, -12), (("B", 4.05), 652, 4.2, .42, .55, 0, 19, -8), (("B", 4.65), 716, 4.9, .40, .55, -.2, 21, 6), (("B", 5.25), 775, 5.4, .95, .50, 0, 21, 10),
    (("B", 5.85), 846, 7.4, 4.6, .3, 1.5, 20, 4), (("B", 6.45), 862, 8.2, 4.6, .3, 1.0, 21, -2), (("B", 7.00), 800, 7.2, 2.6, .5, 0, 23, -8), (("B", 7.50), 728, 8.2, 2.7, .5, 0, 26, -4), ((1, 0), 696, 10.2, 3.3, .6, 0, 28, 0),
    # the snow bike: out of the bank over the lens, side to side down the run, away over the kicker
    ((1, .9), 704, 8.0, 1.9, .7, 0, 25, 4), ((1, 1.7), 734, 5.4, .75, .75, 0, 23, 8), (("C", .55), 778, 4.3, .50, .78, 0, 21, 6), (("C", 1.15), 858, 3.8, .50, .78, .2, 18, -4), (("C", 1.75), 918, 3.4, .48, .80, .5, 17, -12), (("C", 2.35), 978, 3.0, .42, .76, .2, 18, 2), (("C", 2.95), 1022, 3.3, .40, .76, 0, 19, 12),
    (("C", 3.50), 1068, 5.4, .55, .72, 0, 22, 2), (("C", 4.2), 1078, 8.0, .60, .72, 0, 24, 0), (("C", 5.2), 1250, 5.0, 1.2, .72, 0, 19, 0), (("C", 5.95), 1262, 3.5, .70, .78, .6, 17, 10), (("C", 6.75), 1254, 4.6, 1.9, .6, 2.6, 17, -8), (("C", 7.45), 1284, 4.6, 1.5, .6, 1.2, 19, -12), (("C", 8.15), 1318, 5.3, .80, .72, .4, 24, -8), ((2, 0), 1336, 5.6, .80, .70, 0, 26, 0),
    # the jet ski: falls with it, drops below it, waits at the water, chases the turn
    ((2, .9), 1362, 5.6, .30, .7, 0, 26, 12), ((2, 1.8), 1392, 5.6, -.60, .7, 0, 25, 24), (("D", .9), 1424, 6.0, -1.9, .6, 0, 24, 30), (("D", 1.7), 1470, 5.4, -2.0, .6, 0, 22, 16), (("D", 2.5), 1500, 5.2, -1.0, .6, 0, 22, 4), (("D", 3.4), 1565, 4.8, .9, .8, 0, 21, 0), (("D", 4.35), 1626, 4.3, .75, .80, .6, 18, 6),
    (("D", 5.0), 1658, 4.0, .60, .78, .5, 18, -8), (("D", 5.7), 1706, 3.9, .55, .78, .2, 20, -14), (("D", 6.5), 1730, 4.1, .55, .78, .1, 20, -12), (("D", 7.3), 1768, 5.8, 1.1, .7, 0, 22, 0), (("D", 8.1), 1802, 6.2, 1.5, .6, 0, 22, 8), (("D", 9.0), 1820, 7.4, 1.3, .5, 0, 25, 4), ((3, 0), 1828, 8.6, 1.4, .6, 0, 26, 0),
    # the truck: out of the lake, along the wheel, high over the road, then down beside the lifted wheels
    ((3, .9), 1838, 8.8, 1.5, .8, 0, 25, -4), ((3, 1.8), 1862, 7.4, 1.0, .85, 0, 24, -8), (("E", .6), 1898, 6.2, .75, .85, 0, 22, -6), (("E", 1.2), 1930, 5.2, .55, .75, 0, 20, 6), (("E", 1.85), 1938, 5.3, .50, .75, 0, 17, 10, .3, .5), (("E", 2.5), 1950, 5.4, .95, .70, .5, 17, 4),
    (("E", 3.25), 1970, 7.8, 7.6, 0, 6.5, 19, -6), (("E", 4.0), 1980, 8.8, 10.0, 0, 8.0, 20, 0), (("E", 4.7), 1982, 7.6, 7.6, 0, 6.5, 20, 4), (("E", 5.4), 1976, 5.8, 2.4, .8, 1.0, 19, 10), (("E", 6.0), 1962, 5.2, .55, 1.0, 0, 19, 12), (("E", 6.6), 1934, 5.4, .36, 1.05, 0, 20, 8), (("E", 7.15), 1896, 7.0, .42, 1.0, 0, 24, 2), ((4, 0), 1874, 8.8, .50, 1.0, 0, 26, 0),
    # the motorhome: sideways at the lens, then the craft lets go and climbs
    ((4, .9), 1864, 9.4, .60, 1.2, 0, 25, 3), ((4, 1.8), 1842, 8.8, .60, 1.4, 0, 22, 8), (("F", .8), 1812, 8.4, .70, 1.4, 0, 20, 4), (("F", 1.8), 1800, 13.0, 1.0, 1.5, 0, 28, 0), (("F", 3.0), 1800, 14.0, 1.0, 1.5, 0, 28, 0), (("F", 9.9), 1800, 14.0, 1.0, 1.5, 0, 28, 0)]
# the craft waits in the world: anchor moment ("CEN" = the meeting place), fade in from-to, fade out from-to, then (when, right, ahead, up) and, if it looks somewhere of its own, when that look fades in (in place of fade out) and (right, ahead, up), lens, tilt
HOLD = [
    (("A", .36), None, (("A", .34), ("A", 1.15)), [(("A", -.90), 1.85, -2.5, .30), (("A", .36), 1.80, .3, .28), (("A", 1.2), 1.3, 3.0, .40)], None),
    (("C", 4.72), (("C", 3.55), ("C", 4.35)), (("C", 5.15), ("C", 5.85)), [(("C", 3.5), 2.6, 8.0, -1.6), (("C", 4.72), 2.3, 9.2, -2.0), (("C", 5.9), 2.0, 11.0, -1.9)], None),
    (("D", 3.317), (("D", 2.1), ("D", 3.05)), (("D", 3.50), ("D", 4.15)), [(("D", 2.0), 3.0, 6.0, 1.3), (("D", 3.3), 2.8, 6.8, .55), (("D", 4.3), 2.6, 9.0, .62)], None),
    ("CEN", (("F", 1.25), ("F", 2.85)), (("F", 2.3), ("F", 3.9)), [(("F", 1.4), 3.4, -13, 1.1), (("F", 2.75), 2.6, -13, .9), (("F", 4.15), 1.2, -11, .9), ((5, .55), -.6, -12, 2.2), ((5, 1.5), -3.6, -15, 12), ((5, 2.5), -2.0, -11, 29), ((5, 4.2), 0, -1.6, 49), (("F", 9.9), 0, .55, 55)],
     [(("F", 1.4), 0, 13, 1.7, 26, 0), (("F", 2.75), 0, 13, 1.8, 36, 0), (("F", 4.15), 0, 12, 1.7, 34, 0), ((5, .55), 0, 9.5, 1.4, 24, 4), ((5, 1.5), 0, 5.5, 0, 20, 16), ((5, 2.5), 0, 3.0, 0, 20, 10), ((5, 4.2), 0, .9, 0, 24, 0), (("F", 9.9), 0, .85, 0, 26, 0)])]
KICK = [(0, 0, .34, .55), (1, 0, .34, .55), (2, 0, .34, .55), (3, 0, .34, .55), (4, 0, .34, .55), (("B", 1.95), 0, .30, .80), (("A", .42), 0, .16, .60), (("A", 5.30), 0, .16, .5), (("C", 1.3), 0, .18, .7), (("D", 3.32), 0, .22, .5), (("E", 1.6), 0, .18, .7), (5, 0, .18, .5)]      # the lens bursts wide, then eases back: (when, film seconds later, how much, seconds)


def smooth(x, s): return gaussian_filter1d(x, s * HZ, axis=0, mode="nearest")
def spring(x, w):
    """critically damped follower: arrives late and never jerks"""
    y = np.empty_like(x); y[0] = p = float(x[0]); v = 0.0; h = 1 / HZ
    for i in range(1, len(x)): a = w * w * (x[i] - p) - 2 * w * v; v += a * h; p += v * h; y[i] = p
    return y


class Take:
    """the whole flight; Part cuts it into the ride and the last picture without the camera noticing"""
    def __init__(s, S):
        s.S = S; r = np.array([(S.g(l, x), v) for l, x, v in RATE]); q = np.arange(r[0, 0], r[-1, 0] + 1e-9, 1 / 2000); v = PchipInterpolator(r[:, 0], np.log(r[:, 1]))(q); v = np.exp(v); t = np.r_[0, np.cumsum(.5 / 2000 * (1 / v[1:] + 1 / v[:-1]))]; s.dur = float(t[-1]); s.t = u = np.arange(-PAD, s.dur + PAD, 1 / HZ); qq = np.interp(u, t, q); qq = np.where(u < 0, q[0] + u * v[0], np.where(u > s.dur, q[-1] + (u - s.dur) * v[-1], qq)); s.qa = smooth(qq, .05); s.hits = [s.when(j) for j in S.JOLT]; s.fly()
    def q(s, x): return np.interp(x, s.t, s.qa)
    def when(s, j): return float(np.interp(j, s.qa, s.t))
    def whole(s): return Part(s, "The ride", "take", 0.0, s.dur, 1)
    def at(s, m): return s.when(s.S.g(*m)) if isinstance(m[0], str) else s.hits[m[0]] + m[1]
    def fly(s):
        S, t = s.S, s.t; O = [S.pose(float(x)) for x in s.qa]; P = np.array([o.p for o in O]); ch = np.unwrap([o.ch for o in O]); yaw = np.unwrap([o.yaw for o in O]); K = np.array([(s.at(k[0]), *k[1:], *([0, 0] if len(k) < 10 else [])) for k in PATH], float); assert (np.diff(K[:, 0]) > 0).all(), [PATH[i + 1][0] for i in np.nonzero(np.diff(K[:, 0]) <= 0)[0]]
        u = np.clip(t, K[0, 0], K[-1, 0]); az, r, h, ah, ad, lens, tilt, bx, by = (smooth(PchipInterpolator(K[:, 0], K[:, i])(u), .17) for i in range(1, 10)); az = np.radians(az); n = lambda k, h: np.sin(2 * np.pi * k * t + h) * .6 + np.sin(2 * np.pi * k * 1.7 * t + 2 * h) * .4; r = r * (1 + .025 * n(.31, 1)); az = az + .03 * n(.27, 4)
        head = spring(smooth(ch, .08), 5.0); c = smooth(P, .16); b = head - az; pos = c + np.column_stack([-np.sin(b) * r, np.cos(b) * r, h]); aim = smooth(P, .07) * .75 + c * .25 + np.column_stack([-np.sin(head) * ad + np.cos(yaw) * bx - np.sin(yaw) * by, np.cos(head) * ad + np.sin(yaw) * bx + np.cos(yaw) * by, ah]); fwd = np.column_stack([-np.sin(head), np.cos(head), 0 * head]); mine = 0 * t
        for ref, i, o, pk, ak in HOLD:
            if ref == "CEN": o0 = S.to_world(S.LEGS[5], S.CEN); A = S.Rz(S.LEGS[5].ang) @ np.stack([np.r_[S.RT, 0], np.r_[S.UP, 0], [0, 0, 1]], 1)
            else: p = S.pose(S.g(*ref)); o0 = p.p; A = S.Rz(p.ch)
            w = np.ones_like(t); e = lambda a, x: (lambda k: k ** 3 * (k * (6 * k - 15) + 10))(np.clip((t - s.at(a)) / (s.at(x) - s.at(a)), 0, 1)); w *= e(*i) if i else 1; w *= 1 - e(*o) if o and not ak else 1; w = w[:, None]; k = np.array([(s.at(a[0]), *a[1:]) for a in pk], float); W = smooth(PchipInterpolator(k[:, 0], k[:, 1:])(np.clip(t, k[0, 0], k[-1, 0])), .15) @ A.T + o0; pos = pos * (1 - w) + W * w
            if ak: k = np.array([(s.at(a[0]), *a[1:]) for a in ak], float); G = smooth(PchipInterpolator(k[:, 0], k[:, 1:])(np.clip(t, k[0, 0], k[-1, 0])), .15); a_ = e(*o)[:, None]; aim = aim * (1 - a_) + (G[:, :3] @ A.T + o0) * a_; lens = lens * (1 - w[:, 0]) + G[:, 3] * w[:, 0]; tilt = tilt * (1 - w[:, 0]) + G[:, 4] * w[:, 0]; fwd = fwd * (1 - w) + A[:, 1] * w; mine = w[:, 0]
        # never below the ground or the water: lift early and gently
        j = np.arange(0, len(t), 8); gz = np.full(len(j), -1e9); near = lambda x: {O[i].k for i in (max(x - 300, 0), x, min(x + 300, len(t) - 1))}
        for a, x in enumerate(j):
            for k in near(x): L = S.LEGS[k]; v = S.to_local(L, pos[x]); z = float(L.ground(np.array([v[0]]), np.array([v[1]]))[0]); z = max(z, dict(ski=.25, truck=.15, rv=-1.2).get(L.kind, -1e9)); gz[a] = max(gz[a], z + L.off[2]) if k == O[x].k or abs(t[x] - min(s.hits, key=lambda q: abs(q - t[x]))) < .8 else gz[a]
        gz = smooth(np.interp(t, t[j], gz), .05); s.low = pos[:, 2] - gz
        for _ in range(5): need = np.maximum(gz + .24 - pos[:, 2], 0); pos[:, 2] += smooth(need, .14) * 1.3
        pos = smooth(pos, .06); s.clear = pos[:, 2] - gz; d = aim - pos; s.dist = np.linalg.norm(d, axis=1); d /= s.dist[:, None]; d = smooth(d, .085); d /= np.linalg.norm(d, axis=1, keepdims=True); e = S.ss(.72, .97, -d[:, 2])[:, None]; up = np.array([0, 0, 1.]) * (1 - e) + fwd * e; R = np.cross(d, up); R /= np.linalg.norm(R, axis=1, keepdims=True); acc = np.gradient(np.gradient(pos, 1 / HZ, axis=0), 1 / HZ, axis=0); bank = smooth(np.clip((smooth(acc, .10) * R).sum(1) / 9.81 * .13, -.6, .6), .20) * (1 - mine); roll = .30 * np.tanh(bank / .30) + np.radians(tilt)      # banks into its own turns
        z = np.ones_like(t); sh = np.zeros((len(t), 3))
        for a, dt, amt, back in KICK: x = t - (s.hits[a] if isinstance(a, int) else s.at(a)) - dt; z -= amt * S.ss(-.02, .13, x) * np.exp(-np.maximum(x - .13, 0) / back)
        for tj in s.hits + [s.when(S.g("D", S.TS))]: x = np.maximum(t - tj, 0); e = np.exp(-x * 3.2) * S.ss(0, .05, x); sh += np.column_stack([.020 * np.sin(2 * np.pi * 2.6 * x), .026 * np.sin(2 * np.pi * 3.1 * x + .6), .022 * np.sin(2 * np.pi * 2.2 * x)]) * e[:, None]
        v = np.clip(np.linalg.norm(np.gradient(pos, 1 / HZ, axis=0), axis=1) / 40, 0, 1)[:, None]; sh += np.column_stack([n(.9, 1), n(1.1, 2), n(.7, 3)]) * [.0026, .0032, .0040] * (.4 + .6 * v) * (1 - .9 * mine[:, None]); s.P, s.D, s.U, s.roll, s.lens, s.sh, s.R_ = pos, d, up, roll, smooth(lens * z, .03), sh, R
    def view(s, t):
        x = (t + PAD) * HZ; i = int(np.clip(x, 0, len(s.t) - 2)); u = np.clip(x - i, 0, 1); g = lambda A: A[i] * (1 - u) + A[i + 1] * u; p, f, w, ro, lens, (a, b, c) = g(s.P), g(s.D), g(s.U), g(s.roll), g(s.lens), g(s.sh); r = np.cross(f, w); r /= np.linalg.norm(r); up = np.cross(r, f); f = f + r * a + up * b; f /= np.linalg.norm(f); r = np.cross(f, up); r /= np.linalg.norm(r); up = np.cross(r, f); ro = ro + c; r, up = r * np.cos(ro) - up * np.sin(ro), up * np.cos(ro) + r * np.sin(ro); return p, np.stack([r, up, -f], 1), lens / 36 * 1280


class Part:
    """a stretch of the flight, as the rest of the program expects a shot to look"""
    card, shake = None, 0
    def __init__(s, T, name, mode, a, b, no): s.T, s.name, s.mode, s.t0, s.t1, s.no = T, name, mode, a, b, no; s.dur = b - a; s.k = {}; s.qe = (0.0, s.dur); s.view = T.view; s.jolt = [(k, j - a) for k, j in enumerate(T.hits) if a < j < b]
    def q(s, x): return s.T.q(np.asarray(x, float) + s.t0)
    def when(s, j): return s.T.when(j) - s.t0
def parts(S): T = Take(S); m, e = (round(x * 30) / 30 for x in (T.when(S.g("F", 2.75)), T.dur)); return [Part(T, "Take", "take", 0.0, m, 1), Part(T, "All arrive", "final", m, e, 2)]
