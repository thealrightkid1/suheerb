"""A generic street motorbike and rider. x right, y forward, z up, metres; origin on the ground under the back of the rear tyre."""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", "motokloz-next-ride"), os.path.join(HERE, "..", "motokloz-road")]
from ski import *
from rider import rider, skin_logo, decal, livery
RA, FA, WR = .33, 1.76, .322


def tyre(w, r=WR): a = np.linspace(-1.25, 1.25, 15); return [(r - .075, -w * .40)] + [(r - w * .5 * (1 - math.cos(t)) * .82, w * .5 * math.sin(t) / math.sin(1.25)) for t in a] + [(r - .075, w * .40)]
def wheel(name, y, w, root, M):
    e = empty(name, root, (0, y, WR)); lathe("tyre", tyre(w), M["rub"], 72, e); k = w * .36; lathe("rim", [(.245, -k), (.238, -k * .7), (.222, 0), (.238, k * .7), (.245, k), (.230, k * .8), (.214, 0), (.230, -k * .8), (.245, -k)], M["orim"], 64, e); lathe("hub", [(.0, -.07), (.045, -.07), (.045, .07), (.0, .07)], M["rimm"], 24, e)
    for i in range(5):
        a = i * 2 * np.pi / 5
        for s in (-.13, .13): tube("spoke", [(0, .03 * math.cos(a), .03 * math.sin(a)), (0, .225 * math.cos(a + s), .225 * math.sin(a + s))], [.013, .009], M["rimm"], 8, e)
    for s in ((-1, 1) if name == "wf" else (1,)): lathe("disc", [(.10, s * .062), (.155, s * .062), (.155, s * .067), (.10, s * .067)], M["steel"], 48, e)
    return e


def build():
    M = materials(); M["orim"] = Mat("orim", color=(.90, .21, .002), rough=.3, metal=.3, coat=.6).m; M["alu"] = Mat("alu", color=(.34, .34, .35), rough=.38, metal=1).m
    root = empty("bike"); B = empty("bikebody", root); P = dict(parent=B); wr, wf = wheel("wr", RA, .19, root, M), wheel("wf", FA, .125, root, M)
    for s in (-1, 1):
        tube("swing", [(s * .125, RA, WR), (s * .12, .60, .40), (s * .10, .88, .46)], [.024, .030, .034], M["alu"], 12, B); tube("frame", [(s * .035, 1.43, .95), (s * .15, 1.22, .80), (s * .15, 1.0, .68), (s * .12, .86, .47)], [.030, .036, .036, .030], M["orim"], 12, B); tube("sub", [(s * .12, .92, .72), (s * .08, .42, .90)], .014, M["black"], 8, B)
        tube("fork", [(s * .095, FA + .01, WR - .01), (s * .095, 1.655, .58)], .029, M["orim"], 14, B); tube("forkup", [(s * .095, 1.655, .58), (s * .095, 1.485, 1.0)], .025, M["steel"], 14, B); tube("bar", [(s * .05, 1.45, 1.03), (s * .18, 1.42, 1.07), (s * .33, 1.345, 1.05)], .012, M["black"], 10, B); tube("grip", [(s * .25, 1.385, 1.062), (s * .37, 1.33, 1.046)], .018, M["black"], 10, B)
        tube("mstalk", [(s * .24, 1.40, 1.07), (s * .31, 1.43, 1.20)], .006, M["black"], 6, B); rbox("mir", (.12, .03, .07), (s * .33, 1.43, 1.22), M["black"], .012, **P); rbox("mirg", (.10, .004, .055), (s * .33, 1.412, 1.22), M["mirror"], 0, **P); tube("peg", [(s * .12, .80, .40), (s * .24, .80, .40)], .011, M["steel"], 8, B); tube("header", [(s * .06, 1.28, .52), (s * .08, 1.30, .36), (s * .07, 1.12, .20), (.05, .85, .19)], .020, M["steel"], 10, B)
    rbox("yoke", (.25, .07, .035), (0, 1.485, 1.0), M["black"], .01, **P); rbox("case", (.33, .46, .27), (0, 1.0, .40), M["rimm"], .05, 4, **P); rbox("cyl", (.30, .22, .32), (0, 1.16, .60), M["alu"], .03, 4, rot=(math.radians(-24), 0, 0), **P); rbox("rad", (.34, .05, .27), (0, 1.36, .56), M["black"], .012, rot=(math.radians(-14), 0, 0), **P)
    for s in (-1, 1): lathe("cover", [(.0, .0), (.085, .0), (.095, -.012), (.095, -.04)], M["alu"], 30, B).matrix_world = __import__("mathutils").Matrix.Translation((s * .185, .96, .40)) @ __import__("mathutils").Matrix.Scale(s, 4, (1, 0, 0))
    for k in range(7): rbox("fin", (.31, .235, .006), (0, 1.11 + .018 * k, .50 + .036 * k), M["rimm"], 0, rot=(math.radians(-24), 0, 0), **P)
    tube("exh", [(.05, .85, .19), (.12, .66, .22), (.175, .50, .33)], .026, M["steel"], 14, B); tube("can", [(.175, .50, .33), (.19, .40, .39), (.20, .06, .54)], [.030, .056, .050], M["steel"], 22, B); tube("cant", [(.20, .06, .54), (.201, .035, .55)], [.052, .040], M["black"], 22, B)
    sq = lambda Q, c, r, p=2.6: (np.sum(np.abs((Q - np.array(c)) / np.array(r)) ** p, -1)) ** (1 / p) * min(r) - min(r); sm = lambda f, lo, hi, m, h=.011: blob("body", f, lo, hi, m, h, B)
    sm(lambda Q: np.maximum(su([sq(Q, (0, 1.20, .90), (.165, .27, .135)), sq(Q, (0, .99, .86), (.10, .16, .08))], .10), .80 - Q[..., 2] - .25 * np.abs(Q[..., 0])), (-.24, .74, .68), (.24, 1.56, 1.10), M["paint"]); sm(lambda Q: su([cap(Q, (0, .86, .84), (0, .56, .885), .105, .10)], .05), (-.2, .36, .66), (.2, 1.0, 1.04), Mat("seat", color=(.02, .02, .021), rough=.6).m)
    sm(lambda Q: su([cap(Q, (0, .58, .885), (0, .20, 1.0), .088, .026), cap(Q, (-.06, .5, .88), (-.02, .2, .985), .05, .02), cap(Q, (.06, .5, .88), (.02, .2, .985), .05, .02)], .04), (-.2, .10, .72), (.2, .74, 1.10), M["paint"])
    sm(lambda Q: np.maximum(su([sq(Q, (0, 1.58, .92), (.125, .15, .13), 2.2), sq(Q, (0, 1.50, 1.03), (.10, .10, .09), 2.1)], .06), Q[..., 1] * .5 - Q[..., 2] * .2 - .665), (-.2, 1.36, .74), (.2, 1.80, 1.18), M["paint"]); sm(lambda Q: np.maximum(sq(Q, (0, 1.55, 1.07), (.095, .11, .12), 2.1), 1.07 - Q[..., 2]), (-.15, 1.40, 1.0), (.15, 1.70, 1.22), M["tint"])
    hl = Mat("hl2", color=(1, 1, 1), emit=(1, .95, .86), power=26).m; rbox("lamp", (.13, .02, .05), (0, 1.715, .905), hl, .009, rot=(math.radians(-18), 0, 0), **P); rbox("drl", (.17, .015, .010), (0, 1.700, .95), hl, .003, rot=(math.radians(-18), 0, 0), **P); rbox("tail", (.11, .012, .022), (0, .165, .995), M["bar"], .004, **P)
    def shroud(Q, s): return np.maximum(np.maximum(sq(Q, (s * .17, 1.34, .74), (.055, .22, .20), 2.3), (.60 - Q[..., 2]) * .8 - (1.36 - Q[..., 1]) * .55), sq(Q, (s * .2, 1.34, .74), (.10, .24, .22), 2.3))
    lv = livery("shroud", (.93, .215, .002), (.010, .010, .011))
    for s in (-1, 1): o = blob("shroud", lambda Q: shroud(Q, s), (s * .17 - .1, 1.08, .48), (s * .17 + .1, 1.62, .98), lv, .010, B); v = np.empty(3 * len(o.data.vertices), np.float32); o.data.vertices.foreach_get("co", v); v = v.reshape(-1, 3); o.data.attributes.new("f", "FLOAT", "POINT").data.foreach_set("value", .050 - np.abs(v[:, 2] - .735 - .22 * (v[:, 1] - 1.34)))
    th = np.linspace(.35, 2.2, 26); u = np.linspace(-1, 1, 7); A, U = np.meshgrid(th, u, indexing="ij"); rr = .352 - .028 * U ** 2; mesh("fender", np.stack([.072 * U, FA - rr * np.cos(A), WR + rr * np.sin(A)], -1).reshape(-1, 3), grid(26, 7), M["paint"], parent=B)
    for s in (-1, 1): skin_logo(lambda Q, s=s: shroud(Q, s), (s * .34, 1.345, .736), (0, s, .22 * s), (0, -.22, 1), (-s, 0, 0), .33, B)
    rbox("plate", (.20, .006, .11), (0, .10, .74), Mat("bplate", color=(.012, .012, .013), rough=.3).m, .004, rot=(math.radians(-15), 0, 0), **P); l = plane_logo(.18, (0, .0955, .74), (math.pi / 2 - math.radians(15), 0, 0)); l.parent = B; rbox("plarm", (.03, .25, .02), (0, .23, .84), M["black"], .005, rot=(math.radians(28), 0, 0), **P)
    R = empty("rider", B); rider(R, dict(hip=(.10, .655, 1.01), knee=(.285, 1.03, .845), foot=(.20, .80, .46), shoulder=(.18, 1.05, 1.385), elbow=(.335, 1.16, 1.15), hand=(.315, 1.355, 1.065), head=(0, 1.24, 1.60)), M)
    return root, B, [wr, wf], M


if __name__ == "__main__": bpy.ops.wm.read_factory_settings(use_empty=True); build(); studio(build, [((-2.9, -1.5, 1.25), (0, .95, .75)), ((-2.6, 3.9, 1.0), (0, 1.0, .78))], sys.argv[1], "bike", spp=20)
