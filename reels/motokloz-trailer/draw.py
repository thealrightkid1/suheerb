"""Small software renderer for the rough cut (numba): solids with near clipping, glowing lines, soft puffs, sky and haze."""
import math, numpy as np, numba as nb
J = dict(cache=True, fastmath=True)


@nb.njit(**J)
def _tri(x0, y0, d0, x1, y1, d1, x2, y2, d2, c, Z, C):
    h, w = Z.shape; lx, hx = max(0, int(min(x0, x1, x2))), min(w - 1, int(max(x0, x1, x2)) + 1); ly, hy = max(0, int(min(y0, y1, y2))), min(h - 1, int(max(y0, y1, y2)) + 1)
    if lx > hx or ly > hy: return
    D = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    if abs(D) < 1e-9: return
    i0, i1, i2, iD = 1 / d0, 1 / d1, 1 / d2, 1 / D; ux, uy, vx, vy = (y2 - y0) * iD, -(x2 - x0) * iD, -(y1 - y0) * iD, (x1 - x0) * iD
    for y in range(ly, hy + 1):
        py = y + .5 - y0; a, b = 0., 1e9
        for x in range(lx, hx + 1):
            px = x + .5 - x0; u = px * ux + py * uy; v = px * vx + py * vy
            if u < -1e-6 or v < -1e-6 or u + v > 1.000001: continue
            z = 1 / (i0 + u * (i1 - i0) + v * (i2 - i0))
            if z < Z[y, x]: Z[y, x] = z; C[y, x, 0] = c[0]; C[y, x, 1] = c[1]; C[y, x, 2] = c[2]; C[y, x, 3] = c[3]


@nb.njit(**J)
def solids(Q, tri, col, f, cx, cy, Z, C, near=.07):
    """Q: camera space x right, y up, depth. col: r g b detail"""
    bx, by = np.empty(4), np.empty(4); bd = np.empty(4)
    for t in range(len(tri)):
        a, b, c = tri[t, 0], tri[t, 1], tri[t, 2]; da, db, dc = Q[a, 2], Q[b, 2], Q[c, 2]; n = (da > near) + (db > near) + (dc > near)
        if n == 0: continue
        if n == 3: _tri(cx + f * Q[a, 0] / da, cy - f * Q[a, 1] / da, da, cx + f * Q[b, 0] / db, cy - f * Q[b, 1] / db, db, cx + f * Q[c, 0] / dc, cy - f * Q[c, 1] / dc, dc, col[t], Z, C); continue
        k = 0; I = (a, b, c)
        for j in range(3):
            p, q = I[j], I[(j + 1) % 3]; dp, dq = Q[p, 2], Q[q, 2]
            if dp > near: bx[k] = cx + f * Q[p, 0] / dp; by[k] = cy - f * Q[p, 1] / dp; bd[k] = dp; k += 1
            if (dp > near) != (dq > near): u = (near - dp) / (dq - dp); x, y = Q[p, 0] + u * (Q[q, 0] - Q[p, 0]), Q[p, 1] + u * (Q[q, 1] - Q[p, 1]); bx[k] = cx + f * x / near; by[k] = cy - f * y / near; bd[k] = near; k += 1
        for j in range(1, k - 1): _tri(bx[0], by[0], bd[0], bx[j], by[j], bd[j], bx[j + 1], by[j + 1], bd[j + 1], col[t], Z, C)


@nb.njit(**J)
def shadow(Q, tri, f, cx, cy, Z, S, tol):
    """darken whatever lies where the flattened vehicle falls"""
    h, w = Z.shape
    for t in range(len(tri)):
        a, b, c = tri[t, 0], tri[t, 1], tri[t, 2]; d0, d1, d2 = Q[a, 2], Q[b, 2], Q[c, 2]
        if d0 < .1 or d1 < .1 or d2 < .1: continue
        x0, y0, x1, y1, x2, y2 = cx + f * Q[a, 0] / d0, cy - f * Q[a, 1] / d0, cx + f * Q[b, 0] / d1, cy - f * Q[b, 1] / d1, cx + f * Q[c, 0] / d2, cy - f * Q[c, 1] / d2; lx, hx = max(0, int(min(x0, x1, x2))), min(w - 1, int(max(x0, x1, x2)) + 1); ly, hy = max(0, int(min(y0, y1, y2))), min(h - 1, int(max(y0, y1, y2)) + 1)
        if lx > hx or ly > hy: continue
        D = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(D) < 1e-9: continue
        for y in range(ly, hy + 1):
            for x in range(lx, hx + 1):
                u = ((x + .5 - x0) * (y2 - y0) - (x2 - x0) * (y + .5 - y0)) / D; v = ((x1 - x0) * (y + .5 - y0) - (x + .5 - x0) * (y1 - y0)) / D
                if u < 0 or v < 0 or u + v > 1: continue
                z = 1 / ((1 - u - v) / d0 + u / d1 + v / d2)
                if abs(z - Z[y, x]) < tol + .03 * z: S[y, x] = 1


@nb.njit(**J)
def wires(A, B, ca, wd, f, cx, cy, Z, C, bias, rel):
    """anti-aliased glowing lines, hidden behind nearer solids. A, B in camera space"""
    hh, ww = Z.shape
    for i in range(len(A)):
        d0, d1 = A[i, 2], B[i, 2]
        if d0 < .12 or d1 < .12: continue
        x0, y0, x1, y1 = cx + f * A[i, 0] / d0, cy - f * A[i, 1] / d0, cx + f * B[i, 0] / d1, cy - f * B[i, 1] / d1
        if max(x0, x1) < -2 or max(y0, y1) < -2 or min(x0, x1) > ww + 2 or min(y0, y1) > hh + 2: continue
        L = math.sqrt((x1 - x0) ** 2 + (y1 - y0) ** 2)
        if L > 5000: continue
        w = wd[i]; fine = min(1., max(L, .6)); rr = int(w + 1.5); nx, ny = (-(y1 - y0) / L, (x1 - x0) / L) if L > 1e-6 else (0., 1.); steep = abs(y1 - y0) > abs(x1 - x0); n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for k in range(n + 1):
            q = (k + .5) / (n + 1); x, y = x0 + (x1 - x0) * q, y0 + (y1 - y0) * q; z = 1 / ((1 - q) / d0 + q / d1)
            for o in range(-rr, rr + 1):
                px, py = (int(math.floor(x)) + o, int(math.floor(y))) if steep else (int(math.floor(x)), int(math.floor(y)) + o)
                if px < 0 or py < 0 or px >= ww or py >= hh: continue
                c = w * .5 + .5 - abs((px + .5 - x) * nx + (py + .5 - y) * ny)
                if c <= 0: continue
                if c > 1: c = 1.
                if z > Z[py, px] * (1 + rel) + bias: continue
                c *= fine; C[py, px, 0] += ca[i, 0] * c; C[py, px, 1] += ca[i, 1] * c; C[py, px, 2] += ca[i, 2] * c


@nb.njit(**J)
def air(Z, C, S, R, p, f, cx, cy, T, sky, sun, fog, dens, cloud, scol, shade, hz):
    """sky, ground texture, vehicle shadow, haze. R columns: right, up, back"""
    h, w = Z.shape; n = T.shape[0]; O = np.empty((h, w, 3), np.float32)
    for y in range(h):
        for x in range(w):
            a, b = (x + .5 - cx) / f, (cy - y - .5) / f; L = math.sqrt(1 + a * a + b * b); dx, dy, dz = (R[0, 0] * a + R[0, 1] * b - R[0, 2]) / L, (R[1, 0] * a + R[1, 1] * b - R[1, 2]) / L, (R[2, 0] * a + R[2, 1] * b - R[2, 2]) / L; cs = dx * sun[0] + dy * sun[1] + dz * sun[2]; g = max(cs, 0.); glow = g ** 6 * .22 + g ** 60 * .55; z = Z[y, x]; u = max(dz, 0.); k = 1 - math.exp(-u * 5.2)
            if z > 1e8:
                r0, r1, r2 = fog[0] + (sky[0] - fog[0]) * k, fog[1] + (sky[1] - fog[1]) * k, fog[2] + (sky[2] - fog[2]) * k
                if dz > .015 and cloud > 0:
                    X, Y = dx / (dz + .08), dy / (dz + .08); i, j = X * .16 * n, Y * .16 * n; i0, j0 = int(math.floor(i)), int(math.floor(j)); fi, fj = i - i0, j - j0; c = (T[i0 % n, j0 % n] * (1 - fi) + T[(i0 + 1) % n, j0 % n] * fi) * (1 - fj) + (T[i0 % n, (j0 + 1) % n] * (1 - fi) + T[(i0 + 1) % n, (j0 + 1) % n] * fi) * fj; c = min(1., max(0., (c - .52) * 3.2)) * cloud * min(1., dz * 9)
                    r0 += (scol[0] * .55 + .12 - r0) * c; r1 += (scol[1] * .55 + .12 - r1) * c; r2 += (scol[2] * .55 + .14 - r2) * c
                disc = 7. if cs > .9994 else 0.; O[y, x, 0] = r0 + scol[0] * (glow + disc); O[y, x, 1] = r1 + scol[1] * (glow + disc); O[y, x, 2] = r2 + scol[2] * (glow + disc); continue
            t = z * L; r0, r1, r2, d = C[y, x, 0], C[y, x, 1], C[y, x, 2], C[y, x, 3]
            if d > 0:
                X, Y = p[0] + dx * t, p[1] + dy * t; m = 0.
                for q, am in ((52., .55), (9., .40), (1.3, .32)):
                    e = am * min(1., 900. / (q * z + 1)) if q > 2 else am; i, j = int(math.floor(X * q)), int(math.floor(Y * q)); m += (T[i % n, j % n] - .5) * 2 * e
                m = 1 + d * m; r0 *= m; r1 *= m; r2 *= m
                if S[y, x]: r0 *= shade[0]; r1 *= shade[1]; r2 *= shade[2]
            H = p[2] + dz * t - hz; e = (1 - math.exp(-t * dens * math.exp(-max(0., min(H, 400.)) / 160.))); O[y, x, 0] = r0 + (fog[0] + scol[0] * glow * .8 - r0) * e; O[y, x, 1] = r1 + (fog[1] + scol[1] * glow * .8 - r1) * e; O[y, x, 2] = r2 + (fog[2] + scol[2] * glow * .8 - r2) * e
    return O


@nb.njit(**J)
def puffs(X, Y, D, Rr, A, Col, V, ang, SP, Z, I):
    """soft sprites, far to near, laid over the picture I"""
    h, w = Z.shape; n = SP.shape[1]
    for i in range(len(X)):
        r = Rr[i]
        if r < .4: continue
        lx, hx, ly, hy = max(0, int(X[i] - r)), min(w - 1, int(X[i] + r) + 1), max(0, int(Y[i] - r)), min(h - 1, int(Y[i] + r) + 1); ca, sa = math.cos(ang[i]), math.sin(ang[i]); soft = V[i]
        for y in range(ly, hy + 1):
            for x in range(lx, hx + 1):
                a, b = (x + .5 - X[i]) / r, (y + .5 - Y[i]) / r; q = a * a + b * b
                if q >= 1: continue
                s = (Z[y, x] - D[i]) / soft + .5
                if s <= 0: continue
                if s > 1: s = 1.
                u, v = a * ca - b * sa, a * sa + b * ca; e = SP[i % SP.shape[0], min(n - 1, int((u * .5 + .5) * n)), min(n - 1, int((v * .5 + .5) * n))] * A[i] * s; lit = 1. - .38 * b
                I[y, x, 0] += (Col[i, 0] * lit - I[y, x, 0]) * e; I[y, x, 1] += (Col[i, 1] * lit - I[y, x, 1]) * e; I[y, x, 2] += (Col[i, 2] * lit - I[y, x, 2]) * e
