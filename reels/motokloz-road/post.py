"""
Finishing: haze, glow and grade, the roll-out from toy to finished, lettering.
  python post.py check EXR...            quick look at single frames
  python post.py film  EXRDIR out.mp4    needs toy_0000-0113 and real_0075-0209
"""
import os, sys, math, subprocess
from multiprocessing import Pool
import numpy as np, cv2, OpenEXR
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); W, H, FPS, NF = 1080, 1920, 30, 210
T0, T1 = 2.50, 3.75                         # the finished world rolls out along the road
LNEAR, LFAR, LSKY = math.log(3.0), math.log(9000), 1.35
ORANGE = np.array([255, 150, 6], np.float32) / 255
SEG = np.radians([151.5, 121.2, 90.6, 60.6, 29.4]); REST, POSE = math.radians(168), math.radians(29.4)
smooth = lambda x: (lambda v: v * v * v * (v * (6 * v - 15) + 10))(np.clip(x, 0, 1))


def load(p):
    """picture (linear light) and distance in metres"""
    k = {}
    with OpenEXR.File(p) as f:
        for i in range(len(f.parts)): k.update({n: c.pixels for n, c in f.channels(i).items()})
    rgb = next(v for n, v in k.items() if "Combined" in n); m = next(v for n, v in k.items() if "Mist" in n); m = m[..., 0] if m.ndim == 3 else m
    return rgb[..., :3].astype(np.float32), 9000 * np.clip(m.astype(np.float32), 0, 1) ** 2
up = lambda a, k=cv2.INTER_LANCZOS4: a if a.shape[1] == W else cv2.resize(a, (W, H), interpolation=k)
XX, YY = np.meshgrid(np.linspace(0, 1, W, dtype=np.float32), np.linspace(0, 1, H, dtype=np.float32))


def finished(c, d):
    c = np.maximum(up(c), 0); d = up(d, cv2.INTER_LINEAR); sky = np.clip((d - 8200) / 700, 0, 1)
    side = np.exp(-((XX + .05) / .55) ** 2)[..., None]                       # warmer toward the sun, off frame left
    hz = side * np.array([1.55, .98, .60], np.float32) + (1 - side) * np.array([.62, .64, .76], np.float32)
    a = (1 - np.exp(-np.maximum(d - 60, 0) / 11500)) * .72; a = np.where(sky > 0, a * (1 - sky) + sky * .50 * np.exp(-np.maximum(.51 - YY, 0) / .055), a)
    c = c * (1 - a[..., None]) + hz * .80 * a[..., None]
    # shafts of light raking in from the sun
    sm = cv2.resize(np.minimum(c.mean(2), 2.2) * sky, (W // 4, H // 4), interpolation=cv2.INTER_AREA); sx, sy = -.22 * W / 4, .26 * H / 4; acc = sm.copy()
    for k in range(6): z = 1 + .035 * 2 ** k * .5; M = np.float32([[z, 0, sx * (1 - z)], [0, z, sy * (1 - z)]]); acc = .5 * acc + .5 * cv2.warpAffine(acc, M, (W // 4, H // 4), borderMode=cv2.BORDER_REPLICATE)
    c = c + (cv2.resize(cv2.GaussianBlur(acc, (0, 0), 3), (W, H)) * np.exp(-XX / .6))[..., None] * np.array([1, .66, .38], np.float32) * .085
    c = c + (np.exp(-(((XX + .12) / .62) ** 2 + ((YY - .34) / .30) ** 2)) * .20)[..., None] * np.array([1, .60, .30], np.float32)
    s = cv2.resize(np.maximum(c - .85, 0).clip(0, 8), (W // 4, H // 4), interpolation=cv2.INTER_AREA); c = c + cv2.resize(cv2.GaussianBlur(s, (0, 0), 3) * .16 + cv2.GaussianBlur(s, (0, 0), 14) * .14, (W, H))
    x = c * 1.02; x = np.clip((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0, 1) ** (1 / 2.2)
    x = x + .10 * (x * x * (3 - 2 * x) - x) * 2; l = x.mean(2, keepdims=True); x = l + (x - l) * 1.10; x = x + (1 - l) ** 2 * np.array([-.020, .006, .012], np.float32) + l ** 2 * np.array([.018, .004, -.020], np.float32)
    x = x * (1 - .26 * np.clip(((XX - .5) / .62) ** 2 * .7 + ((YY - .5) / .60) ** 2, 0, 1) ** 1.6)[..., None]; x = x + (x - cv2.GaussianBlur(x, (0, 0), 1.1)) * .35
    return np.clip(x, 0, 1).astype(np.float32), d
def plain(c, d): return np.clip(np.maximum(up(c), 0) ** (1 / 2.2), 0, 1).astype(np.float32), up(d, cv2.INTER_LINEAR)


def front(t): return LNEAR + (LFAR + LSKY - LNEAR) * float(np.clip((t - T0) / (T1 - T0), 0, 1)) ** .92
def key(d, hz=.50): l = np.log(np.maximum(d, 1)); return np.where(d > 8600, LFAR + LSKY * np.clip((hz - YY) / hz, 0, 1), l)
def reveal(t, toy, td, real, rd):
    td, rd = cv2.medianBlur(td, 5), cv2.medianBlur(rd, 5); D = front(t); wob = .020 * np.sin(XX * 6.5 + 5 * t) + .010 * np.sin(XX * 15 - 8 * t); kt, kr = key(td) + wob, key(rd) + wob
    m = np.maximum(1 / (1 + np.exp(np.clip((kt - D) / .018, -40, 40))), 1 / (1 + np.exp(np.clip((kr - D) / .018, -40, 40))))[..., None].astype(np.float32); im = toy * (1 - m) + real * m
    e = np.minimum(np.abs(kt - D), np.abs(kr - D)) if D < LFAR else np.abs(kt - D); g = (np.exp(-(e / .030) ** 2) + .40 * np.exp(-np.abs(e) / .12))[..., None].astype(np.float32) * float(np.clip((t - T0) / .12, 0, 1) * np.clip((T1 - t) / .15, 0, 1))
    return 1 - (1 - im) * (1 - np.clip(g * np.array([1, .62, .20], np.float32) + g ** 3 * .6, 0, 1))


def lettering(img, t):
    S = 2; lay = [Image.new("L", (W * S, 640 * S), 0) for _ in range(2)]; dw, do = map(ImageDraw.Draw, lay); A = lambda v: int(255 * min(1, max(0, v)))
    a0 = float(smooth((t - .15) / .35)); fill = np.array([float(smooth((t - (T0 + .12 + .21 * i)) / .16)) for i in range(5)]); q = float(smooth((t - T0 - .05) / 1.25)); nd = REST + (POSE - REST) * q + .05 * math.exp(-3 * max(t - T1, 0)) * math.sin(16 * max(t - T1, 0)) * (t > T1)
    cx, cy, R = W / 2 * S, 372 * S, 70 * S; P = lambda r, a: (cx + r * math.cos(a), cy - r * math.sin(a))
    for i, c in enumerate(SEG):
        th = np.linspace(c - .181, c + .181, 14); k = 1 + .10 * float(np.exp(-((t - (T0 + .24 + .21 * i)) / .09) ** 2)); poly = [P(R * k, a) for a in th] + [P(R * .635 * k, a) for a in th[::-1]]; dw.polygon(poly, fill=A(.42 * a0 * (1 - fill[i]))); do.polygon(poly, fill=A(a0 * fill[i]))
    th = np.linspace(-math.pi, 0, 60); dw.polygon([P(R, a) for a in th] + [P(R * .635, a) for a in th[::-1]], fill=A(a0))
    px, py = cx - .0604 * R, cy - .0037 * R; c, s = math.cos(nd), math.sin(nd); r = .132 * R; L = .742 * R; ed = [(px + r * math.cos(b), py - r * math.sin(b)) for b in np.linspace(nd + math.pi / 2, nd + 1.5 * math.pi, 24)]
    dw.polygon(ed + [(px + L * c + .012 * R * s, py - L * s + .012 * R * c), (px + L * c - .012 * R * s, py - L * s - .012 * R * c)], fill=A(a0)); f = ImageFont.truetype(os.path.join(HERE, "VendSans-700.ttf"), 112 * S)
    for txt, a, b in (("Same truck.", .25, T0 + .15), ("Better listing.", T1 - .42, 99)):
        o = float(smooth((t - a) / .30) * (1 - smooth((t - b) / .22)))
        if o > 0: dw.text((cx, (568 + 16 * (1 - float(smooth((t - a) / .4)))) * S), txt, font=f, fill=A(o), anchor="ms")
    w, o = [np.asarray(l.resize((W, 640), Image.BOX), np.float32) / 255 for l in lay]; sh = cv2.GaussianBlur(np.maximum(w, o), (0, 0), 16) * .50 + cv2.GaussianBlur(np.maximum(w, o), (0, 0), 3) * .20; p = img[:640]
    p = p * (1 - sh[..., None] * np.array([.9, .85, .75], np.float32)); p = p * (1 - w[..., None]) + w[..., None]; img[:640] = p * (1 - o[..., None]) + ORANGE * o[..., None]; return img


def frame(a):
    d, f = a; t = f / FPS; toy = real = None
    if t < T1 + .02: toy = plain(*load(f"{d}/toy_{f:04d}.exr"))
    if t >= T0: real = finished(*load(f"{d}/real_{f:04d}.exr"))
    img = reveal(t, *toy, *real) if toy and real else (toy or real)[0].copy(); img = lettering(img, t)
    return np.clip(img * 255 + (np.random.default_rng(f).random((H, W, 1)) - .5) * 2.2 + .5, 0, 255).astype(np.uint8)


if __name__ == "__main__":
    cv2.setNumThreads(1)
    if sys.argv[1] == "check":
        for p in sys.argv[2:]:
            f = int(p[-8:-4]); c, d = load(p); im = (finished if "real" in p else plain)(c, d)[0]; cv2.imwrite(p[:-4] + ".png", (lettering(im, f / FPS) * 255).clip(0, 255).astype(np.uint8)[..., ::-1])
    elif sys.argv[1] == "still": cv2.imwrite(sys.argv[4], frame((sys.argv[2], int(sys.argv[3])))[..., ::-1])
    else:
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-maxrate", "16M", "-bufsize", "32M", "-pix_fmt", "yuv420p",
                               "-vf", "scale=out_color_matrix=bt709", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", sys.argv[3]], stdin=subprocess.PIPE)
        with Pool(4) as p:
            for b in p.imap(frame, [(sys.argv[2], f) for f in range(NF)]): ff.stdin.write(b.tobytes())
        ff.stdin.close(); ff.wait()
