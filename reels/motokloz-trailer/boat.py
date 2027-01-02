"""A generic sport boat and driver. x right, y forward, z up, metres; stern at y=0, resting waterline at z=0."""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from bike import *
LB = 6.7
bw = lambda y: I(y, [0, 1.5, 3.2, 4.4, 5.4, 6.2, 6.62, 6.75], [1.08, 1.16, 1.18, 1.08, .80, .42, .14, .03]); bg = lambda y: I(y, [0, 2, 4, 5.5, 6.7], [.72, .74, .82, .94, 1.06]); bk = lambda y: I(y, [0, 3.2, 4.8, 5.8, 6.4, 6.75], [-.34, -.38, -.28, .02, .48, 1.0])
def bdeck(y):
    w, g = bw(y), bg(y); o = ss(.62, .80, y) * (1 - ss(3.95, 4.35, y)); fl = .20; cr = g + .10 * (1 - ss(5.5, 6.7, y)) + .02; m = lambda a, b: a * (1 - o) + b * o; c = .20
    return np.stack([pt(w, g), pt(w - .015, g + .05), pt(m(w * .82, w - c * .7), m(g + .07, g + .065)), pt(m(w * .66, w - c), m(cr - .02, g + .05)), pt(m(w * .52, w - c - .01), m(cr - .01, g - .10)), pt(m(w * .40, w - c - .02), m(cr, fl + .20)), pt(m(w * .28, w - c - .05), m(cr, fl)), pt(m(w * .14, w * .40), m(cr, fl)), pt(0 * y, m(cr, fl))])
def bhull(y):
    w, g, k = bw(y), bg(y), bk(y); c = k + (g - k) * .40; return np.stack([pt(0 * y, k), pt(w * .30, k + (c - k) * .36), pt(w * .68, c - .03), pt(w * .90, c + .02), pt(w * .96, c + (g - c) * .5), pt(w, g)])[::-1]
BD, BH = 2.0, 1.35
deck2, hull2 = loft(smoothed(bdeck, -.5, 7.2, 7), BD), loft(smoothed(bhull, -.5, 7.2, 9), BH)


def build():
    M = materials(); M["orim"] = Mat("orim", color=(.90, .21, .002), rough=.3, metal=.3, coat=.6).m; root = empty("boat"); B = empty("boatbody", root); P = dict(parent=B); white = Mat("gel", color=(.80, .81, .82), rough=.2, coat=1, coatr=.03).m; cream = Mat("vinyl", color=(.62, .60, .56), rough=.5).m; teak = Mat("teak", color=(.16, .085, .035), rough=.6).m
    Y, S_ = np.meshgrid(np.linspace(0, 6.74, 210), np.linspace(0, 2 * BH, 81), indexing="ij"); mesh("hull", hull2(Y.ravel(), S_.ravel()), grid(210, 81), M["paint"], parent=B); Y, S_ = np.meshgrid(np.unique(np.r_[np.linspace(0, 6.74, 190), np.linspace(.6, .85, 16), np.linspace(3.9, 4.4, 26)]), np.linspace(0, 2 * BD, 161), indexing="ij"); mesh("deck", deck2(Y.ravel(), S_.ravel()), grid(*Y.shape), white, parent=B)
    for s in (0, 2 * BD): tube("rub", deck2(np.linspace(0, 6.74, 150), np.full(150, float(s))) + [0, 0, .004], .028, M["black"], 10, B)
    a, b = deck2(np.zeros(70), np.linspace(0, 2 * BD, 70)), hull2(np.zeros(70), np.linspace(0, 2 * BH, 70)); tr = Polygon(np.r_[a, b[::-1]][:, [0, 2]]).buffer(0); tr = max(getattr(tr, "geoms", [tr]), key=lambda g: g.area); panel("transom", tr, lambda x, z: np.column_stack([x, 0 * x + .005, z]), M["paint"], .01, .02, .07, **P); rbox("swim", (1.9, .55, .05), (0, -.24, .18), teak, .02, **P)
    l = plane_logo(1.15, (0, -.008, .50)); l.parent = B; im = os.path.join(HERE, "..", "motokloz-road", "logo_big.png"); m = Mat("decal3", rough=.3, coat=.5); t = m.t.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(im, check_existing=True); t.extension = "CLIP"; m.t.links.new(m.uv(), t.inputs[0]); m.set(color=t.outputs[0], emit=t.outputs[0], power=.1); m.t.links.new(m.node("ShaderNodeMixShader", i0=t.outputs[1], i1=m.node("ShaderNodeBsdfTransparent"), i2=m.b.outputs[0]), m.out.inputs[0])
    for sd in (-1, 1):
        q = Polygon([(.25, .07), (5.0, .07), (5.5, .42), (.55, .42)]).buffer(.01); q = shapely.affinity.scale(q, 1, -1, origin=(0, BH)) if sd > 0 else q; panel("flash", q, lambda y, s: lift(hull2, .005)(y, s), M["gloss"], .002, .004, .05, **P); U, V_ = np.meshgrid(np.linspace(0, 1, 60), np.linspace(0, 1, 11), indexing="ij"); w = 2.5; y = (3.9 - w * U if sd < 0 else 3.9 - w + w * U).ravel(); z = (.405 - w * 62 / 477 * V_).ravel(); mesh("sidelogo", lift(hull2, .010)(y, z if sd < 0 else 2 * BH - z), grid(60, 11), m.m, parent=B, uv=np.column_stack([U.ravel(), V_.ravel()]))
    th = np.linspace(-1.35, 1.35, 41); rows = []      # wrap-round windscreen
    for k, (r, z) in enumerate(((1.0, .0), (.97, .16), (.90, .34), (.80, .48))): yy = 3.35 + 1.10 * r * np.cos(th) - .55 * (z / .48) * .8; rows.append(np.column_stack([np.sin(th) / np.sin(1.35) * (1.0 - .10 * z / .48), yy, .86 + z + .04 * np.cos(th)]))
    G = np.stack(rows, 1); mesh("screen", G.reshape(-1, 3), grid(41, 4), M["tint"], parent=B); tube("frame", G[:, -1], .014, M["black"], 8, B); tube("frame", G[:, 0], .014, M["black"], 8, B)
    for s in (-1, 1): tube("tower", [(s * 1.02, 2.15, .78), (s * 1.0, 2.45, 1.45), (s * .84, 2.62, 1.92), (s * .40, 2.66, 2.05), (0, 2.66, 2.07)], .032, M["black"], 12, B); tube("towerb", [(s * 1.02, 2.95, .80), (s * .99, 2.70, 1.50)], .024, M["black"], 10, B); rbox("speaker", (.20, .28, .20), (s * .62, 2.62, 1.88), M["gloss"], .07, 4, **P); rbox("seat", (.52, .50, .16), (s * .46, 2.55, .52), cream, .06, 4, **P); rbox("back", (.52, .14, .50), (s * .46, 2.30, .78), cream, .06, 4, rot=(math.radians(-8), 0, 0), **P); rbox("nav", (.08, .05, .035), (s * .55, 6.05, 1.06), M["bar"] if s < 0 else white, .01, **P)
    rbox("lounge", (1.72, .62, .20), (0, 1.05, .46), cream, .07, 4, **P); rbox("loungeb", (1.72, .16, .42), (0, .78, .68), cream, .06, 4, **P); rbox("pad", (1.70, .60, .10), (0, .33, .79), M["orim"], .045, 4, **P); rbox("dash", (1.5, .30, .25), (0, 3.62, .82), M["black"], .06, 4, **P); lathe("wheel", [(.165, -.012), (.18, 0), (.165, .012), (.155, 0), (.165, -.012)], M["black"], 30, B).matrix_world = __import__("mathutils").Matrix.Translation((.46, 3.38, .93)) @ __import__("mathutils").Matrix.Rotation(math.radians(65), 4, "X") @ __import__("mathutils").Matrix.Rotation(math.pi / 2, 4, "Z")
    R = empty("bdriver", B); R.location = (.46, 0, 0); rider(R, dict(hip=(.10, 2.55, .74), knee=(.14, 3.0, .74), foot=(.13, 3.15, .30), shoulder=(.18, 2.60, 1.24), elbow=(.28, 2.85, 1.06), hand=(.14, 3.28, 1.02), head=(0, 2.68, 1.52)), M, Mat("lj", color=(.016, .017, .020), rough=.6).m, Mat("shirt", color=(.55, .56, .58), rough=.7).m)
    return root, B, R, M


if __name__ == "__main__": bpy.ops.wm.read_factory_settings(use_empty=True); r, *_ = build(); r.location = (0, 0, .40); studio(build, [((-6.5, -4.2, 2.9), (0, 3.0, .9)), ((-6.6, 9.8, 1.5), (0, 3.2, 1.0))], sys.argv[1], "boat", spp=20)
