"""
"Same truck." road test: one Alberta highway, rendered twice.
  python scene.py real|toy OUTDIR scale samples frame [frame ...]     frames may be ranges a-b or a-b:step
Writes multilayer EXRs (picture + distance); post.py turns them into the film.
"""
import bpy, math, os, sys, time
import numpy as np
from mathutils import Vector as V
from kit import *
import truck as TK

FPS, NF = 30, 210
SUN_AZ, SUN_EL = math.radians(-62), math.radians(17)       # azimuth from the direction of travel, minus = left
LANE, V0, Y0 = 1.85, 27.0, 42.0                            # 97 km/h
YS = np.linspace(-200, 3000, 6401)
xr = lambda y: 26 * np.sin(np.asarray(y, float) / 150 - .35) - 26 * math.sin(-.35)
zr = lambda y: 1.5 * np.sin(np.asarray(y, float) / 95 + .4) + 2.2 * np.sin(np.asarray(y, float) / 330)
head = lambda y: np.arctan2(26 / 150 * np.cos(np.asarray(y, float) / 150 - .35), 1.0)       # heading, + = to the right


def on_road(y, d, h=0.0):
    a = head(y); return np.stack([xr(y) + d * np.cos(a), y - d * np.sin(a), zr(y) + h], -1)


def height(d, y):
    a = np.abs(d); x = xr(y) + d
    z = -.05 - .12 * ss(4.8, 6.2, a) - .95 * ss(6.2, 9.4, a) + .95 * ss(10, 13.5, a)
    z = z + fbm(x / 42, y / 42, 5) * 1.5 * ss(13, 45, a) + fbm(x / 7, y / 7, 3) * .13 * ss(7, 16, a)
    z = z + ss(75, 430, -d) * (24 + 18 * vnoise(x / 210, y / 260)) + ss(380, 1300, -d) * (150 + 60 * vnoise(x / 500, y / 420))
    b = ss(8.5, 34, d) * (1 - ss(250, 360, d)) * ss(-90, 40, y) * (1 - ss(1000, 1250, y)); far = ss(270, 760, d) * (95 + 40 * vnoise(x / 260 + 7, y / 300)) + ss(700, 1600, d) * 140
    z = (z + far + zr(y) * (1 - ss(20, 120, a))) * (1 - b) - 9 * b
    return z + ss(1300, 3000, y) * ss(20, 300, a) * 90
WATER = -4.4
SKY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sky.exr")


# ===================================================================  motion shared by both versions
def rig(root, body, wheels):
    s = bpy.context.scene; cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); s.collection.objects.link(co); s.camera = co
    cam.sensor_fit = "HORIZONTAL"; cam.sensor_width = 36; cam.lens = 41; cam.clip_end = 30000; cam.clip_start = .05
    for o in [root, body, co] + wheels: o.rotation_mode = "XYZ"
    for f in range(-2, NF + 3):
        t = f / FPS; y = Y0 + V0 * t; d = LANE + .10 * math.sin(.9 * t + 1); p = on_road(np.array(y), d); a = float(head(y)); sl = float((zr(y + 4) - zr(y)) / 4)
        root.location = p; root.rotation_euler = (sl, 0, -a); root.keyframe_insert("location", frame=f); root.keyframe_insert("rotation_euler", frame=f)
        n = lambda k, q: float(vnoise(np.array(t * k + q), np.array(q * 3.1)))
        body.location = (0, 0, .010 * n(5.5, 3) + .006 * n(11, 9)); body.rotation_euler = (.0035 * n(4.2, 5), .0065 * n(3.1, 7) + .010 * math.sin(.9 * t), 0); body.keyframe_insert("location", frame=f); body.keyframe_insert("rotation_euler", frame=f)
        for w in wheels: w.rotation_euler = (-V0 * t / TK.RT, 0, 0); w.keyframe_insert("rotation_euler", frame=f)
        # chase camera: straight behind, then easing out to the sunny side
        e = float(ss(3.2, 6.9, t)); back = 6.1 - .7 * e; dc = d - .25 - 2.15 * e; h = 2.35 - .62 * e
        c = on_road(np.array(y - back), dc, h + .018 * n(2.3, 21) + .006 * n(9, 4)); tgt = on_road(np.array(y + 7.0 - 3.0 * e), d - .05 - .15 * e, 2.12 - .10 * e)
        q = (V(tgt) - V(c)).to_track_quat("-Z", "Y").to_euler(); co.location = c; co.rotation_euler = (q.x + .0016 * n(6, 31), q.y + .0025 * n(3.3, 17), q.z + .0014 * n(5, 41))
        co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f)
    return co


# ===================================================================  finished version
def conifer(k, seed):
    r = np.random.default_rng(seed); V_, C = [], []; n = 46 + int(r.integers(0, 8)); R = r.uniform(.150, .195)
    for i in range(n):
        h = .07 + .92 * (i / n) ** .93; L = R * (1 - h) ** .82 * 1.05 + .008
        for j in range(int(5 + 3 * (1 - h))):
            a = r.random() * 6.283; l = L * r.uniform(.62, 1.12); dr = r.uniform(.10, .42) * (1 - h * .8); m = max(4, int(k * l / R))
            u = (np.arange(m) + r.random(m)) / m; rr = l * u; dirv = np.array([math.cos(a), math.sin(a)]); sidev = np.array([-dirv[1], dirv[0]])
            z = h - dr * rr + .55 * rr * rr / l * dr; sg = np.where(np.arange(m) % 2, 1, -1); tl = l * (.40 * (1 - .75 * u) + .05) * r.uniform(.7, 1.2, m); wd = .0062 * r.uniform(.7, 1.3, m) + .010 * R
            base = np.column_stack([dirv[0] * rr, dirv[1] * rr, z]); tip = base + np.column_stack([(dirv[0] * .75 + sidev[0] * sg * .8) * tl, (dirv[1] * .75 + sidev[1] * sg * .8) * tl, -tl * r.uniform(.05, .5, m)])
            w = np.column_stack([dirv[0] * wd, dirv[1] * wd, r.normal(0, .35, m) * wd]); V_.append(np.stack([base - w, base + w, tip + w * .25], 1)); C.append(np.repeat(.35 + .65 * u * r.uniform(.7, 1.1), 3).reshape(-1, 3))
    v = np.concatenate(V_).reshape(-1, 3); return v, np.arange(len(v)).reshape(-1, 3), np.concatenate(C).ravel()


def aspen(nl, seed, trunk=True, spread=.17, base=.34, size=.0085):
    r = np.random.default_rng(seed); P = []; tubes = []; lean = r.normal(0, .02, 2)
    for i in range(26):
        h = base + (1 - base) * (i / 26) ** .9; a = i * 2.4 + r.random(); prof = math.sin(math.pi * min(1, (h - base) / (1 - base) * .86 + .14)) ** .7; l = spread * prof * r.uniform(.6, 1.15) + .02
        o = np.array([lean[0] * h, lean[1] * h, h * .93]); e = o + np.array([math.cos(a) * l, math.sin(a) * l, l * r.uniform(.2, .7)]); tubes.append((o, e)); m = nl // 26
        c = o + (e - o) * r.uniform(.35, 1.1, (5, 1)) + r.normal(0, .022, (5, 3)); P.append(c[r.integers(0, 5, m)] + r.normal(0, .023, (m, 3)) * [1, 1, .85])
    P = np.concatenate(P); n = len(P); A = r.normal(0, 1, (n, 3)); A /= np.linalg.norm(A, axis=1, keepdims=True); B = np.cross(A, r.normal(0, 1, (n, 3))); B /= np.linalg.norm(B, axis=1, keepdims=True); s = size * r.uniform(.7, 1.3, (n, 1))
    v = np.stack([P - A * s, P + B * s * .8, P + A * s, P - B * s * .8], 1).reshape(-1, 3); c = np.repeat(r.random(n), 4); return v, np.arange(4 * n).reshape(-1, 4), c, tubes, lean


def grass(n, seed, h=.42, rad=.32):
    r = np.random.default_rng(seed); a = r.random(n) * 6.283; q = rad * np.sqrt(r.random(n)); o = np.column_stack([q * np.cos(a), q * np.sin(a), np.zeros(n)]); b = r.random(n) * 6.283; l = h * r.uniform(.45, 1.25, n); bend = r.uniform(.1, .7, n) * l; w = r.uniform(.003, .0065, n)
    dv = np.column_stack([np.cos(b), np.sin(b), 0 * b]); sv = np.column_stack([-np.sin(b), np.cos(b), 0 * b]); V_, T = [], []
    for t, k in ((0, 1), (.5, .8), (1, .12)): c = o + dv * (bend * t * t)[:, None] + np.array([0, 0, 1]) * (l * (t - .18 * t * t))[:, None]; V_ += [c - sv * (w * k)[:, None], c + sv * (w * k)[:, None]]; T += [np.full(n, t)] * 2
    v = np.stack(V_, 1).reshape(-1, 3); i = np.arange(n)[:, None] * 6; f = np.concatenate([i + [0, 1, 3, 2], i + [2, 3, 5, 4]]); return v, f, np.stack(T, 1).ravel()


def mountains():
    x = np.linspace(-5200, 5200, 640); y = np.linspace(2300, 8600, 420); X, Y = np.meshgrid(x, y, indexing="ij")
    px, py = X / 2300 + 3.1 + .18 * vnoise(X / 1500, Y / 1500), Y / 2300 + 1.7 + .18 * vnoise(X / 1500 + 9, Y / 1500); s, a, dx, dy = 0, 1.0, 0, 0
    for k in range(10):
        n, nx, ny = vnoise(px, py, True); rdg = 1 - np.abs(n); dx, dy = dx - np.sign(n) * nx * a * .55, dy - np.sign(n) * ny * a * .55
        s = s + a * rdg ** 2 / (1 + .55 * (dx * dx + dy * dy)); px, py = 2.03 * (.8 * px - .6 * py) + 1.3, 2.03 * (.6 * px + .8 * py) - .7; a *= .50
    env = ss(2300, 4700, Y) * (.60 + .40 * ss(4200, 6500, Y)); pk = lambda cx, cy, r, h: h * np.exp(-(((X - cx) / r) ** 2 + ((Y - cy) / r) ** 2))
    z = (s * 1500 * (.78 + .22 * vnoise(X / 1900 + 2, Y / 1900)) - 520 + pk(1250, 5200, 900, 900) + pk(-300, 6000, 1000, 620) + pk(-1900, 5000, 900, 700)) * env - 30 + 110 * (1 - env) - 170 * (1 - ss(2300, 2900, Y))
    return X, Y, np.maximum(z, -110)


def world():
    """sky and clouds are worked out once, saved as a panorama, then simply looked up"""
    if not os.path.exists(SKY): bake_sky()
    w = bpy.data.worlds.new("w"); bpy.context.scene.world = w; w.use_nodes = True; nt = w.node_tree; bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    e = nt.nodes.new("ShaderNodeTexEnvironment"); e.image = bpy.data.images.load(SKY); nt.links.new(e.outputs[0], bg.inputs[0]); w.cycles.sampling_method = "MANUAL"; w.cycles.sample_map_resolution = 512
    L = bpy.data.lights.new("sun", "SUN"); L.energy = 7.6; L.color = (1, .70, .40); L.angle = math.radians(.6); o = bpy.data.objects.new("sun", L); bpy.context.scene.collection.objects.link(o)
    d = V((math.sin(SUN_AZ) * math.cos(SUN_EL), math.cos(SUN_AZ) * math.cos(SUN_EL), math.sin(SUN_EL))); o.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()


def bake_sky():
    w = bpy.data.worlds.new("w"); bpy.context.scene.world = w; w.use_nodes = True; nt = w.node_tree; bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    class WM(Mat):
        def __init__(s): s.t = nt
    m = WM(); sky = nt.nodes.new("ShaderNodeTexSky"); sky.sky_type = "MULTIPLE_SCATTERING"; sky.sun_disc = False; sky.sun_elevation = SUN_EL; sky.sun_rotation = SUN_AZ; sky.aerosol_density = 1.6; sky.altitude = 1100
    g = m.node("ShaderNodeTexCoord", 0); x, y, z = m.xyz(g); zz = m.math("ADD", m.math("MAXIMUM", z, 0.0), .11); p = m.node("ShaderNodeCombineXYZ", X=m.math("DIVIDE", x, zz), Y=m.math("DIVIDE", y, zz)); sd = (math.sin(SUN_AZ), math.cos(SUN_AZ))
    warp = m.scalev(p, (.55, 1.0, 1)); off = m.node("ShaderNodeVectorMath", props={"operation": "ADD"}, i0=warp, i1=(sd[0] * .16, sd[1] * .16, 0))
    a = m.noise(warp, .95, 9, .60, dist=.25); b = m.noise(off, .95, 9, .60, dist=.25); cov = m.noise(p, .33, 2, .5); th = m.math("SUBTRACT", .60, m.math("MULTIPLY", cov, .20)); dens = m.step(m.math("SUBTRACT", a, th), 0.0, .16)
    lit = m.step(m.math("SUBTRACT", a, b), -.05, .07); dot = m.node("ShaderNodeVectorMath", 1, {"operation": "DOT_PRODUCT"}, i0=g, i1=(sd[0] * math.cos(SUN_EL), sd[1] * math.cos(SUN_EL), math.sin(SUN_EL))); near = m.step(dot, .1, 1.0)
    warm = m.mix(near, (3.6, 2.75, 2.25), (8.5, 5.4, 3.0)); shade = m.mix(near, (1.05, 1.02, 1.25), (2.6, 1.9, 1.6)); cc = m.mix(lit, shade, warm); hz = m.step(z, .015, .16)
    col = m.mix(m.math("MULTIPLY", m.math("MULTIPLY", dens, .92), hz), sky.outputs[0], cc); nt.links.new(col, bg.inputs[0]); bg.inputs[1].default_value = .20
    sc = bpy.context.scene; c = bpy.data.cameras.new("pano"); c.type = "PANO"; c.panorama_type = "EQUIRECTANGULAR"; o = bpy.data.objects.new("pano", c); sc.collection.objects.link(o); o.rotation_euler = (math.pi / 2, 0, -math.pi / 2); sc.camera = o
    k = sc.render; k.engine = "CYCLES"; k.resolution_x, k.resolution_y = 6000, 3000; sc.cycles.samples = 4; sc.cycles.use_denoising = False; k.image_settings.file_format = "OPEN_EXR"; k.image_settings.color_depth = "16"; k.filepath = SKY; bpy.ops.render.render(write_still=True); bpy.data.objects.remove(o); bpy.data.worlds.remove(w)


def real():
    world()
    # ---- ground
    m = Mat("ground", rough=.95, spec=.15); p = m.pos(); d = m.attr("d"); a = m.math("ABSOLUTE", d); n1, n2, n3 = m.noise(p, .045, 5), m.noise(p, .5, 5), m.noise(p, 5, 4)
    gr = m.mix(m.step(n1, .38, .62), (.215, .150, .050), (.105, .105, .032)); gr = m.mix(m.math("MULTIPLY", n2, .7), gr, (.30, .215, .085)); gr = m.mix(m.step(n3, .45, .75), gr, (.085, .062, .028))
    gv = m.mix(m.noise(p, 22, 3), (.10, .088, .074), (.27, .245, .215)); shore = m.step(m.xyz(p)[2], WATER + 1.1, WATER + .25); near = m.step(a, 6.9, 6.1)
    col = m.mix(near, gr, gv); col = m.mix(m.math("MULTIPLY", shore, m.step(d, 18, 24)), col, gv); m.set(color=col, normal=m.bump(m.math("ADD", n3, m.math("MULTIPLY", m.noise(p, 28, 3), .5)), .6, .06))
    dd = np.unique(np.concatenate([np.linspace(0, 16, 33), np.linspace(16, 60, 36), np.linspace(60, 420, 60), np.linspace(420, 1900, 50)])); dd = np.r_[-dd[:0:-1], dd]; yy = np.concatenate([np.arange(-80, 420, 2.0), np.arange(420, 1300, 7), np.arange(1300, 3300, 25)])
    D, Y = np.meshgrid(dd, yy, indexing="ij"); Z = height(D, Y); X = xr(Y) + D; mesh("ground", np.stack([X, Y, Z], -1).reshape(-1, 3), grid(len(dd), len(yy)), m.m, attr={"d": D.ravel()})
    # ---- asphalt
    m = Mat("road", spec=.45); uv = m.uv(); x, s, _ = m.xyz(uv); ax = m.math("ABSOLUTE", x); fine, mid, big = m.noise(uv, 95, 3, .7), m.noise(uv, 7, 4), m.noise(m.scalev(uv, (1, .12, 1)), .9, 4)
    tr = m.math("ABSOLUTE", m.math("SUBTRACT", m.math("ABSOLUTE", m.math("SUBTRACT", ax, 1.85)), .82)); track = m.step(tr, .42, .08)
    c = m.mix(fine, (.050, .049, .050), (.185, .178, .170)); c = m.mix(m.math("MULTIPLY", track, .50), c, (.050, .049, .051)); c = m.mix(m.step(big, .42, .70), c, m.mix(.45, c, (.17, .16, .15)))
    vo = m.t.nodes.new("ShaderNodeTexVoronoi"); vo.feature = "DISTANCE_TO_EDGE"; m.put(vo.inputs["Vector"], m.mix(.10, uv, m.noise(uv, 1.6, 4, out=1))); vo.inputs["Scale"].default_value = .55; crack = m.step(vo.outputs[0], .012, .003); crack = m.math("MULTIPLY", crack, m.step(m.noise(uv, .12, 2), .48, .56))
    sn = m.math("ABSOLUTE", m.math("SUBTRACT", m.noise(m.scalev(uv, (.35, 1, 1)), .16, 4, .5), .5)); tar = m.step(sn, .0042, .0026); c = m.mix(m.math("MAXIMUM", tar, m.math("MULTIPLY", crack, .8)), c, (.013, .013, .014))
    worn = m.step(m.math("ADD", m.math("MULTIPLY", fine, .55), m.math("MULTIPLY", mid, .6)), .34, .52); e = m.step(m.math("ABSOLUTE", m.math("SUBTRACT", ax, 3.72)), .075, .062); ce = m.step(ax, .075, .062); dash = m.step(m.math("MODULO", m.math("ADD", s, 900), 9.0), 3.03, 3.0)
    c = m.mix(m.math("MULTIPLY", e, worn), c, (.66, .65, .62)); c = m.mix(m.math("MULTIPLY", m.math("MULTIPLY", ce, dash), worn), c, (.72, .40, .035)); c = m.mix(m.math("MULTIPLY", m.step(ax, 4.35, 4.85), m.step(mid, .3, .6)), c, (.21, .19, .165))
    m.set(color=c, rough=m.mix(tar, m.mix(track, .80, .58), .34), normal=m.bump(m.math("SUBTRACT", fine, m.math("MULTIPLY", m.math("MAXIMUM", crack, tar), .6)), .45, .010))
    dd = np.linspace(-4.95, 4.95, 23); yy = np.arange(-60, 1700, 1.5); D, Y = np.meshgrid(dd, yy, indexing="ij"); P = on_road(Y.ravel(), D.ravel()); P[:, 2] += .055 - .013 * np.abs(D.ravel()) - .10 * ss(4.7, 4.95, np.abs(D.ravel())); mesh("road", P, grid(len(dd), len(yy)), m.m, uv=np.column_stack([D.ravel(), Y.ravel()]))
    # ---- lake
    m = Mat("water", color=(.012, .034, .040), rough=.035, spec=.6, ior=1.33); p = m.pos(); m.set(normal=m.bump(m.math("ADD", m.noise(m.scalev(p, (1, .35, 1)), .9, 5), m.math("MULTIPLY", m.noise(p, .07, 3), 1.5)), .20, .10)); mesh("water", [(-100, -300, WATER), (1500, -300, WATER), (1500, 1500, WATER), (-100, 1500, WATER)], [(0, 1, 2, 3)], m.m)
    # ---- the Rockies
    X, Y, Z = mountains(); m = Mat("rock", rough=.95, spec=.1); p = m.pos(); _, _, z = m.xyz(p); nz = m.xyz(m.nrm())[2]; nb, nf = m.noise(p, .0016, 6, .6), m.noise(p, .012, 6, .62)
    st = m.math("ADD", m.math("ADD", m.math("MULTIPLY", z, .020), m.math("MULTIPLY", m.xyz(p)[0], .0045)), m.math("MULTIPLY", nb, 9)); band = m.noise(m.node("ShaderNodeCombineXYZ", X=st), 1.0, 5, .7); c = m.mix(m.step(band, .35, .65), (.130, .120, .118), (.300, .262, .225)); c = m.mix(m.step(nf, .45, .75), c, (.092, .088, .092))
    sn = m.math("ADD", m.math("ADD", m.math("MULTIPLY", nz, 1.05), m.math("MULTIPLY", z, .00036)), m.math("MULTIPLY", m.math("ADD", nf, m.math("MULTIPLY", band, .8)), .42)); c = m.mix(m.step(sn, 1.36, 1.50), c, (.78, .80, .84))
    fo = m.math("SUBTRACT", m.math("ADD", m.math("MULTIPLY", nz, 330), m.math("MULTIPLY", nf, 520)), z); c = m.mix(m.step(fo, -90, 40), c, m.mix(m.noise(p, .05, 4), (.012, .022, .010), (.045, .060, .020))); m.set(color=c, normal=m.bump(m.math("ADD", nf, m.math("MULTIPLY", band, .7)), 1.0, 26)); mesh("mountains", np.stack([X, Y, Z], -1).reshape(-1, 3), grid(*X.shape), m.m)
    # ---- plants
    r = np.random.default_rng(3); mt = Mat("needles"); at = mt.attr("c"); rn = mt.node("ShaderNodeObjectInfo", "Random") if False else mt.t.nodes.new("ShaderNodeObjectInfo").outputs["Random"]; tint = mt.mix(rn, (.020, .046, .016), (.055, .075, .022)); mt.leafy(mt.mix(at, (.010, .018, .008), tint), .22, .5)
    bark = Mat("bark", color=(.055, .038, .026), rough=.95).m; pale = Mat("pale", rough=.8); pp = pale.pos(); pale.set(color=pale.mix(pale.step(pale.noise(pale.scalev(pp, (3, 3, 14)), 1, 4), .55, .68), (.52, .49, .41), (.045, .036, .03)))
    cons = []
    for i, k in enumerate((26, 24, 15, 7)):
        v, f, c = conifer(k, i); o = mesh(f"con{i}", v, f, mt.m, smooth=False, attr={"c": c}); tr_ = tube("t", [(0, 0, -.03), (0, 0, .5), (0, 0, .97)], [.012, .007, .001], bark, 6); import bmesh as B_; o.data.materials.append(bark); bm = B_.new(); bm.from_mesh(o.data); nf0 = len(bm.faces); bm.from_mesh(tr_.data); bm.faces.ensure_lookup_table()
        for q in bm.faces[nf0:]: q.material_index = 1
        bm.to_mesh(o.data); bm.free(); bpy.data.objects.remove(tr_); cons.append(o)
    gold = Mat("gold"); at = gold.attr("c"); rn = gold.t.nodes.new("ShaderNodeObjectInfo").outputs["Random"]; c = gold.ramp(gold.math("ADD", gold.math("MULTIPLY", at, .55), gold.math("MULTIPLY", rn, .45)), [(0, (.34, .30, .03)), (.35, (.68, .46, .03)), (.72, (.78, .42, .018)), (1, (.66, .22, .012))]); gold.leafy(c, .50, .5)
    red = Mat("bush"); at = red.attr("c"); red.leafy(red.ramp(at, [(0, (.10, .10, .02)), (.5, (.34, .13, .02)), (1, (.38, .055, .018))]), .4, .6); asp, bush = [], []
    for i in range(4):
        v, f, c, tb, ln = aspen((15600, 13000, 10400, 5200)[i], 20 + i, size=(.0080, .0085, .0092, .013)[i]); o = mesh(f"asp{i}", v, f, gold.m, smooth=False, attr={"c": c}); o.data.materials.append(pale.m); import bmesh as B_; bm = B_.new(); bm.from_mesh(o.data); nf0 = len(bm.faces)
        ts = [tube("t", [(0, 0, -.02), (ln[0] * .5, ln[1] * .5, .45), (ln[0], ln[1], .93)], [.0125, .009, .002], pale.m, 8)] + [tube("t", [q0, (q0 + q1) / 2, q1], [.0034, .0022, .0008], pale.m, 4) for q0, q1 in tb]
        for q in ts: bm.from_mesh(q.data); bpy.data.objects.remove(q)
        bm.faces.ensure_lookup_table()
        for q in bm.faces[nf0:]: q.material_index = 1
        bm.to_mesh(o.data); bm.free(); asp.append(o)
    for i in range(2): v, f, c, tb, ln = aspen(5200, 40 + i, spread=.42, base=.12, size=.020); bush.append(mesh(f"bush{i}", v * [1, 1, .85], f, red.m, smooth=False, attr={"c": c}))
    gm = Mat("grass"); at = gm.attr("c"); rn = gm.t.nodes.new("ShaderNodeObjectInfo").outputs["Random"]; gm.leafy(gm.mix(at, (.085, .085, .022), gm.mix(rn, (.42, .29, .085), (.50, .37, .16))), .42, .6); gs = []
    for i in range(4): v, f, c = grass((230, 170, 230, 120)[i], 60 + i, (.36, .55, .26, .75)[i], (.42, .36, .5, .22)[i]); gs.append(mesh(f"gr{i}", v, f, gm.m, smooth=False, attr={"c": c}))
    def put(name, kids, d, y, s, sink=.0, tilt=0.0):
        pos = np.column_stack([xr(y) + d, y, height(d, y) - sink * s]); ok = pos[:, 2] > WATER + .15; k = r.integers(0, len(kids), len(d))
        for i, o in enumerate(kids):
            q = ok & (k == i); c = o if name[-1] != "+" else o
            if q.any(): scatter(f"{name}{i}", c, pos[q], s[q], r.random(q.sum()) * 6.283, tilt)
    dup = lambda o: (lambda c: (bpy.context.scene.collection.objects.link(c), c)[1])(o.copy())
    view = lambda d, y: np.abs(d) < 60 + .75 * (y + 40)
    # grass both sides, thick near the road
    n = 52000; y = -10 + 430 * r.random(n) ** 1.25; d = (6.7 + 42 * r.random(n) ** 1.9) * r.choice([-1, 1], n); keep = vnoise(d / 6, y / 6) + r.random(n) * 1.3 > .1; put("grass", gs, d[keep], y[keep], (r.uniform(.7, 1.35, n) * (.75 + .5 * ss(7, 14, np.abs(d))))[keep], tilt=.12)
    n = 700; y = 480 * r.random(n); d = np.where(r.random(n) < .8, -(15 + 70 * r.random(n) ** 1.3), 9 + 22 * r.random(n)); keep = vnoise(d / 22 + 5, y / 22) > .10; put("bush", bush, d[keep], y[keep], r.uniform(.7, 2.0, n)[keep], tilt=.1)
    # golden aspens in loose groves close by; a few lean over the right shoulder
    def grove(cd, cy, k, sd=6): return np.column_stack([cd + r.normal(0, sd * .7, k), cy + r.normal(0, sd, k)])
    near = np.concatenate([grove(-30, 74, 7), grove(-52, 112, 10), grove(-31, 171, 6, 4), grove(-56, 178, 12, 9), grove(-55, 232, 12, 9), grove(-54, 288, 14, 10), grove(-50, 352, 14, 10), grove(-31, 400, 12, 10), grove(13.5, 118, 3, 3), grove(14, 214, 3, 3), grove(15, 322, 6, 7), grove(16, 398, 9, 9), grove(-72, 130, 10, 14), grove(-80, 240, 14, 16)])
    near = near[np.abs(near[:, 0]) > 11.5]; put("aspen", asp[:3], near[:, 0], near[:, 1], r.uniform(8.5, 15, len(near)), .01, .05)
    n = 2600; y = 60 + 1500 * r.random(n); d = np.where(r.random(n) < .62, -(62 + 260 * r.random(n) ** 1.2), 16 + 620 * r.random(n)); keep = ((d < 0) | (y > 380) | (d > 200)) & (vnoise(d / 60 + 3, y / 80) > .12) & view(d, y); put("aspfar", [dup(asp[3])], d[keep], y[keep], r.uniform(8, 16, n)[keep], .01, .05)
    # spruce
    n = 900; y = 20 + 480 * r.random(n); d = np.where(r.random(n) < .75, -(82 + 90 * r.random(n)), 15 + 24 * r.random(n)); keep = ((d < 0) | (y > 390)) & (vnoise(d / 30, y / 34 + 4) + .25 * ss(60, 130, -d) > .16); put("spr", cons[:3], d[keep], y[keep], r.uniform(9, 23, n)[keep], .01, .02)
    n = 90000; y = 60 + 3000 * r.random(n) ** .8; d = r.uniform(-1, 1, n) * (90 + .62 * y); keep = view(d, y) & ((d < -85) | (d > 235) | (y > 1000)) & (np.abs(d) > 16) & (vnoise(d / 85, y / 95) > -.35 + .3 * (y < 600)); put("sprfar", [cons[3], dup(cons[3])], d[keep], y[keep], r.uniform(11, 25, n)[keep], .01, .02)
    # ---- fence, power line, guardrail
    wood = Mat("wood", rough=.9); wood.set(color=wood.mix(wood.noise(wood.scalev(wood.pos(), (9, 9, 1.2)), 3, 4), (.10, .078, .058), (.27, .225, .18))); st = Mat("galv", color=(.40, .41, .43), rough=.42, metal=.9); st.set(rough=st.mix(st.noise(st.pos(), 9, 4), .30, .62))
    y = np.arange(0, 520, 3.2); d = np.full(len(y), -14.6); zf = height(d, y); fp = tube("post", [(0, 0, -.3), (0, 0, 1.25)], [.055, .05], wood.m, 9); scatter("posts", fp, np.column_stack([xr(y) + d, y, zf]), 1.0, r.random(len(y)) * 6, .035)
    for h in (.35, .65, .93, 1.18): tube("wire", np.column_stack([xr(y) + d, y, zf + h]), .0035, st.m, 4)
    yp = np.arange(28, 900, 46.0); dp = np.full(len(yp), -20.5); zp = height(dp, yp); pole = tube("pole", [(0, 0, -.5), (0, 0, 9.6)], [.16, .11], wood.m, 12); arm = rbox("arm", (2.3, .10, .12), (0, 0, 9.0), wood.m, .01); arm.parent = pole; scatter("poles", pole, np.column_stack([xr(yp) + dp, yp, zp]), 1.0, np.full(len(yp), 0.0)); arm.parent = None; bpy.data.objects.remove(arm); arm = rbox("arm", (2.3, .10, .12), (0, 0, 0), wood.m, .01); arm.location = (0, 0, 0)
    scatter("arms", arm, np.column_stack([xr(yp) + dp, yp, zp + 9.0]), 1.0, np.zeros(len(yp)))
    for ox in (-1.05, .15, 1.05):
        q = np.linspace(0, len(yp) - 1, (len(yp) - 1) * 14 + 1); f = q % 1; tube("line", np.column_stack([np.interp(q, range(len(yp)), xr(yp) + dp) + ox, np.interp(q, range(len(yp)), yp), np.interp(q, range(len(yp)), zp + 9.12) - 2.4 * f * (1 - f)]), .011, Mat("cable", color=(.02, .02, .02), rough=.5).m, 5)
    ys = np.arange(74, 330, 1.0); prof = np.array([(0, .46), (.03, .475), (.035, .51), (.0, .545), (-.045, .56), (-.05, .60), (-.045, .64), (0, .655), (.035, .69), (.03, .725), (0, .74)]); P = np.stack([on_road(ys, 5.55 + a_, 0) + np.array([0, 0, h - .09]) for a_, h in prof], 1); mesh("rail", P.reshape(-1, 3), grid(len(ys), len(prof)), st.m)
    ys = np.arange(74, 330, 3.8); pb = rbox("gpost", (.15, .15, 1.0), (0, 0, 0), wood.m, .01); scatter("gposts", pb, on_road(ys, 5.76, .12), 1.0, -head(ys))
    # ---- the truck, and leaves spinning in its wake
    root, body, wheels, M = TK.build(); co = rig(root, body, wheels)
    lf = [mesh("leaf", np.array([(-.035, 0, 0), (0, .028, .008), (.04, 0, 0), (0, -.028, .008)]), [(0, 1, 2, 3)], gold.m, smooth=False, attr={"c": np.full(4, .2 + .2 * i)}) for i in range(4)]
    for i in range(95):
        o = dup(lf[i % 4]); per = r.uniform(1.1, 1.9); ph = r.random() * per; sx, vx, vz, sp = r.uniform(-1, 1), r.normal(0, .55), r.uniform(1.4, 4.2), r.normal(0, 7, 3)
        for f in range(70, NF + 3):
            t = f / FPS; q = (t + ph) % per; yt = Y0 + V0 * (t - q) + .3; p = on_road(np.array(yt + V0 * .62 * (1 - math.exp(-1.5 * q)) / 1.5), LANE + sx + vx * q * 1.6, .06 + max(0, vz * q - 2.6 * q * q))
            o.location = p; o.rotation_euler = sp * q; o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
            k = q < 1 / FPS * 1.01 or q > per - 1.01 / FPS; o.scale = (.001,) * 3 if k else (1,) * 3; o.keyframe_insert("scale", frame=f)
    for o in lf: bpy.data.objects.remove(o)


# ===================================================================  toy version
def toy():
    s = bpy.context.scene; w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (.42, .56, .66, 1); bg.inputs[1].default_value = 1.0
    L = bpy.data.lights.new("sun", "SUN"); L.energy = 2.2; L.use_shadow = False; o = bpy.data.objects.new("sun", L); s.collection.objects.link(o); o.rotation_euler = (math.radians(50), 0, math.radians(28))
    def flat(n, c):
        m = Mat(n); d = m.node("ShaderNodeBsdfDiffuse", Color=(*c, 1)); m.t.links.new(d, m.out.inputs[0]); return m.m
    G, R_, W_, Y_, LK = flat("g", (.17, .42, .10)), flat("r", (.17, .18, .20)), flat("w", (.8, .8, .8)), flat("y", (.85, .62, .05)), flat("l", (.10, .42, .68))
    dd = np.array([-1900, -900, -420, -220, -120, -60, -25, -13, -5, 5, 13, 25, 60, 120, 240, 360, 700, 1500]); yy = np.r_[np.arange(-80, 1300, 60), np.arange(1300, 3300, 200)]; D, Y = np.meshgrid(dd.astype(float), yy.astype(float), indexing="ij"); Z = height(D, Y); Z = np.where(np.abs(D) < 14, zr(Y) - .25, Z); mesh("g", np.stack([xr(Y) + D, Y, Z], -1).reshape(-1, 3), grid(len(dd), len(yy)), G, smooth=False)
    def strip(n, d0, d1, ys, m, h): ys = np.asarray(ys, float); a, b = on_road(ys, d0, h), on_road(ys, d1, h); mesh(n, np.stack([a, b], 1).reshape(-1, 3), grid(len(ys), 2)[:, ::-1], m, smooth=False)
    ys = np.arange(-60, 1700, 6.0); strip("r", -4.8, 4.8, ys, R_, .02); strip("w", -3.8, -3.6, ys, W_, .04); strip("w", 3.6, 3.8, ys, W_, .04)
    for y in np.arange(-54, 600, 9.0): strip("y", -.1, .1, [y, y + 3], Y_, .045)
    mesh("l", [(-100, -300, WATER), (1500, -300, WATER), (1500, 1500, WATER), (-100, 1500, WATER)], [(0, 1, 2, 3)], LK)
    X, Y, Z = mountains(); k = 32; X, Y, Z = X[::k, ::k], Y[::k, ::k], Z[::k, ::k]; mg, sn = flat("m", (.36, .42, .47)), flat("s", (.86, .89, .92)); o = mesh("m", np.stack([X, Y, Z], -1).reshape(-1, 3), grid(*X.shape), [mg, sn], smooth=False); zc = Z.ravel()[grid(*X.shape)].mean(1); o.data.polygons.foreach_set("material_index", (zc > 980).astype(np.int32))
    r = np.random.default_rng(3); tg, tg2, tb, ye = flat("t", (.06, .28, .09)), flat("t2", (.10, .36, .08)), flat("b", (.30, .17, .08)), flat("ye", (.80, .52, .06))
    def cone(z0, z1, rad): a = np.arange(6) * np.pi / 3; return np.r_[np.column_stack([rad * np.cos(a), rad * np.sin(a), np.full(6, z0)]), [[0, 0, z1]]], [(i, (i + 1) % 6, 6) for i in range(6)] + [tuple(range(5, -1, -1))]
    def tree(parts, mats): 
        vs, fs, mi, b = [], [], [], 0
        for (v, f), k in parts: vs.append(v); fs += [tuple(i + b for i in q) for q in f]; mi += [k] * len(f); b += len(v)
        o = mesh("tree", np.concatenate(vs), fs, mats, smooth=False); o.data.polygons.foreach_set("material_index", np.array(mi, np.int32)); return o
    con = [tree([(cone(0, .3, .04), 1), (cone(.15, .65, .24), 0), (cone(.42, 1.0, .17), 0)], [m, tb]) for m in (tg, tg2)]
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1); b = bpy.context.object; bv = np.array([v.co[:] for v in b.data.vertices]); bf = [tuple(p.vertices) for p in b.data.polygons]; bpy.data.objects.remove(b); ball = [tree([(cone(0, .6, .045), 1), ((bv * [.24, .24, .27] + [0, 0, .66], bf), 0)], [m, tb]) for m in (ye, tg2)]
    def put(k, d, y, h):
        q = height(d, y) > WATER; i = r.integers(0, 2, len(d))
        for j in range(2): u = q & (i == j); scatter("p", k[j], np.column_stack([xr(y) + d, y, height(d, y)])[u], h[u], r.random(u.sum()) * 6.28)
    n = 210; put(ball, -(18 + 60 * r.random(n)), 30 + 700 * r.random(n), r.uniform(7, 12, n)); n = 24; y = 90 + 500 * r.random(n); 
    ball = [(lambda c: (s.collection.objects.link(c), c)[1])(o.copy()) for o in ball]; put(ball, 14 + 6 * r.random(n), y, r.uniform(6, 10, n)); n = 2600; y = 60 + 2200 * r.random(n); d = r.uniform(-1, 1, n) * (90 + .6 * y); k = (d < -80) | (d > 250); put(con, d[k], y[k], r.uniform(14, 26, n)[k])
    # same truck, as blocks
    root = TK.empty("truck"); B = TK.empty("body", root); O, K, Gs, Rd, Gy = flat("o", (.90, .30, .01)), flat("k", (.05, .05, .06)), flat("gl", (.16, .24, .32)), flat("rd", (.80, .04, .03)), flat("gy", (.55, .57, .60))
    bx = lambda sz, lo, m: rbox("b", sz, lo, m, 0, parent=B)
    bx((1.98, 5.6, .52), (0, 2.95, .86), O); bx((.14, 2.0, .32), (-.92, 1.05, 1.26), O); bx((.14, 2.0, .32), (.92, 1.05, 1.26), O); bx((1.72, .10, .32), (0, .10, 1.26), O); bx((1.9, 1.05, .22), (0, 5.2, 1.2), O); bx((1.70, 1.9, .04), (0, 1.1, 1.12), K); bx((1.90, 2.5, .30), (0, 3.4, 1.26), O); bx((1.62, 1.75, .50), (0, 3.05, 1.66), O); bx((1.30, .02, .30), (0, 2.165, 1.68), Gs)
    for x in (-1, 1): bx((.02, 1.4, .30), (x * .815, 3.05, 1.68), Gs); bx((.20, .04, .34), (x * .87, .14, 1.17), Rd); bx((.2, .12, .24), (x * 1.12, 4.1, 1.5), K)
    bx((1.96, .2, .20), (0, .06, .62), Gy); bx((.34, .02, .16), (0, -.05, .62), W_); wheels = []
    for x, y in ((-TK.TX, TK.AR), (TK.TX, TK.AR), (-TK.TX, TK.AF), (TK.TX, TK.AF)): w = TK.empty("w", root, (x, y, TK.RT)); lathe("ty", [(0, -.15), (.42, -.15), (.42, .15), (0, .15)], K, 10, w).data.polygons.foreach_set("use_smooth", np.zeros(30, bool)); wheels.append(w)
    rig(root, B, wheels); pf = flat("pf", (.86, .87, .88))
    for i in range(34):       # puffs of "dust"
        v = mesh("puff", bv, bf, pf, smooth=False); per = r.uniform(.7, 1.1); ph = r.random() * per; sx = r.choice([-1, 1]) * r.uniform(.6, 1.3); vz = r.uniform(.8, 2.0); sz = r.uniform(.05, .16)
        for f in range(-1, 125): t = f / FPS; q = (t + ph) % per; v.location = on_road(np.array(Y0 + V0 * (t - q) + 1.0 + V0 * .75 * q), LANE + sx * (1 + .5 * q), .1 + vz * q - 1.2 * q * q); v.scale = (sz * (.4 + q),) * 3; v.keyframe_insert("location", frame=f); v.keyframe_insert("scale", frame=f)


def main():
    kind, out, scale, spp = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4]); fr = []
    for a in sys.argv[5:]:
        if "-" in a: b, *st = a.split(":"); lo, hi = map(int, b.split("-")); fr += list(range(lo, hi + 1, int(st[0]) if st else 1))
        else: fr.append(int(a))
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.fps = FPS; t0 = time.time(); (real if kind == "real" else toy)(); os.makedirs(out, exist_ok=True)
    r, c = s.render, s.cycles; r.engine = "CYCLES"; r.resolution_x, r.resolution_y = int(1080 * scale) // 2 * 2, int(1920 * scale) // 2 * 2; r.use_persistent_data = True; r.use_motion_blur = True; r.motion_blur_shutter = .5; r.film_transparent = False
    c.samples = spp; c.use_adaptive_sampling = kind == "real"; c.adaptive_threshold = .04; c.use_denoising = True; c.denoising_prefilter = "FAST"; c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 4; c.sample_clamp_direct = 30
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = (5, 2, 3, 3, 8) if kind == "real" else (0, 0, 0, 0, 4); c.use_fast_gi = False
    if "db" in os.environ: c.diffuse_bounces = int(os.environ["db"])
    vl = s.view_layers[0]; vl.use_pass_mist = True; ms = s.world.mist_settings; ms.start, ms.depth, ms.falloff = 0, 9000, "INVERSE_QUADRATIC"
    i = r.image_settings
    try: i.media_type = "MULTI_LAYER_IMAGE"
    except Exception: pass
    i.file_format = "OPEN_EXR_MULTILAYER"; i.color_depth = "16"; i.exr_codec = "DWAA" if kind == "real" else "ZIP"
    print("BUILT", round(time.time() - t0, 1), "objects", len(bpy.data.objects), flush=True)
    for f in fr:
        p = f"{out}/{kind}_{f:04d}.exr"
        if os.path.exists(p): continue
        t1 = time.time(); s.frame_set(f); r.filepath = p + ".part.exr"; bpy.ops.render.render(write_still=True); os.replace(p + ".part.exr", p); print("FRAME", f, round(time.time() - t1, 1), flush=True)


if __name__ == "__main__": main()
