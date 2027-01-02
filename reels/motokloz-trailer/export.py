"""Save every vehicle as plain coloured triangles for the rough cut:  python export.py OUTDIR name [name ...]"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..", "motokloz-next-ride"), os.path.join(HERE, "..", "motokloz-road")]
import bpy, numpy as np, importlib
SKIP = ("sidelogo", "logo", "decal", "ground", "sky"); MODS = dict(bike="bike", car="coupe", sled="sled", ski="jetski", truck="pickup", rv="rv", boat="boat")


def look(m):
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m and m.use_nodes else None
    if b is None: return (.3, .3, .3, 0, .5)
    i = b.inputs; c = i["Base Color"].default_value; p = i["Emission Strength"].default_value if max(i["Emission Color"].default_value[:3]) > 0 else 0; e = i["Emission Color"].default_value
    if p > 3: return (e[0], e[1], e[2], 1, .2)
    if i["Base Color"].is_linked: c = (.035, .035, .037)
    return (c[0], c[1], c[2], 0, i["Roughness"].default_value)


for name in sys.argv[2:]:
    bpy.ops.wm.read_factory_settings(use_empty=True); m = importlib.import_module(MODS[name]); r = m.build(); wheels = r[2] if isinstance(r[2], list) else []; bpy.context.view_layer.update()
    r[0]["role"] = "root"; r[1]["role"] = "body"     # the full model, for the ray-traced scenes
    for i, w in enumerate(wheels): w["role"] = f"wheel{i}"
    for o in list(bpy.data.objects):
        if o.name not in bpy.context.scene.objects: bpy.data.objects.remove(o)
    bpy.ops.wm.save_as_mainfile(filepath=f"{sys.argv[1]}/{name}.blend", compress=False); dg = bpy.context.evaluated_depsgraph_get(); T, C, G = [], [], []; piv = [list(w.matrix_world.translation) for w in wheels]
    def group(o):
        while o: 
            if o in wheels: return wheels.index(o) + 1
            o = o.parent
        return 0
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.name.split(".")[0] in SKIP: continue
        k = 1
        if len(o.data.polygons) > 5000: q = o.modifiers.new("d", "DECIMATE"); q.ratio = max(.12, 4200 / len(o.data.polygons)); k = 2
        dg.update(); e = o.evaluated_get(dg); me = e.to_mesh(); me.calc_loop_triangles(); n = len(me.loop_triangles)
        if not n: continue
        v = np.empty(3 * len(me.vertices), np.float32); me.vertices.foreach_get("co", v); M = np.array(o.matrix_world); v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; f = np.empty(3 * n, np.int32); me.loop_triangles.foreach_get("vertices", f); mi = np.empty(n, np.int32); me.loop_triangles.foreach_get("material_index", mi); L = np.array([look(s.material) for s in o.material_slots] or [look(None)], np.float32); T.append(v[f.reshape(-1, 3)]); C.append(L[np.minimum(mi, len(L) - 1)]); G.append(np.full(n, group(o), np.int8))
    T, C, G = np.concatenate(T).astype(np.float32), np.concatenate(C), np.concatenate(G); np.savez_compressed(f"{sys.argv[1]}/{name}.npz", tri=T, col=C, grp=G, piv=np.array(piv, np.float32).reshape(-1, 3)); print("EXPORT", name, len(T), T.reshape(-1, 3).min(0).round(2), T.reshape(-1, 3).max(0).round(2), "wheels", np.round(piv, 2).tolist())
