"""
The finished locations, ray traced with the approved cameras and choreography.
  python world.py MODELS OUTDIR wide|phone scale samples LEG frame [frame ...]      LEG 0-5; frames a:b or a:b:step or single
One multilayer EXR per frame: picture, distance, and how much of each pixel is vehicle. Frames already on disk are skipped.
"""
import sys, os, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..", "motokloz-next-ride"), os.path.join(HERE, "..", "motokloz-road")]
import bpy, numpy as np, story as S, sets, scene as RS, spray as SP, world_kit as WK, driver
from mathutils import Matrix, Vector as Vec, Quaternion
from scipy.spatial import cKDTree
from kit import *
from story import LEGS, FPS, MID, pose, camera, Rz, to_local
SIZE = dict(wide=(1920, 804), phone=(1080, 1920)); r = np.random.default_rng(3); V3 = lambda *a: tuple(float(x) for x in a)
HIT = dict(bike=(0, -.72, 0), car=(1, 0, .5), sled=(.5, 1, .1), ski=(.5, 0, 0), truck=(1, 0, .1), rv=(0, 0, .5)); HMAX = {}
HOT = (1, .62, .30)


# ------------------------------------------------------------------ which frames need which place
def plates(fmt, k):
    """film frames that show leg k: (frame, vehicle state)   state: whole | leave | arrive | empty"""
    o = []
    for i in range(S.NF):
        t = i / FPS; sh = S.shot_at(t)
        if sh.card: continue
        q = float(sh.q(t - sh.t0)); J = S.jolt_at(sh, t - sh.t0); w = S.WAIT
        if J:
            if J[0] == k and J[1] < S.GONE: o.append((i, "whole" if J[1] < w else "leave" if J[1] < .52 + w else "empty", J[1]))
            if J[0] + 1 == k and J[1] > .76 + w: o.append((i, "arrive" if J[1] < 1.9 + w else "whole", J[1]))
        elif S.leg_at(q) == k: o.append((i, "whole", 0.))
    return o



# ------------------------------------------------------------------ vehicles
class Cast:
    """one finished model and its rider, driven by the story; can dissolve from the point of impact"""
    def __init__(s, d, kind):
        def fetch(n):
            with bpy.data.libraries.load(f"{d}/{n}.blend") as (a, b): b.objects = a.objects
            o = [o for o in b.objects if o]; [bpy.context.scene.collection.objects.link(x) for x in o]; return o
        obs = fetch(kind); role = {o["role"]: o for o in obs if "role" in o}; s.kind, s.root, s.body = kind, role["root"], role["body"]; pick = lambda n: [role[f"{n}{i}"] for i in range(sum(k.startswith(n) for k in role))]; s.wh, s.hub, s.steer = pick("wheel"), pick("hub"), role.get("steer"); s.root.matrix_world = Matrix(); bpy.context.view_layer.update(); s.rider = None
        if kind in driver.RIDE: new = fetch("rider"); rr = next(o for o in new if o.get("role") == "root"); s.rider = driver.Rider(next(o for o in new if o.get("role") == "rider")); rr.parent = s.root; rr.matrix_parent_inverse = Matrix(); rr.matrix_basis = Matrix(); obs += new
        s.obs = obs; bpy.context.view_layer.update(); s.move = [s.root, s.body, *s.wh, *s.hub, *([s.steer] if s.steer else [])]; s.m0 = {o: o.matrix_local.copy() for o in s.move}; s.feel = {}; s.ax = None
        if s.steer: m = s.root.matrix_world.inverted() @ s.steer.matrix_world; s.ax = np.array(m.translation), np.array(m.to_3x3().col[2].normalized())
        for o in s.move: o.rotation_mode = "QUATERNION"
        z = np.load(f"{d}/{kind}.npz"); m = z["tri"].mean(1) - [0, MID[kind], 0]; s.hm = float(np.linalg.norm(m - HIT[kind], axis=1).max()); s.mats = []; s.shown = True
        for M in {m for o in obs if o.type == "MESH" for m in o.data.materials if m}: s.wire(M)
        s.state(99.)
    def wire(s, M):
        t = M.node_tree; W = Mat.__new__(Mat); W.t = t; out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL"); src = out.inputs[0].links[0].from_socket; v = t.nodes.new("ShaderNodeValue"); w = t.nodes.new("ShaderNodeValue"); tc = t.nodes.new("ShaderNodeTexCoord"); tc.object = s.root
        d = W.node("ShaderNodeVectorMath", 1, {"operation": "DISTANCE"}, i0=tc.outputs["Object"], i1=V3(HIT[s.kind][0], HIT[s.kind][1] + MID[s.kind], HIT[s.kind][2])); rk = W.math("ADD", W.math("DIVIDE", d, s.hm), W.math("MULTIPLY", W.math("SUBTRACT", W.noise(tc.outputs["Object"], 9, 2), .5), .16)); e = W.math("MULTIPLY", W.math("SUBTRACT", v.outputs[0], rk), w.outputs[0]); on = W.math("GREATER_THAN", e, 0.0); gl = W.math("ADD", W.math("MULTIPLY", W.math("EXPONENT", W.math("MULTIPLY", e, -30.0)), 6.0), W.math("MULTIPLY", W.math("EXPONENT", W.math("MULTIPLY", e, -6.0)), .22))
        em = W.node("ShaderNodeEmission", Color=(1, .40, .085, 1), Strength=gl); add = t.nodes.new("ShaderNodeAddShader"); t.links.new(src, add.inputs[0]); t.links.new(em, add.inputs[1]); mx = W.node("ShaderNodeMixShader", i0=on, i1=W.node("ShaderNodeBsdfTransparent"), i2=add.outputs[0]); ao = t.nodes.new("ShaderNodeOutputAOV"); ao.aov_name = "veh"; ao.inputs[1].default_value = 1.0; s.mats.append((t, out, src, mx, v, w, ao, on))
    def state(s, u, way=1.0):
        """u: how far the dissolve front has travelled (0..1 of the vehicle); way +1 appears behind it, -1 disappears behind it. 99 = whole"""
        for t, out, src, mx, v, w, ao, on in s.mats:
            whole = u > 50
            if whole != (out.inputs[0].links[0].from_socket == src) or not whole:
                t.links.new(src if whole else mx, out.inputs[0])
                if whole: [t.links.remove(l) for l in list(ao.inputs[1].links)]; ao.inputs[1].default_value = 1.0
                else: t.links.new(on, ao.inputs[1])
            if not whole: v.outputs[0].default_value = u; w.outputs[0].default_value = way
    def show(s, on):
        if on != s.shown: [setattr(o, "hide_render", not on) for o in s.obs]; s.shown = on
    def turn(s, o):
        """how far the bars or front wheels are turned into the slide"""
        k = s.kind; f = s.feel.get(id(o.L)) if getattr(o, "L", None) is not None else None; c = .28 * f.at(o.s)["turn"] * max(0., 1 - o.v / 30) if f else 0.; return float(np.clip(-o.sl * (.72 if s.steer else .55) + c, -.5, .5))
    def drive(s, L, P, f, extra=0.0, eye=None, glance=0.0):
        """P: poses at three instants inside the exposure, keyed at f, f+.25, f+.5"""
        for o in s.move: o.animation_data_clear()
        if s.rider: s.rider.arm.animation_data_clear()
        prev = {}
        def put(o, M, t): l, q, c = M.decompose(); q = q if o not in prev or prev[o].dot(q) >= 0 else -q; prev[o] = q; o.location, o.rotation_quaternion, o.scale = l, q, c; o.keyframe_insert("location", frame=t); o.keyframe_insert("rotation_quaternion", frame=t)
        a0 = P[0].dist + extra; y = Matrix.Translation((0, -MID[s.kind], 0)); c = Vec((0, MID[s.kind], .35)); m0 = s.m0
        for j, o in enumerate(P):
            lg = getattr(o, "L", None)
            if lg is not None and id(lg) not in s.feel: s.feel[id(lg)] = driver.Feel(lg, S.DS)
            t = f + .25 * j; R = Rz(-L.ang) @ o.R; p = to_local(L, o.p); put(s.root, Matrix.Translation(Vec(p)) @ Matrix(R.tolist()).to_4x4() @ y, t); B = Matrix(S.rot(*o.sway, 0).tolist()).to_4x4(); put(s.body, Matrix.Translation(c) @ B @ Matrix.Translation(-c) @ m0[s.body], t); st = s.turn(o)
            if s.steer: put(s.steer, m0[s.steer] @ Matrix.Rotation(st, 4, "Z"), t); g, a = s.ax; G4 = Matrix.Translation(Vec(g)) @ Matrix.Rotation(st, 4, Vec(a)) @ Matrix.Translation(-Vec(g))
            a = -(a0 + (o.dist - P[0].dist if abs(o.dist - P[0].dist) < 3 else P[0].v * .5 / FPS * .5 * j)) / S.WHEEL.get(s.kind, 1)
            for w in s.wh:
                g = m0[w].translation; spin = Matrix.Translation(g) @ Matrix(S.rot(math.fmod(a, 2 * math.pi), 0, 0).tolist()).to_4x4() @ Matrix.Translation(-g); front = g.y > MID[s.kind]; W = (G4 if s.steer else Matrix.Translation(g) @ Matrix.Rotation(st, 4, "Z") @ Matrix.Translation(-g)) if front else Matrix(); put(w, W @ spin @ m0[w], t)
            for w in s.hub: g = m0[w].translation; put(w, Matrix.Translation(g) @ Matrix.Rotation(st if g.y > MID[s.kind] else 0, 4, "Z") @ Matrix.Translation(-g) @ m0[w], t)
            if s.rider: q = s.feel[id(lg)].at(o.s) if lg is not None else dict.fromkeys(("acc", "brk", "R", "Rl", "P", "Pl", "turn", "sl", "jig", "drop"), 0.); v = o.R.T @ (eye - o.p) if eye is not None else None; s.rider.put(s.rider.solve(**driver.alive(s.kind, q, st, s.ax, (glance, math.atan2(-v[0], v[1]), math.atan2(1.45 - v[2], math.hypot(v[0], v[1]))) if glance > 0 else None)), frame=t)


def fill(C, K, L, o, eye):
    """a large soft light carried beside the camera, falling on the vehicles alone, as on a car-commercial set"""
    l = bpy.data.objects.get("fill")
    if l is None:
        d = bpy.data.lights.new("fill", "AREA"); d.shape = "RECTANGLE"; d.size, d.size_y = 3.6, 2.2; d.color = (1, .95, .88); l = bpy.data.objects.new("fill", d); bpy.context.scene.collection.objects.link(l); g = bpy.data.collections.new("lit"); [g.objects.link(x) for c in C.values() for x in c.obs if x.type == "MESH"]; l.light_linking.receiver_collection = g
    c = np.array(to_local(L, o.p)) + [0, 0, .7]; v = eye - c; r = np.linalg.norm(v); side = np.cross(v / r, [0, 0, 1.]); p = c + v / r * 3.4 + side * 1.0 + [0, 0, 1.5]; l.location = Vec(p); l.rotation_euler = Vec(c - p).to_track_quat("-Z", "Y").to_euler(); l.data.energy = FILL.get(K.kind, 90)
FILL = dict(bike=170, car=110)


FSTOP = {"Ignition": 2.2, "Burning rubber": 2.8, "House at full send": 2.8, "Full lean": 3.2}
def main():
    md, out, fmt, scale, spp, k = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6]); want = []
    for a in sys.argv[7:]: b = list(map(int, a.split(":"))); want += list(range(b[0], b[1] + 1, b[2] if len(b) > 2 else 1)) if len(b) > 1 else b
    todo = [p for p in plates(fmt, k) if p[0] in set(want) and not os.path.exists(f"{out}/{fmt}_{p[0]:04d}_{k}.exr")]; os.makedirs(out, exist_ok=True)
    if not todo: return print("NOTHING TO DO")
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"; s = bpy.context.scene; s.render.fps = FPS; t0 = time.time(); WK.CACHE = md; K = WK.Loc(k); L = LEGS[k]; W, H = (int(x * scale) // 2 * 2 for x in SIZE[fmt])
    need = {L.kind} | ({LEGS[k + 1].kind} if 0 else set()) | ({m.kind for m in S.MATES} if k == 5 else set()); C = {n: Cast(md, n) for n in need}; print("MODELS", round(time.time() - t0, 1), flush=True); cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); s.collection.objects.link(co); s.camera = co; cam.sensor_fit = "HORIZONTAL"; cam.sensor_width = 36; cam.clip_end = 40000; cam.clip_start = .05; co.rotation_mode = "QUATERNION"
    R_, c = s.render, s.cycles; R_.engine = "CYCLES"; R_.resolution_x, R_.resolution_y = W, H; R_.use_persistent_data = True; R_.use_motion_blur = True; R_.motion_blur_shutter = .5; R_.motion_blur_position = "START"; c.samples = spp; c.use_adaptive_sampling = True; c.adaptive_threshold = .05; c.use_denoising = True; c.denoising_prefilter = "FAST"; c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 4; c.sample_clamp_direct = 30; c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 5, 2, 3, 3, 10
    vl = s.view_layers[0]; vl.use_pass_mist = True; vl.use_pass_z = True; a = vl.aovs.add(); a.name = "veh"; a.type = "VALUE"; ms = s.world.mist_settings; ms.start, ms.depth, ms.falloff = 0, 9000, "INVERSE_QUADRATIC"; i_ = R_.image_settings
    try: i_.media_type = "MULTI_LAYER_IMAGE"
    except Exception: pass
    i_.file_format = "OPEN_EXR_MULTILAYER"; i_.color_depth = "16"; i_.exr_codec = "DWAA"; print("BUILT", round(time.time() - t0, 1), flush=True)
    if os.environ.get("STATS"): import _cycles; _cycles.enable_print_stats()
    if os.environ.get("TWEAK"): exec(os.environ["TWEAK"], dict(R_=R_, c=c, bpy=bpy, s=s))      # for timing experiments
    for i, st, a in todo:
        t1 = time.time(); t = i / FPS; sh = S.shot_at(t); ts = [min(t + .25 * j / FPS, sh.t1 - 1e-4) for j in range(3)]; qs = [float(sh.q(np.clip(x - sh.t0, 0, sh.dur))) for x in ts]; P = [pose(q) for q in qs]; co.animation_data_clear(); pv = None
        for j, x in enumerate(ts):
            p, R, f = camera(sh, x, fmt); q = Matrix((Rz(-L.ang) @ R).tolist()).to_quaternion(); q = -q if pv and pv.dot(q) < 0 else q; pv = q; co.location = Vec(to_local(L, p)); co.rotation_quaternion = q; co.keyframe_insert("location", frame=i + .25 * j); co.keyframe_insert("rotation_quaternion", frame=i + .25 * j)
            if j == 1: cam.lens = f * 36 / (1280 if fmt == "wide" else 720); eye = np.array(co.location); d = np.linalg.norm(p - P[1].p); cam.dof.use_dof = True; cam.dof.focus_distance = max(.6, d - .5 * min(1, d / 6)); cam.dof.aperture_fstop = FSTOP.get(sh.name, 4.5)
        lead = C[L.kind]; spin = lambda o: 15 * min(o.s, 1.8) if o.kind == "car" and o.k == 1 else 0
        if k != 5 or st != "whole" or True: lead.show(st != "empty"); near = min((t - sh.t0 - tj for j_, tj in sh.jolt), key=abs, default=9.); lead.drive(L, P, i, spin(P[0]), np.array(S.camera(sh, t, fmt)[0]), float(S.ss(-.15, .35, near)) if near < 2 else 0.0); fill(C, K, L, P[1], eye); lead.state(99.) if st in ("whole", "empty") else lead.state((a - S.WAIT + .01 - .03) / .42, -1.) if st == "leave" else lead.state((a - S.WAIT + .01 - .79) / .42, 1.)
        if st == "arrive" and (a - S.WAIT - .79) / .42 > 1.25: lead.state(99.)
        if k == 5:
            x = [q - L.g0 for q in qs]
            for m in S.MATES:
                n = C[m.kind]; u = (x[0] - m.t0 - .10) / .42; n.show(u > 0)
                if u > 0: n.drive(L, [m.pose(z) for z in x], i); n.state(99. if u > 1.25 else u)
        t2 = time.time(); K.update(i, qs[1], eye, to_local(L, P[1].p), sh, t); t3 = time.time(); s.frame_set(i); t4 = time.time(); p = f"{out}/{fmt}_{i:04d}_{k}.exr"; R_.filepath = p + ".part.exr"; bpy.ops.render.render(write_still=True); os.replace(p + ".part.exr", p); print("FRAME", fmt, k, i, st, sh.name, round(time.time() - t1, 1), "of which posing", round(t2 - t1, 1), "scenery", round(t3 - t2, 1), "update", round(t4 - t3, 1), flush=True)


if __name__ == "__main__": main()
