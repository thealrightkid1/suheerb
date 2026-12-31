"""Small modelling kit on top of Blender: noise, meshes, car-body panels, lofts, instancing, shader nodes."""
import bpy, math
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
import shapely
from shapely.geometry import Polygon, box

rng = np.random.default_rng(5)
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))


# ---------------------------------------------------------------- noise
_P = np.random.default_rng(11).random((256, 256)).astype(np.float64)
def vnoise(x, y, grad=False):
    x, y = np.asarray(x, float), np.asarray(y, float); i, j = np.floor(x).astype(int), np.floor(y).astype(int); f, g = x - i, y - j
    u, v = f * f * f * (f * (f * 6 - 15) + 10), g * g * g * (g * (g * 6 - 15) + 10)
    a, b, c, d = _P[i & 255, j & 255], _P[(i + 1) & 255, j & 255], _P[i & 255, (j + 1) & 255], _P[(i + 1) & 255, (j + 1) & 255]
    n = a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v
    if not grad: return n * 2 - 1
    du, dv = 30 * f * f * (f * (f - 2) + 1), 30 * g * g * (g * (g - 2) + 1)
    return n * 2 - 1, 2 * du * ((b - a) + (a - b - c + d) * v), 2 * dv * ((c - a) + (a - b - c + d) * u)
def fbm(x, y, o=5, g=.5):
    s, a = 0, 1
    for k in range(o): s = s + a * vnoise(x + 17.3 * k, y - 9.1 * k); x, y = 1.98 * (.8 * x - .6 * y), 1.98 * (.6 * x + .8 * y); a *= g
    return s


# ---------------------------------------------------------------- meshes
def mesh(name, v, f, mat=None, smooth=True, uv=None, attr=None, parent=None, hide=False):
    """v (n,3); f (m,3|4) or list of polygons"""
    me = bpy.data.meshes.new(name); v = np.asarray(v, np.float32); me.vertices.add(len(v)); me.vertices.foreach_set("co", v.ravel())
    if isinstance(f, np.ndarray): L = f.ravel().astype(np.int32); n = np.full(len(f), f.shape[1], np.int32)
    else: L = np.fromiter((i for p in f for i in p), np.int32); n = np.array([len(p) for p in f], np.int32)
    me.loops.add(len(L)); me.loops.foreach_set("vertex_index", L); me.polygons.add(len(n))
    me.polygons.foreach_set("loop_start", np.r_[0, np.cumsum(n)[:-1]].astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.full(len(n), smooth))
    if uv is not None: me.uv_layers.new(name="UV").data.foreach_set("uv", np.asarray(uv, np.float32)[L].ravel())
    for k, a in (attr or {}).items(): me.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", np.asarray(a, np.float32))
    me.update(calc_edges=True); me.validate()
    for m in (mat if isinstance(mat, (list, tuple)) else [mat]):
        if m: me.materials.append(m)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    if parent: o.parent = parent
    return o


def grid(nu, nv, wrap_u=False):
    i = np.arange(nu if wrap_u else nu - 1)[:, None]; j = np.arange(nv - 1)[None]; i2 = (i + 1) % nu
    return np.stack([i * nv + j, i2 * nv + j, i2 * nv + j + 1, i * nv + j + 1], -1).reshape(-1, 4)


def rpoly(pts, r=.03):
    """polygon with rounded corners"""
    p = Polygon(pts); return p.buffer(-r, join_style="mitre").buffer(2 * r, quad_segs=10).buffer(-r, quad_segs=10) if r else p


def panel(name, poly, S, mat, r=.008, depth=.03, g=.03, flip=False, parent=None, thick=None):
    """A pressed-metal panel. poly lives in (u,v) metres; S(u,v)->(n,3) is the outer skin. Edges roll inward with radius r."""
    e = 1e-4
    def N(u, v):
        n = np.cross(S(u + e, v) - S(u - e, v), S(u, v + e) - S(u, v - e)); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12; return -n if flip else n
    V, F, base, cons, P2 = [], [], 0, [], []; rings = [poly.exterior] + list(poly.interiors); st = max(g * .5, r * 1.2); folds = []
    for ring in rings:
        L = ring.length; m = max(8, int(L / st)); c = np.array([ring.interpolate(i / m, True).coords[0] for i in range(m)])
        corner = np.array(ring.coords[:-1]); s = np.array([ring.project(shapely.Point(q)) for q in corner]) if len(corner) < 40 else np.empty(0)
        if len(s): allS = np.unique(np.round(np.r_[np.arange(m) * L / m, s], 5)); c = np.array([ring.interpolate(q).coords[0] for q in allS])
        t = np.roll(c, -1, 0) - np.roll(c, 1, 0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12; nn = np.column_stack([-t[:, 1], t[:, 0]])
        if not shapely.contains_xy(poly, *(c + nn * r * .5).T).mean() > .5: nn = -nn
        folds.append((c, nn, base)); P2.append(c + nn * r); cons += [(base + i, base + (i + 1) % len(c)) for i in range(len(c))]; base += len(c)
    x0, y0, x1, y1 = poly.bounds; gx, gy = np.meshgrid(np.arange(x0 + g / 2, x1, g), np.arange(y0 + g / 2, y1, g)); q = np.column_stack([gx.ravel(), gy.ravel()])
    q = q[shapely.contains_xy(poly.buffer(-r - g * .45), q[:, 0], q[:, 1])]; P = np.concatenate(P2 + [q])
    vo, _, fo, *_ = delaunay_2d_cdt([Vector(a) for a in P], cons, [], 0, 1e-7); vo = np.array([tuple(a) for a in vo]); fo = np.array([list(a) for a in fo])
    inner = poly.buffer(-r * .98); c = vo[fo].mean(1); fo = fo[shapely.contains_xy(inner, c[:, 0], c[:, 1])]
    a = vo[fo]; area = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]) if a.shape[-1] == 3 else (a[:, 1, 0] - a[:, 0, 0]) * (a[:, 2, 1] - a[:, 0, 1]) - (a[:, 1, 1] - a[:, 0, 1]) * (a[:, 2, 0] - a[:, 0, 0])
    fo = np.where((area > 0)[:, None], fo, fo[:, ::-1]); verts = [S(vo[:, 0], vo[:, 1])]; faces = [fo if not flip else fo[:, ::-1]]; uv = [vo]; n = len(vo)
    for c, nn, _ in folds:
        th = np.linspace(0, np.pi / 2, 5); lev = [(r * (1 - math.sin(a)), r * (1 - math.cos(a))) for a in th] + [(0, depth)]; m = len(c); idx = []
        for ins, dep in lev:
            p = c + nn * ins; verts.append(S(p[:, 0], p[:, 1]) - N(p[:, 0], p[:, 1]) * dep); uv.append(p); idx.append(n + np.arange(m)); n += m
        for a, b in zip(idx[:-1], idx[1:]): faces.append(np.column_stack([a, np.roll(a, -1), np.roll(b, -1)])); faces.append(np.column_stack([a, np.roll(b, -1), b]))
    o = mesh(name, np.concatenate(verts), np.concatenate(faces), mat, uv=np.concatenate(uv), parent=parent)
    import bmesh; bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4); bm.to_mesh(o.data); bm.free()
    return o


def rbox(name, size, loc, mat, r=.02, seg=3, parent=None, rot=(0, 0, 0)):
    import bmesh; bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if r: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(r, min(size) * .49), segments=seg, profile=.5, affect="EDGES", clamp_overlap=True)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.polygons.foreach_set("use_smooth", np.full(len(me.polygons), bool(r))); me.materials.append(mat)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location = loc; o.rotation_euler = rot; o.parent = parent
    return o


def lathe(name, prof, mat, n=64, parent=None, axis="x"):
    """prof: (radius, offset along axis)"""
    p = np.array(prof); a = np.linspace(0, 2 * np.pi, n, endpoint=False); c, s = np.cos(a)[:, None], np.sin(a)[:, None]
    X, R = np.broadcast_to(p[:, 1], (n, len(p))), p[:, 0][None]
    return mesh(name, np.stack([X, R * c, R * s], -1).reshape(-1, 3), grid(n, len(p), True), mat, parent=parent)


def tube(name, path, rad, mat, n=8, parent=None):
    P = np.asarray(path, float); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); up = np.array([0, 0, 1.]) if abs(T[0, 2]) < .9 else np.array([1., 0, 0])
    A = np.cross(T, up); A /= np.linalg.norm(A, axis=1, keepdims=True); B = np.cross(T, A); a = np.linspace(0, 2 * np.pi, n, endpoint=False); rad = np.broadcast_to(rad, len(P))
    v = P[:, None] + rad[:, None, None] * (np.cos(a)[None, :, None] * A[:, None] + np.sin(a)[None, :, None] * B[:, None])
    i = np.arange(len(P) - 1)[:, None] * n; j = np.arange(n)[None]; k = (j + 1) % n
    return mesh(name, v.reshape(-1, 3), np.stack([i + j, i + k, i + n + k, i + n + j], -1).reshape(-1, 4), mat, parent=parent)


def scatter(name, child, pos, scale, yaw, tilt=0.0):
    """instance child at many places through little hidden faces (cheap in memory, quick to trace)"""
    n = len(pos); scale = np.broadcast_to(scale, n); h = scale / 2; c, s = np.cos(yaw), np.sin(yaw)
    ex = np.column_stack([c, s, tilt * rng.normal(0, 1, n)]); ey = np.column_stack([-s, c, tilt * rng.normal(0, 1, n)])
    q = np.stack([pos - ex * h[:, None] - ey * h[:, None], pos + ex * h[:, None] - ey * h[:, None], pos + ex * h[:, None] + ey * h[:, None], pos - ex * h[:, None] + ey * h[:, None]], 1)
    o = mesh(name, q.reshape(-1, 3), np.arange(4 * n).reshape(-1, 4), None, smooth=False)
    o.instance_type = "FACES"; o.use_instance_faces_scale = True; o.show_instancer_for_render = False; child.parent = o; child.location = (0, 0, 0)
    return o


# ---------------------------------------------------------------- shader nodes
class Mat:
    """terse node building:  m = Mat('x'); m.noise(...)"""
    def __init__(s, name, **pbr):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.t = s.m.node_tree; s.b = next(n for n in s.t.nodes if n.type == "BSDF_PRINCIPLED"); s.out = next(n for n in s.t.nodes if n.type == "OUTPUT_MATERIAL"); s.set(**pbr)
    def set(s, **k):
        for a, v in k.items():
            i = s.b.inputs[{"color": "Base Color", "rough": "Roughness", "metal": "Metallic", "coat": "Coat Weight", "coatr": "Coat Roughness", "normal": "Normal", "alpha": "Alpha", "emit": "Emission Color",
                            "power": "Emission Strength", "trans": "Transmission Weight", "ior": "IOR", "spec": "Specular IOR Level", "sheen": "Sheen Weight", "sss": "Subsurface Weight"}[a]]; s.put(i, v)
    def put(s, i, v):
        if i.type == "RGBA" and isinstance(v, (int, float)): v = (v, v, v)
        if hasattr(v, "is_output") or isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, i)
        elif isinstance(v, (tuple, list)) and len(v) == 3 and i.type == "RGBA": i.default_value = (*v, 1)
        else: i.default_value = v
    def node(s, kind, out=0, props={}, **inp):
        n = s.t.nodes.new(kind)
        for k, v in props.items(): setattr(n, k, v)
        for k, v in inp.items(): s.put(n.inputs[int(k[1:])] if k[0] == "i" and k[1:].isdigit() else n.inputs[k.replace("_", " ")], v)
        return n.outputs[out]
    def math(s, op, a, b=0.0, c=0.0): return s.node("ShaderNodeMath", props={"operation": op}, i0=a, i1=b, i2=c)
    def uv(s): return s.node("ShaderNodeUVMap")
    def pos(s): return s.node("ShaderNodeNewGeometry", 0)
    def nrm(s): return s.node("ShaderNodeNewGeometry", 1)
    def xyz(s, v): n = s.t.nodes.new("ShaderNodeSeparateXYZ"); s.put(n.inputs[0], v); return n.outputs
    def attr(s, a): return s.node("ShaderNodeAttribute", 2, {"attribute_name": a})
    def noise(s, v, scale, detail=4.0, rough=.55, out=0, dist=0.0): return s.node("ShaderNodeTexNoise", out, Vector=v, Scale=scale, Detail=detail, Roughness=rough, Distortion=dist)
    def scalev(s, v, k): return s.node("ShaderNodeVectorMath", props={"operation": "MULTIPLY"}, i0=v, i1=k)
    def ramp(s, f, stops):
        n = s.t.nodes.new("ShaderNodeValToRGB"); e = n.color_ramp.elements
        while len(e) < len(stops): e.new(.5)
        for a, (p, c) in zip(e, stops): a.position = p; a.color = (*c, 1) if isinstance(c, (tuple, list)) else (c, c, c, 1)
        s.put(n.inputs[0], f); return n.outputs[0]
    def step(s, f, a, b): return s.node("ShaderNodeMapRange", props={"interpolation_type": "SMOOTHSTEP"}, i0=f, i1=a, i2=b)
    def mix(s, f, a, b, mode="MIX"):
        n = s.t.nodes.new("ShaderNodeMix"); n.data_type = "RGBA"; n.blend_type = mode; s.put(n.inputs[0], f); s.put(n.inputs[6], a); s.put(n.inputs[7], b); return n.outputs[2]
    def bump(s, h, strength=.4, dist=.02, normal=None):
        k = dict(Strength=strength, Distance=dist, Height=h)
        if normal is not None: k["Normal"] = normal
        return s.node("ShaderNodeBump", **k)
    def leafy(s, col, translucent=.45, rough=.55, tcol=None):
        """leaf: part reflects, part glows through when the sun is behind it"""
        s.set(color=col, rough=rough, spec=.35); t = s.node("ShaderNodeBsdfTranslucent", Color=tcol or col); s.t.links.new(s.node("ShaderNodeMixShader", i0=translucent, i1=s.b.outputs[0], i2=t), s.out.inputs[0]); return s
