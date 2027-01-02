"""A generic motorhome. x right, y forward, z up, metres; tail at y=0, origin on the ground."""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from bike import *
LR, RR, FR, RWH = 7.5, 1.75, 5.85, .43


def rvnet(y):
    """rounded coach section: flat sides, soft roof, raked nose"""
    w = 1.17 - .10 * ss(6.7, 7.5, y) - .02 * ss(.25, 0, y); zt = 3.02 - .10 * ss(.35, 0, y) - .16 * ss(6.2, 7.0, y) - 1.55 * ss(6.72, 7.5, y) ** 1.15; zb = .46 + .10 * ss(.9, 0, y) + .03 * ss(6.8, 7.5, y); h = zt - zb
    return np.stack([pt(w - .05, zb), pt(w, zb + .06), pt(w + .012, zb + .30 * h), pt(w + .012, zb + .55 * h), pt(w, zb + .80 * h), pt(w - .035, zt - .17), pt(w - .22, zt - .015), pt(w * .4, zt + .02), pt(0 * y, zt + .025)])
SV = 3.2
coach = loft(smoothed(rvnet, -.4, 7.9, 7), SV)
def sat(y, z): t = np.linspace(0, .74 * SV, 300); P = coach(np.full(300, float(y)), t); k = np.argmax(P[:, 2]) + 1; return float(np.interp(z, P[:k, 2], t[:k]))
yz = lambda pts: [(y, sat(y, z)) for y, z in pts]


def build():
    M = materials(); M["orim"] = Mat("orim", color=(.90, .21, .002), rough=.3, metal=.3, coat=.6).m; white = Mat("rvwhite", color=(.78, .77, .74), rough=.28, coat=.8, coatr=.05).m; root = empty("rv"); B = empty("rvbody", root); P = dict(parent=B); mir = lambda q: shapely.affinity.scale(q, 1, -1, origin=(0, SV)); up = lambda d: lift(coach, d, True)
    arch = lambda ya: Polygon(yz([(ya + .55 * math.cos(t), max(.47, .45 + .55 * math.sin(t))) for t in np.linspace(0, np.pi, 50)])).buffer(.002); full = box(.03, .0, 7.47, 2 * SV)
    for a in (arch(RR), arch(FR)): full = full.difference(a).difference(mir(a))
    for q in getattr(full, "geoms", [full]):
        if q.area > .01: panel("coach", q, coach, white, .006, .03, .07, flip=True, **P)
    low = [(.06, .50), (1.1, .50), (1.1, 1.0), (2.4, 1.0), (2.4, .50), (5.2, .50), (5.2, 1.0), (6.5, 1.0), (6.5, .50), (7.1, .50)]
    def both(name, pts, m, d, g=.06, r=.02):
        q = Polygon(yz(pts)).buffer(r).difference(arch(RR).buffer(.03)).difference(arch(FR).buffer(.03))
        for k in getattr(q, "geoms", [q]):
            if k.area > .004: panel(name, k, up(d), m, .002, .005, g, flip=True, **P); panel(name, mir(k), up(d), m, .002, .005, g, flip=True, **P)
    both("lower", [(.05, .50), (7.05, .50), (7.05, 1.04), (4.6, 1.10), (2.2, 1.34), (.05, 1.62)], M["paint"], .004); both("swoosh", [(.05, 1.68), (2.2, 1.40), (4.6, 1.15), (7.05, 1.09), (7.05, 1.15), (4.6, 1.24), (2.3, 1.58), (.05, 1.98)], M["gloss"], .005)
    for a, b, z0, z1 in ((.65, 1.55, 1.98, 2.48), (2.05, 3.55, 1.86, 2.48), (4.75, 5.55, 1.72, 2.48), (5.75, 6.55, 1.55, 2.42)): both("window", [(a, z0), (b, z0), (b - .03, z1), (a + .03, z1)], M["tint"] if a < 5.7 else M["tint"], .008, .08, .04)
    for s in (-1,): both("door", [(3.95, .62), (4.55, .62), (4.55, 2.50), (3.95, 2.50)], M["black"], .002, .08, .03); both("door2", [(3.965, .63), (4.535, .63), (4.535, 2.485), (3.965, 2.485)], white, .006, .08, .03)
    # nose: big raked windscreen wrapped across the front, grille, lamps
    ws = Polygon([(6.80, .62 * SV), (7.16, .52 * SV), (7.16, 1.48 * SV), (6.80, 1.38 * SV)]); fs = lambda x, z: np.column_stack([x, np.interp(z, [.45, .9, 1.40, 1.9, 2.45, 2.85], [7.50, 7.53, 7.47, 7.28, 7.00, 6.78]) - .20 * (np.abs(x) / 1.05) ** 3, z]); panel("nose", box(-1.04, .50, 1.04, 1.36).buffer(-.08).buffer(.08), fs, M["paint"], .02, .25, .06, **P, flip=True); panel("wind", box(-1.0, 1.40, 1.0, 2.55).buffer(-.10).buffer(.10), fs, M["tint"], .01, .25, .06, **P, flip=True); panel("cap", box(-1.0, 2.58, 1.0, 2.82).buffer(-.05).buffer(.05), fs, M["gloss"], .01, .25, .06, **P, flip=True); panel("grille", box(-.46, .58, .46, .86).buffer(-.03).buffer(.03), lambda x, z: fs(x, z) + [0, .012, 0], M["black"], .006, .03, .05, **P, flip=True); hl = Mat("hl4", color=(1, 1, 1), emit=(1, .95, .86), power=20).m
    for s in (-1, 1): panel("rvlamp", box(s * .78 - .20, .78, s * .78 + .20, .92).buffer(-.03).buffer(.03), lambda x, z: fs(x, z) + [0, .014, 0], hl, .004, .02, .04, **P, flip=True); tube("marm", [(s * .98, 7.05, 2.35), (s * 1.30, 7.35, 2.30)], .022, M["black"], 8, B); rbox("rvmir", (.20, .10, .42), (s * 1.36, 7.36, 2.05), M["black"], .04, 4, **P); rbox("rvbar", (.13, .02, .46), (s * 1.0, .0, 1.25), M["bar"], .01, **P); rbox("wiper", (.02, .02, .7), (s * .35, 7.40, 1.70), M["black"], .004, rot=(math.radians(22), math.radians(s * 50), 0), **P)
    l = plane_logo(1.0, (0, 0, 0)); l.parent = B; l.matrix_world = __import__("mathutils").Matrix.Translation((0, 7.565, 1.10)) @ __import__("mathutils").Matrix.Rotation(math.pi, 4, "Z") @ __import__("mathutils").Matrix.Rotation(math.pi / 2, 4, "X")
    E = coach(np.full(120, .03), np.linspace(0, 2 * SV, 120)); panel("back", Polygon(E[:, [0, 2]]).buffer(0), lambda x, z: np.column_stack([x, 0 * x + .025, z]), white, .02, .03, .09, **P); panel("backlow", box(-1.10, .60, 1.10, 1.60), lambda x, z: np.column_stack([x, 0 * x + .015, z]), M["paint"], .01, .02, .09, **P); panel("backw", box(-.62, 1.95, .62, 2.50).buffer(-.05).buffer(.05), lambda x, z: np.column_stack([x, 0 * x + .010, z]), M["tint"], .006, .02, .09, **P); l = plane_logo(1.45, (0, .004, 1.20)); l.parent = B
    for s in (-1, 1): l = plane_logo(2.5, (s * 1.205, 2.55 if s < 0 else 2.55, .80), (math.pi / 2, 0, s * math.pi / 2)); l.parent = B
    for z in np.arange(.75, 2.9, .28): tube("rung", [(.72, -.07, z), (1.0, -.07, z)], .014, M["steel"], 6, B)
    for x in (.72, 1.0): tube("ladder", [(x, -.07, .65), (x, -.07, 2.95), (x, .25, 3.06)], .016, M["steel"], 8, B)
    rbox("ac", (.75, 1.0, .24), (0, 4.6, 3.10), white, .08, 4, **P); rbox("ac2", (.65, .8, .20), (0, 1.5, 3.10), white, .07, 4, **P); tube("awning", [(1.20, 1.9, 2.72), (1.20, 5.4, 2.72)], .055, M["black"], 12, B); rbox("pan", (1.9, 6.9, .30), (0, 3.7, .55), M["under"], .02, **P); wheels = []
    for x, y in ((-1.0, RR), (1.0, RR), (-1.0, FR), (1.0, FR)):
        w = empty("rvwheel", root, (x, y, RWH)); wheels.append(w); s = np.sign(x); wd = .28; e = wd * .47 * s; lathe("tyre", [(.26, -wd * .46), (.34, -wd * .5), (.41, -wd * .46), (.43, -wd * .3), (.43, wd * .3), (.41, wd * .46), (.34, wd * .5), (.26, wd * .46)], M["rub"], 60, w); lathe("rim", [(.265, e), (.25, e * .9), (.20, e * .5), (.10, e * .45), (.08, e * .9), (0, e * .95)], M["steel"], 48, w)
        for k in range(8): a = k * np.pi / 4; lathe("nut", [(.0, e * .62), (.022, e * .60), (.022, e * .40)], M["rimm"], 8, w).matrix_world = __import__("mathutils").Matrix.Translation((0, .155 * math.cos(a), .155 * math.sin(a)))
    return root, B, wheels, M


if __name__ == "__main__": bpy.ops.wm.read_factory_settings(use_empty=True); build(); studio(build, [((-7.2, -5.2, 2.6), (0, 3.2, 1.5)), ((-6.8, 12.6, 1.5), (0, 4.0, 1.5))], sys.argv[1], "rv", spp=16)
