"""Seasonal market on a shared plaza footprint, with separate night lighting."""

import math
import pygame
from assets.components.canopy import make_tree

__all__ = ["make_square", "W", "H", "ANCHOR"]

SS = 2
W, H = 608, 536
ANCHOR = (304, 376)              # ground centre inside the cropped canvas
HALF = 144.0                     # pavement half-extent in u and v
STAR_Z, STAR_R = 310.0, 19.5

# ── Palette (sunlit, shaded, top, seam) ──────────────────────────────────────
PAVE_L, SAND = (251, 243, 228), (244, 230, 206)
STONE = ((252, 243, 229), (186, 178, 204), (255, 249, 239), (150, 140, 170))
STONE_DK = ((238, 226, 212), (170, 162, 192), (246, 235, 222), (136, 126, 160))
WOOD = ((204, 152, 106), (146, 100, 84), (232, 186, 136), (112, 76, 72))
WOOD_D = ((164, 114, 88), (108, 74, 76), (190, 140, 108), (86, 58, 66))
IRON = ((98, 136, 140), (58, 86, 102), (134, 170, 170), (38, 60, 78))
RED = ((226, 76, 74), (160, 48, 66), (246, 122, 102), (134, 40, 58))
TEAL = ((108, 196, 188), (58, 128, 142), (162, 230, 216), (42, 98, 118))
GOLD = ((250, 204, 106), (196, 142, 74), (255, 231, 154), (152, 106, 60))
IVORY = ((255, 245, 226), (200, 190, 206), (255, 251, 240), (160, 148, 170))
GLASS_WARM = ((255, 242, 198), (246, 202, 128), (255, 248, 226), (176, 122, 72))
SNOW_L, SNOW_M, SNOW_S = (250, 250, 253), (226, 231, 244), (188, 197, 222)
SNOW_PAL = (SNOW_L, SNOW_S, SNOW_L, SNOW_S)
PINE_DEEP, PINE_SHADE = (28, 74, 80), (40, 106, 100)
PINE_MID, PINE_LIT, PINE_HI = (58, 138, 106), (94, 174, 114), (152, 212, 138)
RIBBON_RED, RIBBON_CREAM, RIBBON_GOLD = (222, 70, 72), (255, 240, 208), (250, 206, 110)
TIERS = (  # (height z, radius in u/v, boughs, droop)
    (110, 80, 13, 18), (130, 74, 13, 17), (149, 68, 12, 16), (167, 62, 12, 15),
    (184, 56, 11, 14), (200, 50, 11, 13), (215, 44, 10, 12), (230, 38, 10, 11),
    (244, 32, 9, 10), (258, 26, 8, 9), (271, 20, 7, 8), (284, 13.5, 6, 7),
)


def _cl(v):
    return 0 if v < 0 else (255 if v > 255 else int(v))


def _mix(a, b, t):
    if t <= 0:
        return tuple(a[:3])
    if t >= 1:
        return tuple(b[:3])
    return tuple(_cl(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _solid(rgb):
    return (_mix(rgb, (255, 255, 255), 0.18), _mix(rgb, (126, 110, 156), 0.40),
            _mix(rgb, (255, 255, 255), 0.34), _mix(rgb, (62, 50, 84), 0.48))


def _h(*vals):
    h = 2166136261
    for v in vals:
        h = ((h ^ (int(v) * 374761393)) * 16777619) & 0xFFFFFFFF
    return h


def _pp(u, v, z=0.0):
    return (u - v, (u + v) * 0.5 - z)


class _Art:
    def __init__(self):
        size = (W * SS, H * SS)
        self.d, self.l, self.sh = (pygame.Surface(size, pygame.SRCALPHA) for _ in range(3))
        self.ox, self.oy = ANCHOR[0] * SS, ANCHOR[1] * SS

    def p(self, u, v, z=0.0):
        return (self.ox + (u - v) * SS, self.oy + ((u + v) * 0.5 - z) * SS)

    def _t(self, light):
        return self.l if light else self.d

    def P(self, pts, col, light=False):
        pygame.draw.polygon(self._t(light), col, [self.p(*q) for q in pts])

    def S(self, pts, col):
        pygame.draw.polygon(self.sh, col, [self.p(u, v, 0.0) for u, v in pts])

    def L(self, pts, col, w=1.0, closed=False, light=False):
        pp, lw = [self.p(*q) for q in pts], max(1, int(round(w * SS)))
        if len(pp) == 2:
            pygame.draw.line(self._t(light), col, pp[0], pp[1], lw)
        else:
            pygame.draw.lines(self._t(light), col, closed, pp, lw)

    def _xy(self, pts):
        return [(self.ox + x * SS, self.oy + y * SS) for x, y in pts]

    def P2(self, pts, col, light=False):
        pygame.draw.polygon(self._t(light), col, self._xy(pts))

    def L2(self, pts, col, w=1.0, light=False):
        pp, lw = self._xy(pts), max(1, int(round(w * SS)))
        if len(pp) == 2:
            pygame.draw.line(self._t(light), col, pp[0], pp[1], lw)
        else:
            pygame.draw.lines(self._t(light), col, False, pp, lw)

    def C(self, x, y, r, col, light=False):
        pygame.draw.circle(self._t(light), col, (int(round(self.ox + x * SS)), int(round(self.oy + y * SS))),
                           max(1, int(round(r * SS))))

    def E(self, x, y, rx, ry, col, light=False):
        pygame.draw.ellipse(self._t(light), col, pygame.Rect(
            int(round(self.ox + (x - rx) * SS)), int(round(self.oy + (y - ry) * SS)),
            max(1, int(round(2 * rx * SS))), max(1, int(round(2 * ry * SS)))))

    def finish(self, hd):
        if hd:
            return self.d, self.l, (ANCHOR[0] * SS, ANCHOR[1] * SS)
        return (pygame.transform.smoothscale(self.d, (W, H)),
                pygame.transform.smoothscale(self.l, (W, H)), ANCHOR)


def _box(a, u0, u1, v0, v1, z0, z1, pal, edge=True):
    lit, shd, top, seam = pal if isinstance(pal[0], tuple) else _solid(pal)
    a.P([(u1, v0, z1), (u1, v1, z1), (u1, v1, z0), (u1, v0, z0)], shd)
    a.P([(u0, v1, z1), (u1, v1, z1), (u1, v1, z0), (u0, v1, z0)], lit)
    a.P([(u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)], top)
    if edge:
        a.L([(u1, v1, z0), (u1, v1, z1)], seam, 0.55)
        a.L([(u0, v1, z1), (u1, v1, z1), (u1, v0, z1)], seam, 0.5)


def _box_at(a, cu, cv, u0, u1, v0, v1, z0, z1, pal, edge=False):
    _box(a, cu + u0, cu + u1, cv + v0, cv + v1, z0, z1, pal, edge)


# ── Ground: plaza pavement, mosaic medallion, shadow pass ────────────────────
def _ring_poly(R, z=0.0, cx=0.0, cy=0.0, n=36):
    return [(cx + R * math.cos(math.tau * i / n), cy + R * math.sin(math.tau * i / n), z) for i in range(n)]


def _arc(R, t0, t1, z, n):
    return [(R * math.cos(t0 + (t1 - t0) * i / n), R * math.sin(t0 + (t1 - t0) * i / n), z) for i in range(n + 1)]


def _snow_arc(a, R0, R1, z, t0, t1, n=11):
    a.P(_arc(R1, t0, t1, z, n) + _arc(R0, t1, t0, z, n), SNOW_M)
    a.P(_arc(R1, t0, t1, z + 0.25, n)[2:-2] + _arc(R0, t1, t0, z + 0.25, n)[2:-2], SNOW_L)


def _snow_edge(a, edge, t0, t1, depth, phase):
    def pt(t, w):
        if edge == 0:
            return (t, HALF - w)
        if edge == 1:
            return (t, -HALF + w)
        return (HALF - w, t) if edge == 2 else (-HALF + w, t)

    n = 14
    ts = [t0 + (t1 - t0) * i / n for i in range(n + 1)]
    ws = [max(2.5, depth * (0.55 + 0.30 * math.sin(t * 0.075 + phase) + 0.17 * math.sin(t * 0.21 + phase * 2.1)))
          for t in ts]
    outer = [pt(t, 0.0) for t in ts]
    for sc, col, dz in ((1.0, SNOW_M, 0.10), (0.64, SNOW_L, 0.18)):
        poly = outer + [pt(ts[i], ws[i] * sc) for i in range(n, -1, -1)]
        a.P([(u, v, dz) for u, v in (poly[::-1] if edge in (0, 3) else poly)], col)


def _pavement(a, snow):
    a.P([(-HALF, -HALF), (HALF, -HALF), (HALF, HALF), (-HALF, HALF)], PAVE_L)
    for k in (-142, -108, -72, -36, 0, 36, 72, 108, 142):
        col, w = ((232, 218, 202), 1.4) if abs(k) == 142 else ((204, 188, 180), 0.8)
        a.L([(k, -HALF), (k, HALF)], col, w)
        a.L([(-HALF, k), (HALF, k)], col, w)
    a.P(_ring_poly(132, 0, n=64), (204, 188, 180))
    a.P(_ring_poly(130, 0, n=64), SAND)
    for i in range(32):
        a0, a1 = math.tau * i / 32, math.tau * (i + 1) / 32
        col = (110, 190, 182) if i % 2 == 0 else (255, 244, 226)
        if i % 8 == 3:
            col = (226, 136, 100)
        elif i % 8 == 7:
            col = (86, 156, 160)
        a.P([(111 * math.cos(a0), 111 * math.sin(a0), 0), (129 * math.cos(a0), 129 * math.sin(a0), 0),
             (129 * math.cos(a1), 129 * math.sin(a1), 0), (111 * math.cos(a1), 111 * math.sin(a1), 0)], col)
    for R, col, w, n in ((110.5, (84, 148, 152), 1.6, 56), (103, (226, 136, 100), 1.3, 52),
                         (96, (128, 196, 188), 1.4, 48)):
        a.L(_ring_poly(R, 0, n=n), col, w, True)
    a.P(_ring_poly(94.5, 0, n=48), (248, 238, 218))
    for i in range(4):
        cu, cv = (-126 if i & 1 else 126), (-126 if i & 2 else 126)
        a.P([(cu - 9, cv, 0), (cu, cv - 9, 0), (cu + 9, cv, 0), (cu, cv + 9, 0)], (110, 190, 182))
        a.P([(cu - 4, cv, 0), (cu, cv - 4, 0), (cu + 4, cv, 0), (cu, cv + 4, 0)], (226, 136, 100))
    if snow:
        for edge, parts in ((0, ((-141, -4, 25, 0.3), (-6, 141, 28, 2.1))),
                            (1, ((-132, -48, 17, 0.5), (-40, 66, 20, 2.4), (76, 140, 15, 1.0))),
                            (2, ((-141, 4, 26, 1.1), (8, 141, 25, 3.0))),
                            (3, ((-140, -58, 17, 1.7), (-48, 48, 20, 0.2), (60, 138, 18, 2.8)))):
            for t0, t1, dep, ph in parts:
                _snow_edge(a, edge, t0, t1, dep, ph)


def _shadows(a):
    col = (120, 108, 152, 84)
    a.S([(78 * math.cos(math.radians(d)), 78 * math.sin(math.radians(d))) for d in range(102, 259, 13)]
        + [(124, 0), (131, -14), (133, 0), (131, 14)], col)
    for cu, cv, hw, hd, du in ((-101, 69, 29, 25, 20), (89, -81, 29, 25, 20), (10, 106, 17, 4, 13),
                               (105, 3, 4, 17, 13)):
        a.S([(cu - hw + du, cv - hd), (cu + hw + du, cv - hd),
             (cu + hw + du + 4, cv + hd), (cu - hw + du, cv + hd)], col)
    for quad in (((-24, 104), (2, 105), (2, 109), (-24, 107)), ((102, -25), (128, -24), (128, -20), (102, -22)),
                 ((58, 83), (78, 83), (90, 98), (70, 104)), ((92, 60), (112, 60), (124, 75), (104, 81))):
        a.S(quad, col)
    a.d.blit(a.sh, (0, 0))


# ── Planter and tree ─────────────────────────────────────────────────────────
def _cyl(a, R, z0, z1, left, shade, top, n=40):
    for i in range(n):
        a0, a1 = math.tau * i / n, math.tau * (i + 1) / n
        am = (a0 + a1) * 0.5
        if math.cos(am) + math.sin(am) < -0.02:
            continue
        p0, p1 = (R * math.cos(a0), R * math.sin(a0)), (R * math.cos(a1), R * math.sin(a1))
        col = _mix(shade, left, 0.5 + 0.5 * (math.sin(am) - math.cos(am)) * 0.7071)
        a.P([(p0[0], p0[1], z1), (p1[0], p1[1], z1), (p1[0], p1[1], z0), (p0[0], p0[1], z0)], col)
    a.P(_ring_poly(R, z1, n=n), top)


def _planter(a, snow):
    _cyl(a, 88, 0, 8, STONE[0], STONE[1], STONE_DK[2], 48)
    a.L(_ring_poly(87, 8, n=48), STONE[3], 0.6, True)
    _cyl(a, 76, 8, 14, STONE[0], STONE[1], STONE[2], 44)
    for i in range(44):                    # teal glazed band on the wall
        a0, a1 = math.tau * i / 44, math.tau * (i + 1) / 44
        am = (a0 + a1) * 0.5
        if math.cos(am) + math.sin(am) < -0.02:
            continue
        p0, p1 = (76.5 * math.cos(a0), 76.5 * math.sin(a0)), (76.5 * math.cos(a1), 76.5 * math.sin(a1))
        col = _mix(TEAL[1], TEAL[0], 0.5 + 0.5 * (math.sin(am) - math.cos(am)) * 0.7071)
        a.P([(p0[0], p0[1], 11.7), (p1[0], p1[1], 11.7), (p1[0], p1[1], 9.5), (p0[0], p0[1], 9.5)], col)
    a.P(_ring_poly(65, 14.2, n=36), (92, 118, 94))
    for i in range(8):
        ang = 0.12 + i * 0.33
        a.E(*_pp(52 * math.cos(ang), 52 * math.sin(ang), 14.35), 6.0, 2.6, (72, 100, 84))
    if snow:
        for R0, R1, z, spans in ((64, 76, 14.6, ((0.02, 0.72), (0.95, 1.62))),
                                 (77, 88.5, 8.5, ((0.10, 0.86), (1.05, 1.55)))):
            for t0, t1 in spans:
                _snow_arc(a, R0, R1, z, t0, t1)
        _snow_arc(a, 88.5, 100, 0.5, 0.28, 1.30, 13)
        _snow_arc(a, 92, 103, 0.4, -0.15, 0.18, 7)


def _trunk(a):
    _box(a, -8.5, 8.5, -8.5, 8.5, 14, 128, ((180, 128, 94), (114, 78, 72), (152, 108, 86), (82, 56, 62)), False)
    for k in (-6.2, 0.4):
        a.L([(k, 8.75, 16), (k, 8.75, 122)], (146, 100, 80), 0.9)
    for k in (-4.5, 3.0):
        a.L([(8.75, k, 16), (8.75, k, 122)], (96, 66, 66), 0.8)
    a.P([(-9.4, 9.2, 29.5), (9.4, 9.2, 29.5), (9.4, 9.2, 15), (-9.4, 9.2, 15)], RED[0])
    a.P([(9.2, -9.4, 29.5), (9.2, 9.4, 29.5), (9.2, 9.4, 15), (9.2, -9.4, 15)], RED[1])
    a.P([(-9.5, 9.3, 25.2), (9.5, 9.3, 25.2), (9.5, 9.3, 20.4), (-9.5, 9.3, 20.4)], GOLD[0])
    a.P([(9.3, -9.5, 25.2), (9.3, 9.5, 25.2), (9.3, 9.5, 20.4), (9.3, -9.5, 20.4)], GOLD[1])
    bx, by = _pp(6.2, 9.4, 22.8)
    for dx in (-2.6, 2.6):
        a.E(bx + dx + 0.5, by + 0.7, 3.0, 2.1, RED[3])
        a.E(bx + dx, by, 3.0, 2.1, RED[0])
    a.C(bx, by, 1.7, GOLD[0])


def _canopy_r(z):
    if z <= TIERS[0][0]:
        return TIERS[0][1]
    for (z0, r0, _, _), (z1, r1, _, _) in zip(TIERS, TIERS[1:]):
        if z <= z1:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return TIERS[-1][1]


def _cone_core(a):
    left = [(0.0, -298.0)] + [(-R * 0.8, -z + 8) for z, R, _, _ in TIERS] + [(-62, -92), (-28, -80), (0, -74)]
    right = [(0.0, -298.0)] + [(R * 0.8, -z + 8) for z, R, _, _ in TIERS] + [(62, -92), (28, -80), (0, -74)]
    a.P2(left + right[::-1], PINE_DEEP)
    a.P2(left + [(0, -74)], _mix(PINE_DEEP, PINE_MID, 0.28))


def _bough(a, th, R, z, droop, snow, tier, idx):
    cs, sn = math.cos(th), math.sin(th)
    d, f = (cs + sn) * 0.70710678, (sn - cs) * 0.70710678     # depth, +1 lit left
    k, w = R / 80.0, R * 0.385
    sk = ((_h(tier, idx) >> 7) % 100) / 100.0 - 0.5
    wl, wr = w * (1.0 + 0.20 * sk), w * (1.0 - 0.20 * sk)
    px, py = -sn, cs

    def pt(rr, lat, zz):
        return (cs * rr + px * lat, sn * rr + py * lat, zz)

    A = (cs * 0.09 * R, sn * 0.09 * R, z + 0.15 * R)
    SL, NL = pt(0.50 * R, wl, z + 0.03 * R), pt(0.70 * R, wl * 0.86, z - droop * 0.22)
    ML, TL = pt(0.84 * R, wl * 0.56, z - droop * 0.60), pt(0.93 * R, wl * 0.18, z - droop * 0.94)
    TIP = pt(1.04 * R, -wr * 0.08, z - droop * 1.15)
    TR, MR = pt(0.93 * R, -wr * 0.18, z - droop * 0.94), pt(0.84 * R, -wr * 0.56, z - droop * 0.60)
    NR, SR = pt(0.70 * R, -wr * 0.86, z - droop * 0.22), pt(0.50 * R, -wr, z + 0.03 * R)
    SB, SC, SD = pt(0.50 * R, 0, z + 0.08 * R), pt(0.82 * R, 0, z - droop * 0.44), pt(0.97 * R, 0, z - droop * 0.98)
    base = _mix(PINE_LIT, PINE_SHADE, max(0.0, min(1.0, 0.50 - 0.44 * f + (0.24 if d < 0 else 0.0))))
    ncol = _mix(base, PINE_DEEP, 0.32 if f < 0.2 else 0.10)
    for p0, p1, sgn in ((SL, NL, 1), (NL, ML, 1), (ML, TL, 1), (SR, NR, -1), (NR, MR, -1), (MR, TR, -1)):
        for tt in (0.3, 0.75):
            bx, by, bz = (p0[j] + (p1[j] - p0[j]) * tt for j in range(3))
            lat = sgn * w * 0.17
            tip = (bx + px * lat * 1.5 + cs * 0.045 * R, by + py * lat * 1.5 + sn * 0.045 * R, bz - 5.4 * k)
            a.P([(bx - cs * 0.032 * R, by - sn * 0.032 * R, bz + 1.4 * k),
                 (bx + cs * 0.032 * R, by + sn * 0.032 * R, bz + 1.4 * k), tip], ncol)
    under = [(A[0] * 0.9, A[1] * 0.9, A[2] - 0.10 * R - 2 * k)]
    under += [(p[0] * 0.985, p[1] * 0.985, p[2] - 5.0 * k) for p in (SL, NL, ML, TL, TIP, TR, MR, NR, SR)]
    a.P(under, PINE_DEEP)
    a.P([A, SL, NL, ML, TL, SD, TIP], _mix(base, PINE_HI, 0.18))
    a.P([A, TIP, TR, MR, NR, SR], _mix(base, PINE_DEEP, 0.40))
    a.P([A, SL, NL, ML, TL, TIP, SD, SC, SB], _mix(base, PINE_HI, 0.30 if f > -0.25 else 0.14))
    a.P([A, SD, TIP, TR, MR, NR, SR, SB], _mix(base, PINE_DEEP, 0.28 + 0.18 * max(0.0, -f)))
    a.P([A, SL, NL, ML, SD, SB], _mix(base, PINE_HI, 0.42 if f >= -0.1 else 0.20))
    a.L([SB, SC, SD], _mix(base, PINE_HI, 0.46), max(0.65, 0.8 * k + 0.25))


def _star(a, snow):
    cx, cy = 0.0, -STAR_Z
    pts = [((STAR_R if i % 2 == 0 else STAR_R * 0.43) * math.cos(-math.pi / 2 + i * math.pi / 5),
            (STAR_R if i % 2 == 0 else STAR_R * 0.43) * math.sin(-math.pi / 2 + i * math.pi / 5)) for i in range(10)]
    sp = lambda sc: [(cx + x * sc, cy + y * sc) for x, y in pts]      # noqa: E731
    sh = [(cx + x + 2.6, cy + y + 1.8) for x, y in pts]
    a.P2(sh, GOLD[1])
    for i in range(0, 10, 2):
        a.P2([sp(1)[i], sh[i], sh[(i + 1) % 10], sp(1)[(i + 1) % 10]], GOLD[3])
    a.P2(sp(1), GOLD[0])
    a.P2([sp(1)[i] for i in (0, 9, 8, 7, 6, 5)] + [(cx, cy)], (255, 238, 178))
    a.P2([(cx, cy)] + [sp(1)[i] for i in (0, 1, 2, 3, 4, 5)], _mix(GOLD[0], GOLD[1], 0.20))
    a.P2([sp(1)[i] for i in (0, 9, 8, 7)] + [(cx, cy)], (255, 241, 188))
    a.C(cx, cy, 4.4, GOLD[0])
    a.C(cx - 0.8, cy - 0.8, 2.2, (255, 246, 208))
    if snow:
        for sx in (-STAR_R * 0.50, STAR_R * 0.52):
            a.E(cx + sx, cy - STAR_R * 0.30 + 1.1, 4.5, 2.1, SNOW_S)
            a.E(cx + sx, cy - STAR_R * 0.30, 4.5, 2.5, SNOW_L)
    for r, al in ((25, 20), (15, 38), (9, 76)):
        a.C(cx, cy, r, (255, 194, 104, al), True)
    for sc, col, al in ((1.18, (255, 206, 120), 120), (1.0, (255, 226, 148), 248), (0.52, (255, 248, 220), 255)):
        a.P2(sp(sc), col + (al,), True)
    a.C(cx, cy, 4.2, (255, 252, 236, 255), True)


def _garland(a, z, R, snow):
    t0, t1, rr = -0.34, 1.96, R * 1.04
    for s in range(4):
        ta, tb = t0 + (t1 - t0) * s / 4, t0 + (t1 - t0) * (s + 1) / 4
        dip = 0.11 * R + 3.2
        pts = []
        for i in range(8):
            tt = i / 7
            th = ta + (tb - ta) * tt - 0.045 * math.sin(math.pi * tt)
            pts.append(_pp(rr * math.cos(th), rr * math.sin(th),
                           z + 0.05 * R - dip * math.sin(math.pi * tt) - 6.0 * tt * (1 - tt)))
        a.L2(pts, GOLD[3], max(1.0, 0.08 * R + 0.6))
        rb = 2.1 + 0.055 * R
        for i in (1, 2, 3, 4, 5):
            x, y = pts[i]
            col, shd, hi = ((RED[0], RED[1], (255, 164, 142)) if (s + i) % 2 == 0
                            else (GOLD[0], GOLD[1], (255, 244, 200)))
            a.C(x + 0.5, y + 0.6, rb + 0.5, shd)
            a.C(x, y, rb, col)
            a.C(x - 0.7, y - 0.7, rb * 0.34, hi)
            if snow and (s + i) % 3 == 0:
                a.E(x - 0.2, y - rb * 0.75, rb * 0.85, rb * 0.45, SNOW_L)


def _ornaments(a, snow):
    for ti, (z, R, _, droop) in enumerate(TIERS):
        if ti < 2 or ti > 11:
            continue
        count = 3 if R < 32 else 4
        for j in range(count):
            h = _h(ti, j, 91)
            th = -0.25 + 2.30 * (j + 0.5) / count + (((h >> 4) % 100) / 100.0 - 0.5) * 0.24
            if math.cos(th) + math.sin(th) < 0.30:
                continue
            rad = R * (0.78 + 0.08 * (((h >> 11) % 100) / 100.0))
            x, y = _pp(rad * math.cos(th), rad * math.sin(th), z - droop * 0.72 - 1.0)
            rb = (3.1 + 1.5 * ((h >> 17) % 100) / 100.0) * (0.82 + 0.30 * R / 80.0)
            base, shd, hi = ((GOLD[0], GOLD[1], (255, 245, 198)) if ((h >> 23) & 1) == 0
                             else (RED[0], RED[1], (255, 162, 140)))
            a.L2([(x, y - rb - 6.5), (x, y - rb + 0.5)], (120, 92, 74), 0.85)
            a.C(x + 0.9, y + 0.9, rb + 0.7, shd)
            a.C(x, y, rb, base)
            a.C(x - rb * 0.24, y - rb * 0.26, rb * 0.66, _mix(base, (255, 255, 255), 0.22))
            a.C(x - rb * 0.34, y - rb * 0.36, rb * 0.28, hi)
            a.E(x, y - rb * 0.96, rb * 0.46, rb * 0.26, GOLD[0])
            if snow:
                a.E(x - 0.3, y - rb * 0.98, rb * 0.82, rb * 0.42, SNOW_S)
                a.E(x - 0.5, y - rb * 1.10, rb * 0.78, rb * 0.36, SNOW_L)


def _lights(a):
    bulbs = []
    for i in range(176):
        t = i / 175
        th = -1.35 + t * math.tau * 3.35
        if math.cos(th) + math.sin(th) < 0.30:
            continue
        z = 116.0 + t * 168.0
        R = _canopy_r(z) * 0.86 + 0.4
        bulbs.append(_pp(R * math.cos(th), R * math.sin(th), z + 0.5) + (i & 1,))
    for x, y, alt in bulbs:
        a.C(x + 0.4, y + 0.5, 2.4, (126, 82, 54))
        a.C(x, y, 1.95, (255, 236, 172) if alt else (255, 196, 104))
        a.C(x - 0.5, y - 0.55, 0.75, (255, 250, 228))
    for x, y, _ in bulbs:
        a.C(x, y, 4.9, (255, 192, 104, 32), True)
    for x, y, _ in bulbs:
        a.C(x, y, 2.3, (255, 224, 146, 238), True)
        a.C(x, y, 1.15, (255, 246, 214, 255), True)


def _tier_snow(a, ti, z, R, nb):
    for j in range(nb):
        th = ti * 0.43 + math.tau * j / nb
        cs, sn = math.cos(th), math.sin(th)
        d, f, h = (cs + sn) * 0.70710678, (sn - cs) * 0.70710678, _h(ti, j, 73)
        if d < 0.0 or (h >> 3) % 4 == 0 or (f < -0.3 and (h >> 6) & 1):
            continue
        rr = R * 0.66 + 2.5
        x, y = _pp(rr * cs, rr * sn, z + 0.11 * R)
        rx = (0.19 * R + 3.0) * (0.78 + 0.34 * (((h >> 9) % 100) / 100.0))
        top = SNOW_L if f > -0.28 else _mix(SNOW_L, SNOW_M, 0.5)
        a.E(x + 1.0, y + 2.4, rx * 1.02, rx * 0.36, SNOW_S)
        a.E(x, y, rx, rx * 0.40, top)
        a.E(x - rx * 0.26, y - rx * 0.096, rx * 0.50, rx * 0.184, (255, 255, 255))
        if R > 26 and (((h >> 12) & 1) or ti < 2):
            low = ti < 2
            rr2 = R * (0.82 if low else 0.84)
            x2, y2 = _pp(rr2 * cs, rr2 * sn, z - (0.06 * R if low else 4.0 * (1 - R / 80)))
            rx2 = rx * (0.64 if low else 0.50)
            a.E(x2 + 0.8, y2 + 1.8, rx2, rx2 * 0.40, SNOW_S)
            a.E(x2, y2, rx2, rx2 * 0.38, top)


def _tree(a, snow):
    _trunk(a)
    _cone_core(a)
    for ti, (z, R, nb, droop) in enumerate(TIERS):
        order = []
        for i in range(nb):
            th = ti * 0.57 + math.tau * i / nb
            var = ((_h(ti, i, 31) >> 9) % 100) / 100.0
            order.append((math.cos(th) + math.sin(th), th, i, 0.94 + 0.12 * var, droop * (0.86 + 0.26 * var)))
        for _, th, i, rs, dr in sorted(order):
            _bough(a, th, R * rs, z, dr, snow, ti, i)
        if snow:
            _tier_snow(a, ti, z, R, nb)
    for ti in (2, 5, 8):
        _garland(a, TIERS[ti][0], TIERS[ti][1], snow)
    _ornaments(a, snow)
    _lights(a)
    _star(a, snow)


# ── Props ────────────────────────────────────────────────────────────────────
def _gift(a, u, v, w, d, h, pal, rib, z0=0.0, snow=False):
    lit, shd, top, seam = pal
    rl, rs = _mix(rib, (255, 255, 255), 0.16), _mix(rib, (112, 86, 120), 0.38)
    _box(a, u - w / 2, u + w / 2, v - d / 2, v + d / 2, z0, z0 + h - 1.2, pal, False)
    lw, ld, lt = w + 2.4, d + 2.4, z0 + h + 1.8
    _box(a, u - lw / 2, u + lw / 2, v - ld / 2, v + ld / 2, z0 + h - 1.2, lt,
         (_mix(lit, (255, 255, 255), 0.12), _mix(shd, (255, 255, 255), 0.04), top, seam))
    rw, rd = w * 0.2, d * 0.22
    a.P([(u - rw / 2, v + ld / 2 + 0.25, lt - 0.2), (u + rw / 2, v + ld / 2 + 0.25, lt - 0.2),
         (u + rw / 2, v + ld / 2 + 0.25, z0 + 0.4), (u - rw / 2, v + ld / 2 + 0.25, z0 + 0.4)], rl)
    a.P([(u + lw / 2 + 0.25, v - rd / 2, lt - 0.2), (u + lw / 2 + 0.25, v + rd / 2, lt - 0.2),
         (u + lw / 2 + 0.25, v + rd / 2, z0 + 0.4), (u + lw / 2 + 0.25, v - rd / 2, z0 + 0.4)], rs)
    ztop = lt
    if snow:
        sw, sd = lw - 2.2, ld - 2.2
        _box(a, u - sw / 2, u + sw / 2, v - sd / 2, v + sd / 2, lt, lt + 2.4, SNOW_PAL, False)
        for j in (-0.28, 0.28):
            x, y = _pp(u + sw * j, v + sd / 2, lt + 1.4)
            a.E(x, y + 0.8, sw * 0.22, 2.0, SNOW_S)
            a.E(x, y, sw * 0.22, 2.0, SNOW_L)
        ztop = lt + 2.6
    _box(a, u - rw / 2, u + rw / 2, v - ld / 2 + 0.6, v + ld / 2 - 0.6, ztop, ztop + 0.7, (rl, rs, rl, rs), False)
    _box(a, u - lw / 2 + 0.6, u + lw / 2 - 0.6, v - rd / 2, v + rd / 2, ztop + 0.1, ztop + 0.8, (rl, rs, rl, rs), False)
    bx, by = _pp(u, v, ztop + 2.2)
    s = max(0.62, min(1.08, w / 19.0))
    for dx in (-3.3 * s, 3.3 * s):
        a.E(bx + dx + 0.7, by + 0.9, 3.6 * s, 2.5 * s, rs)
        a.E(bx + dx, by, 3.6 * s, 2.5 * s, rl)
        a.E(bx + dx - 0.7 * s, by - 0.6 * s, 1.7 * s, 1.0 * s, (255, 246, 224))
    a.C(bx + 0.5, by + 0.5, 2.3 * s, rs)
    a.C(bx, by, 2.1 * s, rl)


def _bench(a, cu, cv, along, snow):
    hu, hv = (17, 4) if along == 'u' else (4, 17)
    if along == 'u':
        for z in (17, 22.5):
            _box(a, cu - hu, cu + hu, cv - hv - 1.6, cv - hv + 0.2, z, z + 2.8, WOOD)
        for du in (-hu + 1.5, hu - 1.5):
            _box(a, cu + du - 1.5, cu + du + 1.5, cv - hv - 1.8, cv - hv + 0.4, 13, 26, IRON)
        legs = ((-hu + 1.6, -hv + 1.0), (hu - 3.4, -hv + 1.0), (-hu + 1.6, hv - 3.2), (hu - 3.4, hv - 3.2))
    else:
        for z in (17, 22.5):
            _box(a, cu - hv - 1.6, cu - hv + 0.2, cv - hu, cv + hu, z, z + 2.8, WOOD)
        for dv in (-hu + 1.5, hu - 1.5):
            _box(a, cu - hv - 1.8, cu - hv + 0.4, cv + dv - 1.5, cv + dv + 1.5, 13, 26, IRON)
        legs = ((-hv + 1.0, -hu + 1.6), (hv - 3.2, -hu + 1.6), (-hv + 1.0, hu - 3.4), (hv - 3.2, hu - 3.4))
    for du, dv in legs:
        _box(a, cu + du, cu + du + 2.0, cv + dv, cv + dv + 2.2, 0, 13, IRON, False)
    _box(a, cu - hu, cu + hu, cv - hv, cv + hv, 12, 15.5, WOOD)
    if snow:
        hw, hd = hu - 1.2, hv - 0.8
        _box(a, cu - hw, cu + hw, cv - hd, cv + hd, 15.5, 17.2, SNOW_PAL, False)
        for t in (-0.55, 0.0, 0.55):
            x, y = _pp(cu + (hw - 1) * t, cv, 17.2) if along == 'u' else _pp(cu, cv + (hw - 1) * t, 17.2)
            a.E(x, y, 5.0 * (0.7 + 0.3 * abs(t)), 2.2, SNOW_L)
        for t in (-0.6, 0.6):
            x, y = (_pp(cu + (hu - 2) * t, cv - hv - 0.7, 25.4) if along == 'u'
                    else _pp(cu - hv - 0.7, cv + (hu - 2) * t, 25.4))
            a.E(x, y + 0.6, 5.2, 2.0, SNOW_S)
            a.E(x, y, 5.2, 2.0, SNOW_L)


def _lamp(a, u, v, snow):
    _box(a, u - 5, u + 5, v - 5, v + 5, 0, 6, STONE, True)
    _box(a, u - 1.7, u + 1.7, v - 1.7, v + 1.7, 6, 68, IRON, False)
    a.L([(u - 0.5, v + 1.7, 7), (u - 0.5, v + 1.7, 67)], (150, 186, 184), 0.8)
    for z in (22, 66):
        _box(a, u - 2.7, u + 2.7, v - 2.7, v + 2.7, z, z + 2.4, IRON, False)
    _box(a, u - 4.6, u + 4.6, v - 4.6, v + 4.6, 68, 71, IRON, True)
    _box(a, u - 4.2, u + 4.2, v - 4.2, v + 4.2, 71, 81, GLASS_WARM, False)
    a.L([(u + 4.3, v + 4.3, 71), (u + 4.3, v + 4.3, 81)], (128, 84, 66), 1.0)
    a.L([(u - 4.3, v + 4.3, 81), (u + 4.3, v + 4.3, 81), (u + 4.3, v - 4.3, 81)], (128, 84, 66), 0.9)
    _box(a, u - 5.6, u + 5.6, v - 5.6, v + 5.6, 81, 84, IRON, True)
    _box(a, u - 3.2, u + 3.2, v - 3.2, v + 3.2, 84, 87.5, IRON, False)
    _box(a, u - 1.0, u + 1.0, v - 1.0, v + 1.0, 87.5, 90.5, GOLD, False)
    if snow:
        _box(a, u - 4.4, u + 4.4, v - 4.4, v + 4.4, 87.2, 89.2, SNOW_PAL, False)
        x, y = _pp(u, v, 89.4)
        a.E(x, y, 6.4, 3.0, SNOW_S)
        a.E(x - 0.5, y - 0.9, 6.2, 2.8, SNOW_L)
    gx, gy = _pp(u, v, 76.0)
    a.E(gx, gy + 0.5, 14, 14, (255, 194, 104, 18), True)
    for r, al in ((21, 24), (12, 46), (6.2, 96)):
        a.C(gx, gy, r, (255, 198, 112, al), True)
    a.C(gx, gy, 3.4, (255, 228, 152, 252), True)
    a.C(gx, gy, 1.7, (255, 250, 226, 255), True)
    px, py = _pp(u, v, 0)
    a.E(px, py, 24, 12, (255, 190, 102, 28), True)


def _stall(a, cu, cv, stripe, snow, lamp_side=-1):
    def P(pts, col):
        a.P([(cu + x, cv + y, z) for x, y, z in pts], col)

    _box_at(a, cu, cv, -22, 22, -16, 16, 0, 20, WOOD)
    P([(-19, 16.15, 3), (19, 16.15, 3), (19, 16.15, 15), (-19, 16.15, 15)], (176, 124, 92))
    for k in (-12, -4, 4, 12):
        a.L([(cu + k, cv + 16.25, 4), (cu + k, cv + 16.25, 14.5)], (136, 92, 78), 0.8)
    _box_at(a, cu, cv, -24, 24, -18, 20, 20, 22.5, IVORY)
    _box_at(a, cu, cv, -22, 22, -16, -13.6, 22.5, 48, WOOD)
    for z in (32, 39):
        P([(-19, -13.4, z), (19, -13.4, z), (19, -13.4, z + 1.5), (-19, -13.4, z + 1.5)], (168, 118, 90))
    for du, z0, jw, jh, col in ((-15, 33.5, 3.2, 4.6, (238, 132, 96)), (-9, 33.5, 2.8, 3.6, (110, 194, 184)),
                                (1, 33.5, 3.4, 5.0, (248, 202, 108)), (8, 33.5, 2.8, 3.8, (222, 84, 82)),
                                (-12, 40.5, 3.0, 4.0, (244, 232, 210)), (3, 40.5, 3.2, 4.4, (110, 194, 184))):
        _box_at(a, cu, cv, du - jw / 2, du + jw / 2, -13.6, -12.0, z0, z0 + jh, _solid(col), False)
    for du, dv, zt in ((-20.2, 15.2, 47.6), (20.2, 15.2, 47.6), (-20.2, -15.2, 60.0), (20.2, -15.2, 60.0)):
        _box_at(a, cu, cv, du - 1.3, du + 1.3, dv - 1.3, dv + 1.3, 22.5, zt, WOOD, False)
    _box_at(a, cu, cv, -17, -3, 5, 14, 22.5, 24.0, WOOD_D)
    for i, (du, dv) in enumerate(((-13.5, 8.5), (-9.5, 11.5), (-7.0, 7.5), (-11.5, 12.2), (-4.8, 11.0))):
        x, y = _pp(cu + du, cv + dv, 26.2)
        s = 2.8 + 0.5 * ((_h(i, cu) >> 5) % 3)
        a.E(x + 0.5, y + 0.8, s + 0.6, s * 0.62, (132, 84, 62))
        a.E(x, y, s, s * 0.60, (242, 182, 104))
        a.E(x - s * 0.3, y - s * 0.22, s * 0.42, s * 0.24, (255, 222, 156))
    _box_at(a, cu, cv, 2.5, 8.5, 7.5, 13.5, 22.5, 28.5, _solid((104, 188, 180)))
    _box_at(a, cu, cv, 3.5, 7.5, 8.5, 12.5, 28.5, 30.8, _solid((238, 232, 220)))
    a.L([(cu + 9, cv + 10, 25.5), (cu + 14.5, cv + 10, 25.5)], (112, 78, 72), 1.5)
    P([(9.5, 10, 25.5), (14.5, 10, 25.5), (13.5, 10, 30.0), (10.5, 10, 30.0)], GOLD[0])
    _box_at(a, cu, cv, 10.5, 14.0, 12.5, 16.0, 22.5, 25.2, _solid((226, 86, 80)), False)
    _box_at(a, cu, cv, 11.0, 13.5, 13.0, 15.5, 25.2, 26.0, _solid((250, 210, 120)), False)

    ub, uf, vb, vf, zb, zf = -29.0, 29.0, -24.0, 25.0, 60.0, 47.0
    zr = lambda v: zb + (v - vb) / (vf - vb) * (zf - zb)      # noqa: E731
    cream, nb = (255, 243, 224), 8
    wb = (uf - ub) / nb
    for i in range(nb):
        u0, u1 = ub + i * wb, ub + (i + 1) * wb
        col = stripe if i % 2 == 0 else cream
        P([(u0, vb, zr(vb)), (u1, vb, zr(vb)), (u1, vf, zf), (u0, vf, zf)],
          (SNOW_L if i % 2 == 0 else _mix(SNOW_L, SNOW_M, 0.55)) if snow else col)
        fc = _mix(col, (140, 110, 136), 0.10)
        P([(u0, vf, zf), (u1, vf, zf), (u1, vf, zf - 4.2), ((u0 + u1) * 0.5, vf, zf - 6.6), (u0, vf, zf - 4.2)], fc)
    P([(uf, vb, zb), (uf, vf, zf), (uf, vf, zf - 3.0), (uf, vb, zb - 3.0)], _mix(stripe, (112, 84, 116), 0.36))
    if snow:
        for du, dv, rx, ry, col in ((-14, 8, 12, 4.6, _mix(SNOW_L, SNOW_M, 0.7)), (10, 12, 10, 4.0, _mix(SNOW_L, SNOW_M, 0.8)),
                                    (2, -10, 14, 4.4, _mix(SNOW_L, SNOW_M, 0.5)), (15, -15, 8, 3.2, SNOW_L)):
            x, y = _pp(cu + du, cv + dv, zr(dv) + 1.8)
            a.E(x, y, rx, ry, col)
        for u in (ub + 3.0 + (uf - ub - 6.0) * i / 8 for i in range(9)):
            x, y = _pp(cu + u, cv + vf + 1.0, zf + 2.0)
            a.E(x, y + 1.9, 6.4, 3.4, SNOW_S)
            x, y = _pp(cu + u, cv + vf + 0.8, zf + 2.8)
            a.E(x, y, 6.6, 3.6, SNOW_L)
        for u in (ub + 8.0 + (uf - ub - 16.0) * i / 4 for i in range(5)):
            x, y = _pp(cu + u, cv + vb + 1.5, zb + 2.6)
            a.E(x, y + 1.2, 6.8, 3.2, SNOW_S)
            a.E(x, y, 7.0, 3.4, SNOW_L)

    du_l, dv_l = (-13.0, 18.0) if lamp_side < 0 else (21.5, -7.0)
    lu, lv = cu + du_l, cv + dv_l
    top = zr(dv_l) - 1.0
    lz = top - 11.6
    a.L([(lu, lv, top), (lu, lv, lz + 4.2)], (98, 74, 70), 1.2)
    _box(a, lu - 2.5, lu + 2.5, lv - 2.5, lv + 2.5, lz + 3.1, lz + 4.5, IRON, False)
    a.P([(lu - 2.1, lv + 2.1, lz + 2.9), (lu + 2.1, lv + 2.1, lz + 2.9), (lu, lv + 2.1, lz - 2.4)], GLASS_WARM[0])
    a.P([(lu + 2.1, lv + 2.1, lz + 2.9), (lu + 2.1, lv - 2.1, lz + 2.9), (lu + 2.1, lv, lz - 2.4)], GLASS_WARM[1])
    x, y = _pp(lu, lv, lz)
    a.E(x + 0.6, y + 0.7, 3.0, 3.2, (192, 124, 68))
    a.E(x, y, 2.7, 3.0, (255, 230, 152))
    a.C(x - 0.7, y - 0.8, 1.0, (255, 250, 224))
    a.E(x, y, 12.0, 12.0, (255, 194, 106, 20), True)
    a.C(x, y, 7.0, (255, 198, 112, 42), True)
    a.C(x, y, 2.8, (255, 228, 152, 250), True)
    a.C(x, y, 1.4, (255, 250, 226, 255), True)
    gx, gy = _pp(cu + du_l * 0.6 + 4, cv + dv_l * 0.55 + 6, 0)
    a.E(gx, gy, 22, 11, (255, 190, 102, 28), True)



def _parasol(a, u, v, fabric):
    _box(a,u-2,u+2,v-2,v+2,0,38,WOOD_D,False)
    edge = _ring_poly(19,33,u,v,12)
    for j,p in enumerate(edge):
        side = _mix(fabric if j%2 else IVORY[0], IRON[1], .08+.08*math.cos(j*math.pi/6))
        a.P([(u,v,45),edge[j-1],p],side)
        a.L([edge[j-1],p],_mix(side,IRON[1],.36),1.5)
    a.C(*_pp(u,v,46),2.5,GOLD[0])


def _grove(a, season):
    dry = season=='summer'
    wet = season=='rain'
    kind = 'PohonPalem' if dry else 'PohonBulat' if wet else 'PohonSakura'
    flowers = (GOLD[0],IVORY[0],(235,128,63)) if dry else ((163,157,233),IVORY[0],(243,142,162))
    a.P(_ring_poly(65,14.4), (195,153,85) if dry else (65,135,100) if wet else (108,163,93))
    for u,v,i,h in ((-24,5,0,193),(19,-25,1,151),(11,23,2,117)):
        tree,_,(x,y) = make_tree(kind,i,season)
        factor = h*SS/tree.get_height()
        pic = pygame.transform.smoothscale_by(tree.premul_alpha(),factor)
        px,py = a.p(u,v,15)
        a.d.blit(pic,(round(px-x*factor),round(py-y*factor)),special_flags=pygame.BLEND_PREMULTIPLIED)
    for j in range(45):
        theta = j*.061-.55
        x,y = _pp(55*math.cos(theta),55*math.sin(theta),19)
        a.E(x,y,6,5,(116,132,61) if dry else (62,117,73))
        a.C(x,y-3-j%4,2.5,flowers[j%3])
        if j%6==1:
            a.C(x,y-1,2.2,(255,211,103,220),True)
    if wet:
        for u,v in ((30,118),(64,89),(103,61),(-66,110)):
            x,y = _pp(u,v,1)
            a.E(x,y,18,6,(157,184,178))
            a.E(x-3,y-1,12,2,(225,235,210))
    _parasol(a,67,97,TEAL[0] if wet else RED[0] if dry else (218,128,144))
    _parasol(a,103,62,(66,146,143) if wet else GOLD[0])


def make_square(season, *, hd=False):
    winter = season in ('winter','snowfall')
    snow = season=='winter'
    a = _Art()
    _pavement(a, snow)
    _shadows(a)
    _stall(a, -101, 69, (232, 132, 92), snow, -1)
    _stall(a, 89, -81, (88, 170, 168), snow, 1)
    _planter(a, snow)
    if winter:
        _tree(a, snow)
        _gift(a, 14, 48, 15, 13, 14, GOLD, RIBBON_RED, 14.3, snow)
        _gift(a, 50, 10, 14, 14, 12, TEAL, RIBBON_CREAM, 14.3, snow)
        _gift(a, 36, 34, 20, 18, 17, RED, RIBBON_GOLD, 14.3, snow)
        _gift(a, 68, 92, 22, 20, 20, RED, RIBBON_CREAM, 0.0, snow)
        _gift(a, 102, 69, 18, 18, 16, TEAL, RIBBON_GOLD, 0.0, snow)
    else:
        _grove(a,season)
    _lamp(a, -24, 104, snow)
    _lamp(a, 102, -25, snow)
    _bench(a, 10, 106, 'u', snow)
    _bench(a, 105, 3, 'v', snow)
    return a.finish(hd)
