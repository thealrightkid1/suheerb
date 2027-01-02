"""The six places as real scenery: terrain, road, plants, water, sky and sun, built around the driven lines in story.py (leg-local metres)."""
import bpy, os, math, importlib.util, numpy as np, story as S, sets, scene as RS, spray as SP
from mathutils import Matrix, Vector as Vec
from scipy.spatial import cKDTree
from scipy.interpolate import RegularGridInterpolator
from kit import *
from story import LEGS, MID, TOUCH, pose, Rz, to_local, to_world, g as at
from world_light import SUN, ANGLE, sunlight
_s = importlib.util.spec_from_file_location("nextworld", os.path.join(S.HERE, "..", "motokloz-next-ride", "world.py")); NW = importlib.util.module_from_spec(_s); _s.loader.exec_module(NW)
def sprigs(conifer):
    """close to the camera a pine needs real twigs: every flat twig of the two nearer models becomes a feather of ten small ones"""
    def f(k, seed):
        v, t, c = conifer(k, seed)
        if k < 10: return v, t, c
        r = np.random.default_rng(seed + 50); V = v.reshape(-1, 3, 3); b = (V[:, 0] + V[:, 1]) / 2; w = (V[:, 1] - V[:, 0]) / 2; ax = V[:, 2] - b; wl = np.linalg.norm(w, axis=1, keepdims=True) + 1e-9; l = np.linalg.norm(ax, axis=1, keepdims=True); side = np.cross(ax, [0, 0, 1.]); side /= np.linalg.norm(side, axis=1, keepdims=True) + 1e-9; cc = c.reshape(-1, 3)[:, 0]; n = len(V); O = [np.stack([b - w * .22, b + w * .22, V[:, 2]], 1)]; K = [cc * .8]
        for j in range(10):
            u = (j + r.random((n, 1))) / 10.5; g = 1 if j % 2 else -1; q = b + ax * u; L = l * (.46 * (1 - .62 * u)) * r.uniform(.7, 1.25, (n, 1)); d = ax / l * .62 + side * g * .78 + r.normal(0, .20, (n, 3)); d[:, 2] -= .10; d /= np.linalg.norm(d, axis=1, keepdims=True); h = np.cross(d, r.normal(0, 1, (n, 3))); h /= np.linalg.norm(h, axis=1, keepdims=True); h = h * wl * .34 * (1 - .4 * u); m = q + d * L * .45; e = q + d * L; O.append(np.stack([q - h * .5, m + h, e], 1)); K.append(cc * r.uniform(.8, 1.15, n))
        v = np.concatenate(O).reshape(-1, 3); return v, np.arange(len(v)).reshape(-1, 3), np.repeat(np.concatenate(K), 3).clip(0, 1)
    return f
NW.RS.conifer = sprigs(NW.RS.conifer)
CACHE = "."
SKY = dict(bike=(.60, .16, (3.6, 2.75, 2.25), (8.5, 5.4, 3.0), (1.05, 1.02, 1.25), (2.6, 1.9, 1.6), 1.6), car=(.57, .18, (4.6, 4.5, 4.5), (7.6, 6.9, 6.0), (1.5, 1.65, 2.0), (2.5, 2.45, 2.5), .8), sled=(.66, .14, (4.8, 4.8, 4.9), (7.5, 7.0, 6.4), (1.7, 1.85, 2.2), (2.6, 2.6, 2.7), .6),
           ski=(.59, .16, (4.2, 3.8, 3.5), (8.2, 6.2, 4.4), (1.3, 1.4, 1.7), (2.6, 2.3, 2.1), 1.0), truck=(.60, .16, (4.0, 3.3, 2.8), (8.2, 5.8, 3.8), (1.2, 1.2, 1.4), (2.6, 2.1, 1.8), 1.4), rv=(.52, .20, (4.2, 2.3, 1.9), (9.5, 4.3, 1.9), (.80, .74, 1.10), (2.3, 1.25, 1.05), 2.0))


def bake_sky(path, az, el, kind):
    th0, soft, l0, l1, s0, s1, aer = SKY[kind]; w = bpy.data.worlds.new("w"); bpy.context.scene.world = w; w.use_nodes = True; nt = w.node_tree; bg = next(n for n in nt.nodes if n.type == "BACKGROUND"); m = Mat.__new__(Mat); m.t = nt
    sky = nt.nodes.new("ShaderNodeTexSky"); sky.sky_type = "MULTIPLE_SCATTERING"; sky.sun_disc = False; sky.sun_elevation = el; sky.sun_rotation = az; sky.aerosol_density = aer; sky.altitude = 1100
    g = m.node("ShaderNodeTexCoord", 0); x, y, z = m.xyz(g); zz = m.math("ADD", m.math("MAXIMUM", z, 0.0), .11); p = m.node("ShaderNodeCombineXYZ", X=m.math("DIVIDE", x, zz), Y=m.math("DIVIDE", y, zz), Z={"bike": 0., "car": 3.1, "sled": 7.7, "ski": 12.4, "truck": 5.2, "rv": 9.3}[kind]); sd = (math.sin(az), math.cos(az)); warp = m.scalev(p, (.55, 1.0, 1)); off = m.node("ShaderNodeVectorMath", props={"operation": "ADD"}, i0=warp, i1=(sd[0] * .16, sd[1] * .16, 0))
    a = m.noise(warp, .95, 9, .60, dist=.25); b = m.noise(off, .95, 9, .60, dist=.25); cov = m.noise(p, .33, 2, .5); th = m.math("SUBTRACT", th0, m.math("MULTIPLY", cov, .20)); dens = m.step(m.math("SUBTRACT", a, th), 0.0, soft); lit = m.step(m.math("SUBTRACT", a, b), -.05, .07); dot = m.node("ShaderNodeVectorMath", 1, {"operation": "DOT_PRODUCT"}, i0=g, i1=(sd[0] * math.cos(el), sd[1] * math.cos(el), math.sin(el))); near = m.step(dot, .1, 1.0)
    cc = m.mix(lit, m.mix(near, s0, s1), m.mix(near, l0, l1)); hz = m.step(z, .015, .16); nt.links.new(m.mix(m.math("MULTIPLY", m.math("MULTIPLY", dens, .92), hz), sky.outputs[0], cc), bg.inputs[0]); bg.inputs[1].default_value = .20
    sc = bpy.context.scene; c = bpy.data.cameras.new("pano"); c.type = "PANO"; c.panorama_type = "EQUIRECTANGULAR"; o = bpy.data.objects.new("pano", c); sc.collection.objects.link(o); o.rotation_euler = (math.pi / 2, 0, -math.pi / 2); sc.camera = o; k = sc.render; k.engine = "CYCLES"; k.resolution_x, k.resolution_y = 5000, 2500; sc.cycles.samples = 3; sc.cycles.use_denoising = False; k.image_settings.file_format = "OPEN_EXR"; k.image_settings.color_depth = "16"; k.filepath = path + ".part.exr"; bpy.ops.render.render(write_still=True); os.replace(path + ".part.exr", path); bpy.data.objects.remove(o); bpy.data.worlds.remove(w)


def axis(lo, hi, st, far=5600., g=1.055, mx=70.):
    a = np.arange(lo, hi + st, st); d = np.minimum(st * g ** np.arange(1, 400), mx); q = np.cumsum(d); q = q[q < far]; return np.r_[lo - q[::-1], a, a[-1] + q]
GRAVEL = ((.115, .100, .084), (.285, .260, .225))
def terrain(name, g1, g2, g3, dark, rock=((.150, .125, .108), (.400, .315, .235), (.085, .078, .078)), grav=None, gcol=GRAVEL, beach=None, steep0=(.86, .68), snow=None):
    """grass and soil where flat, banded rock where steep, gravel near the road or shore, or snow over everything"""
    m = Mat(name, rough=.95, spec=.15); p = m.pos(); x, y, z = m.xyz(p); nz = m.xyz(m.nrm())[2]; n1, n2, n3, nb, nf = m.noise(p, .045, 5), m.noise(p, .5, 5), m.noise(p, 5, 4), m.noise(p, .012, 6, .6), m.noise(p, .09, 7, .62); d = m.attr("d"); pb = m.noise(p, 26, 3, .7)
    st = m.math("ADD", m.math("ADD", m.math("MULTIPLY", z, .16), m.math("MULTIPLY", x, .004)), m.math("ADD", m.math("MULTIPLY", nb, 3.2), m.math("MULTIPLY", nf, 1.1))); band = m.noise(m.node("ShaderNodeCombineXYZ", X=st), 1.0, 5, .7); rk = m.mix(m.step(band, .35, .65), rock[0], rock[1]); rk = m.mix(m.step(nf, .48, .78), rk, rock[2])
    steep = m.step(m.math("ADD", nz, m.math("MULTIPLY", m.math("SUBTRACT", nf, .5), .35)), *steep0); bm = m.math("ADD", m.math("ADD", m.math("MULTIPLY", n3, .05), m.math("MULTIPLY", m.math("MULTIPLY", nf, steep), 2.2)), m.math("MULTIPLY", m.math("MULTIPLY", band, steep), .55))
    if snow is None:
        gr = m.mix(m.step(n1, .38, .62), g1, g2); gr = m.mix(m.math("MULTIPLY", n2, .7), gr, g3); gr = m.mix(m.step(n3, .45, .75), gr, dark); col = m.mix(steep, gr, rk); gv = m.mix(m.step(pb, .30, .72), *gcol); gv = m.mix(m.math("MULTIPLY", n2, .55), gv, tuple(.6 * c for c in gcol[0])); k = 0.0
        if beach is not None: k = m.math("MULTIPLY", m.step(m.math("ADD", z, m.math("MULTIPLY", n2, 1.0)), beach + 1.5, beach + .6), m.math("SUBTRACT", 1.0, steep)); gv = m.mix(m.step(z, .30 + (beach - 1.2), .05 + (beach - 1.2)), gv, tuple(.30 * c for c in gcol[0]))
        if grav: e = m.step(m.math("ADD", d, m.math("MULTIPLY", m.math("SUBTRACT", n2, .5), 2.4)), grav[1], grav[0]); k = m.math("MAXIMUM", k, e) if k else e
        if k: rut = m.attr("rut"); gv = m.mix(rut, gv, tuple(.72 * (a + b) / 2 for a, b in zip(*gcol))); col = m.mix(k, col, gv); bm = m.math("ADD", bm, m.math("MULTIPLY", m.math("MULTIPLY", m.math("ADD", pb, m.math("MULTIPLY", m.noise(p, 9, 3), 1.2)), k), .030))
        m.set(color=col, normal=m.bump(bm, .9, 1.0)); return m.m
    far = m.step(m.node("ShaderNodeVectorMath", 1, {"operation": "LENGTH"}, i0=p), 300, 900); big, mid, fine = m.noise(m.scalev(p, (1, .5, 1)), .55, 5), m.noise(p, 3.0, 5, .6), m.noise(p, 55, 3); sn = m.mix(m.step(mid, .25, .75), (.66, .73, .84), (.84, .87, .91)); dirt = m.math("MULTIPLY", m.step(m.math("ADD", d, m.math("MULTIPLY", mid, 1.2)), snow[1], snow[0]), m.step(m.math("ADD", mid, m.math("MULTIPLY", fine, .4)), .55, .85)) if snow[1] else 0.0
    if snow[1]: sn = m.mix(m.math("MULTIPLY", dirt, .55), sn, (.20, .185, .17))
    sm = m.step(m.math("ADD", nz, m.math("MULTIPLY", m.math("SUBTRACT", nf, .5), .5)), snow[2], snow[2] - .16); wood = m.math("MULTIPLY", far, m.step(m.noise(p, .008, 5), .42, .55)); sn = m.mix(wood, sn, (.10, .125, .12)); m.set(color=m.mix(sm, sn, rk), rough=m.mix(sm, .50, .95), spec=.4, normal=m.bump(m.math("ADD", m.math("ADD", m.math("MULTIPLY", big, .34), m.math("MULTIPLY", mid, .05)), m.math("ADD", m.math("MULTIPLY", fine, .0035), m.math("MULTIPLY", bm, sm))), .8, 1.0)); return m.m


def mountains(base, snowline=1.30, trees=0.0, c=(0, 0)):
    X, Y, Z = RS.mountains(); m = Mat("mtn", rough=.95, spec=.1); p = m.node("ShaderNodeTexCoord", 3); wn = m.xyz(m.nrm())[2]; _, _, z = m.xyz(p); nb, nf = m.noise(p, .0016, 6, .6), m.noise(p, .012, 6, .62); st = m.math("ADD", m.math("ADD", m.math("MULTIPLY", z, .020), m.math("MULTIPLY", m.xyz(p)[0], .0045)), m.math("MULTIPLY", nb, 9)); band = m.noise(m.node("ShaderNodeCombineXYZ", X=st), 1.0, 5, .7)
    q = m.mix(m.step(band, .35, .65), (.130, .120, .118), (.300, .262, .225)); q = m.mix(m.step(nf, .45, .75), q, (.092, .088, .092)); sn = m.math("ADD", m.math("ADD", m.math("MULTIPLY", wn, 1.05), m.math("MULTIPLY", z, .00036)), m.math("MULTIPLY", m.math("ADD", nf, m.math("MULTIPLY", band, .8)), .42)); q = m.mix(m.step(sn, snowline, snowline + .16), q, (.78, .80, .84)); fo = m.math("SUBTRACT", m.math("ADD", m.math("MULTIPLY", wn, 330), m.math("MULTIPLY", nf, 520)), m.math("ADD", z, trees))
    q = m.mix(m.step(fo, -90, 40), q, m.mix(m.noise(p, .05, 4), (.012, .022, .010), (.045, .060, .020))); m.set(color=q, normal=m.bump(m.math("ADD", nf, m.math("MULTIPLY", band, .7)), 1.0, 26)); o = mesh("mtn", np.stack([X, Y - 2300, Z], -1).reshape(-1, 3), grid(*X.shape), m.m)
    for j, (a, e) in enumerate(((0, 1.), (63, .82), (121, 1.1), (182, .9), (243, 1.02), (301, .85))): u = o if j == 0 else NW.dup(o); w = math.radians(a + 14); u.location = (c[0] - 2150 * math.sin(w), c[1] + 2150 * math.cos(w), base); u.rotation_euler = (0, 0, w); u.scale = (1, 1, e)


def asphalt(winter):
    m = Mat("road", spec=.45); uv = m.uv(); x, s, _ = m.xyz(uv); ax = m.math("ABSOLUTE", x); fine, mid, big = m.noise(uv, 95, 3, .7), m.noise(uv, 7, 4), m.noise(m.scalev(uv, (1, .12, 1)), .9, 4); c = m.mix(fine, (.045, .044, .045), (.165, .158, .152)); c = m.mix(m.step(big, .42, .70), c, m.mix(.45, c, (.15, .14, .135)))
    tr = m.math("ABSOLUTE", m.math("SUBTRACT", m.math("ABSOLUTE", m.math("SUBTRACT", ax, 2.1)), .80)); rub = m.math("MULTIPLY", m.step(tr, .30, .12), m.step(m.noise(m.scalev(uv, (6, .25, 1)), 1, 4), .30, .65)); c = m.mix(m.math("MULTIPLY", rub, .5), c, (.022, .022, .024)); worn = m.step(m.math("ADD", m.math("MULTIPLY", fine, .55), m.math("MULTIPLY", mid, .6)), .30, .50)
    e = m.step(m.math("ABSOLUTE", m.math("SUBTRACT", ax, 4.17)), .075, .062); c = m.mix(m.math("MULTIPLY", e, worn), c, (.66, .65, .62)); ce = m.step(m.math("ABSOLUTE", m.math("SUBTRACT", ax, .11)), .062, .050); c = m.mix(m.math("MULTIPLY", ce, worn), c, (.72, .40, .035)); ro = m.mix(rub, .80, .5); cr = m.step(m.node("ShaderNodeTexVoronoi", 0, {"feature": "DISTANCE_TO_EDGE"}, Vector=m.node("ShaderNodeVectorMath", props={"operation": "ADD"}, i0=m.scalev(uv, (.55, .28, 1)), i1=m.scalev(m.noise(uv, 1.7, 4, out=1), (.35, .35, 0))), Scale=1.0), .010, .004); c = m.mix(m.math("MULTIPLY", cr, .8), c, (.018, .018, .018))
    if winter: wet = m.step(mid, .35, .6); c = m.mix(m.math("MULTIPLY", wet, .55), c, (.030, .031, .034)); ro = m.mix(wet, ro, .22); sn = m.step(m.math("ADD", m.math("ADD", m.math("MULTIPLY", m.noise(m.scalev(uv, (1, .22, 1)), 1.1, 6, .65), 1.0), m.math("MULTIPLY", m.step(ax, 3.0, 4.9), .42)), m.math("MULTIPLY", m.step(tr, .50, .15), -.10)), .60, .74); c = m.mix(m.math("MULTIPLY", sn, .93), c, (.80, .84, .90)); ro = m.mix(sn, ro, .6)
    m.set(color=c, rough=ro, normal=m.bump(fine, .45, .010)); return m.m


def noise4(m, v, t, scale, detail=4.0, rough=.55, flow=1.0): n = m.t.nodes.new("ShaderNodeTexNoise"); n.noise_dimensions = "4D"; m.put(n.inputs["Vector"], v); m.put(n.inputs["W"], m.math("MULTIPLY", t, flow)); m.put(n.inputs["Scale"], scale); m.put(n.inputs["Detail"], detail); m.put(n.inputs["Roughness"], rough); return n.outputs[0]
def water(deep=(.004, .022, .026)):
    w = Mat("water", color=deep, rough=.045, spec=.55, ior=1.33); p = w.pos(); tv = w.t.nodes.new("ShaderNodeValue"); t = tv.outputs[0]; fo = w.attr("foam"); far = w.attr("far"); n1, n2 = w.noise(p, 3.2, 6, .68), w.noise(p, 17, 4, .65); lace = w.math("ADD", w.math("MULTIPLY", n1, .68), w.math("MULTIPLY", n2, .32)); k = w.step(w.math("ADD", fo, w.math("MULTIPLY", w.math("SUBTRACT", lace, .5), 1.9)), .42, .78); k = w.math("MULTIPLY", k, w.step(fo, .02, .12)); aer = w.math("MULTIPLY", fo, .55); near = w.math("SUBTRACT", 1.0, far)
    bump = w.math("ADD", w.math("ADD", w.math("MULTIPLY", noise4(w, w.scalev(p, (1, .55, 1)), t, 3.1, 5, flow=.9), .10), w.math("MULTIPLY", noise4(w, p, t, 11, 3, flow=2.0), .022)), w.math("MULTIPLY", w.math("MULTIPLY", k, lace), .10)); big = w.math("ADD", w.math("MULTIPLY", noise4(w, w.scalev(p, (1, .5, 1)), t, .55, 6, .6, .5), .55), w.math("MULTIPLY", noise4(w, p, t, .11, 3, .5, .2), .9)); h = w.math("ADD", w.math("MULTIPLY", bump, w.math("ADD", .25, w.math("MULTIPLY", near, .75))), w.math("MULTIPLY", big, w.math("MULTIPLY", far, .55)))
    w.set(color=w.mix(k, w.mix(aer, deep, (.07, .26, .27)), (.80, .84, .86)), rough=w.mix(k, w.mix(far, .045, .10), .75), normal=w.bump(h, .5, 1.0)); return w.m, tv


WORDS = dict(bike=[("ROAD.", 5.00, 8.0, 8.4), ("ONE", 5.42, 8.0, 6.8)], truck=[("RIDE.", 4.10, 7.5, 6.4), ("EVERY", 4.58, 7.5, 7.0)])      # the first word lies farther away, so the two read from the top of the picture down
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "motokloz-road", "VendSans-700.ttf")


class Loc:
    def __init__(s, k):
        L = s.L = LEGS[k]; s.k, s.kind = k, L.kind; s.sun = sunlight(L.kind)
        sky = f"{CACHE}/sky_{s.kind}.exr"
        if not os.path.exists(sky): bake_sky(sky, math.atan2(s.sun[0], s.sun[1]), math.asin(s.sun[2]), s.kind)
        w = bpy.data.worlds.new("w"); bpy.context.scene.world = w; w.use_nodes = True; nt = w.node_tree; s.bg = next(n for n in nt.nodes if n.type == "BACKGROUND"); t = nt.nodes.new("ShaderNodeTexEnvironment"); t.image = bpy.data.images.load(sky); nt.links.new(t.outputs[0], s.bg.inputs[0]); w.cycles.sampling_method = "MANUAL"; w.cycles.sample_map_resolution = 512; l = s.lamp = bpy.data.lights.new("sun", "SUN"); l.energy, l.color = SUN[s.kind]; l.angle = math.radians(.6); o = bpy.data.objects.new("sun", l); bpy.context.scene.collection.objects.link(o); o.rotation_euler = (-Vec(s.sun)).to_track_quat("-Z", "Y").to_euler()
        s.now = []; s.keep = {}; s.r = np.random.default_rng(20 + k); s.sight(); s.land(); getattr(s, "at_" + s.kind)(); s.trails(); s.paint(WORDS.get(s.kind, ()))
        for o in bpy.data.objects:          # the master plants stand at the centre of the scene: only their copies may be seen
            if o.parent is None and o.name.split(".")[0] in {f"{n}{i}" for n in ("con", "asp", "gr") for i in range(3)}: o.hide_render = True; s.masters = getattr(s, "masters", 0) + 1
        print("HIDDEN MASTERS", getattr(s, "masters", 0), flush=True)
    # ---- what must stay clear: the driven line, the cameras, and the lines of sight
    def sight(s):
        C = []
        for sh in S.SHOTS:
            if sh.card or sh.mode == "final": continue
            for t in np.arange(0, sh.dur, .08):
                q = float(sh.q(t)); J = [j for j, tj in sh.jolt if j < 5]
                if s.k != S.leg_at(q) and s.k not in [j + d for j in J for d in (0, 1)]: continue
                v = to_local(s.L, pose(q).p)
                for f in ("wide", "phone"): p = to_local(s.L, S.camera(sh, sh.t0 + t, f)[0]); C.append(p + (v - p) * np.linspace(0, 1, 14)[:, None])
        C = np.concatenate(C) if C else np.zeros((1, 3)) + 1e6; z = s.L.ground(C[:, 0], C[:, 1]); C = C[C[:, 2] - z < 17]; s.clear = cKDTree(C[:, :2]) if len(C) else cKDTree([[1e6, 1e6]]); s.line = cKDTree(np.column_stack([s.L.x, s.L.y])[::20])
    def free(s, x, y, h, keep, road=0.0):
        p = np.column_stack([x, y]); ok = (s.clear.query(p)[0] > 1.6 + .17 * h) & (s.line.query(p)[0] > keep)
        if road and s.L.road is not None: ok &= np.abs(s.L.lateral(x, y)) > road
        return ok
    def land(s):
        L = s.L; P = np.column_stack([L.x, L.y]); 
        if s.kind == "rv": P = np.r_[P, [S.CEN[:2] - 46, S.CEN[:2] + 46]]
        if s.kind == "sled": P = np.r_[P, [[L.x[-1], S.YE + 20]]]
        if s.kind == "ski": P = np.r_[np.array([[S.xe - 30, S.ye - 25], [S.xe + 30, S.ye + 40], [-40, -45], [40, 10]]), P[L.t > S.TS]]
        m = dict(bike=16, car=18, sled=16, ski=5, truck=14, rv=4)[s.kind]; lo, hi = P.min(0) - m, P.max(0) + m; st = max(.30, math.sqrt(np.prod(hi - lo) / 420000)); s.xs, s.ys = axis(lo[0], hi[0], st), axis(lo[1], hi[1], st); s.mid = (lo + hi) / 2; X, Y = np.meshgrid(s.xs, s.ys, indexing="ij"); Z = L.ground(X.ravel(), Y.ravel()).reshape(X.shape); q = np.hypot(X - s.mid[0], Y - s.mid[1]); far = ss(1500, 3000, q); Z = Z * (1 - far) + far * np.minimum(Z, -40); Z = np.where(Z > 0, Z * (1 - dict(bike=.45, rv=.55, truck=.35).get(s.kind, 0) * ss(150, 600, q)), Z)
        if s.kind in ("bike", "ski"):      # break the steep faces into ledges and buttresses
            gx, gy = np.gradient(Z, s.xs, s.ys); pp = np.column_stack([X.ravel(), Y.ravel()]); c = np.minimum(s.clear.query(pp)[0], s.line.query(pp)[0] if s.kind == "bike" else 99).reshape(X.shape); k = ss(.35, .95, np.hypot(gx, gy)) * ss(7, 16, c) * ss(1200, 500, q); rdg = sum(a * (1 - 2 * np.abs(vnoise(X / l + 3 * i, Y / l + 7 * i))) for i, (l, a) in enumerate(((31, 3.4), (13, 1.9), (5.5, .9), (2.3, .42)))); z1 = Z + k * rdg; h = 4.6; u = z1 / h + 1.6 * vnoise(X / 37, Y / 37) + .7 * vnoise(X / 13 + 5, Y / 13) + .25 * vnoise(X / 5, Y / 5); fl = np.floor(u); Z = z1 + k * (.75 if s.kind == 'bike' else .42 * ss(-.5, .4, vnoise(X / 41 + 3, Y / 41))) * ((fl + ss(.30, .62, u - fl)) - u) * h
        d = np.abs(L.lateral(X.ravel(), Y.ravel())).reshape(X.shape) if L.road is not None else s.line.query(np.column_stack([X.ravel(), Y.ravel()]))[0].reshape(X.shape)
        if s.kind in ("bike", "car"): Z = Z - .10 * ss(5.1, 4.7, d)
        if s.kind in ("truck", "ski"): a, b = (X, Y) if s.kind == "truck" else (math.cos(S.ce) * (X - S.xe) + math.sin(S.ce) * (Y - S.ye), -math.sin(S.ce) * (X - S.xe) + math.cos(S.ce) * (Y - S.ye)); Z = Z - .10 * ss(4.9, 4.4, np.abs(a)) * ss(-9.5, -9, b) * ss(22.6, 21.6, b)
        if s.kind == "rv": d = np.minimum(np.hypot(X - S.CEN[0], Y - S.CEN[1]) - 34, 400)
        rut = np.exp(-((d - 1.1) / .34) ** 2) * .75 if s.kind == "truck" else 0 * d; s.hz = RegularGridInterpolator((s.xs, s.ys), Z, bounds_error=False, fill_value=-50); s.Z, s.d, s.rut = Z, d, rut; s.grid = (X, Y, Z)
    def ground(s, mat): X, Y, Z = s.grid; s.soil = mesh("land", np.stack([X, Y, Z], -1).reshape(-1, 3), grid(*X.shape), mat, attr={"d": np.minimum(s.d, 500).ravel(), "rut": s.rut.ravel()}); s.h = lambda x, y: s.hz(np.column_stack([np.ravel(x), np.ravel(y)])).reshape(np.shape(x))
    def road(s, winter):
        R, T = s.L.road, s.L.rt; n = np.column_stack([T[:, 1], -T[:, 0]]); d = np.linspace(-4.95, 4.95, 31); z = .004 - .09 * ss(4.72, 4.95, np.abs(d)); u = np.r_[0, np.cumsum(np.hypot(*np.diff(R, axis=0).T))]; P = R[:, None] + n[:, None] * d[None, :, None]; mesh("road", np.concatenate([P, np.broadcast_to(z, (len(R), 31))[..., None]], -1).reshape(-1, 3), grid(len(R), 31), asphalt(winter), uv=np.stack(np.broadcast_arrays(d[None], u[:, None]), -1).reshape(-1, 2)); s.n = n
    def put(s, name, kids, x, y, h, **k): NW.r = s.r; NW.put(name, [NW.dup(o) for o in kids], x, y, h, s.h, **k)
    def band(s, n, lo, hi, p=1.7):
        """random places between lo and hi metres either side of the driven line"""
        L = s.L; i = s.r.integers(0, len(L.t), n); a = s.r.uniform(0, 6.283, n); q = lo + (hi - lo) * s.r.random(n) ** p; return L.x[i] + q * np.cos(a), L.y[i] + q * np.sin(a)
    def forest(s, P, near, far, keep, road, hi=(8, 17), zmin=-1e6, gold=0, clump=-.35, rn=75, rf=900):
        near = int(near * 1.35); x, y = s.band(near, keep, rn, 1.3); h = s.r.uniform(*hi, near); q = s.free(x, y, h, keep, road) & (fbm(x / 40, y / 40, 2) > clump - .2); s.put("tn", P["con"][:2], x[q], y[q], h[q], zmin=zmin, steep=1.0); x, y = s.band(far, rn * .8, rf, 1.0); h = s.r.uniform(hi[0], hi[1] * 1.3, far); q = s.free(x, y, h, max(keep, .6 * rn), road) & (fbm(x / 90, y / 90, 3) > clump); s.put("tf", [P["con"][2]], x[q], y[q], h[q], zmin=zmin, steep=1.1)
        if gold: x, y = s.band(gold, keep, rn, 1.2); h = s.r.uniform(7, 13.5, gold); q = s.free(x, y, h, keep, road) & (fbm(x / 26 + 5, y / 26, 2) > -.05); s.put("an", P["asp"][:2], x[q], y[q], h[q], tilt=.05, zmin=zmin, steep=.9); n = gold * 6; x, y = s.band(n, rn * .8, rf * .8, 1.0); h = s.r.uniform(8, 15, n); q = s.free(x, y, h, keep, road) & (fbm(x / 70 + 5, y / 70, 2) > .12); s.put("af", [P["asp"][2]], x[q], y[q], h[q], zmin=zmin, steep=.9)
    def stones(s, x, y, size, col=(.20, .18, .16), name="stone", sink=.25):
        kids = []; m = Mat(name, rough=.95, spec=.15); p = m.node("ShaderNodeTexCoord", 3); rn = m.t.nodes.new("ShaderNodeObjectInfo").outputs["Random"]; m.set(color=m.mix(rn, tuple(.6 * c for c in col), tuple(1.55 * c for c in col)), normal=m.bump(m.noise(p, 9, 4), .6, .05))
        import bmesh
        for j in range(4): b = bmesh.new(); bmesh.ops.create_icosphere(b, subdivisions=2, radius=.5); v = np.array([q.co for q in b.verts]); f = np.array([[q.index for q in e.verts] for e in b.faces]); b.free(); q = np.random.default_rng(j); v = v * (1 + .30 * vnoise(v[:, 0] * 2.3 + 9 * j, v[:, 1] * 2.3 + v[:, 2] * 1.7)[:, None]) * q.uniform([.8, .6, .45], [1.3, 1, .8]); kids.append(mesh(f"{name}{j}", v, f, m.m, smooth=False))
        NW.r = s.r; NW.put(name + "s", kids, x, y, size, s.h, sink=sink, tilt=.5)
    def turf(s, x, y, lo=.7, hi=1.3, green=0.0, **k):
        ok = s.clear.query(np.column_stack([x, y]))[0] > 1.5; x, y = x[ok], y[ok]      # no blades in front of the lens
        if not hasattr(s, "gk"):
            s.gk = NW.grass()
            if green: n = s.gk[0].data.materials[0].node_tree; [setattr(i.inputs[j], "default_value", (c[0] * (1 - green) + .11 * green, c[1] * (1 - green) + .17 * green, c[2] * (1 - green) + .035 * green, 1)) for i in n.nodes if i.type == "MIX" for j in (6, 7) for c in [tuple(i.inputs[j].default_value)] if not i.inputs[j].is_linked]
        s.put("grass", s.gk, x, y, s.r.uniform(lo, hi, len(x)), tilt=.12, steep=1.0, **k)
    def ramp(s):
        q = np.linspace(-9.3, 22, 90); w = np.linspace(-4.8, 4.8, 13); Q, W = np.meshgrid(q, w, indexing="ij"); z = np.clip(.115 * (Q + 1) - .35, -1.5, 2.3) + .004 - .12 * ss(4.72, 4.8, np.abs(W)); X, Y = (W, Q) if s.kind == "truck" else (S.xe - math.sin(S.ce) * Q + math.cos(S.ce) * W, S.ye + math.cos(S.ce) * Q + math.sin(S.ce) * W)
        m = Mat("concrete", rough=.85, spec=.3); uv = m.uv(); a, b, _ = m.xyz(uv); n, f = m.noise(uv, .9, 6, .65), m.noise(uv, 60, 3); c = m.mix(n, (.15, .147, .138), (.31, .30, .28)); gr = m.step(m.math("ABSOLUTE", m.math("SUBTRACT", m.math("MODULO", m.math("ADD", b, 100), .16), .08)), .05, .075); sl = m.step(m.math("ABSOLUTE", m.math("SUBTRACT", m.math("MODULO", m.math("ADD", b, 101.5), 4.0), 2.0)), .03, .015); wet = m.step(m.math("ADD", m.xyz(m.pos())[2], m.math("MULTIPLY", n, .5)), 1.1, .35); c = m.mix(m.math("MULTIPLY", sl, .8), c, (.03, .03, .03)); c = m.mix(m.math("MULTIPLY", wet, .72), c, (.055, .058, .050)); m.set(color=c, rough=m.mix(wet, .85, .22), normal=m.bump(m.math("ADD", m.math("MULTIPLY", gr, 1.0), m.math("MULTIPLY", f, .35)), .5, .010)); mesh("ramp", np.stack([X, Y, z], -1).reshape(-1, 3), grid(*Q.shape), m.m, uv=np.column_stack([W.ravel(), Q.ravel()]))

    # ---- the places
    def at_bike(s):
        s.ground(terrain("canyon", (.215, .150, .050), (.105, .105, .032), (.30, .215, .085), (.085, .062, .028), grav=(6.0, 7.6))); s.road(False); mountains(-210, c=s.mid); P = NW.plants(); R, n, T = s.L.road, s.n, s.L.rt; m = len(R); galv = Mat("galv", color=(.40, .41, .43), rough=.42, metal=.9).m; prof = np.array([(0, .46), (.03, .475), (.035, .51), (.0, .545), (-.045, .56), (-.05, .60), (-.045, .64), (0, .655), (.035, .69), (.03, .725), (0, .74)])
        mesh("rail", np.stack([np.column_stack([R + n * (5.45 + a), np.full(m, h - .05)]) for a, h in prof], 1).reshape(-1, 3), grid(m, len(prof)), galv); j = np.arange(0, m, 4); ya = np.arctan2(-T[j, 0], T[j, 1]); gp = rbox("gpost", (.15, .15, 1.0), (0, 0, 0), Mat("wood", color=(.15, .12, .09), rough=.9).m, .01); scatter("gposts", gp, np.column_stack([R[j] + n[j] * 5.62, 0 * j + .15]), 1.0, ya); w = rbox("mpost", (.10, .10, 1.0), (0, 0, 0), Mat("mark", color=(.72, .70, .66), rough=.5).m, .02); j = np.arange(0, m, 14); ya = np.arctan2(-T[j, 0], T[j, 1]); scatter("mposts", w, np.column_stack([R[j] - n[j] * 5.3, 0 * j + .40]), 1.0, ya)
        rd = Mat("refl", color=(.9, .25, .01), emit=(1, .3, .02), power=.4).m; scatter("mrefl", rbox("mr", (.11, .11, .14), (0, 0, 0), rd, .01), np.column_stack([R[j] - n[j] * 5.3, 0 * j + .74]), 1.0, ya); x, y = s.band(60000, 4, 42); q = np.abs(s.L.lateral(x, y)) > 6.4; s.turf(x[q], y[q], zmin=-16); x, y = s.band(9000, 4, 26); d = np.abs(s.L.lateral(x, y)); q = d > 5.0; s.stones(x[q], y[q], (s.r.gamma(1.6, .05, len(x)) + .02)[q] * np.where(d[q] > 9, 3.0, 1.0), (.27, .215, .165)); s.forest(P, 2200, 60000, 17, 15, zmin=-75, gold=420, clump=-.30)
    def snowy(s, P):
        m = Mat("snowneedles"); c = m.attr("c"); p = m.node("ShaderNodeTexCoord", 3); rn = m.t.nodes.new("ShaderNodeObjectInfo").outputs["Random"]; k = m.step(m.math("ADD", m.math("ADD", m.noise(p, 11, 4, .65), m.math("MULTIPLY", c, .34)), m.math("MULTIPLY", rn, .10)), .66, .86); m.leafy(m.mix(k, m.mix(c, (.010, .018, .010), (.040, .062, .030)), (.80, .85, .92)), .22, .55)
        for o in P["con"]: o.data.materials[0] = m.m
    def at_car(s):
        s.ground(terrain("alpine", 0, 0, 0, 0, rock=((.075, .070, .070), (.235, .215, .200), (.05, .05, .055)), snow=(5.2, 7.4, .60))); s.road(True); mountains(-260, 1.05, 260, c=s.mid); P = NW.plants(); s.snowy(P); R, n, T = s.L.road, s.n, s.L.rt; j = np.arange(0, len(R), 12); j = j[np.hypot(R[j, 0] - s.L.x[-1], R[j, 1] - s.L.y[-1]) > 13]; pl = rbox("pole", (.07, .07, 2.6), (0, 0, 0), Mat("pole", color=(.80, .16, .012), rough=.5).m, .03); q = np.concatenate([np.column_stack([R[j] + n[j] * 6.1 * e, 0 * j + 1.75]) for e in (-1, 1)]); scatter("poles", pl, q, 1.0, 0 * q[:, 0]); bn = rbox("bandp", (.076, .076, .22), (0, 0, 0), Mat("bnd", color=(.85, .86, .88), rough=.4).m, .03); scatter("bands", bn, q + [0, 0, .85], 1.0, 0 * q[:, 0])
        s.forest(P, 3800, 60000, 10, 9.5, (6, 16), clump=-.45); x, y = s.band(2600, 6, 40); d = np.abs(s.L.lateral(x, y)); q = d > 5.3; s.stones(x[q], y[q], s.r.gamma(1.4, .09, len(x))[q] + .04, (.80, .84, .90), "clod", .3); x, y = s.band(260, 12, 90); q = s.free(x, y, 3, 10, 10); s.stones(x[q], y[q], s.r.uniform(.8, 3.2, len(x))[q], (.13, .12, .115), "boulder", .30)
    def at_sled(s):
        s.ground(terrain("powder", 0, 0, 0, 0, rock=((.075, .070, .070), (.235, .215, .200), (.05, .05, .055)), snow=(0, 0, .56))); w, tv = water(); s.now.append(tv); a = axis(-60, 60, 8.0, 9000, 1.1, 400); z = -float(-(LEGS[3].off[2] - s.L.off[2])); X, Y = np.meshgrid(a, a + S.YE + 200, indexing="ij"); mesh("lake", np.stack([X, Y, 0 * X + z], -1).reshape(-1, 3), grid(*X.shape), w, attr={"foam": 0 * X.ravel(), "far": 0 * X.ravel() + 1}); mountains(z - 20, 1.18, 120, c=(0, S.YE)); P = NW.plants(); s.snowy(P)
        s.forest(P, 3600, 30000, 12, 0, (6, 15), clump=-.50, rn=75, rf=520, zmin=-75); x, y = s.band(2200, 3.5, 40); q = y < S.YE - 6; s.stones(x[q], y[q], s.r.gamma(1.3, .07, len(x))[q] + .03, (.80, .84, .90), "clod", .3); c = S.pose(at("C", 8.599)); u = to_local(s.L, c.p + c.R @ [.95, 1.3, -.1]); s.stones(np.array([u[0], u[0] + .9, u[0] + 1.3]), np.array([u[1] + .5, u[1] - .6, u[1] + 1.3]), np.array([1.5, .9, 1.9]), (.13, .12, .115), "boulder", .25)
    def at_ski(s):
        s.ground(terrain("shore", (.150, .125, .040), (.075, .090, .028), (.20, .155, .060), (.060, .048, .022), beach=1.2, steep0=(.70, .48), gcol=((.085, .075, .062), (.205, .185, .155)))); s.ramp(); s.sea = True; w, tv = water(); s.wm = w; s.now.append(tv); mountains(-30, c=s.mid); P = NW.plants(); n = 90000; a = s.r.uniform(0, 6.283, n); q = 1500 * s.r.random(n) ** .6; x, y = s.mid[0] + q * np.cos(a), s.mid[1] + q * np.sin(a); h = s.r.uniform(9, 23, n); k = s.free(x, y, h, 30) & (fbm(x / 110, y / 110, 3) > -.55) & (y > -2000); s.put("shore", [P["con"][2]], x[k], y[k], h[k], zmin=2.0, steep=1.3)
        n = 9000; a = s.r.uniform(0, 6.283, n); q = 30 + 260 * s.r.random(n) ** .8; x, y = S.xe + q * np.cos(a), S.ye + q * np.sin(a); h = s.r.uniform(8, 17, n); k = s.free(x, y, h, 14) & (fbm(x / 50, y / 50, 2) > -.4); s.put("shn", P["con"][:2], x[k], y[k], h[k], zmin=2.2, steep=1.2); n = 16000; a = s.r.uniform(0, 6.283, n); q = 20 + 900 * s.r.random(n) ** .8; x, y = s.mid[0] + q * np.cos(a), s.mid[1] + q * np.sin(a); h = s.r.uniform(8, 15, n); z = s.h(x, y); k = s.free(x, y, h, 14) & (z < 30) & (fbm(x / 70 + 5, y / 70, 2) > .0); s.put("gold", [P["asp"][2]], x[k], y[k], h[k], zmin=1.9); x, y = S.xe + s.r.normal(0, 16, 9000), S.ye + s.r.normal(0, 9, 9000); z = s.h(x, y); w_ = np.abs(math.cos(S.ce) * (x - S.xe) + math.sin(S.ce) * (y - S.ye)); k = (w_ > 5.0) & (z > -1.2) & (z < 3.4); s.stones(x[k], y[k], (s.r.gamma(1.5, .10, len(x)) + .05)[k], (.21, .195, .175)); s.turf(*(lambda a, b: (a[s.h(a, b) > 2.3], b[s.h(a, b) > 2.3]))(S.xe + s.r.normal(0, 26, 26000), S.ye + s.r.normal(10, 18, 26000)), green=.45, zmin=2.3)
    def lake(s, lv):
        w, tv = water(); s.now.append(tv); a = axis(-80, 80, 2.0, 9000, 1.08, 400); c = s.mid if s.kind == "rv" else (0, -40); X, Y = np.meshgrid(a + c[0], a + c[1], indexing="ij"); q = np.hypot(X - c[0], Y - c[1]); mesh("lake", np.stack([X, Y, 0 * X + lv], -1).reshape(-1, 3), grid(*X.shape), w, attr={"foam": 0 * X.ravel(), "far": ss(20, 220, q).ravel()})
    def at_truck(s):
        s.ground(terrain("woods", (.090, .080, .028), (.050, .062, .020), (.135, .105, .045), (.050, .036, .018), grav=(3.7, 5.6), gcol=((.155, .118, .078), (.350, .275, .190)), beach=1.2)); s.ramp(); s.lake(0.0); mountains(-40, c=s.mid); P = NW.plants(); s.forest(P, 3200, 42000, 12, 11, (8, 18), zmin=1.7, gold=900, clump=-.45, rn=80, rf=900)
        x, y = s.band(70000, 2, 34, 1.3); d = np.abs(s.L.lateral(x, y)); q = d > 4.5 + .8 * s.r.random(len(x)); s.turf(x[q], y[q], .6, 1.35, .55, zmin=2.0); x, y = s.band(26000, 0, 9, 1.0); d = np.abs(s.L.lateral(x, y)); ok = (np.abs(d - 1.1) > .40) & (d < 7) & (y > 22); s.stones(x[ok], y[ok], (s.r.gamma(1.5, .016, len(x)) + .012)[ok] * np.where(d[ok] > 3.6, 2.2, 1), (.27, .215, .16))
    def at_rv(s):
        s.ground(terrain("point", (.120, .095, .032), (.065, .070, .024), (.175, .130, .055), (.050, .038, .018), grav=(6, 12), gcol=((.085, .075, .066), (.235, .212, .188)), beach=-.1)); s.lake(-1.3); mountains(-60, c=s.mid); P = NW.plants(); C = S.CEN; n = 4200; a = s.r.uniform(0, 6.283, n); q = 47 + 90 * s.r.random(n); x, y = C[0] + q * np.cos(a), C[1] + q * np.sin(a); h = s.r.uniform(8, 19, n); k = s.free(x, y, h, 16, 7) & (fbm(x / 40, y / 40, 2) > -.35); s.put("tn", P["con"][:2], x[k], y[k], h[k], zmin=-.8); n = 1300; a = s.r.uniform(0, 6.283, n); q = 45 + 60 * s.r.random(n); x, y = C[0] + q * np.cos(a), C[1] + q * np.sin(a); h = s.r.uniform(7, 13, n); k = s.free(x, y, h, 16, 7) & (fbm(x / 26 + 5, y / 26, 2) > .05); s.put("an", P["asp"][:2], x[k], y[k], h[k], zmin=-.8)
        n = 50000; a = s.r.uniform(0, 6.283, n); q = 120 + 1100 * s.r.random(n) ** .8; x, y = C[0] + q * np.cos(a), C[1] + q * np.sin(a); h = s.r.uniform(10, 23, n); k = fbm(x / 110, y / 110, 3) > -.45; s.put("tf", [P["con"][2]], x[k], y[k], h[k], zmin=-.6, steep=1.1); n = 30000; a = s.r.uniform(0, 6.283, n); q = 34 + 40 * s.r.random(n); x, y = C[0] + q * np.cos(a), C[1] + q * np.sin(a); k = (q > 38 + 5 * vnoise(x / 6, y / 6)) & (np.abs(s.L.lateral(x, y)) > 5.5); s.turf(x[k], y[k], .6, 1.3, .25, zmin=-1.0); n = 60000; a = s.r.uniform(0, 6.283, n); q = 40 * np.sqrt(s.r.random(n)); x, y = C[0] + q * np.cos(a), C[1] + q * np.sin(a); s.stones(x, y, s.r.gamma(1.4, .016, n) + .010, (.20, .185, .165))

    def paint(s, lines):
        """words painted on the road, long in the direction of travel like real road markings: (word, moment the vehicle reaches its middle, length, width)"""
        if not lines: return
        from PIL import Image, ImageDraw, ImageFont
        R = np.asarray(s.L.road, float)[:, :2]; u = np.r_[0, np.cumsum(np.hypot(*np.diff(R, axis=0).T))]; tr = cKDTree(R)
        for a, (w, t, ln, wd) in enumerate(lines):
            f = ImageFont.truetype(FONT, 400); b = f.getbbox(w); im = Image.new("L", (b[2] - b[0] + 40, b[3] - b[1] + 40), 0); ImageDraw.Draw(im).text((20 - b[0], 20 - b[1]), w, font=f, fill=255); p = f"{CACHE}/word_{s.kind}_{a}.png"; im.save(f"{p[:-4]}.{os.getpid()}.png"); os.replace(f"{p[:-4]}.{os.getpid()}.png", p); o = pose(s.L.g0 + t, s.k); u0 = u[tr.query(to_local(s.L, o.p)[:2])[1]]
            v, d = np.linspace(-ln / 2, ln / 2, 90), np.linspace(-wd / 2, wd / 2, 60); c = np.column_stack([np.interp(u0 + v, u, R[:, j]) for j in (0, 1)]); T = np.gradient(c, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); n = np.column_stack([T[:, 1], -T[:, 0]]); P = c[:, None] + n[:, None] * d[None, :, None]; z = .004 * np.ones(P.shape[:2]) if s.kind == "bike" else s.hz(P.reshape(-1, 2)).reshape(P.shape[:2])
            m = Mat(f"word{a}", rough=.62, spec=.3); uv = m.uv(); x = m.t.nodes.new("ShaderNodeTexImage"); x.image = bpy.data.images.load(p); x.image.colorspace_settings.name = "Non-Color"; x.extension = "CLIP"; m.t.links.new(uv, x.inputs[0]); q = m.pos(); wear = m.step(m.math("ADD", m.math("MULTIPLY", m.noise(q, 2.2, 5, .7), .55), m.math("MULTIPLY", m.noise(q, 46, 3, .7), .45)), .36, .47); m.set(color=m.mix(m.noise(q, 7, 4), (.52, .51, .48), (.80, .79, .75))); al = m.math("MULTIPLY", m.math("MULTIPLY", x.outputs[0], wear), .94 if s.kind == "bike" else .82)
            m.t.links.new(m.node("ShaderNodeMixShader", i0=al, i1=m.node("ShaderNodeBsdfTransparent"), i2=m.b.outputs[0]), m.out.inputs[0]); U = np.stack(np.broadcast_arrays((d / wd + .5)[None], (v / ln + .5)[:, None]), -1); mesh(f"word{a}", np.concatenate([P, (z + .008)[..., None]], -1).reshape(-1, 3), grid(90, 60), m.m, uv=U.reshape(-1, 2))

    # ---- marks left on the ground, appearing as they are made
    def trails(s):
        col, wid, al = dict(bike=((.010, .010, .011), .15, .9), car=((.012, .012, .013), .25, .85), sled=((.60, .68, .80), .50, .9), ski=(None, 0, 0), truck=((.105, .080, .055), .30, .62), rv=((.050, .043, .037), .30, .70))[s.kind]
        if col is None: return
        m = Mat("trail", color=col, rough=.8 if s.kind != "sled" else .55); uv = m.uv(); u, b, _ = m.xyz(uv); tv = m.t.nodes.new("ShaderNodeValue"); s.now.append(tv); e = m.step(m.math("ABSOLUTE", u), 1.0, .72); n = m.noise(m.pos(), 34, 3); a = m.math("MULTIPLY", m.math("MULTIPLY", e, m.attr("m")), m.math("MULTIPLY", m.step(m.math("SUBTRACT", tv.outputs[0], b), 0.0, .012), m.step(m.math("ADD", n, m.math("MULTIPLY", m.attr("m"), .5)), .35, .62)))
        if s.kind == "sled": h = m.math("ADD", m.step(m.math("ABSOLUTE", u), .55, .95), m.math("MULTIPLY", m.math("SINE", m.math("MULTIPLY", m.attr("l"), 42)), .22)); m.set(normal=m.bump(h, 1.0, .10)); a = m.math("MULTIPLY", m.step(m.math("ABSOLUTE", u), 1.0, .80), m.math("MULTIPLY", m.attr("m"), m.step(m.math("SUBTRACT", tv.outputs[0], b), 0.0, .012)))
        m.t.links.new(m.node("ShaderNodeMixShader", i0=m.math("MULTIPLY", a, al), i1=m.node("ShaderNodeBsdfTransparent"), i2=m.b.outputs[0]), m.out.inputs[0]); L = s.L; j = 0
        def ribbon(p, t, k, w):
            nonlocal j; d = np.gradient(p, axis=0); ln = np.linalg.norm(d, axis=1, keepdims=True) + 1e-9; d = d / ln; n = np.column_stack([d[:, 1], -d[:, 0]]); l = np.cumsum(ln[:, 0]); V = []; U = []
            for e in np.linspace(-1, 1, 7): q = p + n * e * w / 2; z = s.hz(q); z = np.maximum(z, .004) if L.road is not None and s.kind in ("bike", "car") else z; V.append(np.column_stack([q, z + .012 + .002 * (j % 5)])); U.append(np.column_stack([0 * t + e, t]))
            ok = np.repeat((k[1:] > .02) | (k[:-1] > .02), 1); f = grid(7, len(p)).reshape(6, -1, 4)[:, ok].reshape(-1, 4); j += 1
            if ok.any(): mesh("trail", np.concatenate(V), f, m.m, uv=np.concatenate(U), attr={"m": np.tile(k, 7), "l": np.tile(l, 7)})
        t = np.arange(0, L.S + (.35 if s.kind == "rv" else 0), .012); O = [pose(L.g0 + x, s.k) for x in t]; sl = np.clip(np.abs([o.sl for o in O]) * 1.6 - .12, 0, 1); p = np.array([to_local(L, o.p)[:2] for o in O]); yaw = np.array([o.yaw - L.ang for o in O]); pt = lambda x, y: p + np.column_stack([np.cos(yaw) * x - np.sin(yaw) * (y - MID[s.kind]), np.sin(yaw) * x + np.cos(yaw) * (y - MID[s.kind])]); q = L.g0 + t
        if s.kind == "bike": ribbon(pt(*TOUCH["bike"][1]), q, ss(5.1, 5.5, t) * .9, wid); ribbon(pt(*TOUCH["bike"][0]), q, sl * ss(5.3, 5.0, t) * .3, wid)
        elif s.kind == "car": [ribbon(pt(x, y), q, np.maximum(sl, (1 - ss(1.5, 2.2, t)) * (y < 2)) * .95, wid) for x, y in TOUCH["car"]]
        elif s.kind == "sled": air = np.max([ss(a - .02, a + .02, t) * ss(b + .02, b - .02, t) for a, b in L.air], 0); lip = np.max([ss(a - .16, a - .12, t) * ss(b + .02, b - .02, t) for a, b in L.air], 0); [ribbon(pt(x, y), q, 1 - (lip if y > 1 else np.maximum(air, lip * (t > .5))), w) for x, y, w in ((0, .2, .52), (-.46, 2.3, .17), (.46, 2.3, .17))]
        else: [ribbon(pt(x, y), q, np.clip((.45 if s.kind == "truck" else .25) + sl, 0, 1) * (ss(20, 24, p[:, 1]) if s.kind == "truck" else 1), wid) for x, y in TOUCH[s.kind]]
        if s.kind == "rv":
            for M in S.MATES:
                t = np.arange(M.t0 + .2, M.t1 + .1, .012); O = [M.pose(x) for x in t]; sl = np.clip(np.abs([o.sl for o in O]) * 1.5 + .15, 0, 1); p = np.array([to_local(L, o.p)[:2] for o in O]); yaw = np.array([o.yaw - L.ang for o in O]); s_ = M.kind; c = [(0, 1.5)] if s_ == "ski" else TOUCH[s_]; [ribbon(p + np.column_stack([np.cos(yaw) * x - np.sin(yaw) * (y - MID[s_]), np.sin(yaw) * x + np.cos(yaw) * (y - MID[s_])]), L.g0 + t, sl, dict(ski=.8, bike=.16, sled=.2).get(s_, .27)) for x, y in c]

    # ---- per frame
    def update(s, i, q, eye, car, sh, t):
        for v in s.now: v.outputs[0].default_value = q
        s.hollow(sh, t, car)
        if s.k == 3: s.lakefield(q, eye, car)
        if s.k in (3, 4): s.spray(q, eye)
        if s.k == 0:
            if sh.k.get("night"):
                tau = t - sh.t0; on = float(ss(.92, .96, tau) * (1 - .55 * (ss(1.0, 1.03, tau) - ss(1.06, 1.09, tau)))); s.bg.inputs[1].default_value = .030; s.lamp.energy, s.lamp.color = .22, (.42, .60, 1.0)
                if "spot" not in s.keep: l = bpy.data.lights.new("spot", "SPOT"); l.color = (1, .93, .82); l.spot_size = math.radians(74); l.spot_blend = .7; l.shadow_soft_size = .05; o = bpy.data.objects.new("spot", l); bpy.context.scene.collection.objects.link(o); s.keep["spot"] = o; s.hl = [(n.inputs["Emission Strength"], n.inputs["Emission Strength"].default_value) for M in bpy.data.materials if M.name.startswith(("hl", "drl")) and M.use_nodes for n in M.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]
                o = s.keep["spot"]; P = pose(q); h = Rz(-s.L.ang) @ P.R; o.location = Vec(to_local(s.L, P.p) + h @ np.array([0, 1.86 - MID["bike"], .98])); o.rotation_euler = Vec(h @ np.array([0, 1, -.10])).to_track_quat("-Z", "Y").to_euler(); o.data.energy = 420 * on; [setattr(n, "default_value", e * on * 1.5) for n, e in s.hl]
            elif "spot" in s.keep and s.keep["spot"].data.energy >= 0 and s.bg.inputs[1].default_value < .5: s.keep["spot"].data.energy = 0; s.bg.inputs[1].default_value = 1.0; s.lamp.energy, s.lamp.color = SUN["bike"]; [setattr(n, "default_value", e) for n, e in s.hl]
    def hollow(s, sh, t, car):
        """while the land round the vehicle is wire, the real ground there drops out of the way, so snow or earth never cuts into a vehicle that is meant to be whole"""
        J = S.jolt_at(sh, t - sh.t0); R = 0.0
        if J and hasattr(s, "soil"):
            j, a = J; R = .62 * 1.1 * math.exp(min(max(a - .02, 0) * S.WAVE, 4.0)) * (a > .04) if s.k == j else 14.0 if s.k == j + 1 and a < 1.05 + S.WAIT else 0.0
        if R == getattr(s, "sunk", 0.0): return
        m = s.soil.data
        if not hasattr(s, "co0"): s.co0 = np.empty(3 * len(m.vertices), np.float32); m.vertices.foreach_get("co", s.co0)
        c = s.co0.reshape(-1, 3).copy(); d = np.hypot(c[:, 0] - car[0], c[:, 1] - car[1]); k = d < R; c[k, 2] -= 7.0; m.vertices.foreach_set("co", c.ravel()); m.update(); s.sunk = R
    def swap(s, n, o):
        if n in s.keep: a = s.keep.pop(n); d = a.data; bpy.data.objects.remove(a); (bpy.data.meshes if n == "near" else bpy.data.pointclouds).remove(d)
        if o: s.keep[n] = o
    def lakefield(s, q, eye, car):
        """the whole lake, finest between the camera and the jet ski, with waves, wake and foam"""
        L = s.L; u = q - L.g0; f = .55 if u > S.TS - .5 else .9; c = np.array(eye[:2]) * (1 - f) + np.array(car[:2]) * f; e = np.sinh(np.linspace(-1, 1, 681) * 9.2) / math.sinh(9.2) * 9000; lo = .075; e = np.sign(e) * np.maximum(np.abs(e), lo * np.abs(np.arange(-340, 341))); X, Y = np.meshgrid(c[0] + e, c[1] + e, indexing="ij"); sp = np.gradient(e); D = np.maximum(*np.meshgrid(sp, sp, indexing="ij")); z = 0 * X; t = u
        for l, a, d, h in zip(SP._L, SP._A, SP._D, SP._F):
            k = 2 * np.pi / l; w = ss(l / 3, l / 9, D)
            if (w > 0).any(): m = np.nonzero((w > 0).any(1))[0]; n = np.nonzero((w > 0).any(0))[0]; I = np.ix_(m, n); ph = k * (X[I] * np.sin(d) + Y[I] * np.cos(d)) - np.sqrt(9.81 * k) * t + h; z[I] += .85 * a * w[I] * (np.sin(ph) + .22 * np.cos(2 * ph))
        fo = 0 * X
        if u > S.TS:
            i = np.arange(int(S.TS / S.DS), min(len(L.t) - 1, int(u / S.DS)) + 1, 6); p = np.column_stack([L.x[i], L.y[i]]); near = (np.hypot(X - p[-1, 0], Y - p[-1, 1]) < 110) & (D < 1.2); x, y = X[near], Y[near]; d, j = cKDTree(p).query(np.column_stack([x, y])); a = u - L.t[i][j]; v = L.v[i][j]; j_ = .5 * vnoise(x * 2.1, y * 1.6) + .3 * vnoise(x * 5.3, y * 4.7) + .2 * vnoise(x * 13, y * 11); arm = .55 + 2.1 * a ** .75; g = np.exp(-a * .75); on = ss(.0, .06, a)
            dz = on * (-.26 * np.exp(-a * 2.2) * np.exp(-(d / .55) ** 2) + .22 * g * np.exp(-((d - arm) / (.26 + .5 * a)) ** 2) + .14 * np.exp(-a * 1.1) * np.exp(-(d / (.4 + .5 * a)) ** 2) * ss(.15, .5, a) * (1 + 1.3 * j_) + .07 * j_ * np.exp(-a * .8) * (d < arm + .4)); ff = on * np.maximum((1 - ss(arm * .55, arm * 1.06, d + .55 * j_)) * (.42 + .58 * np.exp(-a * 1.3)), .9 * np.exp(-((d - arm - .1 * j_) / (.16 + .28 * a)) ** 2) * np.exp(-a * .55))
            b = u - S.TS; o = [L.x[i[0]], L.y[i[0]]]; R = np.hypot(x - o[0], (y - o[1] - 1.5 * (1 - np.exp(-2 * b))) * .9); R0 = .6 + 6.5 * (1 - np.exp(-1.5 * b)); dz = dz + .42 * np.exp(-2.1 * b) * ss(0, .06, b) * np.exp(-((R - R0) / (.35 + .5 * b)) ** 2) * (1 + .5 * j_) - .55 * np.exp(-5 * b) * ss(0, .05, b) * np.exp(-(R / (R0 * .7)) ** 2); ff = np.maximum(ff, (1 - ss(R0 * .75, R0 * 1.12, R + 1.0 * j_)) * (.40 + .6 * np.exp(-1.0 * b)) * ss(0, .05, b)); z[near] += dz; fo[near] = np.clip(ff, 0, 1)
        s.swap("near", mesh("near", np.stack([X, Y, z], -1).reshape(-1, 3), grid(*X.shape), s.wm, attr={"foam": fo.ravel(), "far": ss(.15, 1.5, D).ravel()}))
    def spray(s, q, eye):
        if not hasattr(s, "W"): s.W = drops(); m = Mat("spray", color=(.93, .95, .97), rough=.35, spec=.5); m.t.links.new(m.node("ShaderNodeMixShader", i0=.55, i1=m.b.outputs[0], i2=m.node("ShaderNodeBsdfTranslucent", Color=(.95, .97, 1.0))), m.out.inputs[0]); s.dm = m.m
        b, p, v, k, z = s.W; a = (q - b); u = (a > 0) & (a < 3.5); a = a[u]; K = k[u]; e = (1 - np.exp(-K * a)) / K; P = p[u] + v[u] * e[:, None]; P[:, 2] -= 9.81 / K * (a - e); V = v[u] * np.exp(-K * a)[:, None]; V[:, 2] -= 9.81 * e; ok = P[:, 2] > LEGS[3].off[2] - .02; P, V, z = P[ok], V[ok], z[u][ok]; dq = np.linalg.norm(to_local(s.L, P) - eye, axis=1); ok = dq > 1.8; P, V, z = P[ok], V[ok], np.minimum(z[ok], (.0032 if s.L is LEGS[3] else .0011) * dq[ok]); s.swap("drops", None)
        if len(P) < 5: return
        P = to_local(s.L, P); V = V @ Rz(s.L.ang) * (.6 if s.L is LEGS[3] else 1.1); pc = bpy.data.pointclouds.new("drops"); pc.resize(len(P)); pc.attributes["position"].data.foreach_set("vector", P.astype(np.float32).ravel()); A = pc.attributes.get("radius") or pc.attributes.new("radius", "FLOAT", "POINT"); A.data.foreach_set("value", z.astype(np.float32)); A = pc.attributes.new("velocity", "FLOAT_VECTOR", "POINT"); A.data.foreach_set("vector", V.astype(np.float32).ravel()); pc.materials.append(s.dm); o = bpy.data.objects.new("drops", pc); bpy.context.scene.collection.objects.link(o); s.swap("drops", o)


def drops():
    """every drop of water in the film, in world space: birth, place, speed, drag, size"""
    r = np.random.default_rng(8); D = S.LEGS[3]; B, P, V, Z = [], [], [], []; lv = D.off[2]; vel = lambda o: np.array([-np.sin(o.ch), np.cos(o.ch), 0]) * o.v
    def add(b, p, v, z): B.append(b); P.append(p); V.append(v); Z.append(z)
    def size(n, k=1.0): return (.0052 * np.exp(r.normal(0, .55, n))).clip(.002, .024) * k
    def crown(q, c, v0, n, nf, up, out, k=1.3):
        f = r.integers(0, nf, n); a = r.uniform(0, 6.283, nf); w = r.uniform(*up, nf) * np.where(r.random(nf) < .14, 1.3, 1); o = r.uniform(*out, nf); u = r.beta(1.6, 1.1, n); d = np.column_stack([np.cos(a) * o, np.sin(a) * o, w]); add(q + r.exponential(.03, n), c + np.column_stack([np.cos(a[f]) * .6, np.sin(a[f]) * 1.0, 0 * a[f]]) + r.normal(0, .12, (n, 3)) * [1, 1, .2], d[f] * (.25 + .85 * u)[:, None] + v0 * r.uniform(.5, 1, n)[:, None] + r.normal(0, 1, (n, 3)) * (.14 + .6 * (1 - u))[:, None], size(n, k))
    o = pose(at("D", S.TS)); c = o.p * [1, 1, 0] + [0, 0, lv]; crown(at("D", S.TS), c, vel(o) * [.32, .32, 0], 210000, 420, (4.5, 15.5), (2.2, 7.5), 1.6); crown(at("D", S.TS) + .05, c, vel(o) * [.22, .22, 0], 50000, 60, (11, 18), (0, 1.8), 1.8)
    t = np.arange(S.TS + .06, 9.9, .004); O = [pose(at("D", x), 3) for x in t]; p = np.array([x.p for x in O]); R = np.array([x.R for x in O]); v = np.array([vel(x) for x in O]); ac = np.gradient(v, .004, axis=0); ac /= np.linalg.norm(ac, axis=1, keepdims=True) + 1e-6; tn = np.clip(np.abs([x.sl for x in O]) * 2.2, 0, 1); sp = np.linalg.norm(v, axis=1); n = 330000; i = r.integers(0, len(t), n); sd = r.choice([-1, 1], n); k = np.clip(sp[i] / 21, 0, 1.1); pu = .72 + .28 * np.sin(t[i] * 31 + sd) * np.sin(t[i] * 13.7 + 2 * sd); rt, fw = R[i][:, :, 0], R[i][:, :, 1]; w = r.random(n); base = p[i] * [1, 1, 0] + [0, 0, lv + .05]
    a = w < .5; add(at("D", 0) + t[i][a], (base + rt * (sd * r.uniform(.4, .62, n))[:, None] + fw * r.uniform(-.9, 1.1, n)[:, None])[a], (v[i] * r.uniform(.45, .8, n)[:, None] + rt * (sd * (2.6 + 2.2 * r.random(n)) * pu * k)[:, None] + np.column_stack([0 * k, 0 * k, (1.2 + 2.0 * r.random(n)) * pu * k]) + r.normal(0, .25, (n, 3)))[a], size(a.sum())); a = (w >= .5) & (w < .72); add(at("D", 0) + t[i][a], (base - fw * 1.75 + r.normal(0, .08, (n, 3)))[a], (v[i] * .32 + np.column_stack([r.normal(0, .5, (n, 2)), 5.8 * k * r.uniform(.5, 1.05, n)]))[a], size(a.sum())); a = (w >= .72) & (r.random(n) < tn[i]); add(at("D", 0) + t[i][a], (base - ac[i] * .5 + fw * r.uniform(-1.5, 1.1, n)[:, None])[a], (v[i] * r.uniform(.45, .7, n)[:, None] - ac[i] * (2.5 + 7 * r.random(n))[:, None] + np.column_stack([0 * k, 0 * k, 1.5 + 5.5 * r.random(n)]) + r.normal(0, .35, (n, 3)))[a], size(a.sum(), 1.2))
    o = pose(at("D", 9.899)); f = vel(o) / o.v; crown(at("D", 9.9), o.p + f * .6, vel(o) * [.7, .7, 0], 120000, 260, (2.5, 10), (1, 6.5), 1.4); E_ = S.LEGS[4]; n = 60000; x = 1.7 * r.random(n) ** 1.4; i = (x / .02).astype(int); O = [pose(at("E", j * .02), 4) for j in range(86)]; d = np.column_stack([r.uniform(-1, 1, n), r.uniform(-2.6, 2.6, n), r.uniform(.35, 1.5, n)]); add(at("E", 0) + x, np.einsum("nij,nj->ni", np.array([o.R for o in O])[i], d) + np.array([o.p for o in O])[i], np.array([vel(o) for o in O])[i] * .6 + r.normal(0, .9, (n, 3)), size(n, .9)); b, p, v, z = (np.concatenate(q) for q in (B, P, V, Z)); return b, p, v, np.clip(.0034 / z, .15, 3.0) * .9, z
