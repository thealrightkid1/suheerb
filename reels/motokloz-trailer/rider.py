"""The rider shared by the motorbike, snowmobile and jet ski: a fitted jacket with panels, armoured trousers, boots, gloves and a full-face helmet."""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", "motokloz-next-ride"), os.path.join(HERE, "..", "motokloz-road")]
from ski import *
from scipy.interpolate import PchipInterpolator as Pc
import car as _car


def decal():
    m = bpy.data.materials.get("skinlogo")
    if m: return m
    o = plane_logo(1, (0, 0, 0)); m = o.data.materials[0]; m.name = "skinlogo"; bpy.data.objects.remove(o); return m
def skin_logo(f, c, text, up, march, w, parent, off=.0035, n=(44, 8)):
    """the client's logo laid on a modelled skin f: a flat sheet pushed along 'march' until it touches"""
    c, text, up, march = (np.array(q, float) for q in (c, text, up, march)); text, up, march = (q / np.linalg.norm(q) for q in (text, up, march)); h = w * 62 / 477; U, V = np.meshgrid(np.linspace(0, 1, n[0]), np.linspace(0, 1, n[1]), indexing="ij"); p = c + ((U - .5) * w)[..., None] * text + ((V - .5) * h)[..., None] * up
    for _ in range(60): p = p + march * np.clip(f(p) - off, -.02, .05)[..., None] * .8
    return mesh("sidelogo", p.reshape(-1, 3), grid(*n), decal(), parent=parent, uv=np.column_stack([U.ravel(), V.ravel()]))


def livery(name, a, b):
    """glossy bodywork in two colours, split where attribute f crosses zero"""
    m = Mat(name, rough=.26, metal=.2, coat=1.0, coatr=.02); k = m.step(m.attr("f"), -.0015, .0015); w = m.math("MULTIPLY", m.step(m.attr("f"), -.016, -.014), m.step(m.attr("f"), -.006, -.008)); m.set(color=m.mix(w, m.mix(k, a, b), (.75, .75, .73))); return m.m


def cloth(name, cols, field, rough=.62, coat=0.0, pipe=None, bump=.25):
    """two colours split along a modelled line (attribute 'f' = 0), with optional piping and woven grain"""
    m = Mat(name, rough=rough, spec=.35, coat=coat, coatr=.06); f = m.attr(field); k = m.step(f, -.0012, .0012); c = m.mix(k, cols[0], cols[1])
    if pipe: c = m.mix(m.math("MULTIPLY", m.step(f, -pipe[1] - .001, -pipe[1] + .001), m.step(f, .0005, -.0015)), c, pipe[0])
    if bump: o = m.node("ShaderNodeTexCoord", 3); m.set(normal=m.bump(m.math("ADD", m.noise(o, 420, 2), m.math("MULTIPLY", m.noise(o, 26, 3), 2.2)), bump, .004))
    m.set(color=c); return m.m


def rider(R, pose, M, logo=True):
    ORG, BLK, WHT = (.88, .19, .002), (.014, .015, .017), (.72, .72, .70); J = {k: (lambda s, v=v: np.array([s * v[0], v[1], v[2]])) for k, v in pose.items()}; hp, kn, ft, sh, el, ha = (J[k] for k in ("hip", "knee", "foot", "shoulder", "elbow", "hand")); hc = np.array(pose["head"], float); mh, ms = (hp(1) + hp(-1)) / 2, (sh(1) + sh(-1)) / 2; L = np.linalg.norm(ms - mh); d = (ms - mh) / L; fw = np.array([0, d[2], -d[1]])
    tk = [-.30, -.12, 0, .28, .55, .80, .98, 1.10, 1.22]; w_, d_ = Pc(tk, [.090, .150, .163, .140, .160, .188, .176, .108, .070]), Pc(tk, [.080, .118, .124, .106, .122, .130, .106, .080, .066])
    def tor(Q): q = Q - mh; t = np.clip(q @ d / L, -.3, 1.22); w, dp = w_(t), d_(t); v = q @ fw + .034 * np.sin(np.pi * np.clip(t, 0, 1)); g = ((np.abs(q[..., 0]) / w) ** 2.4 + (np.abs(v) / dp) ** 2.4 + 1e-9) ** (1 / 2.4); return np.maximum((g - 1) * np.minimum(w, dp) * .92, np.maximum(-.18 - q @ d / L, q @ d / L - 1.16) * L), t, w, v
    def arm(Q, g=0.): return [u for s in (-1, 1) for u in (np.linalg.norm(Q - sh(s) + [0, .0, .012], axis=-1) - .078 - g, cap(Q, sh(s), el(s), .063 + g, .050 + g), cap(Q, el(s), ha(s) * .78 + el(s) * .22, .051 + g, .041 + g))]
    def folds(Q, t): e = sum(np.exp(-(np.linalg.norm(Q - el(s), axis=-1) / .085) ** 2) for s in (-1, 1)); wst = np.exp(-((t - .16) / .15) ** 2); s1 = np.sin(Q[..., 2] * 92 + 5 * np.sin(Q[..., 0] * 17) + 3 * np.sin(Q[..., 1] * 23)); return .0042 * s1 * (.9 * wst + .9 * e + .14) + .0016 * np.sin(Q[..., 2] * 41 + Q[..., 0] * 57 + 4 * np.sin(Q[..., 1] * 31))
    def jacket(Q): a, t, *_ = tor(Q); return np.maximum(su([a - .010] + arm(Q) + [cap(Q, ms + d * .03, ms + d * .085 + (hc - ms) * .12, .088, .078)], .045) + folds(Q, t), -((Q - mh) @ d + .055))
    P = np.array([j(s) for j in (hp, kn, ft, sh, el, ha) for s in (-1, 1)]); lo, hi = P.min(0) - .2, P.max(0) + .2; jm = cloth("jacket", (ORG, BLK), "f", .58, .15, (WHT, .011)); o = blob("jacket", jacket, np.minimum(mh, np.minimum(ms, ha(1))) - [.55, .24, .18], np.maximum(ms, ha(1)) + [.55, .22, .24], jm, .0105, R)
    def paint(o, F): v = np.empty(3 * len(o.data.vertices), np.float32); o.data.vertices.foreach_get("co", v); o.data.attributes.new("f", "FLOAT", "POINT").data.foreach_set("value", F(v.reshape(-1, 3).astype(float)).astype(np.float32))
    def jf(Q):
        a, t, w, v = tor(Q); side = np.abs(Q[..., 0]) - w * (.80 - .16 * np.clip(t, 0, 1)); side = np.maximum(side, (.10 - t) * .3); out = side
        for s in (-1, 1): A, B = sh(s), el(s); u = np.clip((Q - A) @ (B - A) / ((B - A) @ (B - A)), -.5, 2); k = ss(-.022, .022, a - np.minimum(cap(Q, A, B, .063, .05), cap(Q, B, ha(s), .051, .04))) * (Q[..., 0] * s > 0); q = ss(-.06, .06, np.linalg.norm(Q - A, axis=-1) - np.linalg.norm(Q - ha(s), axis=-1)); out = out * (1 - k) + k * ((u - .74) * .27 * (1 - q) + .05 * q)
        return out
    paint(o, jf)
    def legs(Q): t = (Q - mh) @ d / L; c = [cap(Q, mh + [-.055, .01, .0], mh + [.055, .01, .0], .128)] + [g for s in (-1, 1) for g in (cap(Q, hp(s), kn(s), .098, .071), cap(Q, kn(s), ft(s), .066, .050))]; kf = sum(np.exp(-(np.linalg.norm(Q - kn(s), axis=-1) / .10) ** 2) for s in (-1, 1)); return su(c, .05) + .0045 * np.sin(Q[..., 1] * 84 + 5 * np.sin(Q[..., 2] * 21)) * (kf + .12)
    lm = cloth("trousers", (BLK, ORG), "f", .55, .1); o = blob("trousers", legs, np.r_[-.50, lo[1:]], np.r_[.50, hi[1], mh[2] + .14], lm, .0115, R); paint(o, lambda Q: np.max([.012 - np.abs((Q - hp(s)) @ np.cross(kn(s) - hp(s), [s, 0, 0]) / np.linalg.norm(kn(s) - hp(s)) + .012) - (np.abs(Q[..., 0]) < np.abs(hp(1)[0]) + .04) * 1. - 2. * ((Q - hp(s)) @ (kn(s) - hp(s)) < .03) - 2. * ((Q - hp(s)) @ (kn(s) - hp(s)) > .8 * (kn(s) - hp(s)) @ (kn(s) - hp(s))) for s in (-1, 1)], 0))
    armr = Mat("armour", color=(.02, .02, .022), rough=.32, coat=.4).m
    for s in (-1, 1):
        k, a, h = kn(s), ft(s), ha(s); m = (k - hp(s)) / np.linalg.norm(k - hp(s)) - (a - k) / np.linalg.norm(a - k); m /= np.linalg.norm(m); blob("kneecap", lambda Q: np.maximum(su([cap(Q, k, k + (a - k) * .22, .080, .070), cap(Q, k, k + (hp(s) - k) * .16, .080, .076)], .03), .038 - (Q - k) @ m), k - .17, k + .17, armr, .009, R)
        sd = (k - a) / np.linalg.norm(k - a); blob("boot", lambda Q: su([cap(Q, a + sd * .20, a + [0, -.02, .0], .062, .052), cap(Q, a + [0, -.05, -.03], a + [0, .15, -.045], .048, .038)], .03), a - [.13, .20, .14], a + [.13, .32, .36], M["black"], .010, R); rbox("sole", (.088, .27, .022), a + [0, .055, -.087], M["rub"], .009, parent=R)
        b = (el(s) - h) / np.linalg.norm(el(s) - h); blob("glove", lambda Q: su([cap(Q, h + [-s * .035, .004, 0], h + [s * .05, -.008, 0], .038), cap(Q, h + b * .02, h + b * .10, .040, .052)], .025) + .0025 * np.sin(Q[..., 0] * 290), h - .17, h + .17, armr, .009, R)
    # helmet: shell, chin bar, visor, vents, a little tail
    q0 = lambda Q, a: (np.linalg.norm((Q - hc) / np.array(a), axis=-1) - 1) * .13; lo, hi = hc - .25, hc + .25; chin = lambda Q: su([cap(Q, hc + [-.088, .045, -.075], hc + [-.035, .122, -.083], .040, .044), cap(Q, hc + [.088, .045, -.075], hc + [.035, .122, -.083], .040, .044), cap(Q, hc + [-.035, .122, -.083], hc + [.035, .122, -.083], .044)], .02)
    eye = lambda Q: np.maximum(np.abs(Q[..., 2] - hc[2] - .004 + .10 * np.maximum(hc[1] + .06 - Q[..., 1], 0)) - .047, hc[1] + .012 - Q[..., 1]); shell = lambda Q: np.maximum(su([q0(Q, (.126, .156, .136)), chin(Q), cap(Q, hc + [0, -.12, .045], hc + [0, -.19, .052], .060, .014)], .045), np.maximum(-(eye(Q)), -(q0(Q, (.118, .148, .128)) + .0) - .0) * 1.0)
    shell = lambda Q: su([q0(Q, (.126, .156, .136)), chin(Q), cap(Q, hc + [0, -.11, .045], hc + [0, -.185, .050], .062, .014)], .045); hm = cloth("helmet", (WHT, ORG), "f", .16, 1.0, (BLK, .010), 0); o = blob("helmet", lambda Q: np.maximum(shell(Q), -np.maximum(eye(Q), -q0(Q, (.112, .142, .122)))), lo, hi, hm, .0085, R)
    paint(o, lambda Q: np.maximum(np.where(Q[..., 2] > hc[2] + .035, .030 - np.abs(Q[..., 0]), -1), .020 - np.abs(Q[..., 2] - hc[2] + .030 + .35 * (Q[..., 1] - hc[1])) - 1. * (Q[..., 1] > hc[1] + .02))); blob("visor", lambda Q: np.maximum(q0(Q, (.1275, .160, .1375)), eye(Q) - .002), lo, hi, Mat("visor", color=(.012, .010, .012), rough=.05, metal=.2, coat=1.0, coatr=.01).m, .0075, R)
    for s in (-1, 1): rbox("vent", (.026, .040, .008), hc + [s * .050, .055, .121], M["black"], .004, parent=R, rot=(-.38, s * .45, 0)); lathe("pivot", [(0, 0), (.019, 0), (.021, -.006)], M["black"], 18, R).matrix_world = __import__("mathutils").Matrix.Translation(hc + [s * .128, .02, .0]) @ __import__("mathutils").Matrix.Scale(s, 4, (1, 0, 0))
    rbox("vent", (.052, .012, .013), hc + [0, .1655, -.090], M["black"], .005, parent=R)
    if logo: skin_logo(jacket, mh + d * L * .74 - fw * .26, (1, 0, 0), d, fw, .25, R)
