"""A generic pickup, modelled as pressed panels with real shut lines. x right, y forward, z up, metres. Origin: ground under the tailgate."""
import bpy, math, os
import shapely, shapely.affinity
import numpy as np
from kit import *

HERE = os.path.dirname(os.path.abspath(__file__))
AR, AF, RT, TX = 1.22, 4.95, .425, .855          # axles, tyre radius, half track
ARCH = .535


def empty(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(o); o.parent = parent; o.location = loc; return o


def W(y, z):
    """half width of the body side"""
    w = 1.0 - .060 * np.clip((.92 - z) / .3, 0, 1) ** 2 - .055 * np.clip((z - 1.2) / .22, 0, 1.2) ** 2 + .010 * ss(1.13, 1.17, z) * (1 - ss(1.17, 1.25, z))
    w = w - .030 * np.clip((.25 - y) / .25, 0, 1) ** 2 - .13 * np.clip((y - 5.1) / .7, 0, 1) ** 2
    for ya in (AR, AF):
        r = np.hypot(y - ya, z - .425); w = w + .050 * np.exp(-((r - .545) / .085) ** 2)
    return w


RC = .07
def side(off=0.0):
    def S(u, z):
        w = W(np.maximum(u, .09), z) + off; ang = np.clip((.09 - u) / RC, 0, np.pi / 2); lo = np.maximum(-.02 - u, 0)
        return np.column_stack([w - (RC + off) * (1 - np.cos(ang)) - lo, np.where(u > .09, u, .09 - (RC + off) * np.sin(ang)), z])
    return S
mir = lambda S: (lambda u, v: S(u, v) * np.array([-1, 1, 1]))


RCB = .15
def cab(off=0.0):
    a0, L0 = .93, 4.75 - 2.02 - 2 * RCB; l = np.cumsum([a0 - RCB, RCB * np.pi / 2, L0, RCB * np.pi / 2, a0 - RCB])
    def S(u, v):
        k = np.clip(v / .5, -.2, 1.2); kk = np.sign(k) * np.abs(k) ** 1.25; a = .93 - .165 * kk + off; yr = 2.02 + .19 * kk - off; yf = 4.75 - 1.15 * k + off; r = RCB + off
        s = np.abs(u); f1 = s / l[0]; t1 = (s - l[0]) / RCB; f3 = (s - l[1]) / L0; t4 = (s - l[2]) / RCB; f5 = (s - l[3]) / (a0 - RCB)
        x = np.select([s < l[0], s < l[1], s < l[2], s < l[3]], [f1 * (a - r), a - r + r * np.sin(t1), a, a - r + r * np.cos(t4)], (1 - f5) * (a - r))
        y = np.select([s < l[0], s < l[1], s < l[2], s < l[3]], [yr, yr + r - r * np.cos(t1), yr + r + f3 * (yf - yr - 2 * r), yf - r + r * np.sin(t4)], yf)
        return np.column_stack([x * np.sign(u + 1e-12), y - .025 * np.maximum(0, 1 - (s / l[0]) ** 2), 1.42 + v])
    return S, l


def materials():
    M = {}
    m = Mat("paint", color=(.90, .235, .004), rough=.34, metal=.15, coat=1.0, coatr=.03, spec=.5); u = m.pos()
    d = m.step(m.xyz(m.node("ShaderNodeTexCoord", 3))[2], .95, .55); n = m.noise(u, 6, 5); dust = m.math("MULTIPLY", d, m.step(n, .35, .75))
    m.set(color=m.mix(m.math("MULTIPLY", dust, .55), (.90, .235, .004), (.30, .22, .15)), coat=m.math("SUBTRACT", 1.0, dust), rough=m.math("ADD", .32, m.math("MULTIPLY", dust, .4))); M["paint"] = m.m
    M["black"] = Mat("black", color=(.018, .018, .02), rough=.55).m
    M["gloss"] = Mat("gloss", color=(.008, .008, .009), rough=.18, coat=.6).m
    M["rubber"] = (lambda m: (m.set(normal=m.bump(m.noise(m.pos(), 90, 3), .3, .004)), m.m)[1])(Mat("rubber", color=(.022, .021, .020), rough=.82))
    M["chrome"] = Mat("chrome", color=(.72, .73, .75), rough=.13, metal=1.0).m
    M["steel"] = Mat("steel", color=(.22, .22, .23), rough=.38, metal=1.0).m
    M["under"] = Mat("under", color=(.02, .018, .016), rough=.9).m
    M["lens"] = Mat("lens", color=(.24, .004, .006), rough=.12, coat=1.0, coatr=.02).m
    M["led"] = Mat("led", color=(.8, .02, .02), emit=(1, .025, .012), power=9.0).m
    M["white"] = Mat("white", color=(.75, .76, .78), rough=.15, coat=1).m
    M["mirror"] = Mat("mirror", color=(.85, .87, .9), rough=.02, metal=1.0).m
    M["seat"] = Mat("seat", color=(.035, .032, .030), rough=.8).m; M["skin"] = Mat("skin", color=(.32, .17, .11), rough=.6).m
    m = Mat("tint", color=(.01, .011, .012), rough=.04, coat=0); g = m.node("ShaderNodeBsdfTransparent", Color=(.42, .45, .46, 1)); gl = m.node("ShaderNodeBsdfAnisotropic", Color=(1, 1, 1, 1), Roughness=.02)
    fr = m.node("ShaderNodeFresnel", IOR=1.5); m.t.links.new(m.node("ShaderNodeMixShader", i0=fr, i1=g, i2=gl), m.out.inputs[0]); M["tint"] = m.m
    # tailgate badge: the client's logo, unaltered, on black
    m = Mat("badge", color=(.012, .012, .013), rough=.30, coat=.5); im = bpy.data.images.load(os.path.join(HERE, "logo_big.png")); uv = m.uv(); k = 1.34; h = k * 62 / 477
    v = m.node("ShaderNodeVectorMath", props={"operation": "MULTIPLY_ADD"}, i0=uv, i1=(1 / k, 1 / h, 1), i2=(.5, .5 - 1.130 / h, 0))
    t = m.t.nodes.new("ShaderNodeTexImage"); t.image = im; t.extension = "CLIP"; t.interpolation = "Cubic"; m.t.links.new(v, t.inputs[0])
    m.set(color=m.mix(t.outputs[1], (.012, .012, .013), t.outputs[0]), emit=t.outputs[0], power=m.math("MULTIPLY", t.outputs[1], .10)); M["badge"] = m.m
    return M


def logo_big():
    """smooth 8x version of the logo raster, so edges stay clean on the tailgate"""
    import cv2; from PIL import Image
    a = np.asarray(Image.open(os.path.join(HERE, "logo.png")).convert("RGBA"), np.float32); k = 8
    al = cv2.GaussianBlur(cv2.resize(a[..., 3], None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC), (0, 0), 2.6); al = np.clip((al - 127) / 60 + .5, 0, 1)
    w = a[..., 3:] / 255; c = cv2.resize(a[..., :3] * w, None, fx=k, fy=k) / np.maximum(cv2.resize(w[..., 0], None, fx=k, fy=k)[..., None], .02)
    org = (c[..., 2] < 140)[..., None]; c = np.where(org, np.array([245, 141, 2.]), 255.)
    Image.fromarray(np.dstack([c, al * 255]).clip(0, 255).astype(np.uint8)).save(os.path.join(HERE, "logo_big.png"))


def build():
    if not os.path.exists(os.path.join(HERE, "logo_big.png")): logo_big()
    M = materials(); root = empty("truck"); B = empty("body", root); P = dict(parent=B)
    circ = lambda ya: shapely.Point(ya, .425).buffer(ARCH, quad_segs=48)
    lens = rpoly([(-.150, .985), (.175, .985), (.150, 1.345), (-.150, 1.345)], .030)
    bed = rpoly([(-.157, .60), (1.985, .60), (1.985, 1.415), (-.157, 1.415)], .012).difference(circ(AR)).difference(lens.buffer(.004))
    rdoor = rpoly([(1.992, .625), (3.045, .625), (3.045, 1.415), (1.992, 1.415)], .02).difference(circ(AR).buffer(.02)); fdoor = rpoly([(3.052, .625), (4.215, .625), (4.215, 1.415), (3.052, 1.415)], .02)
    fend = rpoly([(4.222, .60), (5.74, .66), (5.74, 1.30), (4.222, 1.415)], .02).difference(circ(AF))
    fuel = rpoly([(1.62, 1.12), (1.80, 1.12), (1.80, 1.30), (1.62, 1.30)], .02)
    for sg, f in ((side, False), (lambda off=0.0: mir(side(off)), True)):
        for nm, p in (("bed", bed), ("rdoor", rdoor), ("fdoor", fdoor), ("fender", fend)): panel(nm, p, sg(), M["paint"], .007, .035, .022, f, **P)
        panel("lens", lens, sg(-.002), M["lens"], .008, .03, .02, f, **P)
        ring = np.array(lens.buffer(-.034).exterior.coords); ring = ring[(ring[:, 1] > 1.02) | (ring[:, 0] < 9)]
        tube("led", sg(.001)(ring[:, 0], ring[:, 1]), .0075, M["led"], 6, B)
        panel("reverse", rpoly([(-.098, 1.120), (-.030, 1.120), (-.030, 1.205), (-.098, 1.205)], .012), sg(.001), M["white"], .004, .006, .02, f, **P)
        for y in (2.12, 3.18):
            s = 1 if not f else -1; rbox("handle", (.035, .20, .035), (s * (W(np.array(y), np.array(1.27)) + .012), y + .08, 1.27), M["paint"], .012, **P)
        s = -1 if f else 1
        # wheel-arch trim, rocker, bed rail, wheel wells, mirrors
        for ya in (AR, AF):
            a = np.linspace(math.radians(-8), math.radians(188), 60); y, z = ya + (ARCH + .004) * np.cos(a), .425 + (ARCH + .004) * np.sin(a)
            tube("trim", np.column_stack([s * (W(y, z) - .004), y, z]), .014, M["black"], 8, B)
        rbox("rocker", (.10, 2.6, .12), (s * .90, 3.08, .57), M["black"], .03, **P); rbox("step", (.16, 1.9, .035), (s * 1.00, 3.05, .47), M["black"], .012, **P)
        rbox("rail", (.165, 1.93, .028), (s * .885, 1.015, 1.424), M["black"], .010, **P); rbox("wallin", (.02, 1.92, .54), (s * .80, 1.02, 1.15), M["black"], 0, **P)
        rbox("well", (.20, .95, .26), (s * .70, AR, 1.02), M["black"], .05, **P)
        rbox("arm", (.20, .05, .05), (s * 1.02, 4.30, 1.47), M["black"], .015, **P); rbox("mirror", (.21, .13, .27), (s * 1.17, 4.27, 1.53), M["gloss"], .045, 5, **P)
        rbox("mglass", (.17, .004, .20), (s * 1.17, 4.203, 1.54), M["mirror"], .0, **P); rbox("mglass2", (.17, .004, .001), (s * 1.17, 4.200, 1.455), M["black"], 0, **P)
        rbox("flap", (.29, .015, .34), (s * TX, .69, .42), M["rubber"], .004, **P); rbox("frame", (.08, 5.2, .14), (s * .42, 2.9, .60), M["under"], .01, **P)
        tube("spring", [(s * .52, .55, .60), (s * .52, .9, .47), (s * .52, AR, .43), (s * .52, 1.6, .47), (s * .52, 1.95, .62)], .025, M["under"], 6, B)
    # ---- tailgate
    def T(x, z):
        y = .020 - .034 * ss(1.315, 1.385, z) - .012 * (1 - (x / .8) ** 2) + .010 * (ss(.985, 1.0, z) * (1 - ss(1.262, 1.277, z)) * (1 - ss(.715, .73, np.abs(x)))) - .006 * (ss(.86, .885, z) * (1 - ss(.945, .96, z)))
        return np.column_stack([x, y, z])
    panel("tailgate", rpoly([(-.788, .80), (.788, .80), (.788, 1.408), (-.788, 1.408)], .015), T, M["paint"], .010, .055, .013, **P)
    panel("badge", rpoly([(-.712, 1.003), (.712, 1.003), (.712, 1.259), (-.712, 1.259)], .02), lambda x, z: T(x, z) - np.array([0, .004, 0]), M["badge"], .004, .012, .03, **P)
    rbox("latch", (.25, .02, .050), (0, .000, 1.300), M["gloss"], .012, **P); rbox("gatecap", (1.56, .055, .022), (0, .030, 1.412), M["black"], .008, **P)
    rbox("bedfloor", (1.60, 1.95, .03), (0, 1.0, .93), M["black"], 0, **P); rbox("gatein", (1.56, .02, .5), (0, .062, 1.14), M["black"], 0, **P)
    for x in np.linspace(-.66, .66, 9): rbox("rib", (.07, 1.85, .018), (x, 1.0, .952), M["black"], .006, **P)
    # ---- bumper, plate, hitch, exhaust, axle
    yb = lambda x, z: np.column_stack([x, -.115 + .17 * ss(.70, 1.0, np.abs(x)) + .035 * ((z - .635) / .12) ** 2, z])
    nb = rpoly([(-.185, .40), (.185, .40), (.165, .705), (-.165, .705)], .03)
    panel("bumper", rpoly([(-.985, .515), (.985, .515), (.975, .755), (-.975, .755)], .03).difference(nb), yb, M["chrome"], .018, .10, .025, **P)
    rbox("bstep", (1.55, .15, .022), (0, -.035, .762), M["black"], .008, **P); rbox("bback", (1.45, .05, .22), (0, .03, .63), M["under"], 0, **P); rbox("platebed", (.36, .02, .22), (0, -.045, .60), M["black"], .005, **P)
    rbox("plate", (.305, .006, .152), (0, -.060, .610), Mat("plate", color=(.80, .81, .80), rough=.35).m, .004, **P)
    fc = bpy.data.curves.new("ptxt", "FONT"); fc.body = "4 SALE"; fc.size = .080; fc.align_x = "CENTER"; fc.align_y = "CENTER"; fc.extrude = .0008; fc.font = bpy.data.fonts.load(os.path.join(HERE, "../motokloz/fonts/VendSans-700.ttf"))
    o = bpy.data.objects.new("ptxt", fc); bpy.context.scene.collection.objects.link(o); o.data.materials.append(Mat("ink", color=(.02, .04, .12), rough=.5).m); o.location = (0, -.0645, .610); o.rotation_euler = (math.pi / 2, 0, 0); o.parent = B
    for x in (-.125, .125): rbox("plamp", (.03, .02, .014), (x, -.062, .702), M["white"], .004, **P)
    rbox("hitch", (.085, .20, .085), (0, -.02, .455), M["steel"], .012, **P); rbox("hole", (.055, .02, .055), (0, -.115, .455), M["under"], .004, **P)
    tube("axle", [(-.8, AR, .425), (.8, AR, .425)], .045, M["under"], 12, root); lathe("diff", [(0, -.15), (.09, -.13), (.15, -.05), (.16, 0), (.15, .05), (.09, .13), (0, .15)], M["under"], 24, root).location = (.05, AR, .425)
    tube("exhaust", [(.62, 1.75, .52), (.66, .9, .50), (.70, .35, .47), (.74, .10, .455)], .036, M["steel"], 14, B)
    rbox("belly", (1.5, 5.3, .05), (0, 2.95, .66), M["under"], 0, **P); rbox("block", (1.72, 2.65, .74), (0, 3.36, 1.02), M["seat"], .02, **P); rbox("engine", (1.5, 1.0, .6), (0, 5.15, 1.0), M["under"], .02, **P)
    # ---- cab
    S, l = cab(); e = l[-1]
    rear = rpoly([(-.70, .075), (.70, .075), (.655, .395), (-.655, .395)], .045); wr = rpoly([(1.13, .035), (1.93, .035), (1.93, .40), (1.20, .40)], .04); wf = rpoly([(2.02, .035), (3.22, .035), (3.12, .40), (2.02, .40)], .04)
    fl = lambda p: shapely.affinity.scale(p, -1, 1, origin=(0, 0))
    shell = box(-e, 0, e, .462); holes = [rear, wr, wf, fl(wr), fl(wf), box(3.72, .02, e + 1, .42), box(-e - 1, .02, -3.72, .42)]
    for h in holes: shell = shell.difference(h)
    panel("cab", shell, S, M["paint"], .008, .03, .03, **P)
    for i, h in enumerate(holes[:5]): panel("glass", h.buffer(.012), cab(-.012)[0], M["tint"], .002, .003, .06, **P); ringp = h.difference(h.buffer(-.018 if i else -.026)); panel("frit", ringp, cab(-.009)[0], M["gloss"], .002, .003, .03, **P)
    panel("wind", box(3.70, .0, e, .44), cab(-.012)[0], M["tint"], .002, .003, .08, **P); panel("wind", box(-e, .0, -3.70, .44), cab(-.012)[0], M["tint"], .002, .003, .08, **P)
    for x in (-.25, .25): panel("slider", box(x - .009, .07, x + .009, .40), cab(-.006)[0], M["gloss"], .002, .004, .04, **P)
    roofp = box(-.772 + .15, 2.205 + .15, .772 - .15, 3.61 - .15).buffer(.15, quad_segs=16)
    panel("roof", roofp, lambda x, y: np.column_stack([x, y, 1.922 + .030 * (1 - (x / .77) ** 2) * np.clip(1 - ((y - 2.9) / .85) ** 2, 0, 1) - .006 * np.exp(-((np.abs(x) - .52) / .03) ** 2)]), M["paint"], .05, .055, .03, **P)
    rbox("brake3", (.34, .03, .026), (0, 2.198, 1.892), M["lens"], .006, **P); rbox("brake3l", (.30, .012, .012), (0, 2.180, 1.892), M["led"], .003, **P)
    lathe("ant", [(.0, .0), (.045, .0), (.040, .012), (.02, .028), (.0, .032)], M["gloss"], 20, B).matrix_world = __import__("mathutils").Matrix.Translation((0, 2.42, 1.935)) @ __import__("mathutils").Matrix.Rotation(-math.pi / 2, 4, "Y")
    panel("hood", rpoly([(-.87, 4.70), (.87, 4.70), (.82, 5.76), (-.82, 5.76)], .05), lambda x, y: np.column_stack([x, y, 1.415 - .11 * np.clip((y - 4.7) / 1.06, 0, 1) ** 2 - .05 * (np.abs(x) / .87) ** 4 + .02 * (1 - ss(.42, .5, np.abs(x)))]), M["paint"], .03, .05, .04, **P)
    rbox("grille", (1.7, .10, .62), (0, 5.76, .98), M["black"], .04, **P); rbox("fbump", (1.9, .22, .24), (0, 5.82, .60), M["chrome"], .05, **P)
    for x in (-.70, .70): rbox("lamp", (.34, .05, .16), (x, 5.81, 1.16), Mat("lampf", color=(1, 1, 1), emit=(1, .93, .8), power=6).m, .03, **P)
    # ---- seats and a driver, seen as shapes through the tinted glass
    for x, y in ((-.42, 3.25), (.42, 3.25), (-.45, 2.45), (0, 2.45), (.45, 2.45)): rbox("seat", (.46, .13, .42), (x, y, 1.42), M["seat"], .05, **P); rbox("rest", (.25, .09, .16), (x, y - .01, 1.70), M["seat"], .04, **P)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.105, location=(-.42, 3.42, 1.70)); h = bpy.context.object; h.scale = (.9, 1, 1.18); h.parent = B; h.data.materials.append(M["skin"]); rbox("cap", (.20, .25, .09), (-.42, 3.44, 1.80), M["black"], .04, 4, **P); rbox("shoulder", (.46, .2, .3), (-.42, 3.42, 1.44), M["black"], .09, 4, **P)
    # ---- wheels
    prof = [(.235, -.125), (.29, -.146), (.35, -.150), (.385, -.143), (.404, -.125), (.411, -.10), (.412, 0), (.411, .10), (.404, .125), (.385, .143), (.35, .150), (.29, .146), (.235, .125)]
    n = 46; vs, fs, b = [], [], 0; cube = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (0, 1)], float); cf = np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [1, 5, 7, 3], [0, 2, 6, 4]])
    for i in range(n):
        for cx, wx, ly, sk, ph in ((-.122, .030, .0185, .0, 0), (-.066, .021, .0205, .010, .5), (0, .021, .0190, -.010, .15), (.066, .021, .0205, .010, .65), (.122, .030, .0185, .0, .5)):
            a = 2 * np.pi * (i + ph) / n; q = cube * np.array([wx, ly, .020]); q[:, 1] += q[:, 0] / wx * sk; q[:, :2] *= (1 - .10 * cube[:, 2:]); q[:, 0] += cx; r = (.400 if abs(cx) > .1 else .408) + q[:, 2]; t = a + q[:, 1] / .41
            vs.append(np.column_stack([q[:, 0], r * np.cos(t), r * np.sin(t)])); fs.append(cf + b); b += 8
    wheels = []
    for x, y in ((-TX, AR), (TX, AR), (-TX, AF), (TX, AF)):
        w = empty("wheel", root, (x, y, RT)); s = np.sign(x); wheels.append(w); lathe("tyre", prof, M["rubber"], 72, w); mesh("tread", np.concatenate(vs), np.concatenate(fs), M["rubber"], smooth=False, parent=w)
        lathe("rim", [(.245, -.12 * s), (.235, -.10 * s), (.215, .0), (.225, .10 * s), (.243, .125 * s), (.236, .118 * s), (.212, .085 * s), (.205, .04 * s), (.0, .03 * s)], M["steel"], 48, w); lathe("hub", [(.07, .02 * s), (.065, .10 * s), (.05, .115 * s), (0, .117 * s)], M["gloss"], 24, w)
        for k in range(6): a = k * np.pi / 3; rbox("spoke", (.035, .055, .19), (.085 * s, -.13 * math.sin(a), .13 * math.cos(a)), M["steel"], .012, 2, w, (a, 0, 0))
    return root, B, wheels, M


if __name__ == "__main__":
    import sys, time
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; t0 = time.time(); root, B, wh, M = build(); print("built", round(time.time() - t0, 1))
    w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; nt = w.node_tree; bg = next(n for n in nt.nodes if n.type == "BACKGROUND"); k = nt.nodes.new("ShaderNodeTexSky"); k.sun_elevation = math.radians(16); k.sun_rotation = math.radians(-60); k.sun_disc = False; nt.links.new(k.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = .35
    L = bpy.data.lights.new("sun", "SUN"); L.energy = 4; L.color = (1, .78, .5); L.angle = .01; o = bpy.data.objects.new("sun", L); s.collection.objects.link(o); o.rotation_euler = (math.radians(68), 0, math.radians(-40))
    mesh("floor", [(-60, -60, 0), (60, -60, 0), (60, 60, 0), (-60, 60, 0)], [(0, 1, 2, 3)], Mat("f", color=(.10, .10, .10), rough=.6).m)
    c = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", c); s.collection.objects.link(co); s.camera = co; c.lens = 45
    s.render.engine = "CYCLES"; s.cycles.samples = 40; s.cycles.use_denoising = True; s.view_settings.view_transform = "AgX"; s.render.resolution_x, s.render.resolution_y = 900, 640
    from mathutils import Vector as V
    for i, (p, q) in enumerate([((-.8, -5.2, 1.9), (0, 1, .95)), ((-4.6, -4.2, 1.9), (0, 1.9, .9)), ((0, -2.6, 1.25), (0, 1, .98))]):
        co.location = p; co.rotation_euler = (V(q) - V(p)).to_track_quat("-Z", "Y").to_euler(); s.render.filepath = f"{sys.argv[1]}/truck{i}.png"; bpy.ops.render.render(write_still=True)
    print("done", round(time.time() - t0, 1))
