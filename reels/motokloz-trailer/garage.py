"""
Turns openly licensed models (see CREDITS.md) into Motokloz vehicles: brand marks removed, repainted, wheels and steering separated, real size.
  python garage.py RAWDIR OUTDIR name [name ...]
Every result has the same shape: empty 'root' > empty 'body' (sways) > the bodywork; 'wheel0..n' spin, 'hub0..n' hold the brakes, 'steer' turns about its own z.
Axes: y forward, x right, z up, metres, ground at 0.
"""
import sys, os, re, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", "motokloz-next-ride"), os.path.join(HERE, "..", "motokloz-road")]
import bpy, numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from kit import Mat, mesh, grid
LOGO = os.path.join(HERE, "..", "motokloz-road", "logo_big.png"); ORG, BLK, WHT = (.82, .125, .0015), (.012, .013, .015), (.74, .74, .72); I4 = Matrix.Identity(4); has = lambda p, s: re.search(p, s, re.I) is not None
bb = lambda me: (lambda v: (v.min(0), v.max(0)))(verts(me))
def verts(me): v = np.empty(3 * len(me.vertices), np.float32); me.vertices.foreach_get("co", v); return v.reshape(-1, 3).astype(float)


# ------------------------------------------------------------------ materials
def paint(name="paint", c=ORG, metal=.45, rough=.34, flake=.10):
    m = Mat(name, color=c, rough=rough, metal=metal, coat=1.0, coatr=.018); o = m.node("ShaderNodeTexCoord", 3); m.set(normal=m.bump(m.noise(o, 900, 1), flake, .0006)); return m.m
def plain(name, c, rough=.5, metal=0.0, coat=0.0, grain=0.0):
    m = Mat(name, color=c, rough=rough, metal=metal, coat=coat, coatr=.05)
    if grain: o = m.node("ShaderNodeTexCoord", 3); m.set(normal=m.bump(m.noise(o, grain, 2), .18, .002))
    return m.m
def glass(name="glass", c=(.025, .028, .032)): return Mat(name, color=c, rough=.02, metal=0.0, coat=1.0, coatr=.0).m
def lamp(name, c, power): return Mat(name, color=(.02, .02, .02), rough=.1, coat=1.0, emit=c, power=power).m
def projector(C, r, c=(1, .94, .84), power=26, low=.06):
    """a smoked lens with bright round projectors at the given (x, z) places"""
    m = Mat("headlamp", color=(.02, .02, .022), rough=.04, coat=1.0); q = m.t.nodes.new("ShaderNodeSeparateXYZ"); g = m.t.nodes.new("ShaderNodeTexCoord"); m.t.links.new(g.outputs[3], q.inputs[0]); x, z = q.outputs[0], q.outputs[2]; t = None
    for a, b in C: d = m.math("SQRT", m.math("ADD", m.math("POWER", m.math("SUBTRACT", x, a), 2), m.math("POWER", m.math("SUBTRACT", z, b), 2))); k = m.step(d, r * 1.15, r * .85); t = k if t is None else m.math("MAXIMUM", t, k)
    m.set(emit=c, power=m.math("ADD", m.math("MULTIPLY", t, power), low)); return m.m
def decal(name="decal", tint=None):
    m = Mat(name, rough=.3, coat=.6); t = m.t.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(LOGO, check_existing=True); t.extension = "CLIP"; m.t.links.new(m.uv(), t.inputs[0]); m.set(color=tint or t.outputs[0]); m.t.links.new(m.node("ShaderNodeMixShader", i0=t.outputs[1], i1=m.node("ShaderNodeBsdfTransparent"), i2=m.b.outputs[0]), m.out.inputs[0]); return m.m


# ------------------------------------------------------------------ parts
class Part:
    def __init__(s, o): s.name, s.par, s.M = o.name, o.parent.name if o.parent else "", o.matrix_world.copy(); s.me = o.data.copy(); s.mats = [m.name if m else "" for m in s.me.materials]; s.me.transform(s.M); s.me.flip_normals() if s.M.determinant() < 0 else None; s.a, s.b = bb(s.me) if len(s.me.vertices) else (np.zeros(3),) * 2; s.c = (s.a + s.b) / 2; s.d = s.b - s.a; s.mat = s.mats[0] if s.mats else ""
    def move(s, T): s.me.transform(T); s.a, s.b = bb(s.me); s.c = (s.a + s.b) / 2; s.d = s.b - s.a
def raw(path, drop="^$"):
    with bpy.data.libraries.load(path) as (a, b): b.objects = a.objects
    obs = [o for o in b.objects if o]; c = bpy.data.collections.new("raw"); bpy.context.scene.collection.children.link(c); [c.objects.link(o) for o in obs]; bpy.context.view_layer.update(); P = [Part(o) for o in obs if o.type == "MESH" and len(o.data.polygons) and not has(drop, o.name)]
    for o in obs: bpy.data.objects.remove(o)
    return P
def split(p, keep):
    """a copy of the part with only the faces where keep(centres) is true"""
    import bmesh; q = object.__new__(Part); q.__dict__.update(p.__dict__); q.me = p.me.copy(); bm = bmesh.new(); bm.from_mesh(q.me); bm.faces.ensure_lookup_table(); C = np.array([f.calc_center_median() for f in bm.faces]); k = keep(C); bmesh.ops.delete(bm, geom=[f for f, t in zip(bm.faces, k) if not t], context="FACES"); bm.to_mesh(q.me); bm.free()
    if len(q.me.vertices): q.a, q.b = bb(q.me); q.c = (q.a + q.b) / 2; q.d = q.b - q.a
    return q if len(q.me.polygons) else None
def shells(p):
    """number of the connected piece each face belongs to, and the pieces' boxes"""
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components as cc
    n = len(p.me.vertices); e = np.empty(2 * len(p.me.edges), np.int32); p.me.edges.foreach_get("vertices", e); e = e.reshape(-1, 2); k, lab = cc(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), directed=False); v0 = np.array([q.vertices[0] for q in p.me.polygons]); v = verts(p.me); lo, hi = np.full((k, 3), 1e9), np.full((k, 3), -1e9); np.minimum.at(lo, lab, v); np.maximum.at(hi, lab, v); return lab[v0], lo, hi
def join(name, parts, parent, origin=(0, 0, 0), smooth=True):
    obs = []
    for p in parts: p.me.transform(Matrix.Translation(-Vector(origin))); o = bpy.data.objects.new(name, p.me); bpy.context.scene.collection.objects.link(o); obs.append(o)
    for o in obs: 
        while len(o.data.uv_layers) > 1: o.data.uv_layers.remove(o.data.uv_layers[-1])
        if o.data.uv_layers: o.data.uv_layers[0].name = "UVMap"
        else: o.data.uv_layers.new(name="UVMap")
    if len(obs) > 1:
        with bpy.context.temp_override(active_object=obs[0], object=obs[0], selected_objects=obs, selected_editable_objects=obs): bpy.ops.object.join()
    o = obs[0]; o.data.uv_layers[0].active_render = True; o.data.uv_layers.active_index = 0; o.name = name; o.parent = parent; o.location = origin; return o
def straight(p, tyre):
    """turn a steered wheel so its axle is level across the vehicle"""
    v = verts(tyre.me); c = (v.min(0) + v.max(0)) / 2; w, V = np.linalg.eigh(np.cov((v - v.mean(0)).T)); a = V[:, 0] * np.sign(V[0, 0]); return Matrix.Translation(c) @ Vector(a).rotation_difference(Vector((1, 0, 0))).to_matrix().to_4x4() @ Matrix.Translation(-Vector(c)), Vector(c)
def remat(objs, rules):
    """rules: [(pattern of the old material's name, new material)]"""
    for o in objs:
        for s in o.material_slots:
            n = s.material.name if s.material else ""; hit = next((m for p, m in rules if has(p, n)), None)
            if hit: s.material = hit
def frame():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def rig():
    r = bpy.data.objects.new("root", None); b = bpy.data.objects.new("body", None); [bpy.context.scene.collection.objects.link(o) for o in (r, b)]; b.parent = r; r["role"], b["role"] = "root", "body"; return r, b
def role(o, k): o["role"] = k; return o
def stick(target, c, text, up, march, w, parent, mat, off=.0025, n=(40, 7)):
    """the client's logo laid on the bodywork: a sheet of rays shot at it"""
    c, text, up, march = (np.array(q, float) for q in (c, text, up, march)); text, up, march = (q / np.linalg.norm(q) for q in (text, up, march)); h = w * 62 / 477; dg = bpy.context.evaluated_depsgraph_get(); dg.update(); T = [BVHTree.FromObject(o, dg) for o in target]; W = [o.matrix_world.copy() for o in target]; U, V = np.meshgrid(np.linspace(0, 1, n[0]), np.linspace(0, 1, n[1]), indexing="ij"); P = c + ((U - .5) * w)[..., None] * text + ((V - .5) * h)[..., None] * up - march * 1.5; d = np.full(U.shape, np.nan)
    for i in np.ndindex(U.shape):
        for t, m in zip(T, W):
            q = m.inverted(); r = t.ray_cast(q @ Vector(P[i]), (q.to_3x3() @ Vector(march)).normalized())
            if r[0] is not None: x = (m @ r[0] - Vector(P[i])).length; d[i] = np.nanmin([d[i], x])
    md = np.nanmedian(d); d = np.where(np.isfinite(d) & (np.abs(d - md) < .25), d, md); from scipy.ndimage import median_filter, gaussian_filter; d = np.minimum(gaussian_filter(median_filter(d, 3), .8), d); P = P + march * (d - off)[..., None]; return mesh("logo", P.reshape(-1, 3), grid(*n), mat, parent=parent, uv=np.column_stack([U.ravel(), V.ravel()]))
def save(out, name):
    bpy.context.view_layer.update(); obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]; lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for o in obs: a = np.array([o.matrix_world @ Vector(c) for c in o.bound_box]); lo, hi = np.minimum(lo, a.min(0)), np.maximum(hi, a.max(0))
    bpy.ops.outliner.orphans_purge(do_recursive=True); bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=f"{out}/{name}.blend", compress=False); print("BUILT", name, len(obs), "objects", sum(len(o.data.polygons) for o in obs), "faces", lo.round(2).tolist(), hi.round(2).tolist(), {o["role"]: [round(x, 3) for x in o.matrix_world.translation] for o in bpy.context.scene.objects if "role" in o}, flush=True)


# ------------------------------------------------------------------ the vehicles
def bike(raw_):
    """naked street bike: wheelbase 1.43 m; the fork, lamp and bars turn with the front wheel"""
    P = raw(raw_ + "/bike.blend", "kick ?stand|plate$"); s = 1.43 / 235.39; T = Matrix.Translation((0, .33 + 117.7 * s, .002)) @ Matrix.Scale(s, 4); root, body = rig()
    rear = lambda p: has("^(rear tire|rear rim|rear wheel geom|rear sprocket|rear rotor|sprocket nuts|sprocket studs)", p.name) or (has("valve stem", p.name) and p.c[1] < 0); front = lambda p: has("^(front tire|front rim|front rotor|fromt rotor|front +abs (sensor )?ring|front spacer|front axle)", p.name) or (has("valve stem", p.name) and p.c[1] > 0)
    fixed = "radiat|radit|rad[a-z]*tor|header|scoop|tank|ais |valve cover|coolant|harness|head bearing|overflow|cam chain|ecu|link|chain"; turn = lambda p: not has(fixed, p.name) and (p.c[1] > 61 + (160 - p.c[2]) * .51 - 13 or (p.c[2] > 160 and p.c[1] > 38))
    G = dict(w0=[], w1=[], st=[], bd=[])
    for p in P: G["w0" if rear(p) else "w1" if front(p) else "st" if turn(p) else "bd"].append(p)
    for p in P: p.move(T)
    rt, ft = (next(p for p in P if has(n, p.name)) for n in ("^rear tire", "^front tire")); w = [role(join(f"wheel{i}", G[f"w{i}"], root, t.c), f"wheel{i}") for i, t in enumerate((rt, ft))]; b = join("bodywork", G["bd"], body)
    ax = Vector((0, -.457, .889)); top = T @ Vector((0, 62, 158)); e = bpy.data.objects.new("steer", None); bpy.context.scene.collection.objects.link(e); e.parent = root; e.rotation_mode = "QUATERNION"; e.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(ax); e.location = top; role(e, "steer"); M = (Matrix.Translation(top) @ e.rotation_quaternion.to_matrix().to_4x4()).inverted()
    for p in G["st"]: p.me.transform(M)
    f = join("forks", G["st"], e); obs = w + [b, f]; bk = plain("satin black", BLK, .42, .3)
    remat(obs, [("^Paint$", paint()), ("^Wheels$", plain("wheel", (.014, .014, .015), .30, .5, .6)), ("^Tires$", plain("tyre", (.016, .016, .017), .78, grain=260)), ("^Anodized$", plain("anodised", ORG, .30, .9)), ("Red_Plastic", plain("switch", (.6, .03, .01), .35)), ("^Seat$", plain("seat", (.016, .016, .018), .62, grain=420))]); return root, body, obs
def bike_marks(body, obs):
    d = decal("mark", (.9, .9, .88, 1)); b = obs[2]
    for s in (-1, 1): stick([b], (s * .15, 1.06, .845), (0, s, .10), (0, -s * .10 * s, 1), (-s, 0, -.15), .26, body, d)


def car(raw_):
    """the sports car: wheels straightened, badges and number plate gone"""
    P = raw(raw_ + "/car.blend", "License|Emblem"); T = Matrix.Translation((0, 2.25 - .09, 0)) @ Matrix.Rotation(math.pi, 4, "Z"); names = ["WheelRearR", "WheelRearL", "WheelFrontR", "WheelFrontL"]; root, body = rig(); tyre = {n: max((p for p in P if p.par == n), key=lambda p: p.d[1] * (p.name.startswith("Mesh"))) for n in names}
    for p in P: p.move(T)
    lo = min(t.a[2] for t in tyre.values()); obs = []; rest = [p for p in P if p.par not in names]
    for i, n in enumerate(names):
        M, c = straight(None, tyre[n]); mine = [p for p in P if p.par == n]; [p.move(M) for p in mine]; R = tyre[n].d[2] / 2; up = Matrix.Translation((0, 0, R - c.z)); [p.move(up) for p in mine]; c = tyre[n].c; pad = [p for p in mine if has("Pad", p.name)]; spin = [p for p in mine if p not in pad]; obs.append(role(join(f"wheel{i}", spin, root, c), f"wheel{i}")); obs.append(role(join(f"hub{i}", pad, root, c), f"hub{i}")); print("  wheel", n, c.round(3), "radius", round(R, 3))
    [p.move(Matrix.Translation((0, 0, -lo + 0.0))) for p in rest]; b = join("bodywork", rest, body); obs.append(b); bk = paint("black paint", (.010, .010, .012), .5, .22, .05)
    remat(obs, [("^Paint 1", paint()), ("^Paint 2", bk), ("^Glass$", glass("glass", (.012, .014, .016))), ("^Headlight$", lamp("headlamp", (1, .95, .86), 14)), ("^Brakelight$", lamp("taillamp", (1, .02, .005), 9)), ("^Signallight$", lamp("signal", (1, .25, .01), 2)), ("^Interior 3", plain("seat", (.55, .11, .004), .5)), ("^Rim2$", plain("rim edge", ORG, .25, .8, .6)), ("^Rim1$", plain("rim", (.016, .016, .018), .28, .7, .6)), ("^Tireside$", plain("tyre side", (.018, .018, .019), .66)), ("^Brake$", plain("caliper", ORG, .3, .5, .6))]); return root, body, obs
def car_marks(body, obs):
    b = obs[-1]; w = decal("mark", (.9, .9, .88, 1)); stick([b], (0, .18, .70), (1, 0, 0), (0, 0, 1), (0, 1, 0), .62, body, decal("mark2"))
    for s in (-1, 1): stick([b], (s * 1.0, 2.2, .42), (0, s, 0), (0, 0, 1), (-s, 0, 0), .95, body, w)


def tread(name="tyre", c=(.015, .015, .016), k=34, w=7.0, depth=.011, face=.72):
    """rubber with moulded blocks, drawn from the wheel's own axle so it turns with it"""
    m = Mat(name, color=c, rough=.80); o = m.t.nodes.new("ShaderNodeTexCoord").outputs[3]; q = m.t.nodes.new("ShaderNodeSeparateXYZ"); m.t.links.new(o, q.inputs[0]); x, y, z = (q.outputs[i] for i in range(3)); a = m.math("MULTIPLY", m.math("ARCTAN2", z, y), k / (2 * math.pi)); r = m.math("SQRT", m.math("ADD", m.math("MULTIPLY", y, y), m.math("MULTIPLY", z, z))); u = m.math("MULTIPLY", x, w); s = m.math("PINGPONG", m.math("ADD", a, m.math("MULTIPLY", m.math("ABSOLUTE", x), 5.0)), .5); g = m.math("PINGPONG", m.math("ADD", u, m.math("MULTIPLY", m.math("SINE", m.math("MULTIPLY", a, 2 * math.pi)), .10)), .5)
    b = m.math("MULTIPLY", m.math("MINIMUM", m.math("MULTIPLY", s, 9.0), 1.0), m.math("MINIMUM", m.math("MULTIPLY", g, 7.0), 1.0)); n = m.t.nodes.new("ShaderNodeBump"); n.inputs["Strength"].default_value = 1.0; n.inputs["Distance"].default_value = depth; m.t.links.new(b, n.inputs["Height"]); m.set(normal=n.outputs[0], color=m.mix(b, tuple(.35 * v for v in c), c)); return m.m
def pixels(name):
    im = bpy.data.images[name]; a = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(a); return im, a.reshape(im.size[1], im.size[0], 4)[::-1].copy()
def put(im, a): im.pixels.foreach_set(a[::-1].ravel().astype(np.float32)); im.update(); im.pack()
def wash(im, a, boxes, edge=3):
    """paint each box over with what surrounds it: (x0, y0, x1, y1) on a 640-pixel copy"""
    k = a.shape[0] / 640
    for b in boxes: x0, y0, x1, y1 = (int(v * k) for v in b); c = np.median(np.concatenate([a[y0:y1, x0 - edge:x0].reshape(-1, 4), a[y0:y1, x1:x1 + edge].reshape(-1, 4)]), 0); a[y0:y1, x0:x1] = c
    put(im, a)


def truck(raw_):
    """off-road pickup, the first of three in the file; the maker's letters are left out"""
    P = [q for q in (split(p, lambda c: np.abs(c[:, 0] + 3.14) < 1.5) for p in raw(raw_ + "/raptor.blend") if p.mat != "Color_A06") if q]; root, body = rig(); T0 = Matrix.Translation((3.14, 0, 0)); [p.move(T0) for p in P]; ty = next(p for p in P if p.mat == "Color_008"); lab, lo, hi = shells(ty); ok = [i for i in np.unique(lab) if .7 < (hi - lo)[i][2] < 1.1 and lo[i][2] < .2]; C = sorted([tuple((lo[i] + hi[i]) / 2) + ((hi - lo)[i][2] / 2,) for i in ok], key=lambda c: (round(c[1]), -np.sign(c[0]), -c[3])); print("  tyres", np.round(C, 2).tolist()); W = []
    for c in C:
        if not any(np.hypot(c[0] - w[0], c[1] - w[1]) < .5 for w in W): W.append(c)
    R = W[0][3]; near = lambda Q, c: (np.abs(Q[:, 0] - c[0]) < .26) & (np.hypot(Q[:, 1] - c[1], Q[:, 2] - c[2]) < R * 1.03); ym = (W[0][1] + W[-1][1]) / 2; T = Matrix.Translation((0, 3.0 - ym, R - W[0][2])); obs = []; rest = []; wheel = {i: [] for i in range(4)}
    for p in P:
        if p.mat in ("Color_008", "Color_004"):
            for i, c in enumerate(W[:4]): wheel[i] += [q for q in [split(p, lambda Q: near(Q, c))] if q]
            p = split(p, lambda Q: ~np.any([near(Q, c) for c in W[:4]], 0))
        if p: rest.append(p)
    lampy = lambda Q: (Q[:, 1] > 1.9) & (Q[:, 2] < 1.32); G = [p for p in rest if p.mat == "Translucent_Glass_Gray"]; rest = [p for p in rest if p not in G]; L = [q for q in (split(p, lampy) for p in G) if q]; G = [q for q in (split(p, lambda Q: ~lampy(Q)) for p in G) if q]
    for p in rest + L + G + sum(wheel.values(), []): p.move(T)
    for i, c in enumerate(W[:4]): obs.append(role(join(f"wheel{i}", wheel[i], root, T @ Vector(c[:3])), f"wheel{i}"))
    b = join("bodywork", rest, body); g = join("windows", G, body); l = join("lamps", L, body); bk = plain("satin black", BLK, .42, .25, .3); rim = plain("rim", (.018, .018, .020), .30, .75, .5); obs += [g, l, b]; remat([l], [(".", projector([(sx * .79, 1.035) for sx in (-1, 1)] + [(sx * .895, 1.035) for sx in (-1, 1)], .040))]); remat([g], [(".", glass())])
    remat(obs, [("^Color_005$", paint()), ("^Color_008$", tread()), ("^Color_00[43]$", rim), ("^Color_E02$", lamp("light bar", (1, .95, .86), 9)), ("^auto_82$", lamp("taillamp", (1, .02, .004), 5)), ("Gold", lamp("fog", (1, .78, .42), 6)), ("^Color_006$", paint("hooks", ORG, .2, .3)), ("^Color_000$", plain("steel", (.35, .35, .36), .25, 1)), ("^(Color_|material|grille)", bk)]); return root, body, obs
def truck_marks(body, obs):
    b = obs[-1]; stick([b], (0, .2, 1.08), (1, 0, 0), (0, 0, 1), (0, 1, 0), 1.18, body, decal("mark2"))
    for s in (-1, 1): stick([b], (s * 1.0, 2.75, 1.02), (0, s, 0), (0, 0, 1), (-s, 0, 0), 1.15, body, decal("mark", (.9, .9, .88, 1)))


def sled(raw_):
    """snow bike: a ski in front, a track behind; its blue parts become orange by swapping the red and blue channels"""
    P = raw(raw_ + "/snowbike.blend"); s = 1.62; a, b = np.min([p.a for p in P], 0), np.max([p.b for p in P], 0); print("  raw", a.round(3), b.round(3)); T = Matrix.Translation((0, 1.42, 0)) @ Matrix.Scale(s, 4) @ Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Translation((-.008, -(a[1] + b[1]) / 2, -a[2])); root, body = rig()
    turn = lambda p: p.c[1] < -1.13 - (.66 - p.c[2]) * .47 + .05 or (p.c[2] > .61 and p.c[1] < -1.05); st = [p for p in P if turn(p)]; bd = [p for p in P if not turn(p)]; [p.move(T) for p in P]; B = join("bodywork", bd, body); ax = Vector((0, -.425, .905)); top = T @ Vector((0, -1.13, .60)); e = bpy.data.objects.new("steer", None); bpy.context.scene.collection.objects.link(e); e.parent = body; e.rotation_mode = "QUATERNION"; e.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(ax); e.location = top; role(e, "steer"); M = (Matrix.Translation(top) @ e.rotation_quaternion.to_matrix().to_4x4()).inverted(); [p.me.transform(M) for p in st]; F = join("forks", st, e); obs = [F, B]
    for m in {x.material for o in obs for x in o.material_slots if x.material}:
        n = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if n is None: continue
        c = n.inputs["Base Color"].default_value
        if c[2] > c[0] * 1.4 and c[2] > .1: c[0], c[1], c[2] = ORG; n.inputs["Coat Weight"].default_value = .8; n.inputs["Roughness"].default_value = max(.25, n.inputs["Roughness"].default_value)
    remat(obs, [("CAROSS", plain("guard", (.030, .031, .034), .36, .55, .25)), ("^RED_METAL$", paint()), ("^Cuir$", plain("grip", (.014, .014, .015), .7)), ("^Material.010$", plain("seat", (.016, .016, .018), .6, grain=420))]); return root, body, obs
def sled_marks(body, obs):
    for s in (-1, 1): stick(obs, (s * .2, 1.60, .71), (0, s, 0), (0, 0, 1), (-s, 0, 0), .31, body, decal("mark", (.9, .9, .88, 1)))


def ski(raw_):
    """jet ski: flat-painted hull, red made orange, registration numbers left out"""
    P = raw(raw_ + "/seadoo.blend", "Icosphere"); P = [p for p in P if p.mat != "Registration"]; [p.move(Matrix.Rotation(math.pi / 2, 4, "X")) for p in P]; a, b = np.min([p.a for p in P], 0), np.max([p.b for p in P], 0); s = 3.35 / (b - a)[1]; print("  raw", a.round(3), b.round(3)); T = Matrix.Translation((0, 1.60, 0)) @ Matrix.Scale(s, 4) @ Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Translation((-(a + b)[0] / 2, -(a + b)[1] / 2, -a[2])); root, body = rig(); [p.move(T) for p in P]; B = join("bodywork", P, body)
    for n in ("Image_0", "Image_3"):
        im, q = pixels(n); red = (q[..., 0] > .5) & (q[..., 1] < .25); grn = (q[..., 1] > .5) & (q[..., 0] < .4); sg = lambda c: np.array([12.92 * v if v < .0031308 else 1.055 * v ** (1 / 2.4) - .055 for v in c]); q[red | grn, :3] = sg(ORG); put(im, q)
    for o in [B]:
        for x in o.material_slots:
            n = next((n for n in x.material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if n: n.inputs["Coat Weight"].default_value = .9; n.inputs["Coat Roughness"].default_value = .03
    import bmesh; bm = bmesh.new(); bm.from_mesh(B.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0004); bm.to_mesh(B.data); bm.free(); B.data.polygons.foreach_set("use_smooth", np.ones(len(B.data.polygons), bool)); B.data.set_sharp_from_angle(angle=math.radians(33)); return root, body, [B]
def ski_marks(body, obs):
    for s in (-1, 1): stick(obs, (s * .6, 2.05, .47), (0, s, 0), (0, 0, 1), (-s, 0, 0), .62, body, decal("mark", (.9, .9, .88, 1)))


def rv(raw_):
    """motorhome: the badge, studio sticker and plate painted out"""
    P = raw(raw_ + "/gmc.blend"); s = .85; lo = min(p.a[2] for p in P); T = Matrix.Translation((0, 3.95, 0)) @ Matrix.Scale(s, 4) @ Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Translation((0, 0, -lo)); ax = sorted([p for p in P if p.mat == "clay.001"], key=lambda p: -p.c[1]); rest = [p for p in P if p not in ax]; root, body = rig(); [p.move(T) for p in P]; obs = []
    for i, p in enumerate(ax):
        for j, sg in enumerate((1, -1)): q = split(p, lambda Q: Q[:, 0] * sg > 0); obs.append(role(join(f"wheel{2 * i + j}", [q], root, q.c), f"wheel{2 * i + j}"))
    win = [p for p in rest if p.mat == "windows"]; g = join("windows", win, body); b = join("bodywork", [p for p in rest if p not in win], body); remat([g], [(".", glass("glass", (.020, .022, .025)))]); obs += [g, b]
    for n in ("Image_0", "Image_1", "Image_3"): im, a = pixels(n); wash(im, a, [(541, 438, 564, 497), (131, 469, 148, 509), (42, 12, 66, 24), (452, 63, 474, 76)])
    m = next(m for m in bpy.data.materials if m.name.startswith("clay") and "001" not in m.name); n = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); n.inputs["Coat Weight"].default_value = .5; n.inputs["Coat Roughness"].default_value = .04; l = n.inputs["Base Color"].links[0]; h = m.node_tree.nodes.new("ShaderNodeHueSaturation"); h.inputs["Hue"].default_value = .488; h.inputs["Saturation"].default_value = 1.12; m.node_tree.links.new(l.from_socket, h.inputs["Color"]); m.node_tree.links.new(h.outputs[0], n.inputs["Base Color"]); return root, body, obs
def rv_marks(body, obs):
    for s in (-1, 1): stick([obs[-1]], (s * 1.3, 3.1, 2.12), (0, s, 0), (0, 0, 1), (-s, 0, 0), 1.9, body, decal("mark", (.95, .93, .86, 1)))


if __name__ == "__main__":
    a, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
    for n in sys.argv[3:]:
        frame(); r, b, o = globals()[n](a); bpy.context.view_layer.update(); f = globals().get(n + "_marks")
        if f: f(b, o)
        save(out, n)
