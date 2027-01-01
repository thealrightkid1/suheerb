"""A generic personal watercraft and rider. x right, y forward, z up, metres; stern at y=0, resting waterline at z=0."""
import sys, math
from car import *
from skimage.measure import marching_cubes

I = lambda y, a, b: np.interp(y, a, b)
def smoothed(f, lo=-.3, hi=3.6, k=9):
    """control points eased along the length so the loft has no kinks"""
    ys = np.linspace(lo, hi, 391); N = f(ys); g = np.exp(-.5 * (np.arange(-24, 25) / k) ** 2); g /= g.sum(); N = np.stack([np.stack([np.convolve(np.pad(n[:, j], 24, "reflect", reflect_type="odd"), g, "valid") for j in (0, 1)], -1) for n in N])
    return lambda y: np.stack([np.stack([np.interp(y, ys, n[:, j]) for j in (0, 1)], -1) for n in N])
wid = lambda y: I(y, [0, 1, 1.9, 2.5, 2.95, 3.2, 3.32], [.50, .59, .575, .48, .30, .13, .03]); gun = lambda y: I(y, [0, 1.2, 2.4, 3.3], [.17, .21, .30, .43]); keel = lambda y: I(y, [0, 1.6, 2.5, 3.0, 3.3], [-.20, -.22, -.13, .08, .38])
pt = lambda a, b: np.stack([a + 0 * b, b + 0 * a], -1)
def deck_pts(y):
    w, g = wid(y), gun(y); zt = I(y, [0, .30, .46, .60, 1.05, 1.55, 1.80, 1.98, 2.15, 2.6, 3.0, 3.3], [.23, .24, .50, .62, .585, .66, .78, .87, .82, .66, .53, .45]); h = ss(1.70, 2.20, y); r = ss(.55, .30, y); zf = g - .005; m = lambda a, b: a * (1 - h) + b * h; n = lambda a, b: a * (1 - r) + b * r
    return np.stack([pt(w, g), pt(w - .012, g + .055), pt(m(w - .10, w * .90), m(g + .050, g + .11)), pt(m(w - .15, w * .80), m(zf, g + (zt - g) * .48)), pt(n(m(.27, w * .66), w * .55), n(m(zf + .005, g + (zt - g) * .74), zf + .03)), pt(n(m(.205, w * .50), w * .42), n(m(g + (zt - g) * .55, g + (zt - g) * .92), zt - .01)), pt(n(m(.175, w * .34), w * .30), n(zt - .03 * (1 - h), zt)), pt(m(.10, w * .17), zt + .004), pt(0 * y, zt + .006)])
def hull_pts(y):
    w, g, k = wid(y), gun(y), keel(y); c = k + (g - k) * .42; return np.stack([pt(0 * y, k), pt(w * .30, k + (c - k) * .35), pt(w * .70, c - .02), pt(w * .90, c + .015), pt(w * .955, c + (g - c) * .5), pt(w, g)])[::-1]
def loft(net, half, flip=False):
    def S(y, s): y = np.asarray(y, float); s = np.asarray(s, float); q = bspline(net(y), np.where(s > half, 2 * half - s, s) / half); return np.column_stack([np.where(s > half, q[:, 0], -q[:, 0]), y, q[:, 1]])
    return S
DS, HS = 1.0, .62
deck, hull = loft(smoothed(deck_pts), DS), loft(smoothed(hull_pts), HS)


def cap(P, a, b, r0, r1=None):
    a, b = np.asarray(a, float), np.asarray(b, float); d = b - a; t = np.clip(((P - a) @ d) / (d @ d), 0, 1); return np.linalg.norm(P - a - t[..., None] * d, axis=-1) - (r0 + ((r1 if r1 is not None else r0) - r0) * t)
def su(ds, k=.05):
    o = ds[0]
    for d in ds[1:]: h = np.clip(.5 + .5 * (d - o) / k, 0, 1); o = d * (1 - h) + o * h - k * h * (1 - h)
    return o
def blob(name, f, lo, hi, mat, h=.011, parent=None):
    ax = [np.arange(a, b, h) for a, b in zip(lo, hi)]; P = np.stack(np.meshgrid(*ax, indexing="ij"), -1); v, fc, *_ = marching_cubes(f(P), 0, spacing=(h,) * 3); return mesh(name, v + np.array(lo), fc[:, ::-1].astype(np.int64), mat, parent=parent)


def build():
    M = materials(); root = empty("ski"); B = empty("skibody", root); P = dict(parent=B); R = empty("rider", B); white = Mat("gel", color=(.78, .79, .80), rough=.22, coat=1, coatr=.03).m; suit = Mat("suit", color=(.016, .017, .020), rough=.62).m; vest = Mat("vest", color=(.90, .21, .002), rough=.55).m; pad = Mat("pad", color=(.020, .020, .022), rough=.6).m
    mir2 = lambda p, c: shapely.affinity.scale(p, 1, -1, origin=(0, c)); allp = box(.02, .0, 3.30, 2 * DS); seat = Polygon([(.47, .67), (1.72, .665), (1.84, .74), (1.84, 2 * DS - .74), (1.72, 2 * DS - .665), (.47, 2 * DS - .67)]).buffer(-.04).buffer(.04)
    well = Polygon([(.10, .22), (1.75, .24), (1.95, .30), (1.75, .50), (.52, .505), (.10, .46)]).buffer(-.04).buffer(.04); hoodp = Polygon([(2.12, .66), (2.95, .62), (3.1, 1.0), (2.95, 2 * DS - .62), (2.12, 2 * DS - .66)]).buffer(-.06).buffer(.06); stern = box(.02, .50, .40, 2 * DS - .50)
    rest = allp
    for q, m in ((seat, pad), (well, M["black"]), (mir2(well, DS), M["black"]), (hoodp, M["gloss"]), (stern, M["black"])):
        rest = rest.difference(q.buffer(.003))
        for g in getattr(q, "geoms", [q]):
            if g.area > .002: panel("part", g, deck, m, .005, .02, .026, flip=True, **P)
    for q in (list(rest.geoms) if rest.geom_type == "MultiPolygon" else [rest]):
        if q.area > .002: panel("deck", q, deck, M["paint"], .005, .02, .022, flip=True, **P)
    Y, Sg = np.meshgrid(np.linspace(.0, 3.33, 150), np.linspace(0, 2 * HS, 61), indexing="ij"); mesh("hull", np.column_stack([hull(Y.ravel(), Sg.ravel())]), grid(150, 61), white, parent=B)
    yy = np.linspace(.0, 3.33, 120)
    for s in (0, 2 * DS): tube("bumper", deck(yy, 0 * yy + s) + [0, 0, .005], .019, M["black"], 10, B)
    a, b = deck(np.full(60, .02), np.linspace(0, 2 * DS, 60)), hull(np.full(60, .02), np.linspace(0, 2 * HS, 60)); tr = Polygon(np.r_[a, b[::-1]][:, [0, 2]]).buffer(0); tr = max(getattr(tr, "geoms", [tr]), key=lambda g: g.area)
    panel("transom", tr, lambda x, z: np.column_stack([x, 0 * x + .02, z]), M["black"], .01, .02, .04, **P)
    lathe("jet", [(.075, -.10), (.085, -.10), (.10, .05), (.07, .05), (.065, -.08), (0, -.08)], M["steel"], 28, B).matrix_world = __import__("mathutils").Matrix.Translation((0, -.05, -.07)) @ __import__("mathutils").Matrix.Rotation(math.pi / 2, 4, "Z")
    # logo along both flanks, lying on the curved skin
    im = os.path.join(HERE, "..", "motokloz-road", "logo_big.png"); m = Mat("decal2", rough=.3, coat=.5); t = m.t.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(im, check_existing=True); t.extension = "CLIP"; m.t.links.new(m.uv(), t.inputs[0]); m.set(color=t.outputs[0], emit=t.outputs[0], power=.1); m.t.links.new(m.node("ShaderNodeMixShader", i0=t.outputs[1], i1=m.node("ShaderNodeBsdfTransparent"), i2=m.b.outputs[0]), m.out.inputs[0])
    for sd in (-1, 1):      # a black flash on the white hull carries the logo
        q = Polygon([(.25, .045), (2.15, .045), (2.35, .18), (.35, .18)]).buffer(.01); q = mir2(q, HS) if sd > 0 else q; panel("flash", q, lambda y, s: lift(hull, .004)(y, s), M["gloss"], .002, .004, .03, **P)
        U, V_ = np.meshgrid(np.linspace(0, 1, 50), np.linspace(0, 1, 9), indexing="ij"); y = (1.98 - 1.50 * U if sd < 0 else .48 + 1.50 * U).ravel(); z = (.173 - .125 * V_).ravel(); mesh("sidelogo", lift(hull, .008)(y, z if sd < 0 else 2 * HS - z), grid(50, 9), m.m, parent=B, uv=np.column_stack([U.ravel(), V_.ravel()]))
    # controls
    tube("stem", [(0, 2.06, .80), (0, 1.97, .99)], .05, M["black"], 14, B); tube("bar_", [(-.37, 1.86, 1.01), (-.14, 1.95, .995), (.14, 1.95, .995), (.37, 1.86, 1.01)], .014, M["steel"], 10, B); rbox("barpad", (.26, .07, .07), (0, 1.95, 1.0), M["black"], .025, **P); rbox("gauge", (.22, .03, .12), (0, 2.06, .93), M["gloss"], .015, rot=(math.radians(-40), 0, 0), **P)
    for s in (-1, 1): tube("grip", [(s * .25, 1.905, 1.004), (s * .38, 1.855, 1.012)], .019, M["black"], 10, B); rbox("smir", (.13, .07, .08), (s * .40, 2.22, .86), M["paint"], .025, 4, **P); rbox("smirg", (.10, .003, .055), (s * .40, 2.182, .862), M["mirror"], 0, **P)
    # ---- rider, up off the seat and braced for the landing
    sh = lambda s: (s * .185, 1.47, 1.36); hp = lambda s: (s * .10, .98, .93); kn = lambda s: (s * .255, 1.38, .76); ft = lambda s: (s * .36, 1.10, .295); el = lambda s: (s * .385, 1.55, 1.12); ha = lambda s: (s * .315, 1.875, 1.03)
    def body_(Q): return su([cap(Q, (0, .97, .95), (0, 1.40, 1.30), .125, .135)] + [f for s in (-1, 1) for f in (cap(Q, hp(s), kn(s), .092, .068), cap(Q, kn(s), ft(s), .062, .043), cap(Q, sh(s), el(s), .060, .046), cap(Q, el(s), ha(s), .045, .031))] + [cap(Q, (0, 1.42, 1.34), (0, 1.53, 1.50), .058, .055)], .045)
    blob("suit", body_, (-.55, .70, .18), (.55, 2.05, 1.62), suit, .012, R)
    blob("vest", lambda Q: np.maximum(su([cap(Q, (0, 1.07, 1.03), (0, 1.38, 1.285), .165, .172), cap(Q, (-.10, 1.40, 1.33), (.10, 1.40, 1.33), .135)], .06), -(Q[..., 1] * .64 + Q[..., 2] * .77 - 1.415)), (-.40, .8, .8), (.40, 1.75, 1.62), vest, .012, R); tube("strap", [(math.cos(a) * .172, 1.19 + math.sin(a) * .135, 1.155 - math.sin(a) * .115) for a in np.linspace(0, 2 * np.pi, 48)], .012, M["black"], 6, R)
    hc = np.array([0, 1.60, 1.625]); head = lambda Q: np.linalg.norm((Q - hc) / np.array([.128, .158, .138]), axis=-1) - 1
    blob("helmet", lambda Q: su([head(Q) * .13, cap(Q, hc + [-.03, .09, -.075], hc + [.03, .09, -.075], .062)], .05), (-.2, 1.38, 1.42), (.2, 1.86, 1.82), white, .010, R); blob("visor", lambda Q: np.maximum(np.linalg.norm((Q - hc) / np.array([.133, .165, .141]), axis=-1) * .13 - .13, np.maximum(np.abs(Q[..., 2] - hc[2] - .005) - .045, -(Q[..., 1] - hc[1] - .03))), (-.2, 1.55, 1.50), (.2, 1.80, 1.75), M["gloss"], .008, R)
    blob("stripe", lambda Q: np.maximum(np.linalg.norm((Q - hc) / np.array([.131, .161, .141]), axis=-1) * .13 - .13, np.maximum(np.abs(Q[..., 0]) - .022, -(Q[..., 2] - hc[2] - .05))), (-.06, 1.40, 1.64), (.06, 1.80, 1.80), vest, .007, R)
    for s in (-1, 1): blob("boot", lambda Q, s=s: cap(Q, (s * .36, 1.04, .27), (s * .36, 1.24, .262), .048, .040), (s * .36 - .09, .94, .19), (s * .36 + .09, 1.33, .36), M["black"], .010, R); blob("glove", lambda Q, s=s: cap(Q, np.array(ha(s)) + [-s * .03, .0, -.02], np.array(ha(s)) + [s * .05, -.02, -.015], .038), (s * .32 - .12, 1.76, .92), (s * .32 + .12, 1.98, 1.12), M["black"], .010, R)
    return root, B, R, M


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if sys.argv[2] == "ski": r, *_ = build(); r.location = (0, 0, .25); studio(build, [((-3.4, -2.6, 1.5), (0, 1.5, .85)), ((-5.0, 1.5, 1.0), (0, 1.6, .85)), ((-2.9, 5.6, 1.5), (0, 1.5, .8))], sys.argv[1], "ski", spp=24)
    else: import car; car.build(); studio(build, [((-4.6, -2.9, 1.25), (0, 1.9, .55))], sys.argv[1], "car", spp=24)
