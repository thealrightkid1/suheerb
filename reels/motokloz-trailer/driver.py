"""
The rider: an anatomical body (MakeHuman, CC0) in a racing suit, gloves, boots and a full-face helmet (see CREDITS.md), posed by its own solver.
  python driver.py build RAWDIR SUITDIR SHOEDIR OUTDIR      makes rider.blend
Rider(armature).pose(bones...) places hips, spine, head, hands on the real grips and feet on the real pegs. All positions in the vehicle's axes: y forward, x right, z up.
"""
import sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import numpy as np
Z180 = np.diag([-1., -1., 1., 1.]); SP = ["spine05", "spine04", "spine03", "spine02", "spine01"]; unit = lambda v: np.asarray(v, float) / np.linalg.norm(v)
def R3(ax, a): x, y, z = unit(ax); c, s = math.cos(a), math.sin(a); K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]]); return np.eye(3) + s * K + (1 - c) * K @ K
def ypr(pitch=0., yaw=0., roll=0.): return R3((0, 0, 1), yaw) @ R3((1, 0, 0), -pitch) @ R3((0, 1, 0), roll)      # pitch: leaning forward +; yaw: turning left +; roll: right side down +
def log3(R): a = math.acos(np.clip((np.trace(R) - 1) / 2, -1, 1)); return np.zeros(3) if a < 1e-7 else a / (2 * math.sin(a)) * np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
def part(A, B, f): w = log3(A.T @ B) * f; n = np.linalg.norm(w); return A if n < 1e-9 else A @ R3(w, n)
def basis(u, n): u = unit(u); n = np.asarray(n, float); n = unit(n - u * (n @ u)); return np.column_stack([u, n, np.cross(u, n)])
def about(R, h, to): D = np.eye(4); D[:3, :3] = R; D[:3, 3] = to - R @ h; return D
ap = lambda D, p: D[:3, :3] @ p + D[:3, 3]


class Rider:
    def __init__(s, arm):
        s.thumb = {}; s.arm = arm; B = arm.data.bones; s.rest = {b.name: np.array(b.matrix_local) for b in B}; s.par = {b.name: b.parent.name if b.parent else None for b in B}; f = lambda v: np.array([-v[0], -v[1], v[2]]); s.H = {b.name: f(b.head_local) for b in B}; s.T = {b.name: f(b.tail_local) for b in B}; s.hips = (s.H["upperleg01.L"] + s.H["upperleg01.R"]) / 2
        for p in arm.pose.bones: p.rotation_mode = "QUATERNION"
    def solve(s, hip, pelvis, spine, look, hands, feet, elbow=(.55, -.35, -.35), knee=(.16, 1.0, .55), cover=1, shrug=(.16, .05), toe=0.0):
        """hip: middle of the hip joints; pelvis, spine, look: (pitch, yaw, roll) radians, look is absolute; hands/feet: {'L': ..., 'R': ...}"""
        H, T = s.H, s.T; D = {}; D["root"] = about(ypr(*pelvis), s.hips, np.asarray(hip, float)); p = "root"
        for i, b in enumerate(SP): D[b] = about(D[p][:3, :3] @ ypr(*(np.array(spine) * (.16, .18, .2, .24, .22)[i])), H[b], ap(D[p], H[b])); p = b
        L = ypr(*look); R0 = D["spine01"][:3, :3]
        for b, f in (("neck01", .22), ("neck02", .45), ("neck03", .7), ("head", 1.)): D[b] = about(part(R0, L, f), H[b], ap(D[p], H[b])); p = b
        for c, sg in (("L", -1), ("R", 1)):
            n = lambda b: f"{b}.{c}"; G, out, fdir = (np.asarray(v, float) for v in hands[c][:3]); D[n("clavicle")] = about(R0 @ R3((0, 0, 1), sg * shrug[0]) @ R3((0, 1, 0), -sg * shrug[1]), H[n("clavicle")], ap(D["spine01"], H[n("clavicle")])); D[n("shoulder01")] = about(D[n("clavicle")][:3, :3], H[n("shoulder01")], ap(D[n("clavicle")], H[n("shoulder01")]))
            k = [n(f"metacarpal{i}") for i in (1, 2, 3, 4)]; W = H[n("wrist")]; Kc = np.mean([T[q] for q in k], 0); xh = unit(T[k[3]] - T[k[0]]); yh = Kc - W; yh = unit(yh - xh * (yh @ xh)); tip = np.mean([T[n(f"finger{i}-3")] for i in (2, 3, 4, 5)], 0); pn = np.cross(xh, yh); sig = np.sign(pn @ (tip - Kc)); pn = pn * sig; X = unit(out); Y = unit(fdir - X * (fdir @ X)); N = np.cross(X, Y) * sig; Rh = np.column_stack([X, Y, N]) @ np.column_stack([xh, yh, pn]).T; grip = Kc + yh * -.008 + pn * .034; Wt = G - Rh @ (grip - W)
            Rc = D[n("clavicle")][:3, :3]; S0 = ap(D[n("shoulder01")], H[n("upperarm01")]); lift = unit(Wt - S0); rest = unit(H[n("wrist")] - H[n("upperarm01")]); ax = np.cross(Rc @ rest, lift); D[n("shoulder01")] = about(R3(ax, .30 * math.asin(min(1, np.linalg.norm(ax)))) @ Rc, H[n("shoulder01")], ap(D[n("clavicle")], H[n("shoulder01")]))
            S, E = H[n("upperarm01")], H[n("lowerarm01")]; S1 = ap(D[n("shoulder01")], S); a, b = np.linalg.norm(E - S), np.linalg.norm(W - E); d = Wt - S1; r = np.linalg.norm(d); rr = min(r, (a + b) * .995); u = d / r; Wt = S1 + u * rr; h = (a * a - b * b + rr * rr) / (2 * rr); pole = np.array([sg * elbow[0], elbow[1], elbow[2]]); pole = unit(pole - u * (pole @ u)); E1 = S1 + u * h + pole * math.sqrt(max(a * a - h * h, 1e-6)); n0, n1 = np.cross(E - S, W - E), np.cross(E1 - S1, Wt - E1)
            Ru = basis(E1 - S1, n1) @ basis(E - S, n0).T; Rl = basis(Wt - E1, n1) @ basis(W - E, n0).T; D[n("upperarm01")] = about(Ru, S, S1); D[n("upperarm02")] = about(Ru, H[n("upperarm02")], ap(D[n("upperarm01")], H[n("upperarm02")])); D[n("lowerarm01")] = about(Rl, E, ap(D[n("upperarm02")], E)); ax = unit(W - E); w = log3(Rl.T @ Rh) @ ax; D[n("lowerarm02")] = about(Rl @ R3(ax, .6 * w), H[n("lowerarm02")], ap(D[n("lowerarm01")], H[n("lowerarm02")])); D[n("wrist")] = about(Rh, W, ap(D[n("lowerarm02")], W))
            s.gap = max(getattr(s, "gap", 0), r - (a + b)); curl = np.cross(yh, pn)
            for i, q in zip((2, 3, 4, 5), k):
                D[q] = about(Rh, H[q], ap(D[n("wrist")], H[q])); g = q; t = 0; A = (.30, .42, .30) if i == 2 and cover or i == 3 and cover > 1 else (.95, 1.20, .62)
                for j in (1, 2, 3): f = n(f"finger{i}-{j}"); t += A[j - 1]; D[f] = about(Rh @ R3(curl, t), H[f], ap(D[g], H[f])); g = f
            TH = [s.H[n(f"finger1-{j}")] for j in (1, 2, 3)] + [T[n("finger1-3")]]; fr = np.column_stack([xh * sg, yh, pn])      # thumb: round the inside of the grip, tip under the fingers
            if c not in s.thumb:
                from scipy.optimize import minimize
                goal = [grip + fr @ [-.046, -.022, .012], grip + fr @ [-.040, .004, .032], grip + fr @ [-.030, .024, .030]]
                def chain(v): p, R, o = TH[0], np.eye(3), []; A = [R3(fr @ v[:3], np.linalg.norm(v[:3]) + 1e-9)]; A += [A[0] @ R3(fr @ [v[5], v[6], v[7]], v[3]), None]; A[2] = A[1] @ R3(fr @ [v[5], v[6], v[7]], v[4]); [o.append(p := p + A[i] @ (TH[i + 1] - TH[i])) for i in range(3)]; return o, A
                e = lambda v: sum(w * ((a - b) ** 2).sum() for w, a, b in zip((1, 2, 3), chain(v)[0], goal)) * 1e3 + .02 * (v[:3] ** 2).sum() + .03 * ((v[3] - .4) ** 2 + (v[4] - .5) ** 2); s.thumb[c] = chain(minimize(e, [.1, .1, .1, .4, .5, 1, 0, 0], method="Nelder-Mead", options=dict(maxiter=4000, maxfev=4000)).x)[1]
            g = n("wrist")
            for j in (1, 2, 3): f = n(f"finger1-{j}"); D[f] = about(Rh @ s.thumb[c][j - 1], H[f], ap(D[g], H[f])); g = f
            # legs
            Hh, Kn, A = H[n("upperleg01")], H[n("lowerleg01")], H[n("foot")]; peg, fp, fy = feet[c]; Rf = ypr(fp, -sg * fy, 0); ball = np.array([A[0], A[1] + .125, .002]); A1 = np.asarray(peg, float) - Rf @ (ball - A); H1 = ap(D["root"], Hh); D[n("pelvis")] = about(D["root"][:3, :3], H[n("pelvis")], ap(D["root"], H[n("pelvis")])); a, b = np.linalg.norm(Kn - Hh), np.linalg.norm(A - Kn); d = A1 - H1; r = np.linalg.norm(d); rr = min(r, (a + b) * .998); u = d / r; A1 = H1 + u * rr; h = (a * a - b * b + rr * rr) / (2 * rr); kn = knee[c] if isinstance(knee, dict) else knee; pole = np.array([sg * kn[0], kn[1], kn[2]]); pole = unit(pole - u * (pole @ u)); K1 = H1 + u * h + pole * math.sqrt(max(a * a - h * h, 1e-6)); nn = np.cross(K1 - H1, A1 - K1); nr = np.array([-1., 0, 0]); s.gapl = max(getattr(s, "gapl", 0), r - (a + b))
            Ru = basis(K1 - H1, nn) @ basis(Kn - Hh, nr).T; Rl = basis(A1 - K1, nn) @ basis(A - Kn, nr).T; D[n("upperleg01")] = about(Ru, Hh, H1); D[n("upperleg02")] = about(Ru, H[n("upperleg02")], ap(D[n("upperleg01")], H[n("upperleg02")])); D[n("lowerleg01")] = about(Rl, Kn, ap(D[n("upperleg02")], Kn)); D[n("lowerleg02")] = about(Rl, H[n("lowerleg02")], ap(D[n("lowerleg01")], H[n("lowerleg02")])); D[n("foot")] = about(Rf, A, ap(D[n("lowerleg02")], A))
            for i in (1, 2, 3, 4, 5): f = n(f"toe{i}-1"); D[f] = about(Rf @ R3((1, 0, 0), toe), H[f], ap(D[n("foot")], H[f]))
        return D
    def put(s, D, frame=None):
        from mathutils import Matrix
        for b, d in D.items():
            q = s.par[b]
            while q and q not in D: q = s.par[q]
            r = d if q is None else np.linalg.inv(D[q]) @ d; A = Z180 @ r @ Z180; M = np.linalg.inv(s.rest[b]) @ A @ s.rest[b]; pb = s.arm.pose.bones[b]; l, k, _ = Matrix(M.tolist()).decompose(); k = -k if frame is not None and pb.rotation_quaternion.dot(k) < 0 else k; pb.location, pb.rotation_quaternion = l, k
            if frame is not None: pb.keyframe_insert("rotation_quaternion", frame=frame); q is None and pb.keyframe_insert("location", frame=frame)


def grips(x0, x1, y0, y1, z0, z1, down=.42): return {c: ((sg * (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (sg * (x1 - x0), y1 - y0, z1 - z0), (0, math.cos(down), -math.sin(down))) for c, sg in (("L", -1), ("R", 1))}
def pegs(x, y, z, pitch=.10, yaw=.12): return {c: ((sg * x, y, z), pitch, yaw) for c, sg in (("L", -1), ("R", 1))}
RIDE = dict(bike=dict(hip=(0, .705, .900), pelvis=(.34, 0, 0), spine=(.52, 0, 0), look=(.10, 0, 0), hands=grips(.245, .352, 1.324, 1.311, 1.079, 1.079), feet=pegs(.245, .775, .345, .18, .14), knee=(.30, 1.0, .45)),
            sled=dict(hip=(0, 1.07, 1.02), pelvis=(.42, 0, 0), spine=(.55, 0, 0), look=(.08, 0, 0), hands=grips(.287, .363, 1.826, 1.820, 1.102, 1.100), feet=pegs(.25, 1.21, .43, .16, .10), knee=(.32, 1.0, .5)),
            ski=dict(hip=(0, 1.20, .93), pelvis=(.30, 0, 0), spine=(.48, 0, 0), look=(.06, 0, 0), hands=grips(.27, .37, 1.80, 1.76, 1.03, 1.02), feet=pegs(.36, 1.42, .30, 0.0, .10), knee=(.40, 1.0, .5)))


class Feel:
    """what the rider's body feels along one leg of the ride: late, soft copies of braking, leaning and turning"""
    def __init__(s, L, DS):
        from scipy.signal import lfilter; from scipy.ndimage import gaussian_filter1d as gf
        def lag(x, tau): k = 1 - math.exp(-DS / tau); y = np.asarray(x, float); [y := lfilter([k], [1, k - 1], y, zi=[y[0] * (1 - k)])[0] for _ in range(2)]; return y
        s.t = L.t; a = gf(np.gradient(L.v, DS), 12); s.acc, s.brk = lag(np.clip(a / 14, 0, 1), .08), lag(np.clip(-a / 11, 0, 1.3), .07); s.R, s.Rl, s.P, s.Pl = L.R_, lag(L.R_, .07), L.P, lag(L.P, .05); s.turn = lag(np.gradient(gf(L.ch, 10), DS), .05); s.sl = lag(L.sl, .04); n = np.random.default_rng(5).normal(size=len(L.t)); s.jig = gf(n, 14) * math.sqrt(2 * math.sqrt(math.pi) * 14) * np.clip(L.v / 25, 0, 1); vz = gf(np.gradient(L.z, DS), 10); az = np.clip(gf(np.gradient(vz, DS), 8), -40, 60); s.drop = lag(az / 9.81, .07)
    def at(s, x): return {k: float(np.interp(x, s.t, getattr(s, k))) for k in ("acc", "brk", "R", "Rl", "P", "Pl", "turn", "sl", "jig", "drop")}
def alive(kind, f, steer=0.0, axis=None, gaze=None):
    """the riding position of this moment. f: Feel.at(...); steer: bars turned, left +, about axis (point, direction)"""
    b = RIDE[kind]; c = lambda v, m: max(-m, min(m, v)); lean = c(f["Rl"], .9); up = c(.75 * f["Pl"], .75); brk, acc = f["brk"], f["acc"]; nose = max(0., -f["Pl"]); d = c(f["drop"], 2.5); hx, hy, hz = b["hip"]; pp, sp, lp = b["pelvis"][0], b["spine"][0], b["look"][0]; j = f["jig"]
    hip = (hx + .085 * lean, hy - .035 * brk + .03 * acc - .10 * nose, hz + .016 * abs(lean) + .03 * brk * .5 + .10 * nose - .018 * d + .004 * j); pel = (pp + .06 * acc - .12 * brk - .25 * nose, -.10 * lean, .10 * lean); spn = (sp + .16 * acc - .20 * brk - .25 * nose + .05 * d + .012 * j, c(.30 * f["turn"], .22), .22 * lean); tot = pel[0] + spn[0]
    look = (lp + up + .05 * d, c(.55 * f["turn"] - .55 * f["sl"], .75), c(-.62 * f["R"], .6))
    if gaze: w, y, x = gaze; look = (look[0] + (c(x, .5) - look[0]) * w, look[1] + (c(y, 1.15) - look[1]) * w, look[2] * (1 - w) - .10 * w)      # a glance into the lens
    k0 = b["knee"]; kn = {q: (k0[0] + .9 * max(0., -sg * -lean * 1.0) * (1 if kind == "bike" else .4), k0[1], k0[2]) for q, sg in (("L", -1), ("R", 1))}; H = b["hands"]
    if axis is not None: o, a = axis; M = R3(a, steer); H = {q: (o + M @ (np.array(g) - o), M @ np.array(u), M @ np.array(w)) for q, (g, u, w) in H.items()}
    return dict(hip=hip, pelvis=pel, spine=spn, look=look, hands=H, feet=b["feet"], knee=kn, elbow=(.62, -.30 + .1 * brk, -.30 + .15 * acc))


# ------------------------------------------------------------------ build
def build(raw_, suit, shoe, out):
    import bpy, bmesh; from mathutils import Matrix, Vector; import garage as G
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.preferences.addon_enable(module="bl_ext.user_default.mpfb"); from bl_ext.user_default.mpfb.services.humanservice import HumanService as HS; from bl_ext.user_default.mpfb.services.targetservice import TargetService as TS
    m = TS.get_default_macro_info_dict(); m.update(gender=1.0, age=.5, muscle=.72, weight=.48, height=.58, proportions=.8); b = HS.create_human(scale=.1, macro_detail_dict=m); arm = HS.add_builtin_rig(b, "default"); s_, k_ = (HS.add_mhclo_asset(p, b, asset_type="Clothes", subdiv_levels=0, material_type="MAKESKIN") for p in (suit, shoe))
    # body: only hands (as gloves) and neck (as a balaclava) are ever seen
    names = [g.name for g in b.vertex_groups]; hand = {i for i, n in enumerate(names) if n.startswith(("wrist", "finger", "metacarpal")) and "nail" not in n}; neck = {i for i, n in enumerate(names) if n.startswith("neck") and n[4:5].isdigit()}; low = {i for i, n in enumerate(names) if n.startswith("lowerarm02")}; bd = next(i for i, n in enumerate(names) if n == "body"); W = np.zeros((len(b.data.vertices), 3)); isb = np.zeros(len(W), bool)
    for v in b.data.vertices:
        for g in v.groups: W[v.index] += g.weight * np.array([g.group in hand, g.group in neck, g.group in low]); isb[v.index] |= g.group == bd
    dup = lambda keep, name: piece(b, keep & isb, name); arm_ = lambda o: (o.modifiers.clear(), setattr(o.modifiers.new("arm", "ARMATURE"), "object", arm))
    def piece(src, keep, name):
        o = src.copy(); o.data = src.data.copy(); o.name = name; bpy.context.scene.collection.objects.link(o); 
        if o.data.shape_keys: o.shape_key_clear()
        bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[v for v, k in zip(list(bm.verts), keep) if not k], context="VERTS"); bm.to_mesh(o.data); bm.free(); return o
    dg = bpy.context.evaluated_depsgraph_get(); co = np.array([v.co for v in b.data.vertices]) if not b.data.shape_keys else None
    if co is None:      # bake the body shape, without masks or pose
        [setattr(x, "show_viewport", False) for x in b.modifiers]; dg.update(); e = b.evaluated_get(dg).to_mesh(); co = np.empty(3 * len(e.vertices)); e.vertices.foreach_get("co", co); b.shape_key_clear(); b.data.vertices.foreach_set("co", co)
    gl = dup((W[:, 0] + W[:, 2]) > .55, "gloves"); nk = dup(W[:, 1] > .25, "neck"); bpy.data.objects.remove(b)
    for o, t in ((gl, .0035), (nk, .004)):
        arm_(o); o.data.update(); N = np.array([v.normal for v in o.data.vertices]); c = np.array([v.co for v in o.data.vertices]); o.data.vertices.foreach_set("co", (c + N * t).ravel()); x = o.modifiers.new("s", "SUBSURF"); x.levels = x.render_levels = 1
    rp = lambda M: (lambda a: (setattr(a, "attribute_name", "rp"), a.outputs["Vector"])[1])(M.t.nodes.new("ShaderNodeAttribute")); lea = G.Mat("glove", color=(.016, .016, .017), rough=.48, coat=.15); oc = rp(lea); lea.set(normal=lea.bump(lea.math("ADD", lea.noise(oc, 320, 3), lea.math("MULTIPLY", lea.noise(oc, 60, 2), 1.5)), .35, .0018)); cl = G.plain("balaclava", (.012, .012, .013), .85)
    for o, mt in ((gl, lea.m), (nk, cl)): o.data.materials.clear(); o.data.materials.append(mt); o.data.polygons.foreach_set("material_index", np.zeros(len(o.data.polygons), int)); o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), bool))
    # suit: repaint the sheet
    for o in (s_, k_): arm_(o); o.modifiers[0].use_deform_preserve_volume = True; c_ = o.modifiers.new("c", "CORRECTIVE_SMOOTH"); c_.factor, c_.iterations = .5, 12; c_.use_only_smooth = False; x = o.modifiers.new("s", "SUBSURF"); x.levels = x.render_levels = 1 if o is k_ else 0; o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), bool))
    gl.modifiers["arm"].use_deform_preserve_volume = True; s_.name, k_.name = "suit", "boots"; d = os.path.dirname(suit); im = bpy.data.images.load(d + "/racesuittex10.png"); im, a = G.pixels(im.name); import cv2; q = a[..., :3]; n = a.shape[0]; z = n / 1932
    org = (q[..., 0] > .85) & (np.abs(q[..., 1] - .51) < .09) & (q[..., 2] < .25); org = cv2.morphologyEx(cv2.morphologyEx(org.astype(np.uint8), cv2.MORPH_OPEN, np.ones((9, 9))), cv2.MORPH_CLOSE, np.ones((61, 61))); nc, lb, st, _ = cv2.connectedComponentsWithStats(org); org = np.isin(lb, [i for i in range(1, nc) if st[i, 4] > 30000 * z * z]).astype(np.uint8); fl, hi = cv2.findContours(org, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE); org = cv2.drawContours(org.copy(), fl, -1, 1, -1); plainq = (np.abs(q - q.reshape(-1, 3)[::97].mean(0) * 0 - np.array([.267, .267, .267])).max(-1) < .03) | ((np.abs(q - np.array([.96, .51, .13])).max(-1) < .08) & (org > 0)); art = cv2.dilate(cv2.morphologyEx((~plainq).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3))), np.ones((25, 25))); lite = cv2.morphologyEx(((np.abs(q[..., 0] - .55) < .06) & (q[..., 2] > .55)).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((25, 25))); big = lambda m, a: np.isin(*(lambda n, L, T, _: (L, [i for i in range(1, n) if T[i, 4] > a * z * z]))(*cv2.connectedComponentsWithStats(m.astype(np.uint8)))).astype(np.uint8); tidy = lambda m: (cv2.GaussianBlur(m.astype(np.float32), (0, 0), 7 * z) > .5).astype(np.uint8); org, lite = tidy(big(org, 12000)), tidy(big(lite, 9000)); base = np.full_like(q, 0) + np.array([.125, .128, .137]); sg = lambda c: np.array([1.055 * v ** (1 / 2.4) - .055 if v > .0031 else 12.92 * v for v in c]); base[org > 0] = sg(G.ORG); base[lite > 0] = sg(G.ORG); y0, x0, x1 = int(130 * z), int(500 * z), int(1332 * z); base[int(18 * z):y0, x0:x1] = .05; im2 = np.dstack([base, np.ones(base.shape[:2])]).astype(np.float32)
    lg = bpy.data.images.load(G.LOGO, check_existing=True); _, l = None, np.empty(lg.size[0] * lg.size[1] * 4, np.float32); lg.pixels.foreach_get(l); l = l.reshape(lg.size[1], lg.size[0], 4)[::-1]
    def stamp(cx, cy, w, white=True, rot=0): wp = int(w * z); hp = int(wp * 62 / 477); t = cv2.resize(l, (wp, hp), interpolation=cv2.INTER_AREA); t = np.rot90(t, rot).copy(); hp, wp = t.shape[:2]; X, Y = int(cx * z) - wp // 2, int(cy * z) - hp // 2; A = t[..., 3:4]; im2[Y:Y + hp, X:X + wp, :3] = im2[Y:Y + hp, X:X + wp, :3] * (1 - A) + A * (.92 if white else t[..., :3])
    for p in STAMPS: stamp(*p)
    G.put(im, np.ascontiguousarray(im2)); M = G.Mat("suit", rough=.50, spec=.4, coat=.12, coatr=.3); uv = M.uv(); t = M.t.nodes.new("ShaderNodeTexImage"); t.image = im; M.t.links.new(uv, t.inputs[0]); nt = M.t.nodes.new("ShaderNodeTexImage"); ni = bpy.data.images.load(d + "/normals1.png"); ni.colorspace_settings.name = "Non-Color"; _, na = G.pixels(ni.name); na[cv2.resize(art, (na.shape[1], na.shape[0]), interpolation=cv2.INTER_NEAREST) > 0] = (.5, .5, 1, 1); G.put(ni, na); nt.image = ni; M.t.links.new(uv, nt.inputs[0]); nm = M.t.nodes.new("ShaderNodeNormalMap"); nm.inputs[0].default_value = 1.5; M.t.links.new(nt.outputs[0], nm.inputs[1]); oc = rp(M); fa = M.t.nodes.new("ShaderNodeAttribute"); fa.attribute_name = "fold"; M.set(color=t.outputs[0], normal=M.bump(M.math("ADD", M.noise(oc, 700, 2), M.math("MULTIPLY", M.math("MULTIPLY", M.math("POWER", M.math("SUBTRACT", 1.0, M.math("ABSOLUTE", M.math("SUBTRACT", M.math("MULTIPLY", M.noise(oc, 15, 2, .5, dist=1.1), 2.0), 1.0))), 4.0), 5.0), fa.outputs["Fac"])), .42, .0024, nm.outputs[0])); s_.data.materials.clear(); s_.data.materials.append(M.m); k_.data.materials.clear(); bt = G.Mat("boot", color=(.014, .014, .015), rough=.38, coat=.35); k_.data.materials.append(bt.m)
    for o in (s_, k_): o.data.polygons.foreach_set("material_index", np.zeros(len(o.data.polygons), int))
    # helmet: stickers off, smoked visor, black with an orange centre stripe
    P = G.raw(raw_ + "/helmet.blend", "FAVPNG|hiclipart|pngguru"); c = np.array([-1.62, -2.5, 3.0]); T = Matrix.Translation((0, -.058, 1.722)) @ Matrix.Rotation(-.04, 4, "X") @ Matrix.Scale(.00705, 4) @ Matrix.Translation(-Vector(c)); [p.move(T) for p in P]; h = G.join("helmet", P, None); H = G.Mat("shell", rough=.22, coat=1.0, coatr=.015); q = H.t.nodes.new("ShaderNodeSeparateXYZ"); H.t.links.new(rp(H), q.inputs[0]); ax = H.math("ABSOLUTE", q.outputs[0]); k = H.step(ax, .0385, .0375); w = H.math("MULTIPLY", H.step(ax, .0425, .0435), H.step(ax, .0500, .0490)); H.set(color=H.mix(w, H.mix(k, (.013, .013, .015), G.ORG), (.72, .72, .70)))
    G.remat([h], [("helmet_base", H.m), ("helmet_glass", G.Mat("visor", color=(.03, .018, .010), rough=.03, metal=.85, coat=1.0, coatr=.0).m), ("chrome|Cylinder", G.plain("trim", (.02, .02, .022), .25, .8, .5)), ("inside", cl)]); h.vertex_groups.new(name="head").add(range(len(h.data.vertices)), 1.0, "REPLACE"); arm_(h)
    for o in (s_, k_, gl, nk, h): o.parent = arm; o["role"] = "skin"
    bpy.context.view_layer.update(); dk = G.decal("mark", (.9, .9, .88, 1)); new = []
    for sx in (-1, 1): L = G.stick([h], (sx * .11, -.008, 1.780), (0, sx, 0), (0, 0, 1), (-sx, 0, 0), .100, None, dk, .0012); L.vertex_groups.new(name="head").add(range(len(L.data.vertices)), 1.0, "REPLACE"); arm_(L); L.parent = arm; L["role"] = "skin"
    J = np.array([arm.data.bones[n].head_local for n in ("lowerarm01.L", "lowerarm01.R", "lowerleg01.L", "lowerleg01.R", "upperarm01.L", "upperarm01.R", "upperleg01.L", "upperleg01.R", "spine04", "foot.L", "foot.R", "wrist.L", "wrist.R")]); wd = np.array([.10, .10, .12, .12, .10, .10, .13, .13, .13, .09, .09, .08, .08])
    for o in [x for x in bpy.data.objects if x.type == "MESH"]:
        c = np.empty(3 * len(o.data.vertices), np.float32); o.data.vertices.foreach_get("co", c); o.data.attributes.new("rp", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", c); c = c.reshape(-1, 3); w = np.exp(-(np.linalg.norm(c[:, None] - J[None], axis=2) / wd) ** 2).max(1) if len(c) < 60000 else np.zeros(len(c)); o.data.attributes.new("fold", "FLOAT", "POINT").data.foreach_set("value", (.12 + .88 * w).astype(np.float32))
    arm.name = "rider"; arm["role"] = "rider"; arm.hide_render = False; r = bpy.data.objects.new("root", None); bpy.context.scene.collection.objects.link(r); r["role"] = "root"; arm.parent = r; arm.matrix_world = Matrix.Rotation(math.pi, 4, "Z"); G.save(out, "rider")
STAMPS = [(285, 385, 330), (838, 370, 250)]


if __name__ == "__main__" and sys.argv[1] == "build": build(*sys.argv[2:6])
