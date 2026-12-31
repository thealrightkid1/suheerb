"""
Five vehicles modelled from scratch as signed-distance shapes, then turned into
specks that know which way their surface faces. Units are metres; x is forward,
y is up, z is towards the viewer. Generic designs: no make or badge is copied.
"""
import numpy as np

rng = np.random.default_rng(4)
NP = 150000          # specks per vehicle (equal, so one vehicle can morph into the next)
V = lambda *a: np.array(a, float)


# ---- distance functions
def poly2(p, pts):
    pts = np.asarray(pts, float); d = np.full(len(p), 1e9); s = np.ones(len(p))
    for i in range(len(pts)):
        a, b = pts[i], pts[i - 1]; e = b - a; w = p - a
        q = w - e * np.clip((w @ e) / (e @ e), 0, 1)[:, None]
        d = np.minimum(d, (q ** 2).sum(1))
        c = np.stack([p[:, 1] >= a[1], p[:, 1] < b[1], e[0] * w[:, 1] > e[1] * w[:, 0]])
        s = np.where(c.all(0) | (~c).all(0), -s, s)
    return s * np.sqrt(d)


def extr(p, pts, w, r=.06, zc=0.0):
    d = poly2(p[:, :2], pts) + r; h = np.abs(p[:, 2] - zc) - (w(p[:, 0], p[:, 1]) if callable(w) else w) + r
    return np.minimum(np.maximum(d, h), 0) + np.hypot(np.maximum(d, 0), np.maximum(h, 0)) - r


def box(p, c, h, r=.03):
    q = np.abs(p - V(*c)) - V(*h) + r
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r


def cap(p, a, b, r, r2=None):
    a, b = V(*a), V(*b); e = b - a; t = np.clip(((p - a) @ e) / (e @ e), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * e, axis=1) - (r if r2 is None else r + (r2 - r) * t)


def ell(p, c, r, tilt=0.0):
    q = p - V(*c); co, si = np.cos(tilt), np.sin(tilt)
    q = np.column_stack([co * q[:, 0] + si * q[:, 1], -si * q[:, 0] + co * q[:, 1], q[:, 2]])
    k = np.linalg.norm(q / V(*r), axis=1); return (k - 1) * min(r)


def cylz(p, x, y, r): return np.hypot(p[:, 0] - x, p[:, 1] - y) - r
def soft(pts, n=2):
    """round a profile's corners (Chaikin), keeping the flat underside"""
    pts = np.asarray(pts, float)
    for _ in range(n):
        nx = np.roll(pts, -1, 0); pts = np.stack([.75 * pts + .25 * nx, .25 * pts + .75 * nx], 1).reshape(-1, 2)
    return pts
def smin(a, b, k): h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b + (a - b) * h - k * h * (1 - h)
def U(*d): return np.minimum.reduce(d)
def both(f): return lambda p: f(np.column_stack([p[:, 0], p[:, 1], np.abs(p[:, 2])]))


def grad(f, p, e=.004):
    k = np.array([[1, -1, -1], [-1, -1, 1], [-1, 1, -1], [1, 1, 1]], float)
    return sum(k[i] * f(p + k[i] * e)[:, None] for i in range(4)) / (4 * e)


def surface(f, lo, hi, n, crease=.035):
    """specks on the surface, extra ones where it bends sharply"""
    lo, hi = V(*lo), V(*hi); out = []
    m = 0
    while m < n * 2:
        p = lo + rng.random((n * 4, 3)) * (hi - lo); d = f(p)
        p = p[np.abs(d) < .16]
        for _ in range(6):
            g = grad(f, p); p = p - .9 * (f(p) / np.maximum((g ** 2).sum(1), .2))[:, None] * g
        p = p[np.abs(f(p)) < .006]; out.append(p); m += len(p)
    p = np.concatenate(out); g = grad(f, p); nn = g / np.linalg.norm(g, axis=1, keepdims=True)
    lap = np.abs(sum(f(p + crease * o) + f(p - crease * o) for o in np.eye(3)) - 6 * f(p)) / crease
    w = np.clip(lap, 0, 1.2)
    i = rng.choice(len(p), n, p=(.25 + 2.2 * w) / (.25 + 2.2 * w).sum())
    return p[i], nn[i], w[i] / 1.2


def line(pts, closed=False):
    pts = [V(*q) for q in pts]
    return pts + [pts[0]] if closed else pts


def along(strokes, n):
    segs = [(a, b) for s in strokes for a, b in zip(s[:-1], s[1:])]
    L = np.array([np.linalg.norm(b - a) for a, b in segs]); i = rng.choice(len(segs), n, p=L / L.sum()); t = rng.random(n)[:, None]
    A, B = np.array([s[0] for s in segs]), np.array([s[1] for s in segs])
    return A[i] * (1 - t) + B[i] * t


def rr(x0, y0, x1, y1, r=.08):
    c = [(x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180), (x1 - r, y0 + r, 270)]
    return line([(cx + r * np.cos(np.radians(a + b)), cy + r * np.sin(np.radians(a + b))) for cx, cy, a in c for b in range(0, 91, 15)], True)


def onto_side(f, xy, z0=2.2):
    """press a side-view drawing onto both flanks"""
    p = np.column_stack([xy, np.full(len(xy), z0)])
    for _ in range(60): p[:, 2] -= .85 * f(p)
    ok = (np.abs(f(p)) < .02) & (p[:, 2] > 0); p = p[ok]
    sg = rng.choice([-1, 1], len(p), p=[.3, .7]); n = grad(f, p); p[:, 2] *= sg; n[:, 2] *= sg; return p, n


def onto_front(f, zy, x0):
    p = np.column_stack([np.full(len(zy), x0), zy[:, 1], zy[:, 0]])
    for _ in range(60): p[:, 0] -= .85 * f(p)
    p = p[np.abs(f(p)) < .02]; return p, grad(f, p)


class Model:
    """kind: 0 body, 1 spinning wheel, 2 head light, 3 tail light, 4 moving track, 5 trim (orange), 6 drawn line"""
    def __init__(s): s.p, s.n, s.w, s.k, s.h = [], [], [], [], []; s.hubs = []
    def add(s, p, n=None, w=1.0, kind=0, hub=0):
        m = len(p); s.p.append(p); s.n.append(np.zeros((m, 3)) if n is None else n)
        s.w.append(np.broadcast_to(w, m).astype(float)); s.k.append(np.full(m, kind)); s.h.append(np.full(m, hub))
    def wheel(s, x, y, z, r, wd, spokes, n):
        h = len(s.hubs); s.hubs.append((x, y, r)); a = rng.random(n) * 2 * np.pi
        # tyre
        m = n // 2; v = rng.random(m) * 2 - 1; q = np.sign(v) * np.abs(v) ** .6
        rad = r * (1 - .16 * np.abs(q) ** 5); nz = np.sign(q) * np.abs(q) ** 6; nr = np.sqrt(1 - nz ** 2)
        s.add(np.column_stack([rad * np.cos(a[:m]), rad * np.sin(a[:m]), z + q * wd / 2]),
              np.column_stack([nr * np.cos(a[:m]), nr * np.sin(a[:m]), nz]), .25, 1, h)
        side = np.sign(z) if z else rng.choice([-1, 1], n - m)
        b = a[m:]; c = rng.random(n - m); rad = np.where(c < .32, r * .985, np.where(c < .62, r * .70, np.where(c < .72, r * .20, 0)))
        sp = c >= .72; k = rng.integers(0, spokes, n - m); rr_ = r * (.18 + .52 * rng.random(n - m))
        ang = np.where(sp, k * 2 * np.pi / spokes + rng.normal(0, .05, n - m), b); rad = np.where(sp, rr_, rad)
        s.add(np.column_stack([rad * np.cos(ang), rad * np.sin(ang), np.broadcast_to(z + side * wd * .5, n - m)]),
              np.tile([0, 0, 1.0], (n - m, 1)) * np.reshape(np.broadcast_to(side, n - m), (-1, 1)), 1.0, 1, h)
    def lamp(s, c, r, kind, n=1500):
        a = rng.random(n) * 6.283; q = np.sqrt(rng.random(n))
        s.add(np.column_stack([np.full(n, c[0]), c[1] + r[1] * q * np.sin(a), c[2] + r[0] * q * np.cos(a)]), None, 1.0, kind)
    def done(s):
        p, n, w, k, h = (np.concatenate(v) for v in (s.p, s.n, s.w, s.k, s.h))
        i = rng.permutation(len(p)); i = np.resize(i, NP) if len(p) < NP else i[:NP]
        hub = np.array(s.hubs) if s.hubs else np.zeros((1, 3))
        return dict(p=p[i].astype(np.float32), n=n[i].astype(np.float32), w=w[i].astype(np.float32), k=k[i].astype(np.int8), h=h[i].astype(np.int8), hubs=hub)


# =====================================================================  the five
def car():
    m = Model()
    low = [(-2.28, .30), (-2.40, .60), (-2.36, .90), (-2.05, 1.00), (-1.2, .99), (.95, .95), (1.70, .83), (2.20, .69), (2.38, .50), (2.30, .28)]
    cab = [(-2.15, .72), (-1.42, 1.30), (-.80, 1.50), (-.05, 1.50), (.40, 1.32), (1.50, .70)]
    low, cab = soft(low), soft(cab)
    wl = lambda x, y: .93 - .22 * np.abs(x / 2.4) ** 5 - .10 * np.clip((.55 - y) / .3, 0, 1) ** 2 - .05 * np.clip((y - .75) / .25, 0, 1)
    wc = lambda x, y: .84 - .42 * np.clip((y - .93) / .52, 0, 1)
    def f(p):
        d = smin(extr(p, low, wl, .10), extr(p, cab, wc, .09), .05)
        return np.maximum(d, -np.maximum(np.minimum(cylz(p, 1.44, .35, .41), cylz(p, -1.40, .35, .41)), .5 - np.abs(p[:, 2])))
    m.add(*surface(f, (-2.6, .1, -1.1), (2.6, 1.6, 1.1), 86000))
    s = [[V(*q) for q in soft([(-1.72, .99), (-1.25, 1.27), (-.80, 1.385), (-.10, 1.38), (.30, 1.22), (.86, .97), (.2, .99), (-.9, 1.0)])], line([(-.30, 1.36), (-.36, .99)]),
         line([(.80, .97), (.72, .42), (-.34, .40), (-.36, .98)]), line([(-.36, .40), (-1.00, .44), (-1.12, .62), (-1.30, .98)]),
         line([(-2.3, .80), (-1.0, .78), (1.3, .72), (2.1, .62)]), line([(-.95, .36), (.98, .33)]),
         rr(-.72, .80, -.52, .85, .02), rr(.20, .78, .40, .83, .02)]
    m.add(*onto_side(f, along(s, 21000)), .95, 6)
    fr = [line([(-.62, .50), (.62, .50), (.52, .34), (-.52, .34)], True), line([(-.55, .45), (.55, .45)]), line([(-.54, .39), (.54, .39)])]
    m.add(*onto_front(f, along(fr, 3500), 3), .8, 6)
    for z in (-.64, .64): m.lamp((2.28, .64, z), (.17, .035), 2); m.lamp((-2.39, .80, z), (.2, .04), 3)
    for x in (1.44, -1.40):
        for z in (-.82, .82): m.wheel(x, .345, z, .345, .22, 5, 9000)
    return m.done()


def moto():
    m = Model()
    def f0(p):
        q = p.copy(); q[:, 2] = np.abs(q[:, 2])
        tank = ell(q, (.10, .87, 0), (.33, .16, .17), -.20); seat = ell(q, (-.36, .815, 0), (.36, .065, .14), -.06)
        tail = cap(q, (-.55, .84, 0), (-.98, .985, 0), .085, .035)
        eng = box(q, (.04, .44, 0), (.25, .15, .17), .05); cyl = np.minimum(*(box(np.column_stack([q[:, 0] - .17 - .25 * (q[:, 1] - .62), q[:, 1], q[:, 2]]), (0, .60 + .055 * i, 0), (.115, .02, .16), .012) for i in (0, 1)))
        cyl = U(cyl, *(box(np.column_stack([q[:, 0] - .17 - .25 * (q[:, 1] - .62), q[:, 1], q[:, 2]]), (0, .60 + .055 * i, 0), (.115, .02, .16), .012) for i in (-1, 2)))
        case = np.maximum(np.hypot(q[:, 0] + .06, q[:, 1] - .42) - .13, np.abs(q[:, 2]) - .215)
        fork = cap(q, (.75, .31, .105), (.43, 1.02, .095), .030, .036); fr = U(cap(q, (.40, .93, .02), (.0, .72, .13), .028), cap(q, (.0, .72, .13), (-.20, .42, .14), .028), cap(q, (.40, .88, .02), (.30, .36, .08), .024), cap(q, (-.05, .70, .12), (-.60, .82, .08), .02))
        sw = cap(q, (-.18, .42, .125), (-.72, .31, .125), .040, .028); bar = U(cap(q, (.38, 1.07, 0), (.36, 1.10, .2), .016), cap(q, (.36, 1.10, .2), (.24, 1.08, .40), .018), cap(q, (.27, 1.085, .33), (.23, 1.08, .42), .026))
        mir = U(cap(q, (.31, 1.09, .27), (.36, 1.24, .33), .009), ell(q, (.36, 1.26, .36), (.02, .035, .06)))
        lamp = np.maximum(ell(q, (.55, .93, 0), (.13, .115, .115)), p[:, 0] - .62)
        fen = np.maximum(np.abs(np.hypot(q[:, 0] - .75, q[:, 1] - .31) - .345) - .008, np.maximum(q[:, 2] - .075, .42 - q[:, 1]))
        rad = box(q, (.40, .60, 0), (.025, .15, .14), .01)
        return U(smin(tank, seat, .05), smin(seat, tail, .06), eng, cyl, case, fork, fr, sw, bar, mir, lamp, fen, rad)
    def f(p):
        ex = U(cap(p, (.29, .58, .10), (.36, .30, .16), .026), cap(p, (.36, .30, .16), (.18, .20, .18), .028), cap(p, (.18, .20, .18), (-.30, .23, .19), .030), cap(p, (-.30, .23, .20), (-.80, .42, .22), .052, .062))
        return np.minimum(f0(p), ex)
    m.add(*surface(f, (-1.15, .1, -.5), (.95, 1.35, .5), 96000, .02))
    m.lamp((.625, .93, 0), (.085, .085), 2, 2600); m.lamp((-1.0, .985, 0), (.06, .02), 3, 1200)
    m.wheel(.75, .31, 0, .31, .12, 7, 21000); m.wheel(-.72, .31, 0, .31, .17, 7, 21000)
    return m.done()


def sled():
    m = Model()
    hood = [(-.12, .50), (-.10, .86), (.10, 1.00), (.38, .93), (.95, .70), (1.30, .50), (1.18, .36), (.70, .30), (.1, .36)]
    f1 = lambda p: extr(p, hood, lambda x, y: .37 - .16 * np.clip((x - .3) / 1.0, 0, 1) ** 1.5 - .16 * np.clip((y - .62) / .4, 0, 1), .06)
    def f(p):
        q = p.copy(); q[:, 2] = np.abs(q[:, 2])
        wind = extr(q, [(.34, .92), (.02, 1.30), (-.03, 1.28), (.20, .93)], lambda x, y: .25 - .16 * np.clip((y - .95) / .35, 0, 1), .012)
        seat = extr(q, [(-1.12, .60), (-1.10, .80), (-.55, .77), (-.12, .90), (-.02, .60)], .165, .05)
        tun = extr(q, [(-1.72, .52), (-1.72, .60), (.0, .62), (.0, .46)], .215, .015); flap = extr(q, [(-1.74, .60), (-1.92, .22), (-1.88, .21), (-1.68, .58)], .20, .008)
        ski = U(box(q, (.86, .045, .50), (.46, .016, .065), .012), cap(q, (1.30, .05, .50), (1.52, .15, .50), .035), cap(q, (1.52, .15, .50), (1.60, .29, .50), .030), cap(q, (1.60, .29, .5), (1.35, .20, .5), .014))
        leg = U(cap(q, (.90, .07, .50), (.80, .36, .46), .035), cap(q, (.80, .33, .46), (.62, .42, .20), .020), cap(q, (.80, .20, .47), (.62, .32, .20), .020), cap(q, (.80, .32, .43), (.62, .62, .24), .032))
        bar = U(cap(q, (.05, .92, 0), (-.06, 1.14, 0), .035), cap(q, (-.06, 1.14, 0), (-.10, 1.17, .22), .016), cap(q, (-.10, 1.17, .22), (-.18, 1.14, .38), .022))
        rail = U(cap(q, (-1.25, .10, .13), (.05, .10, .13), .022), cap(q, (-.95, .12, .13), (-.70, .48, .15), .018), cap(q, (-.25, .12, .13), (-.05, .46, .15), .018), *(np.maximum(cylz(q, x, y, r), np.abs(q[:, 2] - .13) - .03) for x, y, r in ((-1.38, .24, .13), (-.9, .16, .06), (-.5, .16, .06), (.16, .30, .11))))
        return U(smin(f1(q), seat, .03), wind, tun, flap, ski, leg, bar, rail)
    m.add(*surface(f, (-2.0, 0, -.65), (1.75, 1.4, .65), 98000, .025))
    s = [line([(-.02, .52), (.25, .72), (.80, .60), (1.15, .47)]), line([(.10, .92), (.55, .78), (.95, .62)]), line([(.15, .42), (.50, .56), (.70, .46), (.45, .36)], True)]
    m.add(*onto_side(f, along(s, 9000), 1.2), .9, 6)
    # the track: a loop whose lugs crawl round it
    n = 34000; u = rng.random(n); lug = rng.random(n) < .55
    m.hubs.append((0, 0, .30)); m.add(np.column_stack([u, np.where(lug, .0062 + rng.random(n) * .05, rng.random(n) * .006), np.where(rng.random(n) < .55, rng.choice([-1, 1], n), rng.random(n) * 2 - 1) * .19]), None, np.where(lug, 1.0, .4), 4)
    for z in (-.13, .13): m.lamp((1.20, .55, z), (.085, .035), 2, 1700)
    m.lamp((-1.73, .57, 0), (.12, .02), 3, 1200)
    return m.done()


def track_xy(u):
    """point and outward normal on the sled's track loop, u in 0..1"""
    pts = np.array([(-1.38, .24, .215), (.16, .30, .165)]); (x0, y0, r0), (x1, y1, r1) = pts
    P = [(-1.38, .025), (-.02, .025)] + [(.16 + r1 * np.cos(a), .30 + r1 * np.sin(a)) for a in np.linspace(-1.1, 1.62, 14)] + [(-1.38 + r0 * np.cos(a), .24 + r0 * np.sin(a)) for a in np.linspace(1.55, 4.71, 16)]
    P = np.array(P); d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; s = (u % 1) * d[-1]
    x, y = np.interp(s, d, P[:, 0]), np.interp(s, d, P[:, 1]); e = .01
    tx, ty = np.interp((s + e) % d[-1], d, P[:, 0]) - x, np.interp((s + e) % d[-1], d, P[:, 1]) - y; l = np.hypot(tx, ty) + 1e-9
    return x, y, ty / l, -tx / l


def rv():
    m = Model()
    coach = [(-3.65, .55), (-3.68, 2.95), (-3.55, 3.08), (2.0, 3.10), (2.75, 2.85), (2.95, 2.45), (2.80, 2.12), (1.60, 2.02), (1.50, .50)]
    cab = [(1.3, .42), (1.3, 2.10), (2.10, 2.08), (2.72, 1.36), (3.42, 1.16), (3.66, .92), (3.70, .45)]
    def f(p):
        d = U(extr(p, coach, 1.16, .09), extr(p, cab, lambda x, y: 1.0 - .12 * np.clip((x - 2.8) / .9, 0, 1) ** 2 - .16 * np.clip((y - 1.25) / .8, 0, 1), .10),
              box(p, (-1.2, 3.19, 0), (.42, .11, .36), .06), box(p, (.7, 3.14, 0), (.22, .05, .22), .03), np.maximum(cap(p, (-3.0, 3.0, 1.22), (.6, 3.0, 1.22), .06), -9))
        return np.maximum(d, -np.maximum(np.minimum(cylz(p, 2.80, .40, .47), cylz(p, -1.95, .40, .47)), .6 - np.abs(p[:, 2])))
    m.add(*surface(f, (-3.9, .2, -1.4), (3.9, 3.4, 1.4), 84000, .05))
    s = [rr(-3.15, 1.72, -2.05, 2.42, .1), rr(-.95, 1.72, .15, 2.42, .1), rr(.62, .62, 1.30, 2.55, .08), rr(.74, 1.75, 1.18, 2.35, .06), rr(1.75, 2.35, 2.45, 2.75, .08),
         line([(1.72, 1.32), (1.72, 1.98), (2.08, 1.98), (2.58, 1.36)], True), line([(1.62, .55), (1.62, 1.30), (2.60, 1.30), (2.36, .80), (2.30, .55)]), rr(-3.3, .72, -2.55, 1.18, .05), rr(-1.25, .72, -.2, 1.18, .05), rr(-3.05, 1.42, -2.9, 1.5, .02)]
    m.add(*onto_side(f, along(s, 24000)), 1.0, 6)
    m.add(*onto_side(f, along([line([(-3.62, 1.46), (-2.2, 1.36), (-.4, 1.52), (.60, 1.34)]), line([(-3.62, 1.36), (-2.2, 1.26), (-.4, 1.42), (.60, 1.24)])], 8000)), 1.0, 5)
    fr = [line([(-.80, 1.42), (-.72, 1.98), (.72, 1.98), (.80, 1.42)], True), line([(-.55, .96), (.55, .96), (.50, .68), (-.50, .68)], True), line([(-.53, .87), (.53, .87)]), line([(-.52, .78), (.52, .78)]), rr(-.8, 2.3, .8, 2.7, .1)]
    m.add(*onto_front(f, along(fr, 9000), 4.4), .9, 6)
    for z in (-.76, .76): m.lamp((3.68, .86, z), (.15, .09), 2); m.lamp((-3.69, .95, z * 1.25), (.07, .16), 3)
    for x in (2.80, -1.95):
        for z in (-.93, .93): m.wheel(x, .385, z, .385, .26, 8, 8500)
    return m.done()


def truck():
    m = Model()
    sleeper = [(1.1, .95), (1.08, 3.80), (1.55, 3.98), (2.35, 3.62), (3.00, 3.12), (3.22, 2.92), (3.62, 2.12), (3.62, .95)]
    hood = [(3.3, .95), (3.3, 2.16), (3.62, 2.14), (5.20, 1.92), (5.58, 1.72), (5.66, 1.30), (5.66, .78), (3.3, .78)]
    def f(p):
        q = p.copy(); q[:, 2] = np.abs(q[:, 2])
        d = U(extr(q, sleeper, lambda x, y: 1.16 - .10 * np.clip((y - 2.9) / 1.1, 0, 1), .10), extr(q, hood, lambda x, y: .82 - .10 * np.clip((x - 3.6) / 2, 0, 1), .10),
              np.maximum(np.maximum(np.abs(np.hypot(q[:, 0] - 4.75, q[:, 1] - .52) - .66) - .035, np.abs(q[:, 2] - .95) - .27), .52 - q[:, 1]),
              box(q, (5.72, .60, 0), (.09, .17, 1.18), .05), box(q, (2.2, .82, .40), (3.2, .11, .06), .02), cap(q, (1.75, .74, 1.02), (2.95, .74, 1.02), .30),
              cap(q, (.98, 1.0, 1.14), (.98, 4.15, 1.14), .085), box(q, (3.42, 2.45, 1.36), (.03, .28, .10), .02), cap(q, (3.4, 2.65, 1.12), (3.42, 2.65, 1.34), .02),
              extr(q, [(-8.4, 1.18), (-8.4, 4.12), (.70, 4.12), (.70, 1.18)], 1.29, .04), box(q, (-6.9, .92, .55), (1.3, .12, .05), .02), cap(q, (-2.2, .15, .8), (-2.2, 1.2, .8), .05))
        return d
    m.add(*surface(f, (-8.6, .05, -1.6), (6.0, 4.3, 1.6), 88000, .06))
    s = [line([(2.55, 2.12), (2.55, 2.88), (3.02, 2.88), (3.40, 2.12)], True), line([(2.45, 1.05), (2.45, 2.95)]), line([(3.48, 1.05), (3.48, 2.05)]), rr(1.45, 2.25, 2.05, 2.75, .08), line([(3.75, 1.80), (5.35, 1.62)])]
    s += [line([(x, 1.24), (x, 4.06)]) for x in np.arange(-8.0, .6, .62)]
    m.add(*onto_side(f, along(s, 17000), 2.4), .62, 6)
    m.add(*onto_side(f, along([line([(-8.35, 1.34), (.66, 1.34)]), line([(-8.35, 1.26), (.66, 1.26)])], 5000), 2.4), 1.0, 5)
    fr = [rr(-.50, .86, .50, 1.66, .06)] + [line([(-.48, y), (.48, y)]) for y in np.arange(.94, 1.62, .085)]
    m.add(*onto_front(f, along(fr, 8000), 6.4), .9, 6)
    m.add(*onto_front(f, along([line([(-1.0, 2.24), (-.92, 2.86), (.92, 2.86), (1.0, 2.24)], True), line([(0, 2.24), (0, 2.86)])], 3500), 6.4), .9, 6)
    for z in (-.98, .98): m.lamp((5.55, 1.12, z), (.15, .10), 2); m.lamp((-8.42, 1.05, z), (.12, .06), 3)
    for z in np.linspace(-.8, .8, 5): m.lamp((2.55, 3.62, z), (.05, .025), 3, 300)
    for x in (4.75, .35, -.95, -6.3, -7.55):
        for z in (-1.0, 1.0): m.wheel(x, .52, z, .52, .30, 10, 4200)
    return m.done()


def build(path, only=None):
    from multiprocessing import Pool
    fs = (car, moto, sled, rv, truck); keep = {} if only is None else dict(np.load(path))
    ids = range(5) if only is None else only
    with Pool(4) as p: r = [(i, p.apply_async(fs[i])) for i in ids]; r = [(i, x.get()) for i, x in r]
    np.savez(path, **{**keep, **{f"{k}{i}": v for i, d in r for k, v in d.items()}})


if __name__ == "__main__":   # python vehicles.py vehicles.npz [indices to rebuild]
    import sys; build(sys.argv[1], [int(a) for a in sys.argv[2:]] or None)
