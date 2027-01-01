"""
The finished worlds.
  python world.py A|B OUTDIR scale samples frame [frame ...]      A = canyon road and car, B = lake and jet ski; ranges a-b or a-b:step
Writes multilayer EXRs (picture + distance). finish.py turns them into the film.
"""
import sys, os, time, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "motokloz-road"))
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector as Vec
from kit import *
import scene as RS, motion as M, spray as SP
from motion import ss as sst
r = np.random.default_rng(3)


def joined(o, extra, mats):
    """merge helper tubes into a plant as a second material"""
    for m in mats: o.data.materials.append(m)
    b = bmesh.new(); b.from_mesh(o.data); n = len(b.faces)
    for q in extra: b.from_mesh(q.data); bpy.data.objects.remove(q)
    b.faces.ensure_lookup_table()
    for f in b.faces[n:]: f.material_index = 1
    b.to_mesh(o.data); b.free(); return o
def dup(o): c = o.copy(); bpy.context.scene.collection.objects.link(c); return c


def plants():
    P = {}; mt = Mat("needles"); at = mt.attr("c"); rn = mt.t.nodes.new("ShaderNodeObjectInfo").outputs["Random"]; mt.leafy(mt.mix(at, (.010, .018, .008), mt.mix(rn, (.020, .046, .016), (.060, .078, .022))), .22, .5); bark = Mat("bark", color=(.055, .038, .026), rough=.95).m
    pale = Mat("pale", rough=.8); pp = pale.pos(); pale.set(color=pale.mix(pale.step(pale.noise(pale.scalev(pp, (3, 3, 14)), 1, 4), .55, .68), (.52, .49, .41), (.045, .036, .03)))
    P["con"] = [joined(mesh(f"con{i}", *RS.conifer(k, i)[:2], mt.m, smooth=False, attr={"c": RS.conifer(k, i)[2]}), [tube("t", [(0, 0, -.03), (0, 0, .5), (0, 0, .97)], [.012, .007, .001], bark, 6)], [bark]) for i, k in enumerate((22, 14, 7))]
    g = Mat("gold"); at = g.attr("c"); rn = g.t.nodes.new("ShaderNodeObjectInfo").outputs["Random"]; g.leafy(g.ramp(g.math("ADD", g.math("MULTIPLY", at, .55), g.math("MULTIPLY", rn, .45)), [(0, (.34, .30, .03)), (.35, (.68, .46, .03)), (.72, (.78, .42, .018)), (1, (.66, .22, .012))]), .50, .5); P["goldm"] = g.m; P["asp"] = []
    for i, (n, s) in enumerate(((15000, .0080), (12000, .0086), (4200, .014))):
        v, f, c, tb, ln = RS.aspen(n, 20 + i, size=s); ts = [tube("t", [(0, 0, -.02), (ln[0] * .5, ln[1] * .5, .45), (ln[0], ln[1], .93)], [.0125, .009, .002], pale.m, 8)] + [tube("t", [a, (a + b) / 2, b], [.0034, .0022, .0008], pale.m, 4) for a, b in tb]; P["asp"].append(joined(mesh(f"asp{i}", v, f, g.m, smooth=False, attr={"c": c}), ts, [pale.m]))
    return P
def grass():
    gm = Mat("grass"); at = gm.attr("c"); rn = gm.t.nodes.new("ShaderNodeObjectInfo").outputs["Random"]; gm.leafy(gm.mix(at, (.085, .085, .022), gm.mix(rn, (.42, .29, .085), (.50, .37, .16))), .42, .6); return [mesh(f"gr{i}", *RS.grass((230, 170, 230)[i], 60 + i, (.36, .55, .26)[i], (.42, .36, .5)[i])[:2], gm.m, smooth=False, attr={"c": RS.grass((230, 170, 230)[i], 60 + i, (.36, .55, .26)[i], (.42, .36, .5)[i])[2]}) for i in range(3)]
def put(name, kids, x, y, s, land, sink=.01, tilt=.02, zmin=-1e9, steep=None):
    z = land(x, y); ok = z > zmin
    if steep: ok &= np.hypot(land(x + 2, y) - land(x - 2, y), land(x, y + 2) - land(x, y - 2)) / 4 < steep
    k = r.integers(0, len(kids), len(x))
    for i, o in enumerate(kids):
        q = ok & (k == i)
        if q.any(): scatter(f"{name}{i}", o, np.column_stack([x, y, z - sink * s])[q], s[q], r.random(q.sum()) * 6.283, tilt)


def rocks(name, cliff=True):
    """grass where it is flat, banded rock where it is steep, woodland floor low down"""
    m = Mat(name, rough=.95, spec=.15); p = m.pos(); x, y, z = m.xyz(p); nz = m.xyz(m.nrm())[2]; n1, n2, n3, nb, nf = m.noise(p, .045, 5), m.noise(p, .5, 5), m.noise(p, 5, 4), m.noise(p, .012, 6, .6), m.noise(p, .09, 7, .62)
    gr = m.mix(m.step(n1, .38, .62), (.215, .150, .050), (.105, .105, .032)); gr = m.mix(m.math("MULTIPLY", n2, .7), gr, (.30, .215, .085)); gr = m.mix(m.step(n3, .45, .75), gr, (.085, .062, .028)); wood = m.mix(m.noise(p, .02, 5), (.060, .055, .022), (.16, .125, .045)); col = m.mix(m.step(z, -60, -20) if cliff else m.step(z, 30, 14), wood, gr)
    st = m.math("ADD", m.math("ADD", m.math("MULTIPLY", z, .16), m.math("MULTIPLY", x, .004)), m.math("ADD", m.math("MULTIPLY", nb, 3.2), m.math("MULTIPLY", nf, 1.1))); band = m.noise(m.node("ShaderNodeCombineXYZ", X=st), 1.0, 5, .7); rk = m.mix(m.step(band, .35, .65), (.150, .125, .108), (.400, .315, .235)); rk = m.mix(m.step(nf, .48, .78), rk, (.085, .078, .078)); steep = m.step(m.math("ADD", nz, m.math("MULTIPLY", m.math("SUBTRACT", nf, .5), .35)), .86, .68)
    m.set(color=m.mix(steep, col, rk), normal=m.bump(m.math("ADD", m.math("ADD", m.math("MULTIPLY", n3, .05), m.math("MULTIPLY", nf, 2.2)), m.math("MULTIPLY", m.math("MULTIPLY", band, steep), .55)), .9, 1.0)); return m.m
def mountains(base):
    X, Y, Z = RS.mountains(); m = Mat("rock", rough=.95, spec=.1); p = m.pos(); _, _, z = m.xyz(p); nz = m.xyz(m.nrm())[2]; nb, nf = m.noise(p, .0016, 6, .6), m.noise(p, .012, 6, .62)
    st = m.math("ADD", m.math("ADD", m.math("MULTIPLY", z, .020), m.math("MULTIPLY", m.xyz(p)[0], .0045)), m.math("MULTIPLY", nb, 9)); band = m.noise(m.node("ShaderNodeCombineXYZ", X=st), 1.0, 5, .7); c = m.mix(m.step(band, .35, .65), (.130, .120, .118), (.300, .262, .225)); c = m.mix(m.step(nf, .45, .75), c, (.092, .088, .092))
    sn = m.math("ADD", m.math("ADD", m.math("MULTIPLY", nz, 1.05), m.math("MULTIPLY", z, .00036)), m.math("MULTIPLY", m.math("ADD", nf, m.math("MULTIPLY", band, .8)), .42)); c = m.mix(m.step(sn, 1.30, 1.46), c, (.78, .80, .84)); fo = m.math("SUBTRACT", m.math("ADD", m.math("MULTIPLY", nz, 330), m.math("MULTIPLY", nf, 520)), z)
    c = m.mix(m.step(fo, -90, 40), c, m.mix(m.noise(p, .05, 4), (.012, .022, .010), (.045, .060, .020))); m.set(color=c, normal=m.bump(m.math("ADD", nf, m.math("MULTIPLY", band, .7)), 1.0, 26)); mesh("mountains", np.stack([X, Y, Z + base], -1).reshape(-1, 3), grid(*X.shape), m.m)
def sheet(name, land, xs, ys, mat): X, Y = np.meshgrid(xs, ys, indexing="ij"); mesh(name, np.stack([X, Y, land(X, Y)], -1).reshape(-1, 3), grid(len(xs), len(ys)), mat)
GX_A = np.unique(np.r_[np.linspace(-1500, -420, 40), np.linspace(-420, -60, 110), np.linspace(-60, -12, 50), np.linspace(-12, 12, 33), np.linspace(12, 60, 50), np.linspace(60, 360, 170), np.linspace(360, 1500, 60)]); GY_A = np.unique(np.r_[np.arange(-130, 90, 1.25), np.arange(90, 900, 3.5), np.arange(900, 2700, 18)])


def driven(t, c, root, f):
    R, o = M.place(t, c); root.matrix_world = Matrix.Translation(Vec(o)) @ Matrix(R.tolist()).to_4x4(); root.keyframe_insert("location", frame=f); root.keyframe_insert("rotation_euler", frame=f)
def camera(f0, f1):
    s = bpy.context.scene; cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); s.collection.objects.link(co); s.camera = co; cam.sensor_fit = "HORIZONTAL"; cam.sensor_width = 36; cam.lens = M.LENS; cam.clip_end = 30000; cam.clip_start = .05; e0 = None
    for f in range(f0 - 2, f1 + 3):
        p, R = M.camera(f / M.FPS); e = Matrix(R.tolist()).to_euler("XYZ", e0) if e0 else Matrix(R.tolist()).to_euler("XYZ"); e0 = e; co.location = p; co.rotation_euler = e; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f)


def world_a():
    import car as C
    RS.world(); gm = rocks("canyon"); sheet("land", M.land_a, GX_A, GY_A, gm); mountains(M.DEEP + 40); P = plants()
    w = Mat("river", color=(.020, .050, .052), rough=.05, spec=.6, ior=1.33); w.set(normal=w.bump(w.noise(w.pos(), .25, 5), .25, .3)); mesh("river", [(-900, 60, M.DEEP - 8.5), (1100, 60, M.DEEP - 8.5), (1100, 2300, M.DEEP - 8.5), (-900, 2300, M.DEEP - 8.5)], [(0, 1, 2, 3)], w.m)
    # road: old asphalt, tyre marks, and a launch ramp where it runs out
    m = Mat("road", spec=.45); uv = m.uv(); x, s, _ = m.xyz(uv); ax = m.math("ABSOLUTE", x); fine, mid, big = m.noise(uv, 95, 3, .7), m.noise(uv, 7, 4), m.noise(m.scalev(uv, (1, .12, 1)), .9, 4); c = m.mix(fine, (.045, .044, .045), (.165, .158, .152)); c = m.mix(m.step(big, .42, .70), c, m.mix(.45, c, (.15, .14, .135)))
    tr = m.math("ABSOLUTE", m.math("SUBTRACT", ax, .80)); rub = m.math("MULTIPLY", m.step(tr, .17, .11), m.step(m.noise(m.scalev(uv, (6, .25, 1)), 1, 4), .25, .55)); c = m.mix(m.math("MULTIPLY", rub, .85), c, (.012, .012, .013))
    worn = m.step(m.math("ADD", m.math("MULTIPLY", fine, .55), m.math("MULTIPLY", mid, .6)), .30, .50); e = m.step(m.math("ABSOLUTE", m.math("SUBTRACT", ax, 3.72)), .075, .062); c = m.mix(m.math("MULTIPLY", e, worn), c, (.66, .65, .62)); ce = m.math("MULTIPLY", m.step(m.math("ABSOLUTE", m.math("SUBTRACT", x, -1.85)), .075, .062), m.step(m.math("MODULO", m.math("ADD", s, 900), 9.0), 3.03, 3.0)); c = m.mix(m.math("MULTIPLY", ce, worn), c, (.72, .40, .035))
    on = m.step(s, -M.RAMP_L + .02, -M.RAMP_L + .03); chev = m.step(m.math("ABSOLUTE", m.math("SUBTRACT", m.math("MODULO", m.math("ADD", m.math("ADD", s, 60), m.math("MULTIPLY", ax, .8)), 2.2), 1.1)), .56, .54); lane = m.math("MULTIPLY", m.step(ax, 1.75, 1.77), m.step(ax, 2.62, 2.60)); c = m.mix(m.math("MULTIPLY", m.math("MULTIPLY", on, lane), worn), c, m.mix(chev, (.02, .02, .02), (.90, .24, .004))); m.set(color=c, rough=m.mix(rub, .80, .45), normal=m.bump(fine, .45, .010))
    dd = np.linspace(-4.9, 4.9, 29); yy = np.unique(np.r_[np.arange(-130, -12, 1.5), np.linspace(-12, .35, 40)]); D, Y = np.meshgrid(dd, yy, indexing="ij"); Z = .05 - .012 * np.abs(D) - .10 * sst(4.65, 4.9, np.abs(D)); k = 1 - sst(2.60, 2.66, np.abs(D)); Z = np.maximum(Z, 0) + 0 * Z; mesh("road", np.stack([D, np.minimum(Y, .35), Z], -1).reshape(-1, 3), grid(*D.shape), m.m, uv=np.column_stack([D.ravel(), Y.ravel()]))
    yy = np.linspace(-M.RAMP_L, .05, 40); dd = np.linspace(-2.7, 2.7, 15); D, Y = np.meshgrid(dd, yy, indexing="ij"); mesh("ramp", np.stack([D, Y, M.ramp(Y) + .055], -1).reshape(-1, 3), grid(*D.shape), m.m, uv=np.column_stack([D.ravel(), Y.ravel()])); st = Mat("steel", color=(.30, .30, .31), rough=.45, metal=.9).m
    for sd in (-1, 1): a = np.column_stack([np.full(40, sd * 2.7), yy, M.ramp(yy) + .05]); b = a.copy(); b[:, 2] = -.1; mesh("rside", np.r_[a, b], grid(2, 40), st); tube("rrail", a, .035, st, 8)
    for y in np.linspace(-11, -.1, 9): tube("brace", [(-2.7, y, 0), (-2.7, y, float(M.ramp(y)) + .04)], .03, st, 6)
    galv = Mat("galv", color=(.40, .41, .43), rough=.42, metal=.9).m; ys = np.arange(-130, -14, 1.0); prof = np.array([(0, .46), (.03, .475), (.035, .51), (.0, .545), (-.045, .56), (-.05, .60), (-.045, .64), (0, .655), (.035, .69), (.03, .725), (0, .74)])
    for sd in (-1, 1): mesh("rail", np.stack([np.column_stack([np.full(len(ys), sd * (5.35 + a)), ys, np.full(len(ys), h - .05)]) for a, h in prof], 1).reshape(-1, 3), grid(len(ys), len(prof)), galv)
    gp = rbox("gpost", (.15, .15, 1.0), (0, 0, 0), Mat("wood", color=(.15, .12, .09), rough=.9).m, .01); yp = np.arange(-130, -14, 3.8); scatter("gposts", gp, np.r_[np.column_stack([np.full(len(yp), -5.55), yp, 0 * yp + .15]), np.column_stack([np.full(len(yp), 5.55), yp, 0 * yp + .15])], 1.0, np.zeros(2 * len(yp)))
    L = M.land_a; n = 26000; y = r.uniform(-70, 40, n); x = (6.1 + 34 * r.random(n) ** 1.7) * r.choice([-1, 1], n); put("grass", grass(), x, y, r.uniform(.7, 1.3, n), L, tilt=.12, zmin=-6, steep=1.0)
    a = np.array([(-13, -24), (-17, -31), (-20, -16), (-26, -22), (15, -12), (19, -20), (23, -8), (14.5, -30), (28, -17), (33, -4), (-31, -8), (-24, -4), (21, -33), (39, 4), (-36, -28), (48, 14), (56, 30)], float); put("aspen", P["asp"][:2], a[:, 0], a[:, 1], r.uniform(8, 13.5, len(a)), L, tilt=.05, zmin=-12)
    n = 9000; y = r.uniform(-60, 900, n); x = r.uniform(-700, 700, n); q = (np.abs(x) > 24) & (fbm(x / 60, y / 60, 2) > -.35); put("spr", P["con"][:2], x[q], y[q], r.uniform(9, 22, n)[q], L, zmin=-14, steep=1.0)
    n = 120000; y = 50 + 2500 * r.random(n) ** .75; x = r.uniform(-1, 1, n) * (260 + .55 * y); q = (np.abs(x - M.river(y)) > 30) & (fbm(x / 110, y / 110, 3) > -.50); put("val", [P["con"][2], dup(P["con"][2])], x[q], y[q], r.uniform(11, 24, n)[q], L, zmin=-1e6, steep=.95)
    n = 9000; y = 60 + 1700 * r.random(n); x = M.river(y) + r.normal(0, 1, n) * 70; q = np.abs(x - M.river(y)) > 27; put("valg", [P["asp"][2]], x[q], y[q], r.uniform(9, 17, n)[q], L, steep=.9)
    root, body, wheels, _ = C.build()
    for f in range(-2, 84):
        t = f / M.FPS; driven(t, M.CAR_C, root, f)
        for i, w in enumerate(wheels): w.rotation_euler = (-(M.VY * t / .345 * (1.35 if i < 2 and t < M.TL else 1)), 0, 0); w.keyframe_insert("rotation_euler", frame=f)
    camera(0, 82); return None


def world_b():
    import ski as K
    RS.world(); L = M.land_b; xs = np.unique(np.r_[np.linspace(-2200, -700, 50), np.linspace(-700, 800, 260), np.linspace(800, 2400, 50)]); ys = np.unique(np.r_[np.arange(-60, 900, 7.0), np.arange(900, 2700, 16)]); sheet("land", L, xs, ys, rocks("shore", False)); mountains(M.LAKE - 4); P = plants()
    n = 90000; y = -20 + 2600 * r.random(n) ** .8; x = r.uniform(-1, 1, n) * (420 + .60 * y); q = fbm(x / 110, y / 110, 3) > -.55; put("shore", [P["con"][2], dup(P["con"][2]), P["con"][1]], x[q], y[q], r.uniform(11, 25, n)[q], L, zmin=M.LAKE + .8, steep=1.2)
    n = 30000; y = 2300 * r.random(n); x = r.uniform(-1, 1, n) * (420 + .55 * y); z = L(x, y); q = (z > M.LAKE + .6) & (z < M.LAKE + 26) & (fbm(x / 70 + 5, y / 70, 2) > -.1); put("gold", [P["asp"][2]], x[q], y[q], r.uniform(9, 17, n)[q], L, zmin=M.LAKE + .5)
    w = Mat("water", color=(.006, .040, .046), rough=.045, spec=.55, ior=1.33); p = w.pos(); fo = w.attr("foam"); n1, n2 = w.noise(p, 3.2, 6, .68), w.noise(p, 17, 4, .65); lace = w.math("ADD", w.math("MULTIPLY", n1, .68), w.math("MULTIPLY", n2, .32)); k = w.step(w.math("ADD", fo, w.math("MULTIPLY", w.math("SUBTRACT", lace, .5), 1.9)), .42, .78); k = w.math("MULTIPLY", k, w.step(fo, .02, .12)); aer = w.math("MULTIPLY", fo, .55)
    bump = w.math("ADD", w.math("ADD", w.math("MULTIPLY", w.noise(w.scalev(p, (1, .55, 1)), 3.1, 5), .10), w.math("MULTIPLY", w.noise(p, 11, 3), .022)), w.math("MULTIPLY", w.math("MULTIPLY", k, lace), .10)); w.set(color=w.mix(k, w.mix(aer, (.006, .040, .046), (.07, .26, .27)), (.80, .84, .86)), rough=w.mix(k, .045, .75), normal=w.bump(bump, .55, 1.0))
    far = Mat("farwater", color=(.008, .034, .040), rough=.09, spec=.55, ior=1.33); p = far.pos(); far.set(normal=far.bump(far.math("ADD", far.math("MULTIPLY", far.noise(far.scalev(p, (1, .5, 1)), .55, 6, .6), 1.0), far.math("MULTIPLY", far.noise(p, .11, 3), 1.6)), .32, .55)); Y0, Y1 = 30.0, 330.0
    for a in ([(-2600, -200), (2600, -200), (2600, Y0), (-2600, Y0)], [(-2600, Y1), (2600, Y1), (2600, 4200), (-2600, 4200)], [(-2600, Y0), (-90, Y0), (-90, Y1), (-2600, Y1)], [(90, Y0), (2600, Y0), (2600, Y1), (90, Y1)]): mesh("farw", [(x, y, M.LAKE) for x, y in a], [(0, 1, 2, 3)], far.m)
    root, body, rider, _ = K.build()
    for f in range(100, M.NF + 4): driven(f / M.FPS, M.SKI_C, root, f)
    camera(100, M.NF + 1); wm = Mat("spray", color=(.93, .95, .97), rough=.35, spec=.5); wm.t.links.new(wm.node("ShaderNodeMixShader", i0=.55, i1=wm.b.outputs[0], i2=wm.node("ShaderNodeBsdfTranslucent", Color=(.95, .97, 1.0))), wm.out.inputs[0]); keep = {}
    gx = np.sinh(np.linspace(-1, 1, 321) * 5.4) / math.sinh(5.4) * 90; gs = np.cumsum(np.r_[0, .055 * 1.0108 ** np.arange(430)])
    def update(f):
        t = f / M.FPS; cy = M.camera(t)[0][1]; ys = np.r_[Y0, np.linspace(Y0, cy - 4, 30)[1:-1], cy - 4 + gs]; ys = np.r_[ys[ys < Y1 - 2], Y1]; X, Y = np.meshgrid(gx, ys, indexing="ij"); z, fo = SP.water(X, Y, t); z = z * np.minimum(ss(90, 70, np.abs(X)), ss(Y1, Y1 - 60, Y) * ss(Y0, Y0 + 3, Y)); foc = fo
        for n in ("near", "drops"):
            if n in keep: d = keep[n].data; bpy.data.objects.remove(keep[n]); (bpy.data.meshes if n == "near" else bpy.data.pointclouds).remove(d); keep.pop(n)
        keep["near"] = mesh("near", np.stack([X, Y, M.LAKE + z], -1).reshape(-1, 3), grid(*X.shape), w.m, attr={"foam": foc.ravel()}); P_, V_, R_ = SP.drops(t)
        if len(P_):
            pc = bpy.data.pointclouds.new("drops"); pc.resize(len(P_)); pc.attributes["position"].data.foreach_set("vector", P_.astype(np.float32).ravel()); a = pc.attributes.get("radius") or pc.attributes.new("radius", "FLOAT", "POINT"); a.data.foreach_set("value", R_.astype(np.float32)); a = pc.attributes.new("velocity", "FLOAT_VECTOR", "POINT"); a.data.foreach_set("vector", V_.astype(np.float32).ravel()); pc.materials.append(wm.m); o = bpy.data.objects.new("drops", pc); bpy.context.scene.collection.objects.link(o); keep["drops"] = o
    return update


def main():
    kind, out, scale, spp = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4]); fr = []
    for a in sys.argv[5:]:
        if "-" in a: b, *st = a.split(":"); lo, hi = map(int, b.split("-")); fr += list(range(lo, hi + 1, int(st[0]) if st else 1))
        else: fr.append(int(a))
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.fps = M.FPS; t0 = time.time(); upd = (world_a if kind == "A" else world_b)(); os.makedirs(out, exist_ok=True); r_, c = s.render, s.cycles; r_.engine = "CYCLES"; r_.resolution_x, r_.resolution_y = int(1080 * scale) // 2 * 2, int(1920 * scale) // 2 * 2; r_.use_persistent_data = True; r_.use_motion_blur = True; r_.motion_blur_shutter = .5
    c.samples = spp; c.use_adaptive_sampling = True; c.adaptive_threshold = .04; c.use_denoising = True; c.denoising_prefilter = "FAST"; c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 4; c.sample_clamp_direct = 30; c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 5, 2, 3, 3, 8
    vl = s.view_layers[0]; vl.use_pass_mist = True; ms = s.world.mist_settings; ms.start, ms.depth, ms.falloff = 0, 9000, "INVERSE_QUADRATIC"; i = r_.image_settings
    try: i.media_type = "MULTI_LAYER_IMAGE"
    except Exception: pass
    i.file_format = "OPEN_EXR_MULTILAYER"; i.color_depth = "16"; i.exr_codec = "DWAA"; print("BUILT", round(time.time() - t0, 1), flush=True)
    for f in fr:
        p = f"{out}/{kind}_{f:04d}.exr"
        if os.path.exists(p): continue
        t1 = time.time(); s.frame_set(f)
        if upd: upd(f)
        r_.filepath = p + ".part.exr"; bpy.ops.render.render(write_still=True); os.replace(p + ".part.exr", p); print("FRAME", f, round(time.time() - t1, 1), flush=True)


if __name__ == "__main__": main()
