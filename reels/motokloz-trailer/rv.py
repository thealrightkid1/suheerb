"""A generic motorhome. x right, y forward, z up, metres; tail at y=0, origin on the ground."""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from bike import *
LR, RR, FR, RWH = 7.5, 1.75, 5.85, .43


NOSE = 7.16
def rvnet(y):
    """coach section: flat sides, soft roof edge"""
    w = 1.17 - .02 * ss(.25, 0, y) - .02 * ss(6.4, 7.16, y); zt = 3.02 - .10 * ss(.35, 0, y) - .07 * ss(6.0, 7.16, y); zb = .46 + .10 * ss(.9, 0, y); h = zt - zb
    return np.stack([pt(w - .05, zb), pt(w, zb + .06), pt(w + .012, zb + .30 * h), pt(w + .012, zb + .55 * h), pt(w, zb + .80 * h), pt(w - .035, zt - .17), pt(w - .22, zt - .015), pt(w * .4, zt + .02), pt(0 * y, zt + .025)])
SV = 3.2
_c = loft(smoothed(rvnet, -.4, 7.9, 7), SV); rake = lambda y, z: .40 * ss(1.30, 3.0, z) ** 1.2 * ss(5.9, NOSE, y)
def coach(y, s): P = _c(y, s); P[:, 1] -= rake(P[:, 1], P[:, 2]); return P
def face(x, z):
    """the front: a broad raked face that rolls into the sides all the way round"""
    zc, hh = 1.72, 1.27; q = np.clip((np.abs(x) / 1.158) ** 5 + (np.abs(z - zc) / hh) ** 7, 0, 1); return np.column_stack([x, NOSE + .30 * (1 - q) ** .42 + .05 * (1 - (x / 1.158) ** 2) * (1 - q) - rake(0 * z + NOSE, z), z])
def sat(y, z): t = np.linspace(0, .74 * SV, 300); P = _c(np.full(300, float(y)), t); k = np.argmax(P[:, 2]) + 1; return float(np.interp(z, P[:k, 2], t[:k]))
yz = lambda pts: [(y, sat(y, z)) for y, z in pts]


def paintwork():
    """white coach, orange skirt, black sweep and a thin orange line, all painted by position"""
    m = Mat("rvpaint", rough=.24, metal=.05, coat=1.0, coatr=.03); _, y, z = m.xyz(m.node("ShaderNodeTexCoord", 3)); u = m.step(y, .2, 6.9); u2 = m.math("DIVIDE", y, 7.2); e = m.math("ADD", 1.02, m.math("MULTIPLY", m.math("POWER", m.math("SUBTRACT", 1.0, u2), 1.7), .74)); d = m.math("SUBTRACT", z, e); W, O, K = (.80, .79, .76), (.93, .215, .002), (.010, .010, .011); wd = m.math("ADD", .09, m.math("ADD", m.math("MULTIPLY", m.math("SUBTRACT", 1.0, u2), .26), m.math("MULTIPLY", m.step(y, 6.75, 7.15), .20)))
    st = lambda v, c: m.step(v, c - .0025, c + .0025) if not hasattr(c, "links") else m.step(m.math("SUBTRACT", v, c), -.0025, .0025); c = m.mix(st(d, 0.0), O, K); c = m.mix(st(d, wd), c, W); l = m.math("SUBTRACT", d, m.math("ADD", wd, .055)); c = m.mix(m.math("MULTIPLY", st(l, 0.0), m.math("SUBTRACT", 1.0, st(l, .035))), c, O); c = m.mix(st(z, .60), K, c); c = m.mix(m.step(z, 2.70, 2.705), c, O); m.set(color=c); return m.m


def build():
    M = materials(); M["orim"] = Mat("orim", color=(.90, .21, .002), rough=.3, metal=.3, coat=.6).m; white = Mat("rvwhite", color=(.78, .77, .74), rough=.28, coat=.8, coatr=.05).m; root = empty("rv"); B = empty("rvbody", root); P = dict(parent=B); mir = lambda q: shapely.affinity.scale(q, 1, -1, origin=(0, SV)); up = lambda d: lift(coach, d, True)
    arch = lambda ya: Polygon(yz([(ya + .55 * math.cos(t), max(.47, .45 + .55 * math.sin(t))) for t in np.linspace(0, np.pi, 50)])).buffer(.002); full = box(.03, .0, NOSE, 2 * SV); pw = paintwork()
    for a in (arch(RR), arch(FR)): full = full.difference(a).difference(mir(a))
    for q in getattr(full, "geoms", [full]):
        if q.area > .01: panel("coach", q, coach, pw, .004, .03, .06, flip=True, **P)
    def both(name, pts, m, d, g=.06, r=.02):
        q = Polygon(yz(pts)).buffer(r).difference(arch(RR).buffer(.03)).difference(arch(FR).buffer(.03))
        for k in getattr(q, "geoms", [q]):
            if k.area > .004: panel(name, k, up(d), m, .002, .005, g, flip=True, **P); panel(name, mir(k), up(d), m, .002, .005, g, flip=True, **P)
    for ya in (RR, FR):
        for s_ in (0, 1): a = np.linspace(-.06, np.pi + .06, 60); q = np.array(yz([(ya + .56 * math.cos(t), max(.47, .45 + .56 * math.sin(t))) for t in a])); tube("flare", up(.012)(q[:, 0], q[:, 1] if s_ == 0 else 2 * SV - q[:, 1]), .030, M["black"], 8, B)
    for y in np.arange(.9, 6.2, 1.06):
        if abs(y - RR) > .6 and abs(y - FR) > .6: both("locker", [(y - .46, .62), (y + .46, .62), (y + .46, 1.00), (y - .46, 1.00)], pw, .009, .05)
    for a, b, z0, z1 in ((.65, 1.55, 1.98, 2.48), (2.05, 3.55, 1.86, 2.48), (4.75, 5.55, 1.72, 2.48), (5.95, 6.82, 1.42, 2.44)): both("window", [(a, z0), (b, z0), (b - .03, z1), (a + .03, z1)], M["tint"] if a < 5.7 else M["tint"], .008, .08, .04)
    for s in (-1,): both("door", [(3.95, .62), (4.55, .62), (4.55, 2.50), (3.95, 2.50)], M["black"], .002, .08, .03); both("door2", [(3.965, .63), (4.535, .63), (4.535, 2.485), (3.965, 2.485)], pw, .006, .05, .03); both("dwin", [(4.06, 1.70), (4.44, 1.70), (4.44, 2.34), (4.06, 2.34)], M["tint"], .009, .05, .03)
    # nose: big raked windscreen wrapped across the front, grille, lamps
    fs = lambda d: lift(face, d, True); hl = Mat("hl4", color=(1, 1, 1), emit=(1, .95, .86), power=20).m; E = _c(np.full(160, NOSE), np.linspace(0, 2 * SV, 160)); rim = Polygon(E[:, [0, 2]]).buffer(0).buffer(-.004); fr = lambda a, r: Polygon(a).buffer(-r).buffer(r); panel("nose", rim, face, pw, .004, .03, .045, **P, flip=True)
    ws = [(-1.06, 1.36), (1.06, 1.36), (1.02, 2.62), (.55, 2.70), (-.55, 2.70), (-1.02, 2.62)]; panel("frit", fr(ws, .10), fs(.006), M["gloss"], .003, .005, .04, **P, flip=True)
    for a, b in ((-1.0, -.012), (.012, 1.0)): panel("wind", fr([(a, 1.43), (b, 1.43), (b, 2.63), (a * .98, 2.58 if a < -.5 else 2.63), ], .05) if a < 0 else fr([(a, 1.43), (b, 1.43), (b * .98, 2.58), (a, 2.63)], .05), fs(.011), M["tint"], .003, .005, .04, **P, flip=True)
    panel("grille", fr([(-.60, .66), (.60, .66), (.54, .96), (-.54, .96)], .04), fs(.008), M["black"], .006, .01, .04, **P, flip=True)
    for z in np.arange(.70, .95, .05): tube("slat", fs(.022)(np.linspace(-.52, .52, 20), np.full(20, z)), .008, M["steel"], 6, B)
    tube("fbump", fs(.03)(np.linspace(-1.02, 1.02, 40), np.full(40, .54)), .065, M["black"], 12, B)
    for s in (-1, 1):
        q = lambda *a: fr([(s * x, z) for x, z in a], .025); panel("lampb", q((.64, .70), (1.06, .74), (1.07, 1.06), (.66, .98)), fs(.007), M["gloss"], .004, .006, .03, **P, flip=True); panel("rvlamp", q((.70, .84), (1.02, .88), (1.02, 1.00), (.70, .94)), fs(.014), hl, .003, .006, .03, **P, flip=True); panel("rvdrl", Polygon([(s * x, z) for x, z in ((.70, .755), (1.02, .795), (1.02, .84), (.70, .80))]), fs(.014), hl, .002, .004, .03, **P, flip=True)
        tube("marm", [(s * 1.10, 6.95, 2.62), (s * 1.32, 7.30, 2.58), (s * 1.36, 7.34, 2.35)], .022, M["black"], 8, B); rbox("rvmir", (.20, .10, .46), (s * 1.36, 7.34, 2.10), M["black"], .04, 4, **P); rbox("rvbar", (.13, .02, .46), (s * 1.0, .0, 1.25), M["bar"], .01, **P); tube("wiper", fs(.03)(np.linspace(s * .10, s * .72, 16), np.linspace(1.42, 1.86, 16)), .010, M["black"], 6, B)
    U, V_ = np.meshgrid(np.linspace(0, 1, 50), np.linspace(0, 1, 6), indexing="ij"); mesh("sidelogo", fs(.008)((.50 - 1.0 * U).ravel(), (1.110 + .13 * V_).ravel()), grid(50, 6), decal(), parent=B, uv=np.column_stack([U.ravel(), V_.ravel()]))
    E = coach(np.full(120, .03), np.linspace(0, 2 * SV, 120)); panel("back", Polygon(E[:, [0, 2]]).buffer(0), lambda x, z: np.column_stack([x, 0 * x + .025, z]), white, .02, .03, .09, **P); panel("backlow", box(-1.10, .60, 1.10, 1.60), lambda x, z: np.column_stack([x, 0 * x + .015, z]), M["paint"], .01, .02, .09, **P); panel("backw", box(-.62, 1.95, .62, 2.50).buffer(-.05).buffer(.05), lambda x, z: np.column_stack([x, 0 * x + .010, z]), M["tint"], .006, .02, .09, **P); l = plane_logo(1.45, (0, .004, 1.20)); l.parent = B
    for s in (-1, 1): y = (4.95 - 2.1 * U if s < 0 else 2.55 + 2.1 * U).ravel() if s > 0 else (3.85 - 1.45 * U).ravel(); w_ = 2.1 if s > 0 else 1.45; z = .66 + (.273 if s > 0 else .188) * V_.ravel(); t = np.interp(z, np.linspace(.5, 1.2, 40), [sat(3.5, k) for k in np.linspace(.5, 1.2, 40)]); mesh("sidelogo", up(.012)(y, t if s < 0 else 2 * SV - t), grid(50, 6), decal(), parent=B, uv=np.column_stack([U.ravel(), V_.ravel()]))
    for z in np.arange(.75, 2.9, .28): tube("rung", [(.72, -.07, z), (1.0, -.07, z)], .014, M["steel"], 6, B)
    for x in (.72, 1.0): tube("ladder", [(x, -.07, .65), (x, -.07, 2.95), (x, .25, 3.06)], .016, M["steel"], 8, B)
    rbox("ac", (.75, 1.0, .24), (0, 4.6, 3.10), white, .08, 4, **P); rbox("ac2", (.65, .8, .20), (0, 1.5, 3.10), white, .07, 4, **P); tube("awning", [(1.20, 1.9, 2.72), (1.20, 5.4, 2.72)], .055, M["black"], 12, B); rbox("pan", (1.9, 6.9, .30), (0, 3.7, .55), M["under"], .02, **P); wheels = []; [(rbox('well', (1.50, 1.30, .72), (0, y, .76), M['under'], .01, parent=B), rbox('welltop', (2.28, 1.30, .03), (0, y, 1.06), M['under'], .0, parent=B), rbox('wellend', (2.28, .03, .62), (0, y - .62, .75), M['under'], .0, parent=B), rbox('wellend', (2.28, .03, .62), (0, y + .62, .75), M['under'], .0, parent=B)) for y in (RR, FR)]
    for x, y in ((-1.0, RR), (1.0, RR), (-1.0, FR), (1.0, FR)):
        w = empty("rvwheel", root, (x, y, RWH)); wheels.append(w); s = np.sign(x); wd = .28; e = wd * .47 * s; lathe("tyre", [(.26, -wd * .46), (.34, -wd * .5), (.41, -wd * .46), (.43, -wd * .3), (.43, wd * .3), (.41, wd * .46), (.34, wd * .5), (.26, wd * .46)], M["rub"], 60, w); lathe("rim", [(.265, e), (.25, e * .9), (.20, e * .5), (.10, e * .45), (.08, e * .9), (0, e * .95)], M["steel"], 48, w)
        for k in range(8): a = k * np.pi / 4; lathe("nut", [(.0, e * .62), (.022, e * .60), (.022, e * .40)], M["rimm"], 8, w).matrix_world = __import__("mathutils").Matrix.Translation((0, .155 * math.cos(a), .155 * math.sin(a)))
    return root, B, wheels, M


if __name__ == "__main__": bpy.ops.wm.read_factory_settings(use_empty=True); build(); studio(build, [((-7.2, -5.2, 2.6), (0, 3.2, 1.5)), ((-6.8, 12.6, 1.5), (0, 4.0, 1.5))], sys.argv[1], "rv", spp=16)
