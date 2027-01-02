"""Every finished vehicle (with its rider) as plain coloured triangles, for previews and for the strokes of light:  python export.py MODELDIR name [name ...]"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import bpy, numpy as np, driver
from mathutils import Matrix


def look(m):
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m and m.node_tree else None
    if b is None: return (.05, .05, .05, 0, .5)
    i = b.inputs; c = i["Base Color"].default_value; e = i["Emission Color"].default_value; p = i["Emission Strength"].default_value if max(e[:3]) > 0 else 0; n = m.name.lower()
    if p > 3 or "lamp" in n and p > 0: return (e[0], e[1], e[2], 1, .2)
    if i["Base Color"].is_linked: c = (.62, .05, .004) if any(k in n for k in ("paint", "orange", "image_0")) else (.03, .03, .033)
    return (c[0], c[1], c[2], 0, i["Roughness"].default_value)


def whole(d, name):
    bpy.ops.wm.open_mainfile(filepath=f"{d}/{name}.blend"); obs = list(bpy.context.scene.objects); role = {o["role"]: o for o in obs if "role" in o}; wheels = [role[f"wheel{i}"] for i in range(sum(k.startswith("wheel") for k in role))]
    if name in driver.RIDE:
        with bpy.data.libraries.load(f"{d}/rider.blend") as (a, b): b.objects = a.objects
        new = [o for o in b.objects if o]; [bpy.context.scene.collection.objects.link(o) for o in new]; R = driver.Rider(next(o for o in new if o.get("role") == "rider")); R.put(R.solve(**driver.RIDE[name])); obs += new
    return obs, wheels
def moment(d, name):
    """the vehicle and rider exactly as they are while one change is under way: sled@1in = the snow bike forming after the second hit, sled@2out = leaving after the third"""
    import world as W; S = W.S; kind, w = name.split("@"); j, out = int(w[0]), w[1:] == "out"; bpy.ops.wm.read_factory_settings(use_empty=True); C = W.Cast(d, kind); sh = next(s for s in S.SHOTS if s.jolt and any(a == j for a, b in s.jolt)); t = sh.t0 + next(b for a, b in sh.jolt if a == j) + S.WAIT + (.22 if out else 1.0)
    L = S.LEGS[j + (not out)]; P = [S.pose(float(sh.q(t + x / 60 - sh.t0)), j + (not out)) for x in range(3)]; near = S.WAIT + (.22 if out else 1.0); C.drive(L, P, 1, 0, np.array(S.camera(sh, t, "wide")[0]), float(S.ss(-.15, .35, near))); bpy.context.scene.frame_set(1); bpy.context.view_layer.update(); return C, C.obs, C.wh


d = sys.argv[1]
for name in sys.argv[2:]:
    C_ = None
    if "@" in name: C_, obs, wheels = moment(d, name)
    else: obs, wheels = whole(d, name)
    RI = np.array(C_.root.matrix_world.inverted()) if C_ else np.eye(4)
    bpy.context.view_layer.update(); piv = [(RI @ np.array([*w.matrix_world.translation, 1]))[:3] for w in wheels]; T, C, G = [], [], []; total = sum(len(o.data.polygons) for o in obs if o.type == "MESH"); dg = bpy.context.evaluated_depsgraph_get()
    def group(o):
        while o:
            if o in wheels: return wheels.index(o) + 1
            o = o.parent
        return 0
    for o in obs:
        if o.type != "MESH" or not len(o.data.polygons) or o.hide_render: continue
        q = o.modifiers.new("thin", "DECIMATE"); q.ratio = min(1, max(70000 / total, 300 / len(o.data.polygons))); dg.update(); e = o.evaluated_get(dg); me = e.to_mesh(); me.calc_loop_triangles(); n = len(me.loop_triangles)
        if not n: continue
        v = np.empty(3 * len(me.vertices), np.float32); me.vertices.foreach_get("co", v); M = RI @ np.array(o.matrix_world); v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; f = np.empty(3 * n, np.int32); me.loop_triangles.foreach_get("vertices", f); mi = np.empty(n, np.int32); me.loop_triangles.foreach_get("material_index", mi); L = np.array([look(s.material) for s in o.material_slots] or [look(None)], np.float32); T.append(v[f.reshape(-1, 3)]); C.append(L[np.minimum(mi, len(L) - 1)]); G.append(np.full(n, group(o), np.int8))
    T, C, G = np.concatenate(T).astype(np.float32), np.concatenate(C), np.concatenate(G); np.savez_compressed(f"{d}/{name.replace('@', '_')}.npz", tri=T, col=C, grp=G, piv=np.array(piv, np.float32).reshape(-1, 3)); print("EXPORT", name, len(T), T.reshape(-1, 3).min(0).round(2), T.reshape(-1, 3).max(0).round(2), "wheels", [np.round(p, 2).tolist() for p in piv])
