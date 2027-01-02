"""
The new camera: one unbroken flight, no cuts. A chase craft on springs follows the whole ride; speed ramps, never jumps.
Ride time q(t) and the craft's place around the vehicle are given at a few moments and smoothed; everything else (lag, bank, lens kick, soft shake) follows from the motion.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
HZ = 240; PAD = 1.2
# film seconds -> (leg, seconds of ride)
TIME = [(0, "A", .45), (2.7, "A", 3.95), (4.5, "A", 6.20), (5.25, "A", 6.78), (5.75, "A", 7.0), (6.5, "B", .09), (7.4, "B", .22), (8.2, "B", .66), (9.0, "B", 1.55), (9.75, "B", 2.6), (11.4, "B", 4.85)]
# film seconds: bearing around the vehicle (0 ahead, 90 its right, 180 behind, -90 its left), distance, height, aim height, aim ahead, lens mm
PATH = [(0.0, -176, 11.5, 4.4, .6, 3.0, 25), (1.1, -162, 5.0, 1.5, .8, 1.0, 21), (2.1, -124, 3.8, .62, .72, .4, 22), (3.1, -126, 4.0, .66, .75, .4, 20), (4.1, -126, 4.7, .60, .74, .3, 20), (5.1, -88, 4.9, .50, .78, .1, 24), (5.75, -62, 4.7, .48, .74, 0, 25), (6.5, -38, 4.5, .62, .78, 0, 26), (7.2, -4, 5.4, .72, .62, 0, 27), (7.9, 42, 6.2, .70, .52, 0, 27), (8.7, 110, 5.8, .44, .50, 0, 25), (9.4, 154, 5.6, .50, .55, .3, 21), (10.2, 176, 6.2, .90, .60, .8, 18), (11.4, 192, 7.4, 1.7, .55, 1.4, 20)]
KICK = [("jolt", 0, .34, .55), ("time", 9.35, .28, .75)]      # the lens bursts wide, then eases back: (when, which, how much, seconds)


def smooth(x, s): return gaussian_filter1d(x, s * HZ, axis=0, mode="nearest")
def spring(x, w, v0=None):
    """critically damped follower: arrives late and never jerks"""
    y = np.empty_like(x); y[0] = x[0]; v = np.zeros_like(x[0]) if v0 is None else v0; p = x[0].copy() if x.ndim > 1 else float(x[0]); h = 1 / HZ
    for i in range(1, len(x)): a = w * w * (x[i] - p) - 2 * w * v; v = v + a * h; p = p + v * h; y[i] = p
    return y


class Take:
    mode, name, card, shake, k, no = "take", "Take", None, 0, {}, 1
    def __init__(s, S):
        s.S = S; s.t0 = 0.0; s.dur = s.t1 = TIME[-1][0]; K = np.array([(t, S.g(l, x)) for t, l, x in TIME]); t = s.t = np.arange(-PAD, s.dur + PAD, 1 / HZ); f = PchipInterpolator(K[:, 0], K[:, 1]); q = np.where(t < 0, K[0, 1] + t * (K[1, 1] - K[0, 1]) / (K[1, 0] - K[0, 0]), f(np.clip(t, 0, s.dur))); m = t > s.dur; q[m] = K[-1, 1] + (t[m] - s.dur) * (K[-1, 1] - K[-2, 1]) / (K[-1, 0] - K[-2, 0]); s.qa = np.maximum.accumulate(smooth(q, .13)); s.qe = (0.0, s.dur); s.jolt = [(k, s.when(j)) for k, j in enumerate(S.JOLT) if s.qa[0] < j < s.q(s.dur)]; s.fly()
    def q(s, x): return np.interp(x, s.t, s.qa)
    def when(s, j): return float(np.interp(j, s.qa, s.t))
    def fly(s):
        S, t = s.S, s.t; O = [S.pose(float(x)) for x in s.qa]; P = np.array([o.p for o in O]); ch = np.unwrap([o.ch for o in O]); K = np.array(PATH, float); u = np.clip(t, 0, s.dur); az, r, h, ah, ad, lens = (smooth(PchipInterpolator(K[:, 0], K[:, i])(u), .20) for i in range(1, 7)); az = np.radians(az)
        head = spring(smooth(ch, .08), 5.0); c = smooth(P, .20); b = head - az; pos = c + np.column_stack([-np.sin(b) * r, np.cos(b) * r, h])
        # never below the ground: lift early and gently
        gz = np.array([max(float(S.LEGS[k].ground(*(np.array([v]) for v in S.to_local(S.LEGS[k], p)[:2]))[0]) + S.LEGS[k].off[2] for k in {o.k}) for p, o in zip(pos[::8], O[::8])]); gz = smooth(np.interp(t, t[::8], gz), .05)
        for _ in range(4): need = np.maximum(gz + .34 - pos[:, 2], 0); pos[:, 2] += smooth(need, .16) * 1.25
        pos = smooth(pos, .07); aim = smooth(P, .09) * .7 + c * .3 + np.column_stack([-np.sin(head) * ad, np.cos(head) * ad, ah]); d = aim - pos; d /= np.linalg.norm(d, axis=1, keepdims=True); d = smooth(d, .06); d /= np.linalg.norm(d, axis=1, keepdims=True); R = np.cross(d, [0, 0, 1.]); R /= np.linalg.norm(R, axis=1, keepdims=True); acc = np.gradient(np.gradient(pos, 1 / HZ, axis=0), 1 / HZ, axis=0); roll = smooth(np.clip((smooth(acc, .10) * R).sum(1) / 9.81 * .15, -.5, .5), .22); roll = .27 * np.tanh(roll / .27)      # banks into its own turns
        z = np.ones_like(t); sh = np.zeros((len(t), 3))
        for kind, a, amt, back in KICK: w = s.jolt[a][1] if kind == "jolt" and len(s.jolt) > a else a; x = t - w; z -= amt * S.ss(-.02, .13, x) * np.exp(-np.maximum(x - .13, 0) / back)
        for _, tj in s.jolt: x = np.maximum(t - tj, 0); e = np.exp(-x * 3.2) * S.ss(0, .05, x); sh += np.column_stack([.020 * np.sin(2 * np.pi * 2.6 * x), .026 * np.sin(2 * np.pi * 3.1 * x + .6), .022 * np.sin(2 * np.pi * 2.2 * x)]) * e[:, None]
        n = lambda k, h: np.sin(2 * np.pi * k * t + h) * .6 + np.sin(2 * np.pi * k * 1.7 * t + 2 * h) * .4; v = np.clip(np.linalg.norm(np.gradient(pos, 1 / HZ, axis=0), axis=1) / 40, 0, 1)[:, None]; sh += np.column_stack([n(.9, 1), n(1.1, 2), n(.7, 3)]) * [.0022, .0028, .0030] * (.4 + .6 * v)
        s.P, s.D, s.roll, s.lens, s.sh, s.R_ = pos, d, roll, smooth(lens * z, .03), sh, R
    def view(s, t):
        x = (t + PAD) * HZ; i = int(np.clip(x, 0, len(s.t) - 2)); u = np.clip(x - i, 0, 1); g = lambda A: A[i] * (1 - u) + A[i + 1] * u; p, f, ro, lens, (a, b, c) = g(s.P), g(s.D), g(s.roll), g(s.lens), g(s.sh); r = np.cross(f, [0, 0, 1.]); r /= np.linalg.norm(r); up = np.cross(r, f); f = f + r * a + up * b; f /= np.linalg.norm(f); r = np.cross(f, up); r /= np.linalg.norm(r); up = np.cross(r, f); ro = ro + c; r, up = r * np.cos(ro) - up * np.sin(ro), up * np.cos(ro) + r * np.sin(ro); return p, np.stack([r, up, -f], 1), lens / 36 * 1280
