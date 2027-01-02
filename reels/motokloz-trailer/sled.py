"""A generic snowmobile and rider. x right, y forward, z up, metres; tail at y=0, origin on the snow."""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from bike import *


def sbody(y):
    w = I(y, [1.05, 1.5, 2.0, 2.5, 2.85], [.30, .44, .46, .34, .10]); zt = I(y, [1.05, 1.4, 1.75, 2.1, 2.5, 2.85], [.74, .88, .98, .88, .66, .46]); zb = I(y, [1.05, 1.9, 2.5, 2.85], [.34, .30, .34, .42]); h = zt - zb
    return np.stack([pt(w * .55, zb), pt(w * .92, zb + .08 * h), pt(w, zb + .34 * h), pt(w * .93, zb + .58 * h), pt(w * .62, zb + .84 * h), pt(w * .34, zt), pt(0 * y, zt + .01)])
SBH = .75
cowl = loft(smoothed(sbody, .9, 3.0, 8), SBH)


def build():
    M = materials(); M["orim"] = Mat("orim", color=(.90, .21, .002), rough=.3, metal=.3, coat=.6).m; seat = Mat("seat", color=(.02, .02, .021), rough=.6).m; root = empty("sled"); B = empty("sledbody", root); P = dict(parent=B)
    # track: a belt with paddles round two rollers
    a = np.linspace(0, 2 * np.pi, 90, endpoint=False); L0, L1, r0, r1 = .20, 1.72, .155, .175; path = []
    for t in np.linspace(0, 1, 130, endpoint=False):
        s = t * 4
        if s < 1: path.append((L0 + (L1 - .22 - L0) * s, .012))
        elif s < 2: q = -np.pi / 2 + (s - 1) * np.pi; path.append((L1 - .05 + r1 * 1.05 * np.cos(q), .24 + r1 * 1.3 * np.sin(q)))
        elif s < 3: path.append((L1 - .05 - (L1 - .05 - L0) * (s - 2), .465 - .145 * (s - 2)))
        else: q = np.pi / 2 + (s - 3) * np.pi; path.append((L0 + r0 * np.cos(q), .166 + r0 * np.sin(q)))
    p = np.array(path); n = len(p); tk = np.roll(p, -1, 0) - np.roll(p, 1, 0); tk /= np.linalg.norm(tk, axis=1, keepdims=True); nn = np.column_stack([tk[:, 1], -tk[:, 0]]); V, F = [], []
    for i in range(n):
        h = .032 if i % 4 == 0 else 0
        for x in (-.19, .19): V += [(x, *(p[i] + nn[i] * h)), (x, *(p[i] - nn[i] * .02))]
    for i in range(n): a0, b0 = i * 4, (i + 1) % n * 4; F += [(a0, a0 + 2, b0 + 2, b0), (a0 + 1, b0 + 1, b0 + 3, a0 + 3), (a0, b0, b0 + 1, a0 + 1), (a0 + 2, a0 + 3, b0 + 3, b0 + 2)]
    mesh("track", np.array(V), np.array(F), M["rub"], smooth=False, parent=B)
    for y, z, r in ((L0, .166, .115), (L1 - .05, .24, .13), (.62, .10, .065), (.95, .10, .065), (1.28, .10, .065)): lathe("roller", [(0, -.17), (r, -.17), (r, -.10), (r * .6, -.09), (r * .6, .09), (r, .10), (r, .17), (0, .17)], M["rimm"], 24, B).matrix_world = __import__("mathutils").Matrix.Translation((0, y, z))
    for s in (-1, 1):
        rbox("tunnel", (.02, 1.75, .26), (s * .235, .92, .44), M["alu"] if "alu" in M else M["steel"], .006, **P); rbox("board", (.16, 1.25, .025), (s * .33, 1.02, .31), M["black"], .008, **P); q = np.linspace(0, 1, 26); y = 1.72 + 1.15 * q; z = .02 + .20 * np.clip((q - .72) / .28, 0, 1) ** 2; W_ = .075 * (1 - .55 * np.clip((q - .75) / .25, 0, 1)); sk = np.stack([np.column_stack([s * .50 + k * W_, y, z + .012 * (1 - abs(k))]) for k in (-1, -.35, .35, 1)], 1); mesh("ski", sk.reshape(-1, 3), grid(26, 4), M["orim"], parent=B); mesh("skib", sk.reshape(-1, 3) + [0, 0, .014], grid(26, 4), M["orim"], parent=B)
        tube("loop", [(s * .50, 2.78, .17), (s * .50, 2.70, .25), (s * .50, 2.50, .16)], .010, M["black"], 8, B); tube("spindle", [(s * .50, 2.12, .05), (s * .47, 2.05, .42)], .026, M["steel"], 10, B)
        for y0, z0 in ((1.72, .40), (2.28, .42)): tube("arm", [(s * .48, 2.08, .22), (s * .26, y0, z0)], .016, M["black"], 8, B)
        tube("shock", [(s * .44, 2.07, .28), (s * .22, 2.02, .72)], .030, M["orim"], 12, B); tube("sbar", [(s * .04, 1.50, 1.10), (s * .2, 1.44, 1.14), (s * .36, 1.36, 1.12)], .013, M["black"], 10, B); tube("sgrip", [(s * .26, 1.41, 1.136), (s * .38, 1.35, 1.117)], .019, M["black"], 10, B)
    rbox("tuntop", (.48, 1.55, .02), (0, .80, .575), M["black"], .006, **P); rbox("flap", (.40, .02, .24), (0, .02, .42), M["black"], .006, rot=(math.radians(-22), 0, 0), **P); tube("bumper", [(-.2, .12, .52), (-.2, -.02, .60), (.2, -.02, .60), (.2, .12, .52)], .014, M["black"], 8, B); rbox("stail", (.24, .02, .035), (0, .08, .635), M["bar"], .006, **P); tube("column", [(0, 1.66, .90), (0, 1.50, 1.10)], .028, M["black"], 12, B)
    sm = lambda f, lo, hi, m, h=.012: blob("sseat", f, lo, hi, m, h, B); sm(lambda Q: su([cap(Q, (0, 1.28, .76), (0, .46, .74), .125, .115), cap(Q, (0, .5, .66), (0, 1.2, .66), .14, .14)], .05), (-.25, .2, .48), (.25, 1.55, .96), seat)
    Y, S_ = np.meshgrid(np.linspace(1.06, 2.84, 90), np.linspace(0, 2 * SBH, 61), indexing="ij"); sv = np.minimum(S_, 2 * SBH - S_).ravel(); yv = Y.ravel(); fl = np.minimum(np.minimum(sv - .130 - .05 * ss(1.9, 2.5, yv), .340 - .16 * ss(1.9, 2.6, yv) - sv), np.minimum(yv - 1.28 - .5 * (sv - .13), 2.55 - yv) * .5); fl = np.maximum(fl, np.minimum(.085 - np.abs(sv - .512), np.minimum(yv - 2.24, 2.68 - yv) * .6)); mesh("cowl", cowl(yv, S_.ravel()), grid(90, 61), livery("cowlpaint", (.93, .215, .002), (.010, .010, .011)), parent=B, attr={"f": fl}); rbox("belly", (.44, 1.2, .20), (0, 1.95, .38), M["black"], .05, **P); hl = Mat("hl3", color=(1, 1, 1), emit=(1, .95, .86), power=22).m
    for s in (-1, 1): q = Polygon([(2.28, .44), (2.62, .47), (2.60, .58), (2.30, .56)]).buffer(.01); q = q if s < 0 else shapely.affinity.scale(q, 1, -1, origin=(0, SBH)); panel("slamp", q, lift(cowl, .004, True), hl, .002, .004, .03, flip=True, **P); y = np.linspace(0, 1, 44); U, V_ = np.meshgrid(y, np.linspace(0, 1, 8), indexing="ij"); yy = (2.14 - .66 * U if s < 0 else 1.48 + .66 * U).ravel(); ss_ = (.190 + .092 * V_).ravel(); mesh("sidelogo", lift(cowl, .004, True)(yy, ss_ if s < 0 else 2 * SBH - ss_), grid(44, 8), decal(), parent=B, uv=np.column_stack([U.ravel(), V_.ravel()]))
    th = np.linspace(-1.1, 1.1, 21); G = np.stack([np.column_stack([np.sin(th) * .27 * (1 - .25 * k), 2.02 + .20 * np.cos(th) - .30 * k, .86 + .42 * k + .04 * np.cos(th)]) for k in (0, .35, .7, 1)], 1); mesh("sscreen", G.reshape(-1, 3), grid(21, 4), M["tint"], parent=B)
    R = empty("srider", B); rider(R, dict(hip=(.11, .60, .97), knee=(.335, .985, .875), foot=(.345, .86, .41), shoulder=(.18, .98, 1.395), elbow=(.35, 1.16, 1.19), hand=(.32, 1.385, 1.135), head=(0, 1.18, 1.645)), M); return root, B, R, M


if __name__ == "__main__": bpy.ops.wm.read_factory_settings(use_empty=True); build(); studio(build, [((-3.3, -2.0, 1.5), (0, 1.3, .75)), ((-3.0, 5.0, 1.2), (0, 1.5, .72))], sys.argv[1], "sled", spp=16)
