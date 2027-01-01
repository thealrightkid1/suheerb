"""Save the car and the jet ski as plain triangles for the mesh world:  python export.py OUTDIR"""
import sys, bpy, numpy as np
import car, ski
for name, mod in (("car", car), ("ski", ski)):
    bpy.ops.wm.read_factory_settings(use_empty=True); mod.build(); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); T = []
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.name.split(".")[0] in ("sidelogo", "logo"): continue
        e = o.evaluated_get(dg); me = e.to_mesh(); me.calc_loop_triangles(); v = np.empty(3 * len(me.vertices), np.float32); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3); M = np.array(o.matrix_world); v = v @ M[:3, :3].T + M[:3, 3]; f = np.empty(3 * len(me.loop_triangles), np.int32); me.loop_triangles.foreach_get("vertices", f); T.append(v[f.reshape(-1, 3)])
    T = np.concatenate(T).astype(np.float32); np.savez_compressed(f"{sys.argv[1]}/{name}.npz", tri=T); print(name, len(T), T.reshape(-1, 3).min(0).round(2), T.reshape(-1, 3).max(0).round(2))
