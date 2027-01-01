"""A generic sports coupe built from smooth lofted surfaces. x right, y forward, z up, metres; origin on the ground under the tail."""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "motokloz-road"))
import bpy, numpy as np, shapely, shapely.affinity
from shapely.geometry import box, Polygon
from kit import *
import truck as TK
empty = TK.empty
AR, AF, RT, TX = .98, 3.62, .345, .80
G = lambda x, s: np.exp(-(x / s) ** 2)


def bspline(P, s):
    """P (k, n, 2) control points for n stations, s (n,) in 0..1 -> clamped uniform cubic"""
    k = len(P); P = np.concatenate([P[:1] * 2 - P[1:2], P, P[-1:] * 2 - P[-2:-1]]); u = np.clip(s, 0, 1) * (k - 1); i = np.minimum(u.astype(int), k - 2); f = (u - i)[:, None]; n = np.arange(len(s))
    a, b, c, d = P[i, n], P[i + 1, n], P[i + 2, n], P[i + 3, n]
    return ((1 - f) ** 3 * a + (3 * f ** 3 - 6 * f ** 2 + 4) * b + (-3 * f ** 3 + 3 * f ** 2 + 3 * f + 1) * c + f ** 3 * d) / 6


def body_net(y):
    w = .895 + .085 * G(y - AR, .62) + .060 * G(y - AF, .52) - .020 * G(y - 2.3, .5) - .10 * ss(.55, -.05, y) ** 1.5 - .30 * ss(3.75, 4.62, y) ** 1.7
    zf = .715 + .135 * G(y - AR - .05, .72) + .075 * G(y - AF + .08, .55) - .22 * ss(3.72, 4.6, y) ** 1.3
    zc = np.interp(y, [-.1, 0, .12, .30, .8, 1.6, 2.6, 3.2, 3.7, 4.1, 4.5, 4.6], [.865, .865, .850, .835, .845, .86, .86, .800, .720, .610, .455, .43]); wb = w - .055 - .03 * G(y - 2.3, .6)
    o = np.ones_like(y); S = lambda a, b: np.stack([a * o, b * o], -1); zb = .150 + .05 * ss(.7, 0, y) + .03 * ss(3.9, 4.5, y)
    return np.stack([S(wb - .02, zb), S(wb + .015, .27), S(w - .012 - .03 * G(y - 2.3, .75), .42), S(w + .018, .56 - .06 * ss(3.8, 4.5, y)), S(w + .006, zf - .035), S(w - .125, zf + .022), S(w * .62, zc + (zf - zc) * .35), S(w * .30, zc), S(0 * y, zc)])
SB = 1.55
def body(off=0.0):
    def S(y, s):
        y = np.asarray(y, float); s = np.asarray(s, float); q = bspline(body_net(y), np.where(s > SB, 2 * SB - s, s) / SB); x = np.where(s > SB, q[:, 0], -q[:, 0]); return np.column_stack([x, y, q[:, 1] + off])
    return S
def lift(S, d, flip=False, e=1e-3):
    """the same surface, moved outward by d"""
    def F(u, v): n = np.cross(S(u + e, v) - S(u - e, v), S(u, v + e) - S(u, v - e)); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12; return S(u, v) + n * (-d if flip else d)
    return F
def s_at(y, z):
    """position along the left flank where the body reaches height z"""
    t = np.linspace(0, .60, 240) * SB; P = body()(np.full(240, float(y)), t); k = np.argmax(P[:, 2]) + 1; return float(np.interp(z, P[:k, 2], t[:k]))
def flank(pts): return [(y, s_at(y, z)) for y, z in pts]


def roof_net(y):
    zr = np.interp(y, [.42, .7, 1.0, 1.4, 1.8, 2.15, 2.5, 2.85, 3.2, 3.42], [.865, .955, 1.045, 1.140, 1.198, 1.215, 1.185, 1.085, .925, .810])
    for _ in range(0): pass
    w = np.interp(y, [.42, .9, 1.5, 2.2, 2.9, 3.42], [.56, .665, .735, .760, .745, .70]); zb = np.interp(y, [.42, 1.2, 2.2, 3.42], [.845, .855, .850, .795]); o = 0 * y; S = lambda a, b: np.stack([a + o, b + o], -1); h = zr - zb
    return np.stack([S(w + .010, zb - .02), S(w, zb + .12 * h), S(w - .045 - .06 * h, zb + .45 * h), S(w - .10 - .18 * h, zb + .80 * h), S((w - .20 * h) * .72, zb + 1.005 * h), S((w - .2 * h) * .34, zr + .004), S(0 * y, zr + .004)])
_ys = np.linspace(.3, 3.5, 321); _net = roof_net(_ys); _k = np.exp(-.5 * (np.arange(-24, 25) / 9) ** 2); _k /= _k.sum()
_net = np.stack([np.stack([np.convolve(np.pad(_net[i, :, j], 24, "reflect", reflect_type="odd"), _k, "valid") for j in (0, 1)], -1) for i in range(len(_net))])
SR = .95
def roof(off=0.0):
    def S(y, s):
        y = np.asarray(y, float); s = np.asarray(s, float); N = np.stack([np.stack([np.interp(y, _ys, _net[i, :, j]) for j in (0, 1)], -1) for i in range(len(_net))]); N[:, :, 0] += off * (N[:, :, 0] > 0.01); N[2:, :, 1] += off
        q = bspline(N, np.where(s > SR, 2 * SR - s, s) / SR); return np.column_stack([np.where(s > SR, q[:, 0], -q[:, 0]), y, q[:, 1]])
    return S


def materials():
    M = TK.materials(); M["paint"] = Mat("carpaint", color=(.93, .215, .002), rough=.26, metal=.25, coat=1.0, coatr=.015, spec=.5).m
    M["rub"] = Mat("rub", color=(.020, .019, .019), rough=.72).m; M["rimm"] = Mat("rimm", color=(.055, .055, .06), rough=.25, metal=1, coat=.5).m; M["bar"] = Mat("bar", color=(.8, .01, .01), emit=(1, .03, .015), power=14).m
    M["carbon"] = Mat("carbon", color=(.014, .014, .015), rough=.28, coat=.8, coatr=.05).m; M["brake"] = Mat("brake", color=(.90, .20, .0), rough=.4).m; return M


def build():
    M = materials(); root = empty("car"); B = empty("carbody", root); P = dict(parent=B); SY = body(); rho = .385
    def arch(ya): a = np.linspace(-.35, np.pi + .35, 70); return Polygon(flank([(ya + rho * math.cos(t), .345 + rho * math.sin(t)) for t in a]))
    A = [arch(AR), arch(AF)]; mirS = lambda p: shapely.affinity.scale(p, 1, -1, origin=(0, SB))
    full = box(.03, .0, 4.50, 2 * SB)
    for a in A: full = full.difference(a).difference(mirS(a))
    lines = [flank([(1.52, .19), (1.46, .50), (1.60, .845)]), flank([(2.98, .19), (3.02, .55), (2.98, .80)])]; gaps = []
    door = [(1.50, s_at(1.50, .20)), (1.44, s_at(1.44, .52)), (1.58, s_at(1.58, .84)), (2.96, s_at(2.96, .80)), (3.0, s_at(3.0, .5)), (2.96, s_at(2.96, .20))]
    dp = Polygon(door).buffer(.03, quad_segs=8).buffer(-.0); ring = dp.exterior.buffer(.0035); hood = Polygon([(3.25, .88), (4.28, .80), (4.28, 2 * SB - .80), (3.25, 2 * SB - .88)]).buffer(-.06).buffer(.06); hr = hood.exterior.buffer(.0035); deck = Polygon([(.28, .92), (.60, .92), (.60, 2 * SB - .92), (.28, 2 * SB - .92)]).exterior.buffer(.0035)
    parts = list(full.geoms) if full.geom_type == "MultiPolygon" else [full]
    for q in parts:
        if q.area > .002: panel("shell", q, SY, M["paint"], .004, .030, .026, flip=True, **P)
    for q in (dp, mirS(dp), hood):          # shut lines: fine dark seams laid into the skin
        c = np.array([q.exterior.interpolate(t, True).coords[0] for t in np.linspace(0, 1, 161)]); tube("seam", SY(c[:, 0], c[:, 1]), .0032, M["black"], 6, B)
    vent = Polygon(flank([(1.30, .50), (1.45, .44), (1.49, .60), (1.40, .70)])).buffer(.02)
    for v in (vent, mirS(vent)): panel("vent", v, lift(SY, .005, True), M["carbon"], .003, .006, .03, flip=True, **P)
    # ---- greenhouse: one dark glass canopy with painted roof rails
    SG = roof(); can = box(.46, .02, 3.36, 2 * SR - .02); rear = Polygon([(.60, .46), (1.42, .60), (1.42, 2 * SR - .60), (.60, 2 * SR - .46)]).buffer(.03); front = Polygon([(2.42, .58), (3.30, .42), (3.30, 2 * SR - .42), (2.42, 2 * SR - .58)]).buffer(.03)
    sidew = Polygon([(1.22, .10), (1.55, .36), (1.95, .47), (2.38, .48), (2.72, .36), (3.08, .10)]).buffer(.02); mirG = lambda p: shapely.affinity.scale(p, 1, -1, origin=(0, SR)); shell = can
    for h in (rear, front, sidew, mirG(sidew)): shell = shell.difference(h)
    panel("canopy", shell, SG, M["paint"], .006, .02, .03, flip=True, **P)
    for h in (rear, front, sidew, mirG(sidew)): panel("glass", h.buffer(.01), roof(-.008), M["tint"], .002, .003, .05, flip=True, **P); panel("frit", h.difference(h.buffer(-.035)), roof(-.006), M["gloss"], .002, .003, .03, flip=True, **P)
    for k in range(4): y = .74 + .15 * k; panel("louvre", box(y, .62 + .012 * k, y + .035, 2 * SR - .62 - .012 * k), roof(.012), M["carbon"], .004, .010, .03, flip=True, **P)
    # ---- tail
    tz = np.linspace(0, 2 * SB, 160); E = SY(np.full(160, .03), tz); tail = Polygon([(x, z) for x, _, z in E]).buffer(0)
    def T(x, z): return np.column_stack([x, .035 - .050 * (1 - (x / .9) ** 2) - .030 * ss(.60, .30, z) + .040 * (ss(.615, .635, z) * (1 - ss(.745, .765, z))) * (1 - ss(.80, .86, np.abs(x))) - .035 * ss(.80, .86, z), z])
    low = box(-.66, .0, .66, .36).buffer(.03); panel("tail", tail.difference(low), T, M["paint"], .014, .04, .016, **P); panel("tailin", box(-.80, .625, .80, .755).buffer(.0), lambda x, z: T(x, z) - np.array([0, .002, 0]), M["gloss"], .004, .005, .03, **P)
    x = np.linspace(-.80, .80, 60); q = T(x, 0 * x + .718); tube("bar", q - [0, .010, 0], .0085, M["bar"], 8, B)
    for s in (-1, 1):
        x = np.linspace(.50, .80, 16) * s; q = T(x, 0 * x + .655); tube("bar", q - [0, .010, 0], .006, M["bar"], 6, B); rbox("refl", (.16, .01, .025), (s * .74, T(np.array([s * .74]), np.array([.47]))[0, 1] - .004, .47), M["lens"], .005, **P)
        lathe("tip", [(.046, -.07), (.052, -.07), (.052, .06), (.044, .06), (.044, -.05), (.0, -.045)], M["chrome"], 28, B).matrix_world = __import__("mathutils").Matrix.Translation((s * .17, -.02, .315)) @ __import__("mathutils").Matrix.Rotation(math.pi / 2, 4, "Z") @ __import__("mathutils").Matrix.Rotation(math.pi, 4, "Z")
    rbox("diff", (1.36, .30, .025), (0, .10, .19), M["carbon"], .006, rot=(math.radians(14), 0, 0), **P); rbox("diffb", (1.30, .04, .20), (0, .09, .28), M["carbon"], .01, **P)
    for x in np.linspace(-.52, .52, 6): rbox("fin", (.012, .30, .13), (x, .05, .20), M["carbon"], .004, **P)
    rbox("plate", (.34, .006, .10), (0, -.030, .545), Mat("cplate", color=(.012, .012, .013), rough=.3).m, .004, **P); lg = plane_logo(.30, (0, -.0345, .545)); lg.parent = B
    # ---- low wing
    a = np.linspace(0, 2 * np.pi, 40, endpoint=False); f = np.column_stack([.5 + .5 * np.cos(a), .10 * np.sin(a) * (1.15 + .6 * np.cos(a)) * .9 - .10 * (1 - np.cos(a)) * 0]); c = .26; xs = np.linspace(-.86, .86, 41); V = [np.column_stack([np.full(40, x), .00 + c * f[:, 0] * math.cos(.16) + .04 * (x / .86) ** 2, 1.055 - c * f[:, 0] * math.sin(.16) * 1.0 + c * f[:, 1] - .015 * (x / .86) ** 2]) for x in xs]
    o = mesh("wing", np.concatenate(V), grid(41, 40)[0:0] if False else np.array([[i * 40 + j, (i + 1) * 40 + j, (i + 1) * 40 + (j + 1) % 40, i * 40 + (j + 1) % 40] for i in range(40) for j in range(40)]), M["carbon"], parent=B)
    for s in (-1, 1): rbox("endp", (.012, .32, .13), (s * .865, .16, 1.03), M["carbon"], .004, **P); rbox("strut", (.014, .13, .22), (s * .46, .20, .94), M["carbon"], .005, rot=(math.radians(-12), 0, 0), **P)
    # ---- nose, skirts, mirrors, underside, cabin
    E = SY(np.full(160, 4.48), tz); panel("nose", Polygon([(x, z) for x, _, z in E]).buffer(0), lambda x, z: np.column_stack([x, 4.48 + .09 * (1 - (x / .7) ** 2) - .10 * ss(.32, .5, z), z]), M["paint"], .03, .05, .03, flip=True, **P); rbox("intake", (.95, .05, .12), (0, 4.53, .25), M["carbon"], .02, **P)
    for s in (-1, 1):
        rbox("skirt", (.05, 1.95, .035), (s * .90, 2.28, .135), M["carbon"], .01, **P); rbox("mir", (.19, .10, .10), (s * .99, 2.86, .955), M["paint"], .035, 4, **P); rbox("mirg", (.15, .004, .07), (s * .99, 2.806, .955), M["mirror"], 0, **P); rbox("mirs", (.16, .035, .018), (s * .86, 2.87, .90), M["carbon"], .006, **P)
        for y in (3.98,): rbox("head", (.20, .24, .03), (s * .60, 4.18, .665), Mat("hl", color=(1, 1, 1), emit=(1, .95, .86), power=8).m, .012, rot=(math.radians(-22), s * .30, 0), **P)
        rbox("seat", (.46, .16, .52), (s * .36, 1.72, .78), M["seat"], .06, 4, rot=(math.radians(-14), 0, 0), **P); rbox("rest", (.26, .10, .16), (s * .36, 1.64, 1.05), M["seat"], .04, **P)
    rbox("pan", (1.55, 4.0, .04), (0, 2.25, .15), M["under"], 0, **P); rbox("tub", (1.45, 2.2, .50), (0, 2.1, .45), M["seat"], .02, **P); rbox("bayr", (1.10, .9, .45), (0, .72, .48), M["under"], 0, **P); rbox("bayf", (1.05, .9, .35), (0, 3.7, .42), M["under"], 0, **P); rbox("dash", (1.3, .25, .12), (0, 2.85, .80), M["seat"], .04, **P)
    rbox("cap", (.20, .25, .20), (-.36, 1.80, 1.03), M["white"], .09, 6, **P); rbox("sho", (.46, .2, .3), (-.36, 1.80, .78), M["black"], .09, 4, **P)
    # ---- wheels
    wheels = []; prof = lambda w: [(.235, -w * .46), (.285, -w * .50), (.325, -w * .485), (.341, -w * .42), (.345, -w * .30)] + [p for k in (-.17, 0, .17) for p in ((.345, w * (k - .022)), (.338, w * (k - .018)), (.338, w * (k + .018)), (.345, w * (k + .022)))] + [(.345, w * .30), (.341, w * .42), (.325, w * .485), (.285, w * .5), (.235, w * .46)]
    for x, y, wd in ((-TX, AR, .315), (TX, AR, .315), (-TX - .01, AF, .25), (TX + .01, AF, .25)):
        w = empty("cwheel", root, (x, y, RT)); s = np.sign(x); wheels.append(w); lathe("tyre", prof(wd), M["rub"], 72, w); e = wd * .47 * s
        lathe("rim", [(.240, -e), (.232, -e * .9), (.215, 0), (.226, e * .8), (.240, e), (.234, e * .98), (.218, e * .72), (.212, e * .2), (.0, e * .1)], M["rimm"], 56, w); lathe("disc", [(.17, e * .30), (.17, e * .36), (.06, e * .36), (.0, e * .36)], M["steel"], 40, w); lathe("hub", [(.042, e * .5), (.040, e * .92), (.03, e), (0, e)], M["rimm"], 24, w)
        for k in range(10): a = k * np.pi / 5; rbox("spoke", (.022, .024, .19), (e * .84, -.132 * math.sin(a), .132 * math.cos(a)), M["rimm"], .008, 2, w, (a, 0, 0))
    return root, B, wheels, M


def plane_logo(w, loc, rot=(math.pi / 2, 0, 0), name="logo"):
    """the client's logo, unaltered, on a clear decal"""
    p = os.path.join(HERE, "..", "motokloz-road", "logo_big.png")
    if not os.path.exists(p): TK.logo_big()
    h = w * 62 / 477; m = Mat("decal", rough=.3, coat=.5); t = m.t.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(p, check_existing=True); t.extension = "CLIP"; m.t.links.new(m.uv(), t.inputs[0]); m.set(color=t.outputs[0], emit=t.outputs[0], power=.12)
    m.t.links.new(m.node("ShaderNodeMixShader", i0=t.outputs[1], i1=m.node("ShaderNodeBsdfTransparent"), i2=m.b.outputs[0]), m.out.inputs[0]); o = mesh(name, [(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], np.array([[0, 1, 2, 3]]), m.m, smooth=False, uv=[(0, 0), (1, 0), (1, 1), (0, 1)]); o.location = loc; o.rotation_euler = rot; return o


def studio(build_fn, shots, out, name, res=(900, 560), spp=32):
    import time; from mathutils import Vector as V
    t0 = time.time(); s = bpy.context.scene; w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; e = w.node_tree.nodes.new("ShaderNodeTexEnvironment"); e.image = bpy.data.images.load(os.path.join(HERE, "..", "motokloz-road", "sky.exr")); w.node_tree.links.new(e.outputs[0], next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0])
    L = bpy.data.lights.new("sun", "SUN"); L.energy = 6; L.color = (1, .74, .46); L.angle = .01; o = bpy.data.objects.new("sun", L); s.collection.objects.link(o); o.rotation_euler = (math.radians(66), 0, math.radians(-50)); mesh("floor", [(-60, -60, 0), (60, -60, 0), (60, 60, 0), (-60, 60, 0)], np.array([[0, 1, 2, 3]]), Mat("f", color=(.07, .07, .07), rough=.6).m)
    c = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", c); s.collection.objects.link(co); s.camera = co; c.lens = 48; s.render.engine = "CYCLES"; s.cycles.samples = spp; s.cycles.use_denoising = True; s.view_settings.view_transform = "AgX"; s.render.resolution_x, s.render.resolution_y = res
    for i, (p, q) in enumerate(shots): co.location = p; co.rotation_euler = (V(q) - V(p)).to_track_quat("-Z", "Y").to_euler(); s.render.filepath = f"{out}/{name}{i}.png"; bpy.ops.render.render(write_still=True)
    print("studio", round(time.time() - t0, 1))


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True); build(); studio(build, [((-1.1, -4.6, 1.5), (0, 1.0, .62)), ((-4.6, -2.9, 1.25), (0, 1.9, .55)), ((-4.4, 6.9, 1.3), (0, 2.4, .5))], sys.argv[1], "car")
