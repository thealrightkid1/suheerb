"""Proper front ends for the pickup and the sports car, which earlier films only showed from behind."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..", "motokloz-next-ride"), os.path.join(HERE, "..", "motokloz-road")]
from rider import *
import car as CAR, truck as TRUCK, shapely.affinity
def drop(*names):
    for o in list(bpy.data.objects):
        if o.name.split(".")[0] in names: bpy.data.objects.remove(o)
def front_logo(F, w, z, B, off=.012, up=0.0):
    """the logo laid on a front face, reading left to right when you stand in front of the vehicle"""
    U, V_ = np.meshgrid(np.linspace(0, 1, 40), np.linspace(0, 1, 6), indexing="ij"); h = w * 62 / 477; p = F((.5 * w - w * U).ravel(), (z - h / 2 + h * V_).ravel()); p[:, 1] += off; return mesh("frontlogo", p, grid(40, 6), decal(), parent=B, uv=np.column_stack([U.ravel(), V_.ravel()]))
rp = lambda a, r=.02: Polygon(a).buffer(-r).buffer(2 * r, quad_segs=8).buffer(-r, quad_segs=8)
mx = lambda p: shapely.affinity.scale(p, -1, 1, origin=(0, 0))


def pickup():
    root, B, wheels, M = TRUCK.build(); drop("grille", "fbump", "lamp"); P = dict(parent=B, flip=True); Y = lambda x, z: 5.845 - .12 * (np.abs(x) / .95) ** 3 - .05 * ss(1.0, 1.32, z); F = lambda x, z: np.column_stack([x, Y(x, z), z]); G = lambda d: (lambda x, z: F(x, z) + [0, d, 0]); hl = Mat("hltruck", color=(1, 1, 1), emit=(1, .95, .86), power=16).m; am = Mat("amber", color=(.9, .3, .01), emit=(1, .32, .02), power=3).m
    lamp = rp([(.595, 1.00), (.880, 1.02), (.880, 1.225), (.595, 1.235)], .03); gr = rp([(-.565, .80), (.565, .80), (.565, 1.235), (-.565, 1.235)], .04); face = rp([(-.955, .715), (.955, .715), (.945, 1.285), (-.945, 1.285)], .05); panel("surround", face.difference(gr).difference(lamp).difference(mx(lamp)), F, M["paint"], .016, .09, .035, **P); rbox("gback", (1.86, .02, .60), (0, 5.665, 1.0), M["under"], .004, parent=B)
    for x in np.linspace(-.54, .54, 37): rbox("gv", (.006, .012, .43), (x, Y(x, 1.0) - .075, 1.018), M["black"], 0, parent=B)
    for z in np.linspace(.82, 1.215, 14): x = np.linspace(-.56, .56, 12); tube("gh", F(x, 0 * x + z) - [0, .070, 0], .0035, M["black"], 5, B)
    bar = rp([(-.56, .945), (.56, .945), (.56, 1.095), (-.56, 1.095)], .015); panel("gbar", bar, G(-.018), M["gloss"], .010, .04, .04, **P); front_logo(F, .84, 1.02, B, -.012)
    for z, h in ((1.20, .022), (.835, .022)): panel("gtrim", shapely.geometry.box(-.55, z - h / 2, .55, z + h / 2), G(-.012), M["steel"], .006, .03, .05, **P)
    for q in (lambda p: p, mx):
        panel("lampback", q(lamp).buffer(.004), G(-.045), M["gloss"], .004, .01, .03, **P); panel("drl", q(lamp.buffer(-.014).difference(lamp.buffer(-.030))), G(-.020), hl, .003, .012, .03, **P); panel("lensw", q(rp([(.640, 1.055), (.727, 1.058), (.727, 1.185), (.640, 1.188)], .012)), G(-.030), hl, .004, .01, .03, **P); panel("lensw", q(rp([(.752, 1.060), (.838, 1.063), (.838, 1.180), (.752, 1.183)], .012)), G(-.030), hl, .004, .01, .03, **P); panel("amb", q(rp([(.856, 1.06), (.866, 1.06), (.866, 1.18), (.856, 1.18)], .002)), G(-.018), am, .001, .006, .03, **P)
    Yb = lambda x, z: Y(x, .8) + .085 - .05 * np.abs((z - .60) / .14) ** 3 * .6; Fb = lambda x, z: np.column_stack([x, Yb(x, z), z]); air = rp([(-.40, .505), (.40, .505), (.36, .625), (-.36, .625)], .02); fog = rp([(.60, .535), (.80, .545), (.80, .635), (.60, .625)], .015); panel("bumpf", rp([(-.985, .455), (.985, .455), (1.0, .745), (-1.0, .745)], .05).difference(air).difference(fog).difference(mx(fog)), Fb, M["black"], .016, .11, .035, **P); panel("bumpt", rp([(-.96, .690), (.96, .690), (.97, .735), (-.97, .735)], .008), lambda x, z: Fb(x, z) + [0, .006, 0], M["steel"], .005, .01, .05, **P)
    rbox("bback", (1.7, .02, .24), (0, 5.72, .58), M["under"], .004, parent=B); [rbox("fogl", (.12, .03, .05), (s * .70, float(Yb(np.array([.7]), np.array([.585]))[0]) - .05, .585), hl, .008, parent=B) for s in (-1, 1)]; rbox("skid", (.90, .34, .022), (0, 5.72, .435), M["steel"], .008, parent=B, rot=(.34, 0, 0)); red = Mat("hook", color=(.75, .03, .01), rough=.35).m
    for s in (-1, 1): rbox("hook", (.030, .15, .024), (s * .50, 5.915, .500), red, .010, parent=B); rbox("hook", (.030, .15, .024), (s * .50, 5.915, .556), red, .010, parent=B); rbox("hook", (.030, .024, .080), (s * .50, 5.985, .528), red, .010, parent=B); rbox("bend", (.06, .36, .26), (s * .985, 5.62, .60), M["black"], .03, parent=B)
    [rbox('corner', (.105, .17, .60), (s * .935, 5.735, 1.005), M['paint'], .045, 5, parent=B) for s in (-1, 1)]; return root, B, wheels, M


def coupe():
    root, B, wheels, M = CAR.build(); drop("nose", "intake", "head"); SY = CAR.body(); hl = Mat("hlcar", color=(1, 1, 1), emit=(1, .95, .88), power=16).m; P = dict(parent=B, flip=True); tz = np.linspace(0, 2 * CAR.SB, 260); E = SY(np.full(260, 4.497), tz)[:, [0, 2]]; c = np.array([0, .33]); th = np.arctan2(E[:, 1] - c[1], E[:, 0] - c[0]); rr = np.hypot(*(E - c).T); o = np.argsort(th); th, rr = np.r_[th[o] - 2 * np.pi, th[o], th[o] + 2 * np.pi], np.tile(rr[o], 3); zlo = float(E[:, 1].min()); R = lambda a: np.minimum(np.interp(a, th, rr), np.where(np.sin(a) < -1e-3, (c[1] - zlo) / np.maximum(-np.sin(a), 1e-3), 9))
    def F(x, z): a = np.arctan2(z - c[1], x - c[0]); q = np.clip(np.hypot(x - c[0], z - c[1]) / R(a), 0, 1); return np.column_stack([x, 4.497 + .150 * np.sqrt(np.maximum(1 - q ** 3.2, 0)) + .07 * (1 - (x / .7) ** 2) * (1 - q ** 4) - .05 * ss(.34, .52, z) * (1 - q), z])
    q = np.sin(np.linspace(0, np.pi / 2, 26)); a = np.linspace(-np.pi, np.pi, 200); Q, A = np.meshgrid(q, a, indexing="ij"); X, Z = c[0] + Q * R(A) * np.cos(A), c[1] + Q * R(A) * np.sin(A); mesh("nose", F(X.ravel(), Z.ravel()), grid(26, 200), M["paint"], parent=B); G = lambda d: (lambda x, z: F(x, z) + [0, d, 0])
    mid = rp([(-.30, .225), (.30, .225), (.36, .345), (-.36, .345)], .02); side = rp([(.395, .232), (.55, .245), (.57, .41), (.425, .360)], .018)
    for p in (mid, side, mx(side)): panel("intake", p, G(.003), M["under"], .004, .006, .025, **P); panel("intrim", p.buffer(.010).difference(p.buffer(-.004)), G(.008), M["carbon"], .003, .008, .025, **P)
    for z in (.252, .282, .312): x = np.linspace(-.315, .315, 20); tube("slat", F(x, 0 * x + z) + [0, .006, 0], .0045, M["carbon"], 6, B)
    for p in (lambda p: p, mx): panel("drlc", p(rp([(.525, .268), (.538, .269), (.554, .392), (.541, .388)], .002)), G(.010), hl, .002, .004, .02, **P)
    chin = Polygon([(R(t) * math.cos(t) * .985, c[1] + R(t) * math.sin(t) * .985) for t in np.linspace(-math.pi, math.pi, 160)]).intersection(shapely.geometry.box(-1, 0, 1, .212)); panel("chin", chin, G(.003), M["carbon"], .003, .006, .025, **P)
    x = np.linspace(-.72, .72, 50); yv = 4.735 - .20 * (np.abs(x) / .72) ** 2.4; top = np.column_stack([x, yv + .06, 0 * x + .142]); bot = np.column_stack([x, yv + .06, 0 * x + .122]); bk = [0, .34, 0]; mesh("split", np.concatenate([top - bk, top, bot, bot - bk]), grid(4, 50), M["carbon"], parent=B, smooth=False); [rbox("canard", (.10, .16, .008), (s * .66, 4.44, .25), M["carbon"], .003, parent=B, rot=(.25, s * .3, 0)) for s in (-1, 1)]
    def onbody(p, d):      # polygon in plan view (x, y) laid on the top of the bodywork
        up = CAR.lift(SY, d, True); tt = np.linspace(.80, CAR.SB, 120)
        def S(x, y): x = np.asarray(x, float); y = np.asarray(y, float); g = np.stack([SY(y, np.full(len(y), t))[:, 0] for t in tt]); s = np.array([np.interp(-abs(x[i]), g[:, i], tt) for i in range(len(x))]); return up(y, np.where(x > 0, 2 * CAR.SB - s, s))
        return S
    hs = rp([(.745, 3.93), (.665, 3.90), (.400, 4.290), (.470, 4.345), (.640, 4.240)], .012); l1 = rp([(.665, 3.985), (.645, 3.975), (.445, 4.270), (.462, 4.283)], .004); l2 = rp([(.700, 4.030), (.682, 4.018), (.530, 4.240), (.548, 4.250)], .004)
    for p in (lambda p: p, mx): f = dict(parent=B, flip=False); panel("headb", p(hs), onbody(hs, .007), M["gloss"], .003, .010, .014, **f); panel("hled", p(l1), onbody(l1, .012), hl, .002, .003, .02, **f); panel("hled", p(l2), onbody(l2, .012), hl, .002, .003, .02, **f); [panel("hvent", p(rp([(.18, y), (.44, y - .05), (.44, y - .022), (.18, y + .028)], .006)), onbody(hs, .003), M["carbon"], .003, .004, .03, **f) for y in (3.60, 3.67, 3.74)]
    s = np.linspace(.03, 2 * CAR.SR - .03, 90); a = CAR.roof()(np.full(90, 3.35), s); b = []; tt = np.linspace(.6, CAR.SB, 200)
    for x in a[:, 0]: g = SY(np.full(200, 3.47), tt); i = np.interp(-abs(x), g[:, 0], tt); b.append((x, 3.47, np.interp(i, tt, g[:, 2]) - .004))
    mesh("cowl", np.concatenate([a - [0, 0, .004], np.array(b)]), grid(2, 90), M["gloss"], parent=B); return root, B, wheels, M
