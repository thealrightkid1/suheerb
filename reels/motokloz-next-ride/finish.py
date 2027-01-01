"""
Finishing: haze, smoke and mist, the change-over between finished world and mesh world, lens water, lettering.
  python finish.py still FRAMEDIR frame out.png
  python finish.py film  FRAMEDIR out.mp4
FRAMEDIR holds A_0000-0076, M_0059-0122 and B_0103-0191.
"""
import sys, os, math, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "motokloz-road"))
import numpy as np, cv2, numba as nb
from PIL import Image, ImageDraw, ImageFont
import post as P0, motion as M, spray as SP
from motion import W, H, FPS, NF, ss
XX, YY = P0.XX, P0.YY; smooth = P0.smooth


@nb.njit(cache=True, fastmath=True)
def puffs(px, py, pd, pr, a, lit, D, O, L):
    """soft round puffs added up into thickness O and light L (quarter size), hidden behind nearer things"""
    h, w = O.shape
    for i in range(len(px)):
        r = min(pr[i], 26.); R = int(r * 1.8) + 1; x0, y0 = int(px[i]), int(py[i])
        if x0 < -R or y0 < -R or x0 >= w + R or y0 >= h + R: continue
        k = a[i] * min(1., (pr[i] / r)) / (r * r)
        for y in range(max(0, y0 - R), min(h, y0 + R + 1)):
            for x in range(max(0, x0 - R), min(w, x0 + R + 1)):
                q = ((x + .5 - px[i]) ** 2 + (y + .5 - py[i]) ** 2) / (r * r)
                if q > 3.2: continue
                v = (D[y, x] - pd[i]) / .5 + .5
                if v <= 0: continue
                g = k * math.exp(-1.6 * q) * min(1., v); O[y, x] += g; L[y, x] += g * lit[i]


def cloud(c, d, Pt, a, s, lit, t, gain, hi, lo):
    """lay a cloud of puffs over a linear-light picture"""
    if not len(Pt): return c
    w, h = W // 3, H // 3; x, y, z = M.project(Pt, t, w, h); u = z > .55; f = M.LENS / 36 * w; O, L = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32); near = ss(.55, 2.2, z[u]); puffs(x[u], y[u], z[u], np.maximum(f * s[u] / z[u], .7), a[u] * (f / z[u]) ** 2 * gain * near, lit[u], cv2.resize(d, (w, h), interpolation=cv2.INTER_NEAREST), O, L)
    L = cv2.GaussianBlur(L, (0, 0), .8) / (cv2.GaussianBlur(O, (0, 0), .8) + 1e-6); O = cv2.resize(cv2.GaussianBlur(O, (0, 0), .8), (W, H), interpolation=cv2.INTER_CUBIC); L = np.clip(cv2.resize(L, (W, H)), 0, 1)[..., None]; al = (1 - np.exp(-np.maximum(O, 0)))[..., None]; return c * (1 - al) + (np.array(lo, np.float32) * (1 - L) + np.array(hi, np.float32) * L) * al


def real(d, k, f):
    c, dd = P0.load(f"{d}/{k}_{f:04d}.exr"); c = np.maximum(P0.up(c), 0); dd = P0.up(dd, cv2.INTER_LINEAR); t = f / FPS
    if k == "A": p, a, s = SP.smoke(t); g = M.ramp(p[:, 1]) * (p[:, 1] < 0); c = cloud(c, dd, p, a, s, np.clip(.25 + .55 * (p[:, 2] - g) - .25 * p[:, 0], 0, 1), t, 2.6e-4, (1.25, .98, .74), (.34, .33, .38))
    elif t > M.TS: p, a, s = SP.drops(t, "mist"); c = cloud(c, dd, p, a, s, np.clip(.45 - .16 * p[:, 0] + .28 * (p[:, 2] - M.LAKE), 0, 1), t, 1.5e-5, (1.45, 1.22, 1.0), (.50, .60, .70))
    keep, P0.up = P0.up, lambda x, *a: x; out = P0.finished(c, dd)[0]; P0.up = keep; return out, dd
def mesh(d, f):
    z = np.load(f"{d}/M_{f:04d}.npz"); c = z["c"].astype(np.float32); q = cv2.resize(c, (W // 4, H // 4), interpolation=cv2.INTER_AREA); g = cv2.GaussianBlur(c, (0, 0), 2.2) * .30 + cv2.resize(cv2.GaussianBlur(q, (0, 0), 3) * .24 + cv2.GaussianBlur(q, (0, 0), 12) * .17, (W, H)); x = 1 - np.exp(-(c + g) * 1.55); x = np.clip(x, 0, 1) ** (1 / 2.2); x = x + .16 * (x * x * (3 - 2 * x) - x) * 2
    return np.clip(x * (1 - .30 * np.clip(((XX - .5) / .62) ** 2 * .7 + ((YY - .5) / .60) ** 2, 0, 1) ** 1.6)[..., None], 0, 1), z["d"]


FAR = math.log(9000); SKY = 5.0
def bubble(d, t):
    """how far each pixel is from the vehicle, on a log scale; the sky continues outward from there"""
    p, R = M.camera(t); k = M.LENS / 36 * W; dx, dy = (XX * W - W / 2) / k, (H / 2 - YY * H) / k; n = np.sqrt(1 + dx * dx + dy * dy); c = (M.centre(t) - p) @ R; X = np.stack([dx / n * d, dy / n * d, -d / n], -1) - c.astype(np.float32); q = np.log(np.maximum(np.sqrt((X ** 2).sum(-1)), .5)); u, v, _ = M.project(M.centre(t), t); ang = np.hypot(XX * W - u, YY * H - v) / (1.1 * W); return np.where(d > 8600, FAR + SKY * np.clip(ang, 0, 1), q)
def change(t, a, b, old, od, new, nd, tint):
    s = float(np.clip((t - a) / (b - a), 0, 1)); lo = math.log(.45); D = lo + (FAR + SKY + .1 - lo) * s ** .74; od, nd = cv2.medianBlur(od.astype(np.float32), 5), cv2.medianBlur(nd.astype(np.float32), 5); wob = .05 * np.sin(XX * 9 + 6 * t) * np.cos(YY * 11 - 5 * t); ko, kn = bubble(od, t) + wob, bubble(nd, t) + wob; sg = lambda k: 1 / (1 + np.exp(np.clip((k - D) / .035, -40, 40)))
    m = np.maximum(sg(ko), sg(kn))[..., None].astype(np.float32); im = old * (1 - m) + new * m; e = np.minimum(np.abs(ko - D), np.abs(kn - D)); g = (np.exp(-(e / .045) ** 2) + .38 * np.exp(-e / .22))[..., None].astype(np.float32) * math.sin(math.pi * min(1, .12 + s * .88)) ** .5; return 1 - (1 - im) * (1 - np.clip(g * np.array(tint, np.float32) + .5 * g ** 3, 0, 1))


def lens(img, t):
    """a few drops land on the lens and run off"""
    q = t - M.TS - .14
    if q < 0 or q > 1.25: return img
    r = np.random.default_rng(12); n = 26; x, y = r.random(n) * W, r.random(n) * H; R = r.gamma(2.2, 9, n).clip(5, 46); R *= np.clip(1 - (q - r.uniform(.25, .75, n)) / .45, 0, 1) * ss(0, .07, q - r.uniform(0, .16, n)); y = y + np.maximum(q - .25, 0) ** 1.6 * r.uniform(40, 420, n); mx, my, sh = (XX * W).astype(np.float32).copy(), (YY * H).astype(np.float32).copy(), np.zeros((H, W), np.float32)
    for i in range(n):
        if R[i] < 2: continue
        k = int(R[i] * 1.3) + 2; x0, x1, y0, y1 = max(0, int(x[i]) - k), min(W, int(x[i]) + k), max(0, int(y[i]) - k), min(H, int(y[i]) + k)
        if x0 >= x1 or y0 >= y1: continue
        u, v = (np.arange(x0, x1) - x[i])[None] / R[i], (np.arange(y0, y1) - y[i])[:, None] / (R[i] * 1.14); th = np.arctan2(v, u); e = np.sqrt(u * u + v * v) * (1 + .11 * np.sin(2 * th + i) + .07 * np.sin(3 * th + 2.1 * i)); a = ss(.98, .70, e).astype(np.float32)          # uneven, flattened drops with soft rims
        mx[y0:y1, x0:x1] -= (a * u * R[i] * 1.55).astype(np.float32); my[y0:y1, x0:x1] -= (a * v * R[i] * 1.75).astype(np.float32); sh[y0:y1, x0:x1] += (a * (.10 * np.clip(v, -1, 1) + .16 * np.exp(-(((u + .25) / .16) ** 2 + ((v + .42) / .10) ** 2)))).astype(np.float32)
    return np.clip(cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT) + sh[..., None], 0, 1)


T_END = 4.98
def lettering(img, t):
    if t < T_END: return img
    S = 2; lay = [Image.new("L", (W * S, 640 * S), 0) for _ in range(2)]; dw, do = map(ImageDraw.Draw, lay); A = lambda v: int(255 * min(1, max(0, v))); a0 = float(smooth((t - T_END) / .25)); fill = [float(smooth((t - T_END - .10 - .09 * i) / .12)) for i in range(5)]; q = float(smooth((t - T_END - .05) / .62)); T1 = T_END + .6; nd = P0.REST + (P0.POSE - P0.REST) * q + .06 * math.exp(-4 * max(t - T1, 0)) * math.sin(18 * max(t - T1, 0)) * (t > T1)
    cx, cy, R = W / 2 * S, 300 * S, 74 * S; Q = lambda r, a: (cx + r * math.cos(a), cy - r * math.sin(a))
    for i, c in enumerate(P0.SEG): th = np.linspace(c - .181, c + .181, 14); poly = [Q(R, a) for a in th] + [Q(R * .635, a) for a in th[::-1]]; dw.polygon(poly, fill=A(.42 * a0 * (1 - fill[i]))); do.polygon(poly, fill=A(a0 * fill[i]))
    th = np.linspace(-math.pi, 0, 60); dw.polygon([Q(R, a) for a in th] + [Q(R * .635, a) for a in th[::-1]], fill=A(a0)); px, py = cx - .0604 * R, cy - .0037 * R; c, s = math.cos(nd), math.sin(nd); r = .132 * R; l = .742 * R; ed = [(px + r * math.cos(b), py - r * math.sin(b)) for b in np.linspace(nd + math.pi / 2, nd + 1.5 * math.pi, 24)]; dw.polygon(ed + [(px + l * c + .012 * R * s, py - l * s + .012 * R * c), (px + l * c - .012 * R * s, py - l * s - .012 * R * c)], fill=A(a0))
    o = float(smooth((t - T_END - .12) / .30)); dw.text((cx, (500 + 18 * (1 - float(smooth((t - T_END - .12) / .4)))) * S), "Find your next ride.", font=ImageFont.truetype(os.path.join(HERE, "..", "motokloz-road", "VendSans-700.ttf"), 104 * S), fill=A(o), anchor="ms")
    w, o = [np.asarray(k.resize((W, 640), Image.BOX), np.float32) / 255 for k in lay]; sh = cv2.GaussianBlur(np.maximum(w, o), (0, 0), 16) * .55 + cv2.GaussianBlur(np.maximum(w, o), (0, 0), 3) * .22; p = img[:640] * (1 - sh[..., None] * np.array([.9, .85, .75], np.float32)); p = p * (1 - w[..., None]) + w[..., None]; img[:640] = p * (1 - o[..., None]) + P0.ORANGE * o[..., None]; return img


IA, IB, OA, OB = *M.M_IN, *M.M_OUT
def frame(a):
    d, f = a; t = f / FPS
    if t < IA: img = real(d, "A", f)[0]
    elif t < IB: img = change(t, IA, IB, *real(d, "A", f), *mesh(d, f), (.30, .85, 1.0))
    elif t < OA: img = mesh(d, f)[0]
    elif t < OB: img = change(t, OA, OB, *mesh(d, f), *real(d, "B", f), (1.0, .72, .34))
    else: img = real(d, "B", f)[0]
    img = lettering(lens(img.astype(np.float32), t), t); return np.clip(img * 255 + (np.random.default_rng(f).random((H, W, 1)) - .5) * 2.2 + .5, 0, 255).astype(np.uint8)


if __name__ == "__main__":
    cv2.setNumThreads(1)
    if sys.argv[1] == "still": cv2.imwrite(sys.argv[4], frame((sys.argv[2], int(sys.argv[3])))[..., ::-1])
    else:
        from multiprocessing import Pool
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-maxrate", "20M", "-bufsize", "40M", "-pix_fmt", "yuv420p", "-vf", "scale=out_color_matrix=bt709", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", sys.argv[3]], stdin=subprocess.PIPE)
        with Pool(4) as p:
            for b in p.imap(frame, [(sys.argv[2], f) for f in range(NF)]): ff.stdin.write(b.tobytes())
        ff.stdin.close(); ff.wait()
