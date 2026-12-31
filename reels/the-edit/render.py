"""
"The Edit" - a looping 9:16 particle reel.

Every speck belongs to a letter of a real draft paragraph. The draft drifts,
tangles, gets line-edited, goes silent, then the surviving letters burst and
settle into the finished page. All numbers on screen are counted from the text.

  python render.py video out.mp4          full render
  python render.py stills outdir 0 2.4 …  single frames at given seconds

To reuse: change DRAFT, SIGNOFF, and the colours. k = keep, d = delete, i = insert.
"""
import os, sys, math, subprocess
from multiprocessing import Pool
import numpy as np, cv2
from numba import njit
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, T = 1080, 1920, 30, 16.0
NF = int(T * FPS)
SHUTTER = 0.5 / FPS

IVORY = np.array([250, 248, 243], np.float32) / 255
CLAY = np.array([226, 104, 46], np.float32) / 255   # site clay #D4622A, lifted for a dark ground
BG = np.array([12, 11, 10], np.float32) / 255

DRAFT = [
    [("k", "My grandmother "), ("d", "was a woman who always "), ("k", "saved things.")],
    [("d", "She had lots and lots of "), ("d", "b"), ("i", "B"), ("k", "uttons, string, "), ("d", "and "), ("k", "letters.")],
    [("d", "In my opinion, "), ("d", "t"), ("i", "T"), ("k", "he letters "), ("d", "were what "), ("k", "mattered most.")],
    [("d", "They were "), ("i", "She "), ("k", "kept "), ("d", "by her "), ("i", "them "), ("k", "in a "),
     ("i", "blue "), ("k", "tin"), ("d", " that was blue"), ("k", ".")],
    [("k", "Some "), ("d", "of them "), ("k", "had never "), ("d", "even "), ("k", "been opened"), ("d", " before"), ("k", ".")],
    [("d", "I suddenly realized that "), ("d", "o"), ("i", "O"), ("k", "ne was addressed to me.")],
]
SIGNOFF = ("Suheer Baig", "Literary editor & ghostwriter", "Open to new projects")

# ---- timeline (seconds) ----
T_THREAD = 1.45
T_EDIT = np.array([2.9, 3.9, 4.7, 5.45, 6.1, 6.7])
T_COLL, T_HUSH, T_BURST = 7.5, 8.1, 8.55
T_LOOSE = 14.85
CX, CY = 540.0, 690.0

draft_txt = ["".join(s for o, s in L if o != "i") for L in DRAFT]
final_txt = ["".join(s for o, s in L if o != "d") for L in DRAFT]
wc = lambda s: len(s.split())
W_IN, W_OUT = sum(map(wc, draft_txt)), sum(map(wc, final_txt))

F = lambda n, s: ImageFont.truetype(os.path.join(HERE, "fonts", n), s)
SERIF, MONO, MONOM = "Fraunces-400.ttf", "DMMono-400.ttf", "DMMono-500.ttf"
PAGE_FS, PAGE_LH, PAGE_M = 54, 98, 84
PAGE_W, PAGE_H = 940, 800
PAN_X, PAN_Y, PAN_LH, PAN_FS = 118, 1262, 48, 26


# =====================================================================  setup
def build():
    rng = np.random.default_rng(11)
    big = F(SERIF, 200)
    f_em = lambda s: big.getlength(s) / 200

    def glyph(ch, n):
        im = Image.new("L", (360, 360), 0)
        ImageDraw.Draw(im).text((60, 260), ch, font=big, fill=255, anchor="ls")
        a = np.asarray(im, np.float64)
        if a.sum() == 0:
            return None
        idx = rng.choice(a.size, n, p=(a / a.sum()).ravel())
        y, x = np.divmod(idx, 360)
        return (x + rng.random(n) - 60) / 200, (y + rng.random(n) - 260) / 200

    chars, words, shots = [], [], []
    for li, L in enumerate(DRAFT):
        ds = fs = ""
        flen = f_em(final_txt[li])
        nshot = 0
        widx, wstart = -1, 0.0
        newword = True
        for op, s in L:
            sid = -1
            if op == "d" and len(s) > 1:
                sid = len(shots)
                shots.append(dict(line=li, t=T_EDIT[li] + 0.24 + 0.1 * nshot, text=s.strip(), w=f_em(s.strip())))
                nshot += 1
                lead = len(s) - len(s.lstrip())
            for j, c in enumerate(s):
                if op != "i":
                    if c == " ":
                        newword = True
                    elif newword:
                        words.append([0.0, li]); widx = len(words) - 1
                        wstart = f_em(ds); newword = False
                if c != " ":
                    chars.append(dict(
                        c=c, line=li, op="kdi".index(op), word=widx,
                        woff=f_em(ds) - wstart, doff=f_em(ds), foff=f_em(fs), shot=sid,
                        soff=(f_em(s.strip()[:j - lead]) - shots[sid]["w"] / 2) if sid >= 0 else 0.0,
                        px=CX - PAGE_W / 2 + PAGE_M + f_em(fs) * PAGE_FS,
                        py=CY + (li - 2.5) * PAGE_LH + 20))
                    if op != "i":
                        words[widx][0] = max(words[widx][0], f_em(ds) - wstart + f_em(c))
                if op != "i": ds += c
                if op != "d": fs += c

    # --- scatter the draft's words without overlaps
    nw = len(words)
    order = np.argsort([-w[0] for w in words])
    boxes, wd = [], np.zeros((nw, 8))
    for i in order:
        for tr in range(6000):
            shrink = 1 - 0.45 * tr / 6000
            z = rng.uniform(-1, 1)
            fs = (52 + 22 * z) * shrink
            ww, hh = words[i][0] * fs, fs * 0.95
            x, y = rng.uniform(30, W - 30 - min(ww, 900)), rng.uniform(270, 1130)
            if y < 560 and x < 285: continue
            b = (x - 14, y - hh * .85, x + ww + 14, y + hh * .4)
            if all(b[2] < o[0] or b[0] > o[2] or b[3] < o[1] or b[1] > o[3] for o in boxes):
                break
        boxes.append(b)
        wd[i] = (x, y, fs, rng.normal(0, .035), rng.normal(0, 13), rng.normal(0, 9), z, rng.random())

    npt = 520
    P = []
    cache = {}
    for ci, c in enumerate(chars):
        gx, gy = glyph(c["c"], npt if c["c"] not in ".,'" else 140)
        P.append(np.column_stack([np.full(len(gx), ci), gx, gy, rng.random((len(gx), 4))]))
    P = np.concatenate(P)
    # ink per point so every glyph has the same surface brightness
    ink = {c: (np.asarray(big.getmask(c), np.float64).sum() / 255 / 200 ** 2) for c in {c["c"] for c in chars}}
    cnt = np.bincount(P[:, 0].astype(int))
    C = np.array([[c["line"], c["op"], c["word"], c["woff"], c["doff"], c["foff"], c["shot"], c["soff"],
                   c["px"], c["py"], ink[c["c"]] / cnt[i], rng.random()] for i, c in enumerate(chars)])
    # --- landing spots for the cut phrases, spread around the edge of the tangle
    spots = [(640, 372), (330, 1010), (820, 520), (300, 560), (770, 960), (300, 420), (790, 400),
             (690, 1060), (300, 940), (800, 600), (560, 330), (430, 1040), (520, 420)]
    S = []
    for i, s in enumerate(shots):
        fs = min(62.0, 760 / s["w"])
        x, y = spots[i % len(spots)]
        hw = s["w"] * fs / 2
        S.append([s["line"], s["t"], np.clip(x, hw + 50, W - 50 - hw), y, rng.normal(0, .05), fs, s["w"]])
    # --- thread curves, resampled to equal arc length
    M = 4096
    u = np.linspace(0, 1, 8 * M, endpoint=False)
    curves = np.zeros((6, 2, M, 3))
    for k in range(6):
        X = np.zeros((len(u), 3))
        for h in range(1, 6):
            amp = rng.normal(0, 1, (3, 2)) / h ** 0.55
            X += np.cos(2 * np.pi * h * u)[:, None] * amp[:, 0] + np.sin(2 * np.pi * h * u)[:, None] * amp[:, 1]
        X -= X.mean(0)
        X *= 285 / np.sqrt((X ** 2).sum(1).mean())
        R = 170 + 54 * k
        inc, node = 0.10 * (k - 2.5) + .05, k * 1.05
        ring = np.column_stack([R * np.cos(2 * np.pi * u), R * np.sin(2 * np.pi * u) * math.sin(inc),
                                R * np.sin(2 * np.pi * u) * math.cos(inc)])
        c, s = math.cos(node), math.sin(node)
        ring = np.column_stack([c * ring[:, 0] + s * ring[:, 2], ring[:, 1], -s * ring[:, 0] + c * ring[:, 2]])
        for j, Y in enumerate((X, ring)):
            d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([Y, Y[:1]]), axis=0), axis=1))]
            uu = np.interp(np.linspace(0, d[-1], M, endpoint=False), d, np.r_[u, 1])
            for a in range(3):
                curves[k, j, :, a] = np.interp(uu, np.r_[u, 1], np.r_[Y[:, a], Y[0, a]])
            if j == 0: lt = d[-1]
            else: lr = d[-1]
        curves_len[k] = (lt, lr)
    return P, C, wd, np.array(S), shots, curves, chars


curves_len = np.zeros((6, 2))


# =====================================================================  kernels
@njit(cache=True, fastmath=True)
def ss(x):
    x = 0.0 if x < 0 else (1.0 if x > 1 else x)
    return x * x * x * (x * (6 * x - 15) + 10)


@njit(cache=True, fastmath=True)
def eout(x):
    x = 0.0 if x < 0 else (1.0 if x > 1 else x)
    return 1 - (1 - x) ** 4


@njit(cache=True, fastmath=True)
def splat(buf, x, y, w):
    ix, iy = int(math.floor(x)), int(math.floor(y))
    if ix < 0 or iy < 0 or ix >= buf.shape[1] - 1 or iy >= buf.shape[0] - 1: return
    fx, fy = x - ix, y - iy
    buf[iy, ix] += w * (1 - fx) * (1 - fy); buf[iy, ix + 1] += w * fx * (1 - fy)
    buf[iy + 1, ix] += w * (1 - fx) * fy; buf[iy + 1, ix + 1] += w * fx * fy


@njit(cache=True, fastmath=True)
def spin(t):
    # turns faster as the edits land
    return 0.35 * t + 0.045 * max(0.0, t - 2.9) ** 2 + 2.2 * max(0.0, t - T_COLL) ** 2


@njit(cache=True, fastmath=True)
def proj(X, Y, Z, t):
    a = spin(t); c, s = math.cos(a), math.sin(a)
    x, z = c * X + s * Z, -s * X + c * Z
    b = 0.42 + 0.62 * ss((t - 2.9) / 4.0) + 0.10 * math.sin(0.7 * t); cb, sb = math.cos(b), math.sin(b)
    y, z = cb * Y - sb * z, sb * Y + cb * z
    p = 1500.0 / (1500.0 + z)
    return CX + x * p, CY + y * p, z, p


@njit(cache=True, fastmath=True)
def curve(curves, k, s, m):
    M = curves.shape[2]
    s = (s - math.floor(s)) * M
    i = int(s) % M; j = (i + 1) % M; f = s - int(s)
    r0 = curves[k, 0, i, 0] * (1 - f) + curves[k, 0, j, 0] * f
    r1 = curves[k, 0, i, 1] * (1 - f) + curves[k, 0, j, 1] * f
    r2 = curves[k, 0, i, 2] * (1 - f) + curves[k, 0, j, 2] * f
    q0 = curves[k, 1, i, 0] * (1 - f) + curves[k, 1, j, 0] * f
    q1 = curves[k, 1, i, 1] * (1 - f) + curves[k, 1, j, 1] * f
    q2 = curves[k, 1, i, 2] * (1 - f) + curves[k, 1, j, 2] * f
    return r0 + (q0 - r0) * m, r1 + (q1 - r1) * m, r2 + (q2 - r2) * m


@njit(cache=True, fastmath=True)
def collapse(x, y, t):
    e = (t - T_COLL) / (T_HUSH - T_COLL)
    if e <= 0: return x, y, 1.0
    if e > 1: e = 1.0
    k = 1 - e * e * e
    a = 1.9 * e * e
    dx, dy = (x - CX) * k, (y - CY) * k
    return CX + dx * math.cos(a) - dy * math.sin(a), CY + dx * math.sin(a) + dy * math.cos(a), k


@njit(cache=True, fastmath=True)
def draw_glyphs(bi, bc, P, C, WD, S, curves, clen, TE, t0, shutter):
    for n in range(P.shape[0]):
        ci = int(P[n, 0]); gx, gy = P[n, 1], P[n, 2]
        r1, r2, r3, r4 = P[n, 3], P[n, 4], P[n, 5], P[n, 6]
        t = t0 + (r4 - 0.5) * shutter
        k, op, wi = int(C[ci, 0]), int(C[ci, 1]), int(C[ci, 2])
        cr = C[ci, 11]; ink = C[ci, 10]
        ang = 6.2831853 * r1; rad = math.sqrt(r2)
        clay = 0.0; bright = 1.0
        # ---- drift (loops: tau is continuous across the seam)
        tau = t if t < T / 2 else t - T
        cx, cy, fs, a = WD[wi, 0], WD[wi, 1], WD[wi, 2], WD[wi, 3]
        a += 0.02 * math.sin(tau * 1.1 + 9 * WD[wi, 7])
        ox, oy = (C[ci, 3] + gx) * fs, gy * fs
        coc = 5.5 * max(0.0, abs(WD[wi, 6]) - 0.45)
        dx = cx + WD[wi, 4] * tau + ox * math.cos(a) - oy * math.sin(a) + coc * rad * math.cos(ang)
        dy = cy + WD[wi, 5] * tau + ox * math.sin(a) + oy * math.cos(a) + coc * rad * math.sin(ang)
        dfs = fs; dbr = 0.62 + 0.38 * WD[wi, 6]
        if t < T_BURST:
            if t >= T_HUSH: continue
            s1 = ss((t - T_THREAD - 0.55 * cr) / 0.95)
            m = ss((t - TE[k] - 0.3) / 0.85)
            x, y, fs, br = dx, dy, dfs, dbr
            if s1 > 0:
                off = C[ci, 4] + (C[ci, 5] - C[ci, 4]) * m if op == 0 else (C[ci, 4] if op == 1 else C[ci, 5])
                TF = 40.0
                L = clen[k, 0] + (clen[k, 1] - clen[k, 0]) * m
                s = 0.12 * k + 0.028 * t + off * TF / L
                X, Y, Z = curve(curves, k, s, m); X2, Y2, Z2 = curve(curves, k, s + 6.0 / L, m)
                px, py, pz, pp = proj(X, Y, Z, t); qx, qy, qz, qp = proj(X2, Y2, Z2, t)
                tx, ty = qx - px, qy - py; l = math.sqrt(tx * tx + ty * ty) + 1e-6
                sq = min(1.0, l / 6.0 / pp); tx /= l; ty /= l
                f2 = TF * pp
                ux, uy = gx * f2 * (0.25 + 0.75 * sq), (gy - 0.42 * m) * f2
                cz = 0.010 * max(0.0, abs(pz) - 170)
                hx = px + ux * tx - uy * ty + cz * rad * math.cos(ang)
                hy = py + ux * ty + uy * tx + cz * rad * math.sin(ang)
                sw = math.sin(math.pi * s1) * 90 * (cr - 0.5)
                x = dx + (hx - dx) * s1 + sw + math.sin(math.pi * s1) * 10 * (r1 - .5)
                y = dy + (hy - dy) * s1 - sw * 0.6 + math.sin(math.pi * s1) * 10 * (r3 - .5)
                fs = dfs + (f2 - dfs) * s1
                br = dbr + (1.15 * max(0.18, 0.72 - pz / 620) - dbr) * s1
            if op == 2:
                br *= ss((t - TE[k] - 0.35) / 0.3); clay = 1 - ss((t - TE[k] - 0.9) / 0.6)
                if br <= 0: continue
            if op == 1:
                sh = int(C[ci, 6]); q = t - S[sh, 1] if sh >= 0 else -1.0
                clay = ss((t - TE[k]) / 0.18)
                if sh < 0: br *= 1 - ss((t - TE[k] - 0.2) / 0.2)
                if q > 0:
                    e = eout(q / 0.55)
                    sf, sa = S[sh, 5], S[sh, 4]
                    zoom = 1 + 0.10 * q
                    lx, ly = (C[ci, 7] + gx) * sf * zoom, (gy + 0.25) * sf * zoom
                    hx = S[sh, 2] + lx * math.cos(sa) - ly * math.sin(sa)
                    hy = S[sh, 3] + lx * math.sin(sa) + ly * math.cos(sa)
                    x += (hx - x) * e; y += (hy - y) * e
                    fs += (sf - fs) * e; br += (1.25 - br) * e
                    v = max(0.0, q - 0.62 - 0.12 * cr)
                    if v > 0:
                        d = 420 * v * v * (0.3 + r3) + 60 * v
                        x += d * math.cos(ang) + 40 * v; y += d * math.sin(ang) - 50 * v
                        br *= math.exp(-6.5 * v)
                        if br < 0.004: continue
            x, y, kc = collapse(x, y, t)
            bright = br * (0.35 + 0.65 * kc) * (1 + 0.5 * (1 - kc))
        else:
            q = t - T_BURST
            if op == 1:
                s2 = ss((t - T_LOOSE - 0.12 - 0.25 * cr) / 0.70)
                if s2 <= 0: continue
                sp = (1 - s2) * 160
                x = dx + sp * rad * math.cos(ang); y = dy + sp * rad * math.sin(ang)
                fs = dfs; bright = dbr * s2 * s2
            else:
                a0 = 6.2831853 * (math.floor(360 * (cr * 7.3 + r1 - math.floor(cr * 7.3 + r1))) + 0.5) / 360
                R = (46 * r3 * r3 + 860 * r2 ** 1.7) * (1 - math.exp(-7 * q))
                bx, by = CX + R * math.cos(a0), CY + R * math.sin(a0)
                s = ss((q - 0.18 - 0.09 * k - 0.16 * cr) / 0.85)
                j = 0.55
                px = C[ci, 8] + gx * PAGE_FS + j * math.cos(ang + 3 * t) * rad
                py = C[ci, 9] + gy * PAGE_FS + j * math.sin(ang + 3 * t) * rad
                # the page swings flat as it lands
                sw = 0.55 * (1 - ss((q - 0.3) / 1.35))
                xx, zz = (px - CX) * math.cos(sw), (px - CX) * math.sin(sw)
                pp = 1400 / (1400 + zz)
                px, py = CX + xx * pp, CY + (py - CY) * pp
                x = bx + (px - bx) * s; y = by + (py - by) * s
                fs = PAGE_FS; bright = 0.30 + 0.75 * s
                s2 = ss((t - T_LOOSE - 0.27 * cr) / 0.80)
                if s2 > 0:
                    x += (dx - x) * s2 + math.sin(math.pi * s2) * 60 * (cr - .5)
                    y += (dy - y) * s2 - math.sin(math.pi * s2) * 40 * (r3 - .2)
                    fs += (dfs - fs) * s2; bright += (dbr - bright) * s2
                    if op == 2: bright *= (1 - s2) ** 2
        w = bright * ink * fs * fs * 1.7
        if clay > 0: splat(bc, x, y, w * clay * 1.25)
        if clay < 1: splat(bi, x, y, w * (1 - clay))


@njit(cache=True, fastmath=True)
def draw_fibres(bi, curves, clen, TE, rnd, nf, npf, t0, shutter):
    if t0 < T_THREAD or t0 >= T_HUSH: return
    n = 0
    for k in range(6):
        for f in range(nf):
            r0 = rnd[(k * 131 + f * 17) % rnd.shape[0], 0]; r1 = rnd[(k * 71 + f * 29) % rnd.shape[0], 1]
            r2 = rnd[(k * 37 + f * 53) % rnd.shape[0], 2]
            turns = 3 + int(9 * r1); rho = 6 + PAGE_M * r2 * r2; ph = 6.2831853 * r0
            for i in range(npf):
                n += 1
                q = rnd[n % rnd.shape[0]]
                j1, j2, j3 = q[0], q[1], q[2]
                t = t0 + (j3 - .5) * shutter
                m = ss((t - TE[k] - 0.3) / 0.85)
                u = (i + j1) / npf
                # draw-on: each fibre is spun out from its own start point
                pr = ss((t - T_THREAD - 0.5 * r1) / 1.7) * 1.08
                if u > pr: continue
                edge = min(1.0, (pr - u) / 0.06)
                s = u + r0 + 0.028 * t
                X, Y, Z = curve(curves, k, s, m)
                al = 6.2831853 * turns * u + ph + 0.9 * t
                rh = rho * (1 - 0.78 * m) + 1.5
                ro = math.sqrt(X * X + Y * Y + Z * Z) + 1e-6
                e = 1 + rh * math.cos(al) / ro
                x, y, z, p = proj(X * e, Y * e + rh * math.sin(al), Z * e, t)
                cz = 0.012 * max(0.0, abs(z) - 150)
                x += cz * (j2 - .5) * 2; y += cz * (j3 - .5) * 2
                x, y, kc = collapse(x, y, t)
                br = 0.30 * max(0.08, 0.62 - z / 560) * edge * (1 - 0.50 * m) * (0.25 + 0.75 * kc)
                splat(bi, x, y, br)


@njit(cache=True, fastmath=True)
def draw_shots(bc, S, C, t0, rnd):
    # comet trail behind each cut phrase
    for i in range(S.shape[0]):
        q = t0 - S[i, 1]
        if q < 0 or q > 0.9: continue
        hx, hy = S[i, 2], S[i, 3]
        for n in range(5200):
            r = rnd[(n * 7 + i * 991) % rnd.shape[0]]
            e = eout((q - 0.20 * r[0]) / 0.55)
            x = CX + (hx - CX) * e; y = CY + (hy - CY) * e
            sp = S[i, 6] * S[i, 5] * 0.5 * e
            x += (r[1] - .5) * 2 * sp; y += (r[2] - .5) * 30 * e
            splat(bc, x, y, 0.22 * math.exp(-5.5 * q))


@njit(cache=True, fastmath=True)
def draw_burst(bi, bc, P, rnd, starts, t0, shutter):
    q0 = t0 - T_BURST
    if q0 < 0 or q0 > 3.2: return
    nr = 640
    for i in range(nr):
        r = rnd[i * 13 % rnd.shape[0]]
        a = 6.2831853 * (i + r[0] * .9) / nr
        R = 260 + 900 * r[1] ** 1.3
        for n in range(260):
            v = rnd[(i * 260 + n) % rnd.shape[0]]
            q = q0 + (v[2] - .5) * shutter - 0.15 * v[0] * math.exp(-1.0 * q0)
            if q < 0: continue
            d = R * (1 - math.exp(-4.6 * q)) + 14 * q
            x = CX + d * math.cos(a) + (v[1] - .5) * 1.4
            y = CY + d * math.sin(a) + (v[1] - .5) * 1.4 + 34 * q * q
            w = 2.1 * math.exp(-2.5 * q) * (0.35 + v[0]) * (0.3 + 0.7 * r[2])
            splat(bi, x, y, w)
    # white core, gone in a third of a second
    for n in range(60000):
        v = rnd[n]
        q = q0 + (v[2] - .5) * shutter
        if q < 0: continue
        d = 210 * v[0] ** 2 * (1 - math.exp(-9 * q)); a = 6.2831853 * v[1]
        splat(bi, CX + d * math.cos(a), CY + d * math.sin(a), 1.5 * math.exp(-8.5 * q))
    # letters thrown at the camera
    ng = starts.shape[0] - 1
    for i in range(84):
        r = rnd[i * 29 + 5]
        g = int(r[0] * ng); a = 6.2831853 * r[1]
        lo, hi = starts[g], starts[g + 1]
        for n in range(lo, hi):
            q = q0 + (P[n, 6] - .5) * shutter
            if q < 0: continue
            zz = 1 / max(0.12, 1 - 1.15 * (1 - math.exp(-1.9 * q)) * (0.45 + 0.55 * r[2]))
            d = (90 + 330 * r[2]) * zz * (1 - math.exp(-9 * q))
            fs = 24 * zz
            b = a + 1.5 * q * (r[0] - .5)
            lx, ly = P[n, 1] * fs, P[n, 2] * fs
            bl = 0.55 * max(0.0, zz - 2.0)
            x = CX + d * math.cos(a) + lx * math.cos(b) - ly * math.sin(b) + bl * 2 * (P[n, 3] - .5)
            y = CY + d * math.sin(a) + lx * math.sin(b) + ly * math.cos(b) + bl * 2 * (P[n, 4] - .5)
            w = 0.00042 * fs * fs * math.exp(-2.1 * q)
            splat(bi, x, y, min(w, 0.9))


@njit(cache=True, fastmath=True)
def draw_page(bi, rnd, t0, shutter):
    # threads become the page's ruled lines and edges
    q0 = t0 - T_BURST
    if q0 < 0.1: return
    x0, x1 = CX - PAGE_W / 2, CX + PAGE_W / 2
    y0, y1 = CY - PAGE_H / 2, CY + PAGE_H / 2
    N = 66000
    for n in range(N):
        r = rnd[n % rnd.shape[0]]; v = rnd[(n * 3 + 11) % rnd.shape[0]]
        t = t0 + (v[2] - .5) * shutter; q = t - T_BURST
        c = n % 11; u = r[0]
        if c < 6:
            tx = x0 + PAGE_M + u * (PAGE_W - 2 * PAGE_M); ty = CY + (c - 2.5) * PAGE_LH + 46; b = 0.11
        elif c < 8:
            tx = x0 + u * PAGE_W; ty = y0 if c == 6 else y1; b = 0.34
        elif c < 10:
            ty = y0 + u * PAGE_H; tx = x0 if c == 8 else x1; b = 0.34
        else:
            tx = x0 + u * PAGE_W; ty = y0 + v[1] * PAGE_H; b = 0.16
        tx += (v[0] - .5) * 1.3; ty += (v[1] - .5) * 1.3 if c < 10 else 0.0
        sw = 0.55 * (1 - ss((q - 0.3) / 1.35))
        xx, zz = (tx - CX) * math.cos(sw), (tx - CX) * math.sin(sw)
        pp = 1400 / (1400 + zz)
        tx, ty = CX + xx * pp, CY + (ty - CY) * pp
        a = 6.2831853 * (math.floor(300 * r[1]) + 0.25) / 300; R = (60 * v[1] * v[1] + 940 * r[2] ** 1.8) * (1 - math.exp(-6 * q))
        s = ss((q - 0.12 - 0.35 * v[0]) / 1.0)
        x = CX + R * math.cos(a); y = CY + R * math.sin(a)
        x += (tx - x) * s; y += (ty - y) * s
        s2 = ss((t - T_LOOSE - 0.35 * v[1]) / 0.75)
        if s2 >= 1: continue
        if s2 > 0:
            x += s2 * s2 * 260 * math.cos(a); y += s2 * s2 * 260 * math.sin(a)
        tw = 0.75 + 0.25 * math.sin(5 * t + 40 * v[0])
        splat(bi, x, y, b * tw * (0.5 + 0.5 * s) * (1 - s2) * min(1.0, q * 4))


@njit(cache=True, fastmath=True)
def draw_dust(bi, rnd, t, level):
    for n in range(7000):
        r = rnd[n]; v = rnd[n + 9000]
        a = 6.2831853 * t / T
        x = r[0] * W + 46 * math.sin(a * (1 + int(3 * v[0])) + 6.28 * v[1])
        y = r[1] ** 1.0 * 1500 + 38 * math.sin(a * (1 + int(3 * v[1])) + 6.28 * v[2])
        d = math.sqrt((x - CX) ** 2 + (y - CY) ** 2) + 1e-3
        q = t - T_BURST
        if q > 0:
            k = 150 * (1 - math.exp(-6 * q)) * math.exp(-d / 480) * (1 - ss((q - .4) / 4))
            x += k * (x - CX) / d; y += k * (y - CY) / d
        f = math.exp(-(d / 620) ** 2)
        splat(bi, x, y, (0.05 + 0.62 * v[2] ** 5) * (0.25 + f) * level)


# =====================================================================  text layers
def token_layout(li, t):
    """panel line li at time t -> [(text, x, alpha, clay, strike 0..1)]"""
    te = T_EDIT[li]
    adv = MONO_ADV
    out, x = [], 0.0
    close = float(ss((t - te - 0.36) / 0.30)); gone = float(ss((t - te - 0.22) / 0.14))
    for op, s in DRAFT[li]:
        n = len(s) * adv
        if op == "k":
            out.append((s, x, 1.0, 0.0, 0.0)); x += n
        elif op == "d":
            st = float(np.clip((t - te) / 0.2, 0, 1))
            out.append((s, x, 1 - gone, min(1.0, st * 3), st)); x += n * (1 - close)
        elif len(s) == 1:   # capital swap: lands exactly where the old letter was
            out.append((s, x - (1 - close) * adv, gone, 1 - float(ss((t - te - 0.7) / 0.5)), 0.0)); x += n * close
        else:
            out.append((s, x, float(ss((close - .6) / .4)), 1 - float(ss((t - te - 0.7) / 0.5)), 0.0)); x += n * close
    return out


def setup():
    global G, MONO_ADV, fonts
    fonts = dict(pan=F(MONO, PAN_FS), hud=F(MONO, 21), log=F(MONO, 21), head=F(MONOM, 24),
                 name=F(SERIF, 84), role=F(MONO, 31), count=F(MONOM, 31), page=F(SERIF, PAGE_FS), folio=F(MONO, 20))
    MONO_ADV = fonts["pan"].getlength("0" * 100) / 100
    P, C, WD, S, shots, curves, chars = build()
    rnd = np.random.default_rng(5).random((200003, 3))
    starts = np.r_[np.where(np.r_[True, np.diff(P[:, 0]) != 0])[0], len(P)].astype(np.int64)
    # finished page as crisp type, laid over the specks once they land
    pg = Image.new("L", (W, H), 0); d = ImageDraw.Draw(pg)
    for li, s in enumerate(final_txt):
        d.text((CX - PAGE_W / 2 + PAGE_M, CY + (li - 2.5) * PAGE_LH + 20), s, font=fonts["page"], fill=255, anchor="ls")
    # the edited panel, sampled so it can be sucked into the caret
    pm = Image.new("L", (W, H), 0); d = ImageDraw.Draw(pm)
    for li, s in enumerate(final_txt):
        d.text((PAN_X, PAN_Y + li * PAN_LH), s, font=fonts["pan"], fill=255, anchor="ls")
    a = np.asarray(pm, np.float64); r = np.random.default_rng(3)
    idx = r.choice(a.size, 26000, p=(a / a.sum()).ravel()); py, px = np.divmod(idx, W)
    pend = CX - PAGE_W / 2 + PAGE_M + fonts["page"].getlength(final_txt[-1])
    G = dict(P=P, C=C, WD=WD, S=S, shots=shots, curves=curves, rnd=rnd, starts=starts,
             page=np.asarray(pg, np.float32) / 255, pan=np.column_stack([px + .5, py + .5, r.random((26000, 2))]),
             caret_x=pend)


def cubic(p0, p1, p2, p3, n=60):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


def fade(t, a, b, c, d):
    return float(ss((t - a) / max(b - a, 1e-6)) * (1 - ss((t - c) / max(d - c, 1e-6))))


def overlay(t, fi):
    iv, cl = Image.new("L", (W, H), 0), Image.new("L", (W, H), 0)
    di, dc = ImageDraw.Draw(iv), ImageDraw.Draw(cl)
    f = fonts
    A = lambda v: int(round(255 * max(0.0, min(1.0, v))))

    # ---- panel
    chars_in = sum(map(len, draft_txt))
    typed = int(np.clip((t - 0.12) / 1.75, 0, 1) * chars_in) if t < T_LOOSE else 0
    done = int((t >= T_EDIT + 0.3).sum())
    pa = 1 - float(ss((t - T_COLL) / 0.22))
    active = int((t >= T_EDIT - 0.12).sum()) - 1
    if t < T_HUSH and pa > 0:
        words_now = sum(wc(final_txt[i]) if i < done else wc(draft_txt[i]) for i in range(6))
        ha = pa * float(ss(t / 0.5))
        di.text((60, PAN_Y - 62), "draft", font=f["head"], fill=A(.55 * ha), anchor="ls")
        tw = f"{words_now if typed >= chars_in else sum(wc(s) for s in ' '.join(draft_txt)[:typed].split(chr(10)))} words"
        hot = max([0.0] + [1 - (t - te - .3) / .5 for te in T_EDIT if 0 <= t - te - .3 < .5])
        di.text((940, PAN_Y - 62), tw, font=f["head"], fill=A((.55 + .45 * hot) * ha), anchor="rs")
        rem = typed
        for li in range(6):
            n = len(draft_txt[li])
            y = PAN_Y + li * PAN_LH
            if rem <= 0: break
            lum = 1.0 if li == active and t < T_COLL else (0.62 if li < active or active < 0 else 0.40)
            di.text((60, y), f"{li + 1}", font=f["pan"], fill=A(.32 * pa), anchor="ls")
            if rem < n:
                s = draft_txt[li][:rem]
                di.text((PAN_X, y), s, font=f["pan"], fill=A(.8 * pa), anchor="ls")
                cx = PAN_X + len(s) * MONO_ADV + 3
                dc.rectangle((cx, y - 21, cx + 12, y + 5), fill=A(.95))
                break
            for s, x, a, c, st in token_layout(li, t):
                if a <= 0.01: continue
                X = PAN_X + x
                if c < 1: di.text((X, y), s, font=f["pan"], fill=A(lum * a * (1 - c) * pa), anchor="ls")
                if c > 0: dc.text((X, y), s, font=f["pan"], fill=A(a * c * pa), anchor="ls")
                if st > 0:
                    lead = (len(s) - len(s.lstrip())) * MONO_ADV; body = len(s.strip()) * MONO_ADV
                    dc.line((X + lead, y - 8, X + lead + body * st, y - 8), fill=A(a * pa), width=3)
            rem -= n
    if t < 0.12 or t > T - 0.35:   # caret waiting on the empty draft: matches across the loop
        a = 1.0 if t < 0.12 else float(ss((t - (T - .35)) / .3))
        dc.rectangle((PAN_X + 3, PAN_Y - 21, PAN_X + 15, PAN_Y + 5), fill=A(.95 * a))

    # ---- proof lines: struck words -> the phrase flying off
    for i, sh in enumerate(G["shots"]):
        q = t - sh["t"]
        if not (0 <= q < 0.8): continue
        li = sh["line"]; x = 0
        for op, s in DRAFT[li]:
            if op == "d" and s.strip() == sh["text"]: break
            if op != "i": x += len(s) * MONO_ADV
        S = G["S"][i]
        e = float(eout(q / .55))
        p0 = np.array([PAN_X + x + len(sh["text"]) * MONO_ADV / 2, PAN_Y + li * PAN_LH - 26])
        p3 = np.array([CX + (S[2] - CX) * e, CY + (S[3] - CY) * e + 34])
        c = cubic(p0, p0 + [0, -150], p3 + [0, 170], p3)
        g = float(np.clip(q / .16, 0, 1)); al = .75 * (1 - float(ss((q - .35) / .4)))
        pts = [tuple(p) for p in c[: max(2, int(60 * g))]]
        dc.line(pts, fill=A(al), width=2, joint="curve")
        dc.ellipse((p0[0] - 4, p0[1] - 4, p0[0] + 4, p0[1] + 4), fill=A(al))

    # ---- edit log, low on the frame (sits under Instagram's caption, so nothing vital here)
    la = 1 - float(ss((t - T_COLL) / 0.22))
    if t < T_HUSH:
        for i, sh in enumerate([s for s in G["shots"] if t >= s["t"]][-9:]):
            fresh = 1 - float(np.clip((t - sh["t"]) / .6, 0, 1))
            di.text((60, 1590 + i * 30), f"cut   {sh['text']}", font=f["log"], fill=A((.24 + .4 * fresh) * la), anchor="ls")

    # ---- readout, top left
    phases = [("draft", 0), ("tangle", T_THREAD), ("edit", T_EDIT[0]), ("hush", T_HUSH), ("page", T_BURST)]
    cur = max(i for i, p in enumerate(phases) if t >= p[1]) if t < T - .5 else 0
    hu = 0.25 if T_HUSH <= t < T_BURST else 1.0
    hu *= 1 - fade(t, T_BURST + .05, T_BURST + .5, T_LOOSE + .3, T_LOOSE + .9)
    ncut = sum(wc(s["text"]) for s in G["shots"] if t >= s["t"]) if t < T_LOOSE + .6 else 0
    rows = [("time", f"{t:05.2f}", .8), ("frame", f"{fi:03d}", .8), None,
            ("cut", f"{ncut}", .8), None] + [(p[0], "", .95 if i == cur else .26) for i, p in enumerate(phases)]
    for i, r in enumerate(rows):
        if r is None: continue
        di.text((60, 262 + i * 27), r[0], font=f["hud"], fill=A(r[2] * hu * .8), anchor="ls")
        if r[1]: di.text((140, 262 + i * 27), r[1], font=f["hud"], fill=A(r[2] * hu), anchor="ls")

    # ---- the hush: one caret
    if T_COLL + .42 <= t < T_BURST + .10:
        g = float(ss((t - T_COLL - .42) / .18))
        k = 1.0
        if t >= T_BURST: g, k = 1 - (t - T_BURST) / .1, 1 + (t - T_BURST) * 30
        dc.rectangle((CX - 4, CY - 38 * k, CX + 4, CY + 38 * k), fill=A(g))

    # ---- page: caret resting after the last word, folio, sign-off
    pa = fade(t, 9.95, 10.35, T_LOOSE - .1, T_LOOSE + .2)
    if pa > 0:
        if (t - 10.0) % 1.0 < 0.55:
            y = CY + 2.5 * PAGE_LH + 20
            dc.rectangle((G["caret_x"] + 12, y - 45, G["caret_x"] + 17, y + 11), fill=A(pa))
        di.text((CX, CY + PAGE_H / 2 - 34), "1", font=f["folio"], fill=A(.5 * pa), anchor="ms")
    for j, (txt, fn, y, col, lum, t0) in enumerate([
        (f"{W_IN} words in. {W_OUT} words out.", "count", 1212, "c", 1.0, 10.7),
        (SIGNOFF[0], "name", 1338, "i", 1.0, 11.15),
        (SIGNOFF[1], "role", 1404, "i", .86, 11.3),
        (SIGNOFF[2], "role", 1452, "i", .58, 11.45)]):
        a = fade(t, t0, t0 + .5, T_LOOSE - .05, T_LOOSE + .3)
        if a > 0:
            dy = 22 * (1 - float(eout((t - t0) / .6)))
            (dc if col == "c" else di).text((CX - PAGE_W / 2, y + dy), txt, font=f[fn], fill=A(a * lum), anchor="ls")
    return np.asarray(iv, np.float32) / 255, np.asarray(cl, np.float32) / 255


@njit(cache=True, fastmath=True)
def draw_panel_suck(bi, pan, t):
    if t < T_COLL or t >= T_HUSH: return
    for n in range(pan.shape[0]):
        dl = 0.27 * (1 - (pan[n, 0] - PAN_X) / 480) + 0.05 * pan[n, 2]
        e = (t - T_COLL - dl) / (T_HUSH - T_COLL - dl)
        e = 0.0 if e < 0 else (1.0 if e > 1 else e)
        e2 = e * e * e
        x = pan[n, 0] + (CX - pan[n, 0]) * e2 + math.sin(math.pi * e) * 26 * (pan[n, 3] - .5)
        y = pan[n, 1] + (CY - pan[n, 1]) * e2
        splat(bi, x, y, 0.75 * (1 - 0.7 * e2))


# =====================================================================  frame
def frame(fi, t=None):
    if t is None: t = fi / FPS
    g = G
    bi, bc = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)
    lvl = 1.0
    if T_COLL <= t < T_BURST: lvl = 1 - .72 * float(ss((t - T_COLL) / .55))
    draw_dust(bi, g["rnd"], t, lvl)
    draw_fibres(bi, g["curves"], curves_len, T_EDIT, g["rnd"], 34, 3400, t, SHUTTER)
    draw_glyphs(bi, bc, g["P"], g["C"], g["WD"], g["S"], g["curves"], curves_len, T_EDIT, t, SHUTTER)
    draw_shots(bc, g["S"], g["C"], t, g["rnd"])
    for S in g["S"]:
        q = t - S[1]
        if 0 < q < 1.0:
            e = float(eout(q / .55)); a = .86 * e * (1 - float(ss((q - .6) / .35)))
            x, y, hw = CX + (S[2] - CX) * e, CY + (S[3] - CY) * e, S[6] * S[5] * .5
            yy, xx = np.ogrid[0:H, 0:W]
            dx = np.maximum(np.abs(xx - x) - hw, 0) / 34; dy = np.maximum(np.abs(yy - y) - 16, 0) / 26
            bi *= (1 - a * np.exp(-(dx * dx + dy * dy))).astype(np.float32)
    draw_panel_suck(bi, g["pan"], t)
    draw_burst(bi, bc, g["P"], g["rnd"], g["starts"], t, SHUTTER)
    draw_page(bi, g["rnd"], t, SHUTTER)
    crisp = fade(t, 10.12, 10.55, T_LOOSE - .05, T_LOOSE + .22)

    oi, oc = overlay(t, fi)

    def tone(b, glow):
        s = cv2.resize(b, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        g1 = cv2.GaussianBlur(s, (0, 0), 2.6); g2 = cv2.GaussianBlur(s, (0, 0), 13)
        bl = cv2.resize(g1 * .30 + g2 * .34, (W, H), interpolation=cv2.INTER_LINEAR)
        return 1 - np.exp(-(b * 1.15 + bl * glow))

    ti = tone(bi, 1.0)[..., None]
    tc = tone(bc + oc * .55, 1.1)[..., None]
    img = BG + (1 - BG) * (1 - (1 - ti * IVORY) * (1 - tc * CLAY))
    if crisp > 0:
        a = (g["page"] * crisp)[..., None]; img = img * (1 - a) + IVORY * a
    a = oi[..., None]; img = img * (1 - a) + IVORY * a
    a = oc[..., None]; img = img * (1 - a) + CLAY * a
    n = np.random.default_rng(fi).random((H, W, 1), np.float32) - .5
    return np.clip(img * 255 + n * 1.6 + .5, 0, 255).astype(np.uint8)


def work(fi): return frame(fi).tobytes()


if __name__ == "__main__":
    cv2.setNumThreads(1)
    setup()
    if sys.argv[1] == "stills":
        out = sys.argv[2]; os.makedirs(out, exist_ok=True)
        ts = [float(x) for x in sys.argv[3:]]
        def job(t):
            Image.fromarray(frame(int(round(t * FPS)))).save(f"{out}/s_{t:05.2f}.png")
        frame(100)
        with Pool(4) as p: p.map(job, ts)
        print("words", W_IN, W_OUT, "longest line", max(map(len, draft_txt)), "ends x", PAN_X + max(map(len, draft_txt)) * MONO_ADV)
    else:
        frame(100)
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                               "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "19",
                               "-maxrate", "14M", "-bufsize", "28M", "-pix_fmt", "yuv420p", "-colorspace", "bt709",
                               "-color_primaries", "bt709", "-color_trc", "bt709", "-vf", "scale=out_color_matrix=bt709",
                               "-movflags", "+faststart", sys.argv[2]], stdin=subprocess.PIPE)
        with Pool(4) as p:
            for i, b in enumerate(p.imap(work, range(NF))):
                ff.stdin.write(b)
                if i % 96 == 0: print(i, flush=True)
        ff.stdin.close(); ff.wait()
