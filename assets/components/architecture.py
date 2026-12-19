"""architecture.py -- hand-drawn isometric architectural sprites.

Coastal Indonesian miniature art direction: sunlit ivory stone on the +v (left)
faces, cool lavender-grey shadow on the +u (right) faces, terracotta / sage /
charcoal roofs, jade planting, teal glass and sunflower accents.

Coordinate convention (matches the app):
    screen_x = (u - v)                    world units == final pixels
    screen_y = (u + v) / 2 - z
Each sprite's footprint is a ground diamond u, v in [-W/4, +W/4] of width W.
make_sprite() returns (surface, light_surface, (anchor_x, anchor_y), ground_shadow):
    * both surfaces SRCALPHA, identical tight size, origin = ground centre
    * light_surface holds ONLY aligned warm illuminated panes / lamps, meant
      to be composited after the global night tint.
Variants 0, 1 and 2 are deterministic: each changes massing, setbacks, roof
details and/or palettes so neighbouring copies stay unique. Retain the original
supersampled geometry for the largest zoom level in the packaged texture pyramid.
"""

import math
import pygame
from assets.components.sunlight import Sunprint

__all__ = ["WIDTHS", "make_sprite"]

WIDTHS = {
    "RumahA": 210,
    "RumahB": 210,
    "RumahC": 210,
    "RumahD": 210,
    "Apartemen": 340,
    "KafeKota": 270,
    "MenaraLengkung": 440,
    "PencakarLangit": 350,
    "GedungHijau": 360,
    "Masjid": 510,
    "Stadion": 968,
}

# ── Palette ──────────────────────────────────────────────────────────────────
# (sunlit face, shaded face, top face / highlight, deep seam)
IVORY = ((255, 245, 226), (203, 195, 216), (255, 251, 241), (158, 150, 180))
CREAM = ((251, 237, 214), (192, 184, 206), (254, 247, 233), (160, 150, 178))
STONE = ((255, 248, 235), (207, 199, 219), (255, 252, 245), (164, 156, 186))
SAND = ((244, 227, 200), (182, 171, 192), (252, 240, 220), (156, 144, 170))
LAVENDER = ((216, 208, 228), (156, 150, 184), (228, 222, 238), (118, 112, 150))
JADE_WALL = ((104, 178, 142), (56, 122, 112), (134, 204, 160), (38, 88, 90))
GREIGE = ((236, 220, 200), (174, 164, 184), (246, 236, 220), (144, 134, 160))

TERRA = ((238, 136, 94), (180, 88, 76), (252, 168, 118), (142, 68, 66))
CORAL = ((248, 150, 106), (196, 98, 84), (255, 186, 136), (164, 78, 74))
SAGE = ((172, 194, 162), (114, 144, 134), (194, 214, 180), (88, 116, 112))
CHARCOAL = ((114, 122, 138), (76, 82, 102), (140, 148, 164), (56, 60, 80))
SLATE = ((150, 160, 174), (98, 106, 126), (174, 184, 196), (74, 80, 100))
WOOD = ((208, 152, 102), (152, 104, 84), (230, 184, 132), (116, 78, 72))
WOOD_DARK = ((148, 104, 82), (100, 72, 72), (170, 124, 96), (76, 56, 64))
GOLD = ((250, 208, 112), (204, 152, 80), (255, 232, 160), (160, 114, 64))
GOLD_DEEP = ((212, 164, 84), (156, 110, 66), (234, 190, 112), (120, 84, 58))

JADE = ((86, 170, 130), (44, 112, 102), (120, 198, 152), (30, 82, 82))
JADE_DEEP = ((56, 138, 116), (30, 86, 94), (86, 170, 140), (24, 66, 80))
LEAF = ((144, 198, 118), (88, 158, 108), (188, 226, 148), (52, 112, 92))
LEAF_DEEP = ((96, 168, 116), (54, 118, 98), (136, 200, 138), (34, 86, 84))
LEAF_SUN = ((178, 214, 116), (112, 170, 106), (212, 236, 148), (70, 124, 88))
PINK_BLOOM = ((250, 196, 202), (218, 148, 170), (255, 224, 224), (182, 114, 146))
SUNFLOWER = ((255, 212, 96), (222, 156, 64), (255, 234, 150), (176, 116, 58))

GLASS = ((132, 214, 208), (84, 172, 180), (196, 240, 232), (52, 126, 150))
GLASS_DEEP = ((96, 190, 196), (56, 138, 160), (160, 230, 224), (38, 104, 136))
GLASS_SEA = ((110, 202, 204), (62, 146, 168), (182, 236, 228), (42, 110, 140))

PLAZA = ((255, 248, 232), (224, 208, 190), (186, 174, 198), (134, 124, 156))
PAVE_WARM = ((250, 238, 218), (216, 200, 186), (176, 164, 190), (130, 120, 152))
PAVE_COOL = ((238, 232, 226), (202, 192, 204), (158, 150, 182), (112, 104, 142))
LAWN = ((158, 208, 134), (98, 162, 112), (184, 224, 152), (62, 120, 98))
LAWN_DARK = ((110, 178, 124), (62, 128, 108), (142, 202, 144), (40, 92, 88))

WOOD_L, WOOD_R, WOOD_T, WOOD_S = WOOD
TERRA_L, TERRA_R, TERRA_T, TERRA_S = TERRA

WARM = (255, 208, 126)
WARM_HI = (255, 238, 194)
WARM_DEEP = (250, 182, 96)
LIT = (255, 202, 114, 232)
LIT_HI = (255, 232, 172, 242)
LAMP = (255, 222, 140, 238)

SS = 3


# ── Small colour utilities ───────────────────────────────────────────────────
def _clamp(v):
    return 0 if v < 0 else (255 if v > 255 else int(v))


def shade(col, f):
    return (_clamp(col[0] * f), _clamp(col[1] * f), _clamp(col[2] * f))


def mix(a, b, t):
    if t <= 0:
        return tuple(a[:3])
    if t >= 1:
        return tuple(b[:3])
    return (
        _clamp(a[0] + (b[0] - a[0]) * t),
        _clamp(a[1] + (b[1] - a[1]) * t),
        _clamp(a[2] + (b[2] - a[2]) * t),
    )


def _mix_dark(a, b, t):
    """Mix toward a darker/cooler face colour without changing family too far."""
    return mix(a, b, t)


def _hash(*vals):
    h = 2166136261
    for v in vals:
        h ^= (int(v) * 374761393) & 0xFFFFFFFF
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def _col(col):
    """Accept either an RGB(A) colour or a palette tuple; use its sunlit swatch."""
    if col and isinstance(col[0], (tuple, list)):
        return col[0]
    return col


# ── Geometry helpers ─────────────────────────────────────────────────────────
def rr_pts(u0, u1, v0, v1, r, n=6):
    """Closed rounded-rectangle outline in (u, v)."""
    r = max(0.0, min(r, (u1 - u0) * 0.5, (v1 - v0) * 0.5))
    pts = [(u0 + r, v0), (u1 - r, v0)]
    cx, cy = u1 - r, v0 + r
    for i in range(1, n):
        a = -math.pi / 2 + (math.pi / 2) * i / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    pts.append((u1, v0 + r))
    pts.append((u1, v1 - r))
    cx, cy = u1 - r, v1 - r
    for i in range(1, n):
        a = (math.pi / 2) * i / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    pts.append((u1 - r, v1))
    pts.append((u0 + r, v1))
    cx, cy = u0 + r, v1 - r
    for i in range(1, n):
        a = math.pi / 2 + (math.pi / 2) * i / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    pts.append((u0, v1 - r))
    pts.append((u0, v0 + r))
    cx, cy = u0 + r, v0 + r
    for i in range(1, n):
        a = math.pi + (math.pi / 2) * i / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def rr_segments(u0, u1, v0, v1, r, n=8):
    """List of (p0, p1, nx, ny) boundary segments with outward normals."""
    r = max(0.0, min(r, (u1 - u0) * 0.5, (v1 - v0) * 0.5))
    segs = []
    # order: v0 edge -> (+u,-v) corner -> +u edge -> (+u,+v) corner ->
    #        v1 edge -> (-u,+v) corner -> -u edge -> (-u,-v) corner
    segs.append(((u0 + r, v0), (u1 - r, v0), 0.0, -1.0))
    cx, cy = u1 - r, v0 + r
    prev = (u1 - r, v0)
    for i in range(1, n + 1):
        a = -math.pi / 2 + (math.pi / 2) * i / n
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        am = a - (math.pi / 2) / (2 * n)
        segs.append((prev, p, math.cos(am), math.sin(am)))
        prev = p
    segs.append(((u1, v0 + r), (u1, v1 - r), 1.0, 0.0))
    cx, cy = u1 - r, v1 - r
    prev = (u1, v1 - r)
    for i in range(1, n + 1):
        a = (math.pi / 2) * i / n
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        am = a - (math.pi / 2) / (2 * n)
        segs.append((prev, p, math.cos(am), math.sin(am)))
        prev = p
    segs.append(((u1 - r, v1), (u0 + r, v1), 0.0, 1.0))
    cx, cy = u0 + r, v1 - r
    prev = (u0 + r, v1)
    for i in range(1, n + 1):
        a = math.pi / 2 + (math.pi / 2) * i / n
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        am = a - (math.pi / 2) / (2 * n)
        segs.append((prev, p, math.cos(am), math.sin(am)))
        prev = p
    segs.append(((u0, v1 - r), (u0, v0 + r), -1.0, 0.0))
    cx, cy = u0 + r, v0 + r
    prev = (u0, v0 + r)
    for i in range(1, n + 1):
        a = math.pi + (math.pi / 2) * i / n
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        am = a - (math.pi / 2) / (2 * n)
        segs.append((prev, p, math.cos(am), math.sin(am)))
        prev = p
    return segs


def fr_pts(u0, u1, v0, v1, r, n=10):
    """Outline of a rectangle whose front (+u,+v) corner is rounded."""
    r = max(0.0, min(r, (u1 - u0), (v1 - v0)))
    pts = [(u0, v0), (u1, v0)]
    cx, cy = u1 - r, v1 - r
    for i in range(n + 1):
        a = (math.pi / 2) * i / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    pts.append((u0, v1))
    return pts


def _arch_pts(ua, ub, zb, zs, grow=0.0, n=8):
    r = (ub - ua) * 0.5 + grow
    cu = (ua + ub) * 0.5
    pts = [(ua - grow, zb), (ub + grow, zb), (ub + grow, zs)]
    for i in range(1, n):
        a = math.pi * i / n
        pts.append((cu + r * math.cos(a), zs + r * math.sin(a)))
    pts.append((ua - grow, zs))
    return pts


# ═════════════════════════════════════════════════════════════════════════════
#  Art canvas: supersampled daylight + light layers, tight crop on finish
# ═════════════════════════════════════════════════════════════════════════════
class Art:
    def __init__(self, width, height_hint, pad=26):
        self.W = float(width)
        self.h = self.W * 0.25
        self.Hhint = float(height_hint)
        self.pad = pad
        ww = int((self.W + 2 * pad) * SS)
        hh = int((height_hint + self.W * 0.25 + 2 * pad + 16) * SS)
        self.s = pygame.Surface((ww, hh), pygame.SRCALPHA)
        self.l = pygame.Surface((ww, hh), pygame.SRCALPHA)
        self.ox = pad + self.W * 0.5
        self.oy = pad + float(height_hint)
        self.sun = Sunprint(width,height_hint)

    # -- coordinate mapping ---------------------------------------------------
    def p(self, u, v, z=0.0):
        return ((self.ox + u - v) * SS, (self.oy + (u + v) * 0.5 - z) * SS)

    def q(self, u, v, z=0.0):
        """Origin-relative screen position (x right, y down) for screen-space helpers."""
        return (u - v, (u + v) * 0.5 - z)

    def p2(self, x, y):
        """Screen-space helper: x right, y down, origin at ground centre."""
        return ((self.ox + x) * SS, (self.oy + y) * SS)

    # -- polygon & line drawing ----------------------------------------------
    def poly(self, pts, col, lights=False):
        if not lights:
            self.sun.face(pts)
        tgt = self.l if lights else self.s
        points = [self.p(*q) for q in pts]
        pygame.draw.polygon(tgt, _col(col), points)
        if not lights:
            pygame.draw.polygon(self.l,(0,0,0,0),points)

    def lpoly(self, pts, col):
        """Draw a warm light patch on the night light layer."""
        pygame.draw.polygon(self.l, _col(col), [self.p(*q) for q in pts])

    def poly2(self, pts, col, lights=False):
        tgt = self.l if lights else self.s
        points = [self.p2(x, y) for x,y in pts]
        pygame.draw.polygon(tgt, _col(col), points)
        if not lights:
            pygame.draw.polygon(self.l,(0,0,0,0),points)

    def line(self, pts, col, w=1.0, closed=False, lights=False):
        if not lights:
            self.sun.line(pts,w)
        tgt = self.l if lights else self.s
        col = _col(col)
        lw = max(1, int(round(w * SS)))
        if len(pts) == 2:
            pygame.draw.line(tgt, col, self.p(*pts[0]), self.p(*pts[1]), lw)
        else:
            pygame.draw.lines(tgt, col, closed, [self.p(*q) for q in pts], lw)

    def line2(self, pts, col, w=1.0, closed=False, lights=False):
        tgt = self.l if lights else self.s
        col = _col(col)
        lw = max(1, int(round(w * SS)))
        if len(pts) == 2:
            pygame.draw.line(tgt, col, self.p2(*pts[0]), self.p2(*pts[1]), lw)
        else:
            pygame.draw.lines(tgt, col, closed, [self.p2(x, y) for x, y in pts], lw)

    def ellipse2(self, x, y, rx, ry, col, lights=False):
        tgt = self.l if lights else self.s
        col = _col(col)
        rect = pygame.Rect(
            int(round((self.ox + x - rx) * SS)),
            int(round((self.oy + y - ry) * SS)),
            max(1, int(round(2 * rx * SS))),
            max(1, int(round(2 * ry * SS))),
        )
        pygame.draw.ellipse(tgt, col, rect)

    def ring2(self, x, y, rx, ry, col, w=1.0, lights=False):
        tgt = self.l if lights else self.s
        col = _col(col)
        rect = pygame.Rect(int(round((self.ox + x - rx) * SS)), int(round((self.oy + y - ry) * SS)),
                           max(1, int(round(2 * rx * SS))), max(1, int(round(2 * ry * SS))))
        pygame.draw.ellipse(tgt, col, rect, max(1, int(round(w * SS))))

    def circle2(self, x, y, r, col, lights=False):
        tgt = self.l if lights else self.s
        col = _col(col)
        pygame.draw.circle(tgt, col, (int(round((self.ox + x) * SS)), int(round((self.oy + y) * SS))),
                           max(1, int(round(r * SS))))

    def rect2(self, x, y, w, h, col, lights=False, radius=0):
        tgt = self.l if lights else self.s
        col = _col(col)
        rr = pygame.Rect(int(round((self.ox + x - w * 0.5) * SS)), int(round((self.oy + y - h * 0.5) * SS)),
                         max(1, int(round(w * SS))), max(1, int(round(h * SS))))
        if radius:
            pygame.draw.rect(tgt, col, rr, border_radius=int(radius * SS))
        else:
            pygame.draw.rect(tgt, col, rr)

    # -- basic 3D solids ------------------------------------------------------
    def box(self, u0, u1, v0, v1, z0, z1, pal, edges=True, top=True):
        """Axis-aligned box; pal = (left/sunlit, right/shaded, top, seam) or a single RGB."""
        if isinstance(pal[0], (int, float)):
            base = tuple(int(c) for c in pal[:3])
            lit = mix(base, (255, 255, 255), 0.14)
            shd = mix(base, (150, 142, 178), 0.42)
            topc = mix(base, (255, 255, 255), 0.26)
            depth = mix(base, (86, 80, 118), 0.48)
        else:
            lit, shd, topc = pal[0], pal[1], pal[2]
            depth = pal[3] if len(pal) > 3 else shade(shd, 0.82)
        if v1 > v0:
            self.poly([(u0, v1, z0), (u1, v1, z0), (u1, v1, z1), (u0, v1, z1)], lit)
        if u1 > u0:
            self.poly([(u1, v0, z0), (u1, v1, z0), (u1, v1, z1), (u1, v0, z1)], shd)
        if top and z1 >= z0:
            self.poly([(u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)], topc)
        if edges:
            # crisp sunlit corner + soft seam down the shared front edge
            self.line([(u0, v1, z1), (u1, v1, z1)], mix(topc, (255, 255, 255), 0.35), 0.7)
            self.line([(u1, v0, z1), (u1, v1, z1)], mix(shd, topc, 0.55), 0.6)
            self.line([(u1, v1, z0), (u1, v1, z1)], depth, 0.65)

    def cylinder(self, u, v, z, r, h, pal, stripes=False):
        """Vertical cylinder standing at (u, v, z), screen-space clean ellipse cap."""
        x = u - v
        y = (u + v) * 0.5 - z
        rx, ry = r * 1.4142, r * 0.7071
        # body: lower ellipse + rect + highlight + shaded side
        self.ellipse2(x, y, rx, ry, pal[1])
        self.rect2(x, y - h * 0.5, rx * 2.0, h, pal[1])
        self.rect2(x - rx * 0.52, y - h * 0.5, rx * 0.62, h, pal[0])
        self.rect2(x + rx * 0.55, y - h * 0.5, rx * 0.45, h, shade(pal[1], 0.84))
        if stripes:
            for k in (0.33, 0.66):
                self.rect2(x, y - h * k, rx * 2.0, 1.4, shade(pal[1], 0.78))
        self.ellipse2(x, y - h, rx, ry, pal[2])
        self.ellipse2(x - rx * 0.28, y - h - ry * 0.22, rx * 0.5, ry * 0.46, mix(pal[2], (255, 255, 255), 0.4))

    def diamond(self, hh, z, col):
        self.poly([(-hh, hh, z), (-hh, -hh, z), (hh, -hh, z), (hh, hh, z)], col)

    def diamond_band(self, hh, z, w, col):
        self.line([(-hh, hh, z), (-hh, -hh, z), (hh, -hh, z), (hh, hh, z)], col, w, closed=True)

    def ground(self, pts_uv, col, z=0.25):
        self.poly([(u, v, z) for u, v in pts_uv], col)

    def slab_base(self, hh=None, pal=PLAZA, edge=5.0, inset=0.0, joints=0, joint_pad=0):
        """Full ground diamond (or inset) with visible front slab edges."""
        hh = self.h if hh is None else hh
        hh -= inset
        topc, leftc, rightc, seam = pal
        self.poly([(-hh, hh, 0), (hh, hh, 0), (hh, hh, -edge), (-hh, hh, -edge)], leftc)
        self.poly([(hh, -hh, 0), (hh, hh, 0), (hh, hh, -edge), (hh, -hh, -edge)], rightc)
        self.diamond(hh, 0, topc)
        if edge > 0:
            self.line([(-hh, hh, 0), (hh, hh, 0), (hh, -hh, 0)], mix(leftc, (255, 255, 255), 0.3), 0.9)
        if joints:
            lim = hh - joint_pad
            k = -lim + joints
            while k < lim - 0.1:
                c = mix(topc, seam, 0.5)
                self.line([(k, -lim, 0.1), (k, lim, 0.1)], c, 0.45)
                self.line([(-lim, k, 0.1), (lim, k, 0.1)], c, 0.45)
                k += joints

    def ground_diamond(self, cu, cv, hu, hv, col, z=0.3):
        self.poly([(cu - hu, cv - hv, z), (cu + hu, cv - hv, z), (cu + hu, cv + hv, z), (cu - hu, cv + hv, z)], col)

    def lawn(self, cu, cv, hu, hv, pal=LAWN, z=0.35):
        self.ground_diamond(cu, cv, hu, hv, pal[0], z)
        # two-tone striping + lit kerb
        stripes = max(1, int(round(hv * 2 / 9.0)))
        for i in range(stripes):
            v0 = cv - hv + (2 * hv) * i / stripes
            v1 = cv - hv + (2 * hv) * (i + 1) / stripes
            if i % 2 == 0:
                self.poly([(cu - hu, v0, z + 0.05), (cu + hu, v0, z + 0.05),
                           (cu + hu, v1, z + 0.05), (cu - hu, v1, z + 0.05)], mix(pal[0], pal[1], 0.45))
        self.line([(cu - hu, cv + hv, z + 0.1), (cu + hu, cv + hv, z + 0.1)], pal[2], 0.8)
        self.line([(cu + hu, cv - hv, z + 0.1), (cu + hu, cv + hv, z + 0.1)], pal[1], 0.8)

    # -- rounded-rectangle extruded forms ------------------------------------
    def side_rr(self, u0, u1, v0, v1, r, z0, z1, lit, shd, n=8, bias=0.0):
        """Visible (+u/+v) outer wall of a rounded rectangle plan."""
        for (a, b, nx, ny) in rr_segments(u0, u1, v0, v1, r, n):
            if nx + ny <= 0.02:
                continue
            f = nx / (nx + ny)
            f = max(0.0, min(1.0, f * (1.0 + bias) + bias * 0.0))
            col = mix(lit, shd, f)
            self.poly([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], col)

    def top_rr(self, u0, u1, v0, v1, r, z, col, n=6):
        self.poly([(u, v, z) for u, v in rr_pts(u0, u1, v0, v1, r, n)], col)

    def side_front(self, u0, u1, v0, v1, r, z0, z1, lit, shd, n=10):
        """Walls of a plan rounded only at the front (+u,+v) corner."""
        self.poly([(u1, v0, z0), (u1, v1 - r, z0), (u1, v1 - r, z1), (u1, v0, z1)], shd)
        cx, cy = u1 - r, v1 - r
        prev = (u1, v1 - r)
        for i in range(1, n + 1):
            a = (math.pi / 2) * i / n
            p = (cx + r * math.cos(a), cy + r * math.sin(a))
            am = a - (math.pi / 2) / (2 * n)
            f = math.cos(am) / (math.cos(am) + math.sin(am))
            self.poly([(prev[0], prev[1], z0), (p[0], p[1], z0), (p[0], p[1], z1), (prev[0], prev[1], z1)],
                      mix(lit, shd, f))
            prev = p
        self.poly([(u0, v1, z0), (cx, v1, z0), (cx, v1, z1), (u0, v1, z1)], lit)

    # -- windows --------------------------------------------------------------
    def win_left(self, v, ua, ub, zb, zt, warm=False, night=True, frame=None):
        """Single window pane on the +v (sunlit) face.

        warm=True paints a sunlit-amber pane on the daylight layer; night=True
        registers the pane (strong if warm, soft otherwise) on the light layer.
        """
        w = ub - ua
        h = zt - zb
        if frame:
            self.poly([(ua - 1.2, v, zb - 1.2), (ub + 1.2, v, zb - 1.2),
                       (ub + 1.2, v, zt + 1.2), (ua - 1.2, v, zt + 1.2)], frame)
        if warm:
            self.poly([(ua, v, zb), (ub, v, zb), (ub, v, zt), (ua, v, zt)], WARM_DEEP)
            self.poly([(ua, v, zb), (ub, v, zb), (ub, v, zb + h * 0.55), (ua, v, zb + h * 0.55)], WARM)
            self.poly([(ua, v, zt - h * 0.22), (ub, v, zt - h * 0.22), (ub, v, zt), (ua, v, zt)], WARM_HI)
            self.poly([(ua + w * 0.12, v, zb + h * 0.1), (ua + w * 0.34, v, zb + h * 0.1),
                       (ua + w * 0.26, v, zt - h * 0.28), (ua + w * 0.06, v, zt - h * 0.28)], (255, 226, 168))
        else:
            self.poly([(ua, v, zb), (ub, v, zb), (ub, v, zt), (ua, v, zt)], GLASS[1])
            # broad sky reflection sweeping up-right + crisp bright edge
            self.poly([(ua + w * 0.10, v, zb + h * 0.08), (ua + w * 0.38, v, zb + h * 0.08),
                       (ua + w * 0.70, v, zt - h * 0.02), (ua + w * 0.42, v, zt - h * 0.02)], GLASS[0])
            self.poly([(ua + w * 0.46, v, zb + h * 0.08), (ua + w * 0.56, v, zb + h * 0.08),
                       (ua + w * 0.86, v, zt - h * 0.02), (ua + w * 0.76, v, zt - h * 0.02)], GLASS[2])
            self.poly([(ua + w * 0.72, v, zb), (ub, v, zb), (ub, v, zb + h * 0.34), (ua + w * 0.80, v, zb + h * 0.34)], GLASS[3])
            self.line([(ua, v, zt), (ub, v, zt)], mix(GLASS[2], (255, 255, 255), 0.4), 0.55)
        if frame:
            self.line([(ua, v, zt), (ub, v, zt)], frame, 0.55)
        if night:
            if warm:
                self.lpoly([(ua, v, zb), (ub, v, zb), (ub, v, zt), (ua, v, zt)], LIT)
                self.lpoly([(ua, v, zt - h * 0.32), (ub, v, zt - h * 0.32), (ub, v, zt), (ua, v, zt)], LIT_HI)
            else:
                self.lpoly([(ua, v, zb), (ub, v, zb), (ub, v, zt), (ua, v, zt)], (255, 194, 108, 150))

    def win_right(self, u, va, vb, zb, zt, warm=False, night=True, frame=None):
        """Single window pane on the +u (shaded) face."""
        w = vb - va
        h = zt - zb
        if frame:
            self.poly([(u, va - 1.2, zb - 1.2), (u, vb + 1.2, zb - 1.2),
                       (u, vb + 1.2, zt + 1.2), (u, va - 1.2, zt + 1.2)], frame)
        if warm:
            self.poly([(u, va, zb), (u, vb, zb), (u, vb, zt), (u, va, zt)], WARM_DEEP)
            self.poly([(u, va, zb), (u, vb, zb), (u, vb, zb + h * 0.55), (u, va, zb + h * 0.55)], WARM)
            self.poly([(u, va, zt - h * 0.22), (u, vb, zt - h * 0.22), (u, vb, zt), (u, va, zt)], WARM_HI)
            self.poly([(u, va + w * 0.5, zb + h * 0.1), (u, va + w * 0.7, zb + h * 0.1),
                       (u, va + w * 0.66, zt - h * 0.28), (u, va + w * 0.46, zt - h * 0.28)], (236, 190, 132))
        else:
            self.poly([(u, va, zb), (u, vb, zb), (u, vb, zt), (u, va, zt)], GLASS_DEEP[1])
            self.poly([(u, va + w * 0.18, zb + h * 0.08), (u, va + w * 0.40, zb + h * 0.08),
                       (u, va + w * 0.60, zt - h * 0.02), (u, va + w * 0.38, zt - h * 0.02)], GLASS_DEEP[0])
            self.poly([(u, va + w * 0.64, zb + h * 0.08), (u, va + w * 0.74, zb + h * 0.08),
                       (u, va + w * 0.94, zt - h * 0.02), (u, va + w * 0.84, zt - h * 0.02)], GLASS_DEEP[2])
            self.poly([(u, va, zb), (u, va + w * 0.2, zb), (u, va + w * 0.14, zt), (u, va, zt)], GLASS_DEEP[3])
            self.line([(u, va, zt), (u, vb, zt)], mix(GLASS_DEEP[2], (255, 255, 255), 0.25), 0.55)
        if frame:
            self.line([(u, va, zt), (u, vb, zt)], frame, 0.55)
        if night:
            if warm:
                self.lpoly([(u, va, zb), (u, vb, zb), (u, vb, zt), (u, va, zt)], LIT)
                self.lpoly([(u, va, zt - h * 0.32), (u, vb, zt - h * 0.32), (u, vb, zt), (u, va, zt)], LIT_HI)
            else:
                self.lpoly([(u, va, zb), (u, vb, zb), (u, vb, zt), (u, va, zt)], (255, 176, 96, 132))

    def windows_left(self, v, u0, u1, z0, z1, cols, rows, seed=0, mx=1.6, mz=1.6,
                     frame=None, day_mod=7, night_mod=3, day_off=0, night_off=1):
        cw = (u1 - u0) / cols
        rh = (z1 - z0) / rows
        for r in range(rows):
            for ci in range(cols):
                ua = u0 + ci * cw + mx
                ub = u0 + (ci + 1) * cw - mx
                zb = z0 + r * rh + mz
                zt = z0 + (r + 1) * rh - mz
                hsh = _hash(seed, ci, r)
                day = (hsh % day_mod) == day_off
                night = day or ((hsh % night_mod) == night_off)
                self.win_left(v, ua, ub, zb, zt, warm=day, night=night, frame=frame)

    def windows_right(self, u, v0, v1, z0, z1, cols, rows, seed=0, mx=1.6, mz=1.6,
                      frame=None, day_mod=7, night_mod=3, day_off=0, night_off=1):
        cw = (v1 - v0) / cols
        rh = (z1 - z0) / rows
        for r in range(rows):
            for ci in range(cols):
                va = v0 + ci * cw + mx
                vb = v0 + (ci + 1) * cw - mx
                zb = z0 + r * rh + mz
                zt = z0 + (r + 1) * rh - mz
                hsh = _hash(seed, ci, r)
                day = (hsh % day_mod) == day_off
                night = day or ((hsh % night_mod) == night_off)
                self.win_right(u, va, vb, zb, zt, warm=day, night=night, frame=frame)

    # -- arches ---------------------------------------------------------------
    def arch_left(self, v, ua, ub, zb, zs, fill, trim=None, trim_w=2.4, n=8, inner=None,
                  glass_hi=None, night_lit=False):
        if trim is not None and isinstance(trim[0], (tuple, list)):
            trim = trim[0]
        if trim is not None:
            self.poly([(u, v, z) for u, z in _arch_pts(ua, ub, zb, zs, grow=trim_w, n=n)], trim)
        self.poly([(u, v, z) for u, z in _arch_pts(ua, ub, zb, zs, grow=0.0, n=n)], fill)
        if inner is not None:
            self.poly([(u, v, z) for u, z in _arch_pts(ua + trim_w * 0.9, ub - trim_w * 0.9, zb + 1.5, zs, grow=0.0, n=n)], inner)
        if glass_hi is not None:
            uw = (ub - ua) * 0.34
            self.poly([(ua + (ub - ua) * 0.18, v, zb + 2), (ua + (ub - ua) * 0.18 + uw, v, zb + 2),
                       (ua + (ub - ua) * 0.18 + uw * 0.55, v, zs + ((ub - ua) * 0.5) * 0.92),
                       (ua + (ub - ua) * 0.18, v, zs + ((ub - ua) * 0.5) * 0.55)], glass_hi)
        if night_lit:
            pts = _arch_pts(ua + trim_w, ub - trim_w, zb + 1.5, zs - 0.5, grow=0.0, n=n)
            self.lpoly([(u, v, z) for u, z in pts], (255, 194, 104, 176))

    def arch_right(self, u, va, vb, zb, zs, fill, trim=None, trim_w=2.4, n=8, inner=None,
                   glass_hi=None, night_lit=False):
        if trim is not None and isinstance(trim[0], (tuple, list)):
            trim = trim[1]
        if trim is not None:
            self.poly([(u, v, z) for v, z in _arch_pts(va, vb, zb, zs, grow=trim_w, n=n)], trim)
        self.poly([(u, v, z) for v, z in _arch_pts(va, vb, zb, zs, grow=0.0, n=n)], fill)
        if inner is not None:
            self.poly([(u, v, z) for v, z in _arch_pts(va + trim_w * 0.9, vb - trim_w * 0.9, zb + 1.5, zs, grow=0.0, n=n)], inner)
        if night_lit:
            pts = _arch_pts(va + trim_w, vb - trim_w, zb + 1.5, zs - 0.5, grow=0.0, n=n)
            self.lpoly([(u, v, z) for v, z in pts], (248, 180, 92, 150))

    # -- roofs ----------------------------------------------------------------
    def _roof_ribs_u(self, U0, U1, vm, V1, z_eave, z_ridge, ru0, ru1, col, step=8.0, w=0.6):
        k = U0 + step * 0.6
        while k < U1 - 0.5:
            s = (k - U0) / max(1e-6, (U1 - U0))
            rk = ru0 + s * (ru1 - ru0)
            self.line([(k, V1, z_eave + 0.2), (rk, vm, z_ridge - 0.2)], col, w)
            k += step
        for t in (0.34, 0.68):
            zz = z_eave + (z_ridge - z_eave) * t
            uu0 = U0 + (ru0 - U0) * t
            uu1 = U1 + (ru1 - U1) * t
            vv = V1 + (vm - V1) * t
            self.line([(uu0, vv, zz + 0.1), (uu1, vv, zz + 0.1)], col, w * 0.9)

    def hip_roof(self, u0, u1, v0, v1, z_eave, z_ridge, oh, pal, ridge='u', inset=None,
                 ribs=True, thick=2.6, soffit=None, rib_col=None):
        lit, shd, hi, deep = pal
        U0, U1, V0, V1 = u0 - oh, u1 + oh, v0 - oh, v1 + oh
        sf = soffit if soffit is not None else CREAM[1]
        rc = rib_col if rib_col is not None else mix(deep, lit, 0.35)
        if ridge == 'u':
            vm = (V0 + V1) * 0.5
            ins = inset if inset is not None else min((U1 - U0) * 0.26, (V1 - V0) * 0.44)
            ru0, ru1 = U0 + ins, U1 - ins
            # eave fascia
            self.poly([(U0, V1, z_eave), (U1, V1, z_eave), (U1, V1, z_eave - thick), (U0, V1, z_eave - thick)], sf)
            self.poly([(U1, V0, z_eave), (U1, V1, z_eave), (U1, V1, z_eave - thick), (U1, V0, z_eave - thick)], shade(sf, 0.82))
            # hip end (+u, shaded)
            self.poly([(U1, V0, z_eave), (U1, V1, z_eave), (ru1, vm, z_ridge)], shd)
            if ribs:
                for s in (0.2, 0.5, 0.8):
                    vv = V0 + (V1 - V0) * s
                    self.line([(U1, vv, z_eave + 0.3), (ru1, vm, z_ridge - 0.4)], rc, 0.55)
            # long +v slope (sunlit)
            self.poly([(U0, V1, z_eave), (U1, V1, z_eave), (ru1, vm, z_ridge), (ru0, vm, z_ridge)], lit)
            # soft gradient band toward ridge
            zm = z_eave + (z_ridge - z_eave) * 0.62
            self.poly([(U0 + (ru0 - U0) * 0.62, V1 + (vm - V1) * 0.62, zm),
                       (U1 + (ru1 - U1) * 0.62, V1 + (vm - V1) * 0.62, zm),
                       (ru1, vm, z_ridge), (ru0, vm, z_ridge)], mix(lit, hi, 0.55))
            if ribs:
                self._roof_ribs_u(U0, U1, vm, V1, z_eave, z_ridge, ru0, ru1, rc, step=max(7.0, (U1 - U0) / 11.0))
            self.line([(ru0, vm, z_ridge + 0.7), (ru1, vm, z_ridge + 0.7)], hi, 2.0)
            self.line([(ru0, vm, z_ridge - 0.6), (ru1, vm, z_ridge - 0.6)], deep, 0.6)
            self.line([(U0, V1, z_eave + 0.2), (U1, V1, z_eave + 0.2)], mix(hi, (255, 255, 255), 0.4), 1.1)
            self.line([(U1, V1, z_eave + 0.2), (ru1, vm, z_ridge)], deep, 0.7)
            self.line([(U1, V1, z_eave + 0.2), (U1, V0, z_eave + 0.2)], deep, 0.7)
        else:
            um = (U0 + U1) * 0.5
            ins = inset if inset is not None else min((V1 - V0) * 0.26, (U1 - U0) * 0.44)
            rv0, rv1 = V0 + ins, V1 - ins
            self.poly([(U0, V1, z_eave), (U1, V1, z_eave), (U1, V1, z_eave - thick), (U0, V1, z_eave - thick)], sf)
            self.poly([(U1, V0, z_eave), (U1, V1, z_eave), (U1, V1, z_eave - thick), (U1, V0, z_eave - thick)], shade(sf, 0.82))
            # +v hip end (sunlit)
            self.poly([(U0, V1, z_eave), (U1, V1, z_eave), (um, rv1, z_ridge)], lit)
            if ribs:
                for s in (0.2, 0.5, 0.8):
                    uu = U0 + (U1 - U0) * s
                    self.line([(uu, V1, z_eave + 0.3), (um, rv1, z_ridge - 0.4)], rc, 0.55)
            # +u long slope (shaded)
            self.poly([(U1, V0, z_eave), (U1, V1, z_eave), (um, rv1, z_ridge), (um, rv0, z_ridge)], shd)
            zm = z_eave + (z_ridge - z_eave) * 0.6
            self.poly([(U1 + (um - U1) * 0.6, V0 + (rv0 - V0) * 0.6, zm),
                       (U1 + (um - U1) * 0.6, V1 + (rv1 - V1) * 0.6, zm),
                       (um, rv1, z_ridge), (um, rv0, z_ridge)], mix(shd, lit, 0.45))
            if ribs:
                k = V0 + 7.0
                while k < V1 - 0.5:
                    s = (k - V0) / max(1e-6, (V1 - V0))
                    rk = rv0 + s * (rv1 - rv0)
                    self.line([(U1, k, z_eave + 0.2), (um, rk, z_ridge - 0.2)], mix(deep, shd, 0.3), 0.6)
                    k += max(7.0, (V1 - V0) / 11.0)
                for t in (0.34, 0.68):
                    zz = z_eave + (z_ridge - z_eave) * t
                    vv0 = V0 + (rv0 - V0) * t
                    vv1 = V1 + (rv1 - V1) * t
                    uu = U1 + (um - U1) * t
                    self.line([(uu, vv0, zz + 0.1), (uu, vv1, zz + 0.1)], mix(deep, shd, 0.3), 0.55)
            self.line([(um, rv0, z_ridge + 0.7), (um, rv1, z_ridge + 0.7)], hi, 2.0)
            self.line([(um, rv0, z_ridge - 0.6), (um, rv1, z_ridge - 0.6)], deep, 0.6)
            self.line([(U0, V1, z_eave + 0.2), (U1, V1, z_eave + 0.2)], mix(lit, hi, 0.5), 1.0)
            self.line([(U1, V0, z_eave + 0.2), (U1, V1, z_eave + 0.2)], mix(hi, (255, 255, 255), 0.3), 1.1)
            self.line([(U1, V1, z_eave + 0.2), (um, rv1, z_ridge)], deep, 0.7)

    def gable_roof(self, u0, u1, v0, v1, z_eave, z_ridge, oh, roof_pal, ridge='u',
                   gable_pal=IVORY, ribs=True, thick=2.4, soffit=None, gable_band=None,
                   attic_win=None):
        """Gable roof. Gable end faces +u when ridge='u', faces +v when ridge='v'."""
        lit, shd, hi, deep = roof_pal
        if gable_band is not None and isinstance(gable_band[0], (tuple, list)):
            gable_band = gable_band[1]
        sf = soffit if soffit is not None else CREAM[1]
        if ridge == 'u':
            # overhang on v sides and slightly on +u gable
            U0, U1, V0, V1 = u0, u1 + 0.0, v0 - oh, v1 + oh
            vm = (V0 + V1) * 0.5
            # shaded +u gable wall at u1
            self.poly([(u1, v0, z_eave), (u1, v1, z_eave), (u1, (v0 + v1) * 0.5, z_ridge - 0.5)], gable_pal[1])
            if gable_band is not None:
                self.line([(u1, v0 + 1.5, z_eave + 2), (u1, (v0 + v1) * 0.5, z_ridge - 2.5)], gable_band, 1.6)
                self.line([(u1, v1 - 1.5, z_eave + 2), (u1, (v0 + v1) * 0.5, z_ridge - 2.5)], gable_band, 1.6)
            if attic_win:
                au, azb, azt = attic_win
                self.win_right(u1, (v0 + v1) * 0.5 - 4, (v0 + v1) * 0.5 + 4, z_eave + 5, z_eave + azt, False, day=False, night=True)
            # eave fascia + slope
            self.poly([(U0, V1, z_eave), (u1, V1, z_eave), (u1, V1, z_eave - thick), (U0, V1, z_eave - thick)], sf)
            self.poly([(U0, V1, z_eave), (u1, V1, z_eave), (u1, vm, z_ridge), (U0, vm, z_ridge)], lit)
            zm = z_eave + (z_ridge - z_eave) * 0.62
            self.poly([(U0, V1 + (vm - V1) * 0.62, zm), (u1, V1 + (vm - V1) * 0.62, zm), (u1, vm, z_ridge), (U0, vm, z_ridge)], mix(lit, hi, 0.5))
            if ribs:
                k = U0 + 6.0
                while k < U1 - 0.5:
                    self.line([(k, V1, z_eave + 0.2), (k, vm, z_ridge - 0.2)], mix(deep, lit, 0.35), 0.55)
                    k += max(7.0, (U1 - U0) / 10.0)
                for t in (0.36, 0.7):
                    zz = z_eave + (z_ridge - z_eave) * t
                    vv = V1 + (vm - V1) * t
                    self.line([(U0, vv, zz + 0.1), (u1, vv, zz + 0.1)], mix(deep, lit, 0.35), 0.5)
            # bargeboard on +u gable + ridge cap
            self.line([(u1, V1, z_eave + 0.3), (u1, vm, z_ridge + 0.3)], hi, 1.8)
            self.line([(u1, V0, z_eave + 0.3), (u1, vm, z_ridge + 0.3)], mix(deep, shd, 0.4), 1.6)
            self.line([(U0, vm, z_ridge + 0.5), (u1, vm, z_ridge + 0.5)], hi, 2.0)
            self.line([(U0, V1, z_eave + 0.2), (u1, V1, z_eave + 0.2)], mix(hi, (255, 255, 255), 0.35), 1.0)
        else:
            U0, U1, V0, V1 = u0 - oh, u1 + oh, v0, v1
            um = (U0 + U1) * 0.5
            # sunlit +v gable wall at v1
            self.poly([(u0, v1, z_eave), (u1, v1, z_eave), ((u0 + u1) * 0.5, v1, z_ridge - 0.5)], gable_pal[0])
            if gable_band is not None:
                self.line([(u0 + 2, v1 + 0.2, z_eave + 2), ((u0 + u1) * 0.5, v1 + 0.2, z_ridge - 2.5)], gable_band, 1.8)
                self.line([(u1 - 2, v1 + 0.2, z_eave + 2), ((u0 + u1) * 0.5, v1 + 0.2, z_ridge - 2.5)], gable_band, 1.8)
            if attic_win:
                au, azb, azt = attic_win
                va, vb = attic_win[0], attic_win[1]
                self.win_left(v1, va, vb, z_eave + 5, z_eave + azt, True, day=True, night=True)
            # eave fascia on +u + shaded slope
            self.poly([(U1, V0, z_eave), (U1, V1, z_eave), (U1, V1, z_eave - thick), (U1, V0, z_eave - thick)], shade(sf, 0.82))
            self.poly([(U1, V0, z_eave), (U1, V1, z_eave), (um, V1, z_ridge), (um, V0, z_ridge)], shd)
            zm = z_eave + (z_ridge - z_eave) * 0.62
            self.poly([(U1 + (um - U1) * 0.62, V0, zm), (U1 + (um - U1) * 0.62, V1, zm), (um, V1, z_ridge), (um, V0, z_ridge)], mix(shd, lit, 0.42))
            if ribs:
                k = V0 + 6.0
                while k < V1 - 0.5:
                    self.line([(U1, k, z_eave + 0.2), (um, k, z_ridge - 0.2)], mix(deep, shd, 0.3), 0.55)
                    k += max(7.0, (V1 - V0) / 10.0)
                for t in (0.36, 0.7):
                    zz = z_eave + (z_ridge - z_eave) * t
                    uu = U1 + (um - U1) * t
                    self.line([(uu, V0, zz + 0.1), (uu, V1, zz + 0.1)], mix(deep, shd, 0.3), 0.5)
            # bargeboard
            self.line([(U1, V1, z_eave + 0.3), (um, V1, z_ridge + 0.3)], hi, 1.8)
            self.line([(U1, V1, z_eave + 0.2), (U1, V0, z_eave + 0.2)], mix(hi, (255, 255, 255), 0.3), 1.0)
            self.line([(um, V0, z_ridge + 0.5), (um, V1, z_ridge + 0.5)], hi, 2.0)
            self.line([(U1, V1, z_eave + 0.2), (um, V1, z_ridge + 0.2)], hi, 1.4)
            self.line([(U0, V0, z_eave + 0.1), (um, V0, z_ridge + 0.1)], deep, 0.7)

    # -- awnings & balconies --------------------------------------------------
    def awning_left(self, u0, u1, v_wall, v_out, z_hi, z_lo, col_a, col_b, stripes=None,
                    valance=4.0, scallop=None, support=None):
        if support is not None and isinstance(support[0], (tuple, list)):
            support = support[1]
        stripes = stripes or max(3, int(round((u1 - u0) / 8.0)))
        w = (u1 - u0) / stripes
        for i in range(stripes):
            ua, ub = u0 + i * w, u0 + (i + 1) * w
            col = col_a if i % 2 == 0 else col_b
            self.poly([(ua, v_wall, z_hi), (ub, v_wall, z_hi), (ub, v_out, z_lo), (ua, v_out, z_lo)], col)
            # valance tab below outer edge
            self.poly([(ua, v_out, z_lo), (ub, v_out, z_lo), (ub, v_out, z_lo - valance), (ua, v_out, z_lo - valance)],
                      shade(col, 0.86))
            if scallop is not False:
                mx, my = self.p((ua + ub) * 0.5, v_out, z_lo - valance)
                r = max(1.5, (w * 0.5) * SS)
                pygame.draw.circle(self.s, shade(col, 0.86), (int(mx), int(my)), int(round(w * 0.5 * SS * 0.95)))
        self.line([(u0, v_wall, z_hi), (u1, v_wall, z_hi)], mix(col_a, (255, 255, 255), 0.4), 1.0)
        self.line([(u1, v_wall, z_hi), (u1, v_out, z_lo)], shade(col_a, 0.72), 0.7)
        if support:
            sc = support
            for u in (u0 + 1.5, u1 - 1.5):
                self.line([(u, v_wall, z_lo - valance - 2), (u, v_out - 0.5, z_lo - 0.2)], sc, 0.9)

    def awning_right(self, v0, v1, u_wall, u_out, z_hi, z_lo, col_a, col_b, stripes=None,
                     valance=4.0, scallop=None, support=None):
        if support is not None and isinstance(support[0], (tuple, list)):
            support = support[1]
        stripes = stripes or max(3, int(round((v1 - v0) / 8.0)))
        w = (v1 - v0) / stripes
        for i in range(stripes):
            va, vb = v0 + i * w, v0 + (i + 1) * w
            col = col_a if i % 2 == 0 else col_b
            self.poly([(u_wall, va, z_hi), (u_wall, vb, z_hi), (u_out, vb, z_lo), (u_out, va, z_lo)], col)
            self.poly([(u_out, va, z_lo), (u_out, vb, z_lo), (u_out, vb, z_lo - valance), (u_out, va, z_lo - valance)],
                      shade(col, 0.86))
            if scallop is not False:
                mx, my = self.p(u_out, (va + vb) * 0.5, z_lo - valance)
                pygame.draw.circle(self.s, shade(col, 0.86), (int(mx), int(my)), int(round(w * 0.5 * SS * 0.95)))
        self.line([(u_wall, v0, z_hi), (u_wall, v1, z_hi)], mix(col_a, (255, 255, 255), 0.4), 1.0)
        self.line([(u_wall, v1, z_hi), (u_out, v1, z_lo)], shade(col_a, 0.72), 0.7)
        if support:
            for v in (v0 + 1.5, v1 - 1.5):
                self.line([(u_wall, v, z_lo - valance - 2), (u_out - 0.5, v, z_lo - 0.2)], support, 0.9)

    def rail_left(self, v, u0, u1, z0, h=9.0, col=None, glass=None, posts=4, slab=False):
        """Balcony/terrace railing on a +v edge."""
        glass = glass if glass is not None else (GLASS[1], GLASS[2])
        col = col if col is not None else STONE[2]
        if slab:
            self.poly([(u0, v, z0), (u1, v, z0), (u1, v, z0 - 2.6), (u0, v, z0 - 2.6)], mix(col, (255, 255, 255), 0.2))
            self.poly([(u1, v, z0), (u1, v - 5.0, z0), (u1, v - 5.0, z0 - 2.6), (u1, v, z0 - 2.6)], shade(col, 0.84))
        self.poly([(u0, v, z0 + 1), (u1, v, z0 + 1), (u1, v, z0 + h * 0.78), (u0, v, z0 + h * 0.78)], glass[0])
        self.line([(u0, v, z0 + 1), (u0, v, z0 + h * 0.78)], glass[1], 0.8)
        self.line([(u1, v, z0 + 1), (u1, v, z0 + h * 0.78)], glass[1], 0.8)
        self.line([(u0, v, z0 + h), (u1, v, z0 + h)], mix(col, (255, 255, 255), 0.35), 1.5)
        for k in range(posts + 1):
            uu = u0 + (u1 - u0) * k / posts
            self.line([(uu, v, z0), (uu, v, z0 + h)], col, 0.9)

    def rail_right(self, u, v0, v1, z0, h=9.0, col=None, glass=None, posts=4, slab=False):
        glass = glass if glass is not None else (GLASS_DEEP[1], GLASS_DEEP[2])
        col = col if col is not None else STONE[1]
        if slab:
            self.poly([(u, v0, z0), (u, v1, z0), (u, v1, z0 - 2.6), (u, v0, z0 - 2.6)], mix(col, (255, 255, 255), 0.12))
            self.poly([(u, v0, z0), (u - 5.0, v0, z0), (u - 5.0, v0, z0 - 2.6), (u, v0, z0 - 2.6)], shade(col, 0.8))
        self.poly([(u, v0, z0 + 1), (u, v1, z0 + 1), (u, v1, z0 + h * 0.78), (u, v0, z0 + h * 0.78)], glass[0])
        self.line([(u, v0, z0 + 1), (u, v0, z0 + h * 0.78)], glass[1], 0.8)
        self.line([(u, v1, z0 + 1), (u, v1, z0 + h * 0.78)], glass[1], 0.8)
        self.line([(u, v0, z0 + h), (u, v1, z0 + h)], mix(col, (255, 255, 255), 0.25), 1.5)
        for k in range(posts + 1):
            vv = v0 + (v1 - v0) * k / posts
            self.line([(u, vv, z0), (u, vv, z0 + h)], col, 0.9)

    # -- soft greenery & props ------------------------------------------------
    def bush(self, u, v, z, r=6.0, pal=LEAF, bloom=None):
        if bloom is not None and isinstance(bloom[0], (tuple, list)):
            bloom = bloom[0]
        x, y = self.q(u, v, z)
        self.circle2(x + r * 0.12, y + r * 0.35, r * 0.95, pal[1])
        self.circle2(x - r * 0.55, y, r * 0.74, pal[1])
        self.circle2(x + r * 0.5, y + r * 0.16, r * 0.66, pal[0])
        self.circle2(x - r * 0.1, y - r * 0.2, r * 0.86, pal[0])
        self.circle2(x - r * 0.38, y - r * 0.42, r * 0.52, pal[2])
        self.circle2(x + r * 0.15, y - r * 0.55, r * 0.3, mix(pal[2], (255, 255, 255), 0.3))
        if bloom is not None:
            self.circle2(x - r * 0.5, y - r * 0.1, max(1.0, r * 0.16), bloom)
            self.circle2(x + r * 0.3, y - r * 0.5, max(1.0, r * 0.14), bloom)
            self.circle2(x + r * 0.55, y + r * 0.05, max(1.0, r * 0.13), bloom)

    def tree(self, u, v, z=0.0, h=26.0, r=13.0, pal=LEAF, bloom=None, shadow=True,
             shadow_col=(184, 174, 196)):
        if shadow:
            ex = (u - v) + r * 0.55
            ey = (u + v) * 0.5 + 1.0
            self.ellipse2(ex, ey, r * 0.95, r * 0.42, shadow_col)
        bx, by = self.q(u, v, z)
        tx, ty = bx, by - h
        self.line2([(bx, by), (bx + 1.2, by - h * 0.55), (tx, ty)], WOOD_R, max(2.0, r * 0.24))
        self.line2([(bx - 0.4, by), (bx + 0.8, by - h * 0.55), (tx - 0.6, ty)], WOOD_L, max(1.0, r * 0.10))
        cy = ty - r * 0.15
        self.circle2(tx + r * 0.3, cy + r * 0.45, r * 0.88, pal[1])
        self.circle2(tx - r * 0.58, cy + r * 0.22, r * 0.7, pal[1])
        self.circle2(tx + r * 0.62, cy - r * 0.05, r * 0.64, pal[0])
        self.circle2(tx - r * 0.1, cy - r * 0.2, r * 0.92, pal[0])
        self.circle2(tx - r * 0.42, cy - r * 0.46, r * 0.56, pal[2])
        self.circle2(tx + r * 0.16, cy - r * 0.52, r * 0.42, mix(pal[2], (255, 255, 255), 0.25))
        if bloom is not None:
            for dx, dy, rr in ((-0.52, -0.2, 0.17), (0.28, -0.55, 0.15), (0.52, 0.16, 0.15),
                               (-0.16, 0.24, 0.14), (0.02, -0.2, 0.12), (-0.64, 0.18, 0.11)):
                self.circle2(tx + r * dx, cy + r * dy, max(1.0, r * rr), bloom[0])
                self.circle2(tx + r * dx - r * 0.04, cy + r * dy - r * 0.04, max(0.8, r * rr * 0.55), bloom[1])

    def palm(self, u, v, z=0.0, h=46.0, r=15.0, lean=0.0, shadow_col=(176, 168, 192)):
        self.ellipse2((u - v) + r * 0.5, (u + v) * 0.5 + 1.0, r * 0.72, r * 0.32, shadow_col)
        bx, by = self.q(u, v, z)
        # curved slender trunk
        segs = 7
        pts = []
        for i in range(segs + 1):
            t = i / segs
            pts.append((bx + lean * t * t * 10 + math.sin(t * 2.2) * 1.8, by - h * t))
        for i in range(segs):
            t = i / segs
            w = 3.0 - 1.3 * t
            self.line2([pts[i], pts[i + 1]], WOOD_R, w)
            self.line2([(pts[i][0] - w * 0.28, pts[i][1]), (pts[i + 1][0] - w * 0.28, pts[i + 1][1])], WOOD_L, max(1.0, w * 0.42))
        tx, ty = pts[-1]
        # crown: fronds fanning out + down
        fronds = [(-1.0, -0.28, 1.0), (-0.62, -0.62, 0.9), (0.05, -0.78, 0.95), (0.7, -0.56, 0.9),
                  (1.0, -0.12, 0.85), (-0.92, 0.2, 0.8), (0.9, 0.28, 0.78), (-0.34, 0.42, 0.7), (0.4, 0.44, 0.66)]
        for i, (fx, fy, fl) in enumerate(fronds):
            ex = tx + fx * r * fl
            ey = ty + fy * r * fl + r * 0.18 * (1 if i % 2 else 0)
            cxp = tx + fx * r * 0.55 * fl
            cyp = ty - r * 0.30 * fl + fy * r * 0.15
            n = 5
            prev = (tx, ty)
            for k in range(1, n + 1):
                t = k / n
                xx = (1 - t) * (1 - t) * tx + 2 * (1 - t) * t * cxp + t * t * ex
                yy = (1 - t) * (1 - t) * ty + 2 * (1 - t) * t * cyp + t * t * ey
                w = max(1.0, 3.4 * (1 - t * 0.72))
                self.line2([prev, (xx, yy)], JADE[1] if fy > -0.2 else JADE[0], w)
                if k in (2, 3, 4):
                    self.line2([(prev[0] - 0.4, prev[1] - 0.8), (xx - 0.3, yy - 0.8)], LEAF[0], max(1.0, w * 0.5))
                prev = (xx, yy)
        self.circle2(tx, ty + 1.0, r * 0.15, WOOD_DARK[2])

    def flower_pot(self, u, v, z, r=3.4, pal=TERRA, bloom=SUNFLOWER):
        self.poly([(u - r, v + r, z), (u + r, v + r, z), (u + r, v + r, z + r * 1.4), (u - r, v + r, z + r * 1.4)], pal[0])
        self.poly([(u + r, v - r, z), (u + r, v + r, z), (u + r, v + r, z + r * 1.4), (u + r, v - r, z + r * 1.4)], pal[1])
        self.poly([(u - r, v - r, z + r * 1.4), (u + r, v - r, z + r * 1.4), (u + r, v + r, z + r * 1.4), (u - r, v + r, z + r * 1.4)], pal[2])
        x, y = self.q(u, v, z + r * 1.4)
        self.circle2(x, y - r * 0.8, r * 1.05, LEAF[1])
        self.circle2(x - r * 0.4, y - r * 1.25, r * 0.7, LEAF[0])
        self.circle2(x + r * 0.35, y - r * 1.35, r * 0.55, LEAF[2])
        self.circle2(x, y - r * 1.9, max(0.9, r * 0.36), bloom[0])
        self.circle2(x, y - r * 1.9, max(0.5, r * 0.15), WOOD_DARK[1])

    def planter(self, u0, u1, v0, v1, z0, hgt=8.0, pal=STONE, hedge=LEAF, bloom=None, z_gap=2.5):
        self.box(u0, u1, v0, v1, z0, z0 + hgt, pal)
        # hedge / greenery on top
        cu, cv = (u0 + u1) * 0.5, (v0 + v1) * 0.5
        n = max(1, int(round((u1 - u0) / max(5.0, (v1 - v0) * 0.5))))
        for i in range(n):
            t = (i + 0.5) / n
            uu = u0 + (u1 - u0) * t
            r = min((u1 - u0) / n, (v1 - v0)) * 0.62
            self.bush(uu, cv, z0 + hgt + z_gap, r, hedge, bloom)

    def solar_panel(self, u0, u1, v0, v1, z, tilt=0.0):
        """Angled solar panel resting on a roof (tilt raises the -v edge)."""
        c0 = (38, 96, 124)
        c1 = (56, 126, 158)
        c2 = (118, 186, 200)
        self.poly([(u0 - 1, v1 + 1, z + 0.2), (u1 + 1, v1 + 1, z + 0.2), (u1 + 1, v0, z + 0.2 + tilt + 1.5), (u0 - 1, v0, z + 0.2 + tilt + 1.5)], c0)
        self.poly([(u0, v1, z + 1.4), (u1, v1, z + 1.4), (u1, v0 + 0.8, z + 1.4 + tilt), (u0, v0 + 0.8, z + 1.4 + tilt)], c1)
        self.poly([(u0 + (u1 - u0) * 0.14, v1 - (v1 - v0) * 0.1, z + 1.45), (u0 + (u1 - u0) * 0.48, v1 - (v1 - v0) * 0.1, z + 1.45),
                   (u0 + (u1 - u0) * 0.3, v0 + (v1 - v0) * 0.1, z + 1.45 + tilt), (u0, v0 + (v1 - v0) * 0.1, z + 1.45 + tilt)], c2)
        nx, ny = 3, 2
        for i in range(1, nx):
            t = i / nx
            self.line([(u0 + (u1 - u0) * t, v1, z + 1.5), (u0 + (u1 - u0) * t, v0 + 0.8, z + 1.5 + tilt)], c0, 0.5)
        for j in range(1, ny):
            t = j / ny
            self.line([(u0, v1 + (v0 + 0.8 - v1) * t, z + 1.5 + tilt * t), (u1, v1 + (v0 + 0.8 - v1) * t, z + 1.5 + tilt * t)], c0, 0.5)
        self.line([(u0, v1, z + 1.5), (u1, v1, z + 1.5)], mix(c2, (255, 255, 255), 0.4), 0.7)

    def parasol(self, u, v, z, r=14.0, col_a=SUNFLOWER, col_b=CREAM, pole=WOOD_DARK):
        bx, by = self.q(u, v, z)
        self.ellipse2(bx + r * 0.35, by + 1.2, r * 0.9, r * 0.36, (178, 168, 194))
        topy = by - 24.0
        self.line2([(bx, by), (bx, topy)], pole[1], 1.8)
        self.line2([(bx - 0.6, by), (bx - 0.6, topy)], pole[2], 0.7)
        # canopy fan
        n = 8
        basey = topy + 5.0
        for i in range(n):
            a0 = 180 + 180 * i / n
            a1 = 180 + 180 * (i + 1) / n
            p0 = (bx + r * math.cos(math.radians(a0)), basey + r * 0.36 * math.sin(math.radians(a0)))
            p1 = (bx + r * math.cos(math.radians(a1)), basey + r * 0.36 * math.sin(math.radians(a1)))
            col = col_a[0] if i % 2 == 0 else col_b[0]
            self.poly2([(bx, topy - 4.0), p0, p1], col)
            self.poly2([(bx, topy - 4.0), p0, (bx + (p0[0] - bx) * 0.55, basey + (p0[1] - basey) * 0.5)], shade(col, 0.92))
        self.line2([(bx + r * 0.08, topy - 3.2), (bx + r * 0.08, topy - 7.0)], pole[1], 1.6)
        self.circle2(bx + r * 0.08, topy - 7.8, 1.8, col_a[1])

    def cafe_set(self, u, v, z=0.0, r=10.0, umbrella=True, col_a=SUNFLOWER, col_b=CREAM):
        bx, by = self.q(u, v, z)
        self.ellipse2(bx + 2.5, by + 1.0, r * 0.72, r * 0.3, (178, 168, 194))
        # round table
        self.ellipse2(bx, by - 7.0, r * 0.46, r * 0.2, STONE[1])
        self.ellipse2(bx, by - 8.2, r * 0.46, r * 0.2, STONE[2])
        self.line2([(bx, by - 8.0), (bx, by - 0.5)], WOOD_DARK[1], 1.6)
        # two little chairs
        for dx in (-r * 0.72, r * 0.66):
            self.line2([(bx + dx, by - 1.0), (bx + dx, by - 6.0)], WOOD[1], 1.7)
            self.ellipse2(bx + dx, by - 6.4, 2.8, 1.5, TERRA[0])
        if umbrella:
            self.parasol(u, v, z, r=r, col_a=col_a, col_b=col_b)

    # -- finish: crop tightly, downscale, report origin anchor ----------------
    def finish(self):
        crop = self.s.get_bounding_rect().inflate(6,6).clip(self.s.get_rect())
        anchor = self.ox*SS-crop.x, self.oy*SS-crop.y
        return self.s.subsurface(crop), self.l.subsurface(crop), anchor, self.sun.finish(crop.w/SS)


# ═════════════════════════════════════════════════════════════════════════════
#  Shared composite helpers
# ═════════════════════════════════════════════════════════════════════════════
def _lamp_post(a, u, v, z=0.0, h=26.0, col=WOOD_DARK, light=True, arm=0.0):
    """Slim garden lamp post; warm globe sits on the post top."""
    bx, by = a.q(u, v, z)
    tx, ty = bx + arm, by - h
    a.line2([(bx, by), (tx, ty)], col[1], 2.0)
    a.line2([(bx - 0.6, by), (tx - 0.6, ty)], col[2], 0.7)
    a.circle2(tx, ty - 2.2, 3.0, col[1])
    a.circle2(tx, ty - 2.4, 2.2, WARM_HI)
    a.circle2(tx - 0.5, ty - 2.9, 0.9, (255, 252, 238))
    if light:
        a.circle2(tx, ty - 2.4, 2.3, LAMP, lights=True)


def _sign_board(a, cx, cy, w, h, col=CREAM, trim=JADE, icon=None):
    """Small hanging/espresso-style sign in screen-space coordinates."""
    a.rect2(cx, cy, w + 3.0, h + 3.0, trim[1], radius=4)
    a.rect2(cx, cy, w, h, col[2], radius=3)
    a.rect2(cx, cy - h * 0.32, w * 0.86, h * 0.2, col[0], radius=1)
    if icon == 'cup':
        cw, ch = w * 0.34, h * 0.3
        a.rect2(cx, cy + h * 0.08, cw, ch, JADE[1], radius=2)
        a.rect2(cx, cy + h * 0.02, cw * 0.82, ch * 0.34, WOOD_R, radius=1)
        a.line2([(cx + cw * 0.5, cy + h * 0.1), (cx + cw * 0.72, cy + h * 0.16), (cx + cw * 0.45, cy + h * 0.24)], JADE[1], 1.4)
    elif icon == 'leaf':
        a.poly2([(cx - w * 0.2, cy + h * 0.18), (cx - w * 0.02, cy - h * 0.2), (cx + w * 0.2, cy + h * 0.02),
                 (cx + w * 0.02, cy + h * 0.26)], LEAF[1])
        a.line2([(cx - w * 0.14, cy + h * 0.14), (cx + w * 0.12, cy + h * 0.0)], LEAF[2], 1.1)


# ═════════════════════════════════════════════════════════════════════════════
#  Houses — RumahA / B / C / D
# ═════════════════════════════════════════════════════════════════════════════
TEAL = ((60, 140, 142), (38, 98, 114), (94, 174, 168), (28, 74, 94))
ROSE = ((230, 140, 120), (176, 92, 94), (248, 172, 146), (136, 68, 80))
STONE_WALL = ((248, 236, 218), (186, 176, 200), (252, 244, 232), (150, 140, 172))


def _door_left(a, v, ua, ub, z0, z1, pal=TEAL, frame=STONE[2], glass=True, arched=False):
    if arched:
        a.poly([(u, v + 0.15, z) for u, z in _arch_pts(ua, ub, z0, z1 - (ub - ua) * 0.5, grow=1.5)], frame)
        a.poly([(u, v + 0.25, z) for u, z in _arch_pts(ua, ub, z0, z1 - (ub - ua) * 0.5, grow=0.0)], pal[0])
        ztop = z1 - (ub - ua) * 0.5
        if glass:
            pts = _arch_pts(ua + (ub - ua) * 0.22, ub - (ub - ua) * 0.22, z0 + (z1 - z0) * 0.45, ztop - 1.5, grow=0.0)
            a.poly([(u, v + 0.3, z) for u, z in pts], GLASS[1])
            a.poly([(u, v + 0.32, z) for u, z in _arch_pts(ua + (ub - ua) * 0.28, ua + (ub - ua) * 0.5, z0 + (z1 - z0) * 0.45,
                                                           ztop - 2.5, grow=0.0)], GLASS[0])
            a.lpoly([(u, v + 0.3, z) for u, z in pts], (255, 194, 104, 172))
        return
    a.poly([(ua - 1.6, v + 0.15, z0), (ub + 1.6, v + 0.15, z0), (ub + 1.6, v + 0.15, z1 + 1.6), (ua - 1.6, v + 0.15, z1 + 1.6)], frame)
    a.poly([(ua, v + 0.25, z0), (ub, v + 0.25, z0), (ub, v + 0.25, z1), (ua, v + 0.25, z1)], pal[0])
    a.poly([(ub - (ub - ua) * 0.22, v + 0.3, z0), (ub, v + 0.3, z0), (ub, v + 0.3, z1), (ub - (ub - ua) * 0.22, v + 0.3, z1)], pal[1])
    a.line([((ua + ub) * 0.5, v + 0.35, z0), ((ua + ub) * 0.5, v + 0.35, z1)], pal[3], 0.8)
    if glass:
        gw = (ub - ua) * 0.5
        gu = (ua + ub) * 0.5 - gw * 0.5
        a.poly([(gu, v + 0.35, z1 - (z1 - z0) * 0.48), (gu + gw, v + 0.35, z1 - (z1 - z0) * 0.48),
                (gu + gw, v + 0.35, z1 - 3.0), (gu, v + 0.35, z1 - 3.0)], GLASS[0])
        a.poly([(gu, v + 0.36, z1 - (z1 - z0) * 0.48), (gu + gw * 0.5, v + 0.36, z1 - (z1 - z0) * 0.48),
                (gu + gw * 0.4, v + 0.36, z1 - 3.0), (gu, v + 0.36, z1 - 3.0)], GLASS[2])
        a.lpoly([(gu, v + 0.35, z1 - (z1 - z0) * 0.48), (gu + gw, v + 0.35, z1 - (z1 - z0) * 0.48),
                 (gu + gw, v + 0.35, z1 - 3.0), (gu, v + 0.35, z1 - 3.0)], (255, 198, 110, 190))


def _door_right(a, u, va, vb, z0, z1, pal=TEAL, frame=STONE[1], glass=True):
    a.poly([(u + 0.15, va - 1.6, z0), (u + 0.15, vb + 1.6, z0), (u + 0.15, vb + 1.6, z1 + 1.6), (u + 0.15, va - 1.6, z1 + 1.6)], frame)
    a.poly([(u + 0.25, va, z0), (u + 0.25, vb, z0), (u + 0.25, vb, z1), (u + 0.25, va, z1)], pal[0])
    a.poly([(u + 0.3, va, z0), (u + 0.3, va + (vb - va) * 0.22, z0), (u + 0.3, va + (vb - va) * 0.22, z1), (u + 0.3, va, z1)], pal[1])
    a.line([(u + 0.35, (va + vb) * 0.5, z0), (u + 0.35, (va + vb) * 0.5, z1)], pal[3], 0.8)
    if glass:
        gw = (vb - va) * 0.5
        gv = (va + vb) * 0.5 - gw * 0.5
        a.poly([(u + 0.35, gv, z1 - (z1 - z0) * 0.48), (u + 0.35, gv + gw, z1 - (z1 - z0) * 0.48),
                (u + 0.35, gv + gw, z1 - 3.0), (u + 0.35, gv, z1 - 3.0)], GLASS_DEEP[0])
        a.lpoly([(u + 0.35, gv, z1 - (z1 - z0) * 0.48), (u + 0.35, gv + gw, z1 - (z1 - z0) * 0.48),
                 (u + 0.35, gv + gw, z1 - 3.0), (u + 0.35, gv, z1 - 3.0)], (255, 190, 104, 180))


def _shutters_left(a, v, ua, ub, z0, z1, pal, w=4.6):
    for (s0, s1) in ((ua - w, ua - 0.8), (ub + 0.8, ub + w)):
        a.poly([(s0, v + 0.2, z0), (s1, v + 0.2, z0), (s1, v + 0.2, z1), (s0, v + 0.2, z1)], pal[0])
        a.poly([(s1 - 1.0, v + 0.22, z0), (s1, v + 0.22, z0), (s1, v + 0.22, z1), (s1 - 1.0, v + 0.22, z1)], pal[1])
        for k in (0.25, 0.5, 0.75):
            zz = z0 + (z1 - z0) * k
            a.line([(s0 + 0.5, v + 0.25, zz), (s1 - 0.4, v + 0.25, zz)], pal[3], 0.5)


def _shutters_right(a, u, va, vb, z0, z1, pal, w=4.6):
    for (s0, s1) in ((va - w, va - 0.8), (vb + 0.8, vb + w)):
        a.poly([(u + 0.2, s0, z0), (u + 0.2, s1, z0), (u + 0.2, s1, z1), (u + 0.2, s0, z1)], pal[1])
        a.poly([(u + 0.22, s0, z0), (u + 0.22, s0 + 1.0, z0), (u + 0.22, s0 + 1.0, z1), (u + 0.22, s0, z1)], pal[0])
        for k in (0.25, 0.5, 0.75):
            zz = z0 + (z1 - z0) * k
            a.line([(u + 0.25, s0 + 0.5, zz), (u + 0.25, s1 - 0.4, zz)], pal[3], 0.5)


def _win_l(a, v, ua, ub, z0, z1, frame=STONE[2], shutters=None, warm=False, seed=0, night=True):
    if shutters:
        _shutters_left(a, v, ua, ub, z0, z1, shutters)
    a.win_left(v + 0.2, ua, ub, z0, z1, warm=warm, night=night, frame=frame)
    # sill
    a.poly([(ua - 1.6, v + 0.5, z0 - 1.8), (ub + 1.6, v + 0.5, z0 - 1.8), (ub + 1.6, v + 0.5, z0 - 0.4), (ua - 1.6, v + 0.5, z0 - 0.4)], frame)
    a.poly([(ub + 1.6, v + 0.5, z0 - 1.8), (ub + 3.0, v + 1.4, z0 - 1.8), (ub + 3.0, v + 1.4, z0 - 0.4), (ub + 1.6, v + 0.5, z0 - 0.4)], shade(frame, 0.8))


def _win_r(a, u, va, vb, z0, z1, frame=STONE[1], shutters=None, warm=False, night=True):
    if shutters:
        _shutters_right(a, u, va, vb, z0, z1, shutters)
    a.win_right(u + 0.2, va, vb, z0, z1, warm=warm, night=night, frame=frame)
    a.poly([(u + 0.5, va - 1.6, z0 - 1.8), (u + 0.5, vb + 1.6, z0 - 1.8), (u + 0.5, vb + 1.6, z0 - 0.4), (u + 0.5, va - 1.6, z0 - 0.4)], mix(frame, (255, 255, 255), 0.2))
    a.poly([(u + 0.5, va - 1.6, z0 - 1.8), (u + 1.4, va - 3.0, z0 - 1.8), (u + 1.4, va - 3.0, z0 - 0.4), (u + 0.5, va - 1.6, z0 - 0.4)], shade(frame, 0.8))


def _garden_wall(a, u0, u1, v0, v1, z=0.0, h=9.0, wall=STONE, cap=JADE_WALL):
    a.box(u0, u1, v0, v1, z, z + h, wall)
    a.box(u0 - 0.7, u1 + 0.7, v0 - 0.7, v1 + 0.7, z + h, z + h + 1.8, cap)


def _house_base(a, lawns=(), paths=()):
    a.slab_base(pal=PAVE_WARM, edge=5.0, joints=23)
    for (u0, u1, v0, v1) in lawns:
        a.lawn((u0 + u1) * 0.5, (v0 + v1) * 0.5, (u1 - u0) * 0.5, (v1 - v0) * 0.5, LAWN, z=0.35)
    for (u0, u1, v0, v1, col) in paths:
        a.ground_diamond((u0 + u1) * 0.5, (v0 + v1) * 0.5, (u1 - u0) * 0.5, (v1 - v0) * 0.5, col, z=0.4)


def _rumah_a(a, variant):
    v = variant % 3
    roof = (TERRA, SAGE, CHARCOAL)[v]
    wall = (IVORY, CREAM, STONE)[v]
    accent = (TEAL, TERRA, WOOD)[v]
    shut = (TEAL, ROSE, JADE_WALL)[v]
    step_col = GREIGE

    if v == 0:
        _house_base(a, lawns=((-48, -12, 25, 48), (27, 48, -44, 12), (27, 48, 27, 48)),
                    paths=((1, 15, 36, 49, PAVE_COOL[0]),))
        U0, U1, V0, V1 = -42, 24, -42, 20
        a.ground_diamond((U1 + 7), -12, 7, 42, (204, 190, 190), z=.15)  # soft cast shade
        a.box(U0, U1, V0, V1, 0, 44, wall)
        a.poly([(U0, V1 + .2, 0), (U1, V1 + .2, 0), (U1, V1 + .2, 8), (U0, V1 + .2, 8)], GREIGE[1])
        a.poly([(U1 + .2, V0, 0), (U1 + .2, V1, 0), (U1 + .2, V1, 8), (U1 + .2, V0, 8)], shade(GREIGE[0], 0.9))
        a.line([(U0, V1 + .2, 8), (U1, V1 + .2, 8)], mix(GREIGE[1], (255, 255, 255), 0.3), 0.7)
        _win_l(a, V1, -36, -18, 13, 29, frame=STONE[2], shutters=shut, warm=False, night=True)
        _door_left(a, V1, 1, 13, 4, 28, pal=accent, frame=STONE[2], arched=True)
        _win_r(a, U1, -36, -22, 13, 29, frame=STONE[1], shutters=shut, warm=True)
        _win_r(a, U1, -12, 2, 13, 29, frame=STONE[1], shutters=shut, warm=False)
        # low garden walls + gate posts
        _garden_wall(a, -10, -1.5, 48.5, 51.5)
        _garden_wall(a, 17.5, 48.5, 48.5, 51.5)
        _garden_wall(a, 48.5, 51.5, -34, 48.5)
        _garden_wall(a, -1.5, 1.0, 47.5, 52.0, h=13.0, cap=TERRA)
        _garden_wall(a, 15.0, 17.5, 47.5, 52.0, h=13.0, cap=TERRA)
        # porch floor, steps, posts
        a.box(-8, 22, 20, 34, 0, 4, STONE)
        a.box(-7, 21, 34, 37, 0, 2.6, step_col)
        a.box(-6, 20, 37, 39.5, 0, 1.2, step_col)
        a.box(-6.6, -4.2, 31.8, 34.0, 4, 30, CREAM)
        a.box(19.8, 22.2, 31.8, 34.0, 4, 30, CREAM)
        a.box(-8, 23, 31.6, 34.2, 29.2, 31.8, CREAM)
        a.flower_pot(-3.0, 35.4, 3.0, 3.0, TERRA, SUNFLOWER)
        a.flower_pot(19.0, 35.4, 3.0, 3.0, TERRA, SUNFLOWER)
        # chimney behind the roof plane
        a.box(-35, -28, -30, -23, 56, 88, CREAM)
        a.box(-36.4, -26.6, -31.4, -21.6, 88, 91.5, TERRA)
        a.hip_roof(-9, 23, 20, 37, 31, 39, 2.6, roof, ridge='u')
        a.hip_roof(U0, U1, V0, V1, 44, 78, 5.5, roof, ridge='u')
        # garden detail
        a.tree(-45, 40, 0, h=20, r=12.5, pal=LEAF, bloom=PINK_BLOOM, shadow_col=(196, 184, 196))
        a.bush(31, 43, 0, 6.0, LEAF, SUNFLOWER)
        a.bush(42, 31, 0, 5.5, LEAF_DEEP)
        a.bush(43, 40, 0, 5.2, LEAF)
        a.bush(-7.5, 47, 0, 4.3, LEAF_SUN, SUNFLOWER)
        _lamp_post(a, 1.0, 51.0, 0, 25, WOOD_DARK)
        return

    if v == 1:
        _house_base(a, lawns=((-44, 8, 27, 48), (26, 48, 28, 48), (36, 48, -40, -14)),
                    paths=((34, 49, 1, 16, PAVE_COOL[0]),))
        U0, U1, V0, V1 = -42, 20, -42, 24
        a.ground_diamond(U1 + 6, 10, 6, 38, (204, 190, 190), z=.15)
        a.box(U0, U1, V0, V1, 0, 44, wall)
        a.poly([(U0, V1 + .2, 0), (U1, V1 + .2, 0), (U1, V1 + .2, 8), (U0, V1 + .2, 8)], GREIGE[1])
        a.poly([(U1 + .2, V0, 0), (U1 + .2, V1, 0), (U1 + .2, V1, 8), (U1 + .2, V0, 8)], shade(GREIGE[0], 0.9))
        a.line([(U0, V1 + .2, 8), (U1, V1 + .2, 8)], mix(GREIGE[1], (255, 255, 255), 0.3), 0.7)
        _win_l(a, V1, -35, -19, 13, 29, frame=STONE[2], shutters=shut, warm=True)
        _win_l(a, V1, -12, 2, 13, 29, frame=STONE[2], shutters=shut, warm=False)
        _door_right(a, U1, 0, 12, 4, 28, pal=accent, frame=STONE[1])
        _win_r(a, U1, -32, -16, 13, 29, frame=STONE[1], shutters=shut, warm=False)
        _win_r(a, U1, -13, -2, 24, 34, frame=STONE[1], shutters=shut, warm=True)
        # garden walls with gate on the right edge
        _garden_wall(a, 48.5, 51.5, -38, -3.5)
        _garden_wall(a, 48.5, 51.5, 18.5, 51.5)
        _garden_wall(a, -14, 48.5, 48.5, 51.5)
        _garden_wall(a, 47.5, 52.0, -3.5, -1.0, h=13.0, cap=TERRA)
        _garden_wall(a, 47.5, 52.0, 16.0, 18.5, h=13.0, cap=TERRA)
        # porch on the shaded +u side
        a.box(20, 34, -10, 22, 0, 4, STONE)
        a.box(34, 37, -9, 21, 0, 2.6, step_col)
        a.box(37, 39.5, -8, 20, 0, 1.2, step_col)
        a.box(32.0, 34.2, -8.4, -6.0, 4, 31, CREAM)
        a.box(32.0, 34.2, 18.0, 20.4, 4, 31, CREAM)
        a.box(31.8, 34.4, -10, 23, 30, 32.4, CREAM)
        a.flower_pot(35.2, -2.0, 3.0, 3.0, TERRA, SUNFLOWER)
        a.flower_pot(35.2, 16.0, 3.0, 3.0, TERRA, SUNFLOWER)
        a.hip_roof(20, 34, -12, 24, 32, 39.5, 2.6, roof, ridge='v')
        a.hip_roof(U0, U1, V0, V1, 44, 76, 5.5, roof, ridge='v', inset=13.0)
        a.palm(42, -28, 0, h=46, r=15, lean=0.4)
        a.bush(41, 40, 0, 6.0, LEAF, SUNFLOWER)
        a.bush(30, 43, 0, 5.0, LEAF_DEEP)
        a.bush(-8, 43, 0, 5.2, LEAF, PINK_BLOOM)
        a.tree(-34, 40, 0, h=18, r=10.5, pal=LEAF_DEEP, bloom=None, shadow_col=(196, 184, 196))
        _lamp_post(a, 49.5, 17.0, 0, 25, WOOD_DARK, arm=0)
        return

    # variant 2: mixed-height charcoal roofs, stone walls, timber pergola porch
    _house_base(a, lawns=((-46, -14, 24, 48), (28, 48, 26, 48), (27, 48, -42, 2)),
                paths=((2, 15, 35, 49, PAVE_COOL[0]),))
    # tall back-left block
    a.box(-42, -2, -42, -6, 0, 58, wall)
    a.poly([(-42, -5.8, 0), (-2, -5.8, 0), (-2, -5.8, 8), (-42, -5.8, 8)], GREIGE[1])
    _win_l(a, -6, -36, -26, 12, 28, frame=STONE[2], shutters=shut, warm=False)
    _win_l(a, -6, -23, -13, 12, 28, frame=STONE[2], shutters=shut, warm=True)
    _win_l(a, -6, -36, -26, 38, 52, frame=STONE[2], shutters=shut, warm=True)
    _win_l(a, -6, -23, -13, 38, 52, frame=STONE[2], shutters=shut, warm=False)
    a.box(-39, -30, -20, -12, 58, 74, CREAM)
    a.hip_roof(-42, -2, -42, -6, 58, 86, 5.0, roof, ridge='u', inset=11.0)
    # low front wing
    a.box(-10, 24, -14, 18, 0, 38, wall)
    a.poly([(-10, 18.2, 0), (24, 18.2, 0), (24, 18.2, 8), (-10, 18.2, 8)], GREIGE[1])
    a.poly([(24.2, -14, 0), (24.2, 18, 0), (24.2, 18, 8), (24.2, -14, 8)], shade(GREIGE[0], 0.9))
    _win_l(a, 18, -7, -0.5, 12, 26, frame=STONE[2], shutters=shut, warm=False)
    _door_left(a, 18, 3, 15, 4, 27, pal=accent, frame=STONE[2])
    _win_r(a, 24, -9, 4, 12, 26, frame=STONE[1], shutters=shut, warm=True)
    a.hip_roof(-10, 24, -14, 18, 38, 54, 4.5, roof, ridge='v', inset=10.0)
    # timber pergola porch
    a.box(-8, 22, 18, 32, 0, 4, STONE)
    a.box(-7, 21, 32, 35, 0, 2.6, step_col)
    a.box(-6, 20, 35, 37.5, 0, 1.2, step_col)
    for pu in (-6.0, 19.8):
        a.box(pu, pu + 2.4, 29.6, 32.0, 4, 35, WOOD)
    for pv in (16.0, 21.0, 26.0, 31.8):
        a.box(-8.5, 23.0, pv, pv + 2.2, 34.2, 36.2, WOOD_DARK)
    a.box(-9.0, 23.5, 29.4, 32.4, 35.8, 37.6, WOOD)
    a.bush(-6.5, 31.5, 21.0, 5.4, LEAF, PINK_BLOOM)
    a.bush(20.0, 31.0, 17.0, 5.0, LEAF_DEEP, SUNFLOWER)
    a.bush(-5, 30.5, 10.0, 4.2, LEAF_SUN)
    # garden walls + entrance
    _garden_wall(a, -8, 0.5, 48.5, 51.5)
    _garden_wall(a, 16.5, 48.5, 48.5, 51.5)
    _garden_wall(a, 48.5, 51.5, -36, 48.5)
    _garden_wall(a, 0.5, 3.0, 47.5, 52.0, h=13.0, cap=TERRA)
    _garden_wall(a, 14.0, 16.5, 47.5, 52.0, h=13.0, cap=TERRA)
    a.tree(-44, 40, 0, h=22, r=12, pal=LEAF, bloom=SUNFLOWER, shadow_col=(196, 184, 196))
    a.palm(43, -25, 0, h=42, r=14, lean=-0.3)
    a.bush(34, 43, 0, 5.8, LEAF, PINK_BLOOM)
    a.bush(44, 34, 0, 5.2, LEAF_DEEP)
    _lamp_post(a, 16.0, 51.0, 0, 25, WOOD_DARK)



def _rumah_b(a, variant):
    """Two-storey sage-roofed townhouse with upper balcony and garden wall."""
    v = variant % 3
    roof = (SAGE, TERRA, CHARCOAL)[v]
    wall = (IVORY, CREAM, STONE)[v]
    accent = (JADE_WALL, TEAL, WOOD)[v]
    shut = (TEAL, ROSE, JADE_WALL)[v]
    floors = (2, 2, 3)[v]
    top = 76 if floors == 2 else 104

    _house_base(a, lawns=((-50, -14, 30, 48), (24, 48, 4, 26), (30, 48, 34, 48)),
                paths=((-12, 2, 30, 49, PAVE_COOL[0]), (2, 34, 21, 28, PAVE_COOL[0])))
    U0, U1, V0, V1 = -40, 20, -40, 14
    # main two-storey block
    a.box(U0, U1, V0, V1, 0, top, wall)
    a.poly([(U0, V1 + .2, 0), (U1, V1 + .2, 0), (U1, V1 + .2, 12), (U0, V1 + .2, 12)], accent[1])
    a.poly([(U1 + .2, V0, 0), (U1 + .2, V1, 0), (U1 + .2, V1, 12), (U1 + .2, V0, 12)], accent[0])
    a.line([(U0, V1 + .25, 12), (U1, V1 + .25, 12)], accent[2], 0.9)
    a.line([(U1 + .25, V0, 12), (U1 + .25, V1, 12)], accent[3], 0.9)
    # upper floor band divider
    zf = 42
    a.poly([(U0, V1 + .25, zf - 1.4), (U1, V1 + .25, zf - 1.4), (U1, V1 + .25, zf + 1.8), (U0, V1 + .25, zf + 1.8)], STONE[2])
    a.poly([(U1 + .25, V0, zf - 1.4), (U1 + .25, V1, zf - 1.4), (U1 + .25, V1, zf + 1.8), (U1 + .25, V0, zf + 1.8)], STONE[1])

    if v == 0:
        # ground floor + front single-storey wing with terrace
        _door_left(a, V1, -6, 6, 4, 30, pal=TEAL, frame=STONE[2], arched=True)
        _win_l(a, V1, -33, -16, 14, 32, frame=STONE[2], shutters=shut, warm=True)
        _win_l(a, V1, 10, 17, 14, 32, frame=STONE[2], shutters=shut, warm=False)
        _win_r(a, U1, -34, -18, 14, 32, frame=STONE[1], shutters=shut, warm=False)
        _win_r(a, U1, -10, 6, 14, 32, frame=STONE[1], shutters=shut, warm=True)
        # upper floor: balcony + french windows
        _win_l(a, V1, -34, -18, zf + 10, top - 7, frame=STONE[2], shutters=shut, warm=True)
        _door_left(a, V1, -6, 6, zf + 5, top - 5, pal=TEAL, frame=STONE[2])
        _win_r(a, U1, -32, -16, zf + 10, top - 7, frame=STONE[1], shutters=shut, warm=False)
        _win_r(a, U1, -8, 8, zf + 10, top - 7, frame=STONE[1], shutters=shut, warm=True)
        # upper balcony on +v face
        a.box(-12, 12, V1, V1 + 9.5, zf - 1.0, zf + 2.4, STONE)
        a.rail_left(V1 + 9.5, -12, 12, zf + 2.4, h=10.0, glass=(GLASS[1], GLASS[2]), slab=True)
        a.planter(-11, -3, V1 + 4.5, V1 + 8.5, zf + 2.4, 4.5, TERRA, LEAF, SUNFLOWER)
        a.flower_pot(8.5, V1 + 6.0, zf + 2.4, 2.6, TERRA, PINK_BLOOM)
        # jade vertical fin on front corner
        a.box(U1 - 1.5, U1 + 2.0, V1 - 2.0, V1 + 2.0, 12, top - 2, JADE_WALL)
        # low wing (kitchen / garage) on right with roof terrace
        a.box(U1, 40, -34, 6, 0, 40, wall)
        a.poly([(U1, 6.2, 0), (40, 6.2, 0), (40, 6.2, 10), (U1, 6.2, 10)], accent[1])
        a.box(U1 - 1.2, 41.2, -35.2, 7.2, 40, 42.4, STONE)
        a.ground_diamond(33, -14, 5.5, 17, LAWN[0], z=42.7)
        a.bush(35, -25, 42.4, 5.0, LEAF, SUNFLOWER)
        a.bush(37, -12, 42.4, 4.6, LEAF_DEEP)
        a.flower_pot(33, -2, 42.4, 2.8, TERRA, SUNFLOWER)
        _win_r(a, 40, -28, -12, 12, 28, frame=STONE[1], shutters=shut, warm=True)
        # front porch canopy over main door
        a.box(-10, 10, V1, V1 + 9.5, 31.5, 34.2, STONE)
        a.box(-9.0, -6.8, V1 + 7.2, V1 + 9.4, 4, 31.5, CREAM)
        a.box(6.8, 9.0, V1 + 7.2, V1 + 9.4, 4, 31.5, CREAM)
        a.box(-9, 10, V1 + 6.8, V1 + 9.6, 0, 4, STONE)
        a.box(-8, 9, V1 + 9.6, V1 + 12.2, 0, 2.4, GREIGE)
        # sage hip roof on main block, gable accent over low wing
        a.hip_roof(U0, U1, V0, V1, top, top + 28, 5.5, roof, ridge='u', inset=13.0)
        a.hip_roof(U1, 40, -34, 6, 42.4, 54.0, 3.0, roof, ridge='v', inset=8.0)
        # site: walls, gate, planting
        _garden_wall(a, -12, -2, 47.5, 51.0)
        _garden_wall(a, 2, 48, 47.5, 51.0)
        _garden_wall(a, 48, 51.5, -8, 47.5)
        _garden_wall(a, -2, 0.4, 46.5, 51.5, h=13.5, cap=TERRA)
        _garden_wall(a, 1.6, 4.0, 46.5, 51.5, h=13.5, cap=TERRA)
        a.palm(-47, 38, 0, h=54, r=16, lean=0.4)
        a.tree(40, 30, 0, h=20, r=11.5, pal=LEAF, bloom=PINK_BLOOM, shadow_col=(196, 186, 192))
        a.bush(-20, 42, 0, 5.6, LEAF, SUNFLOWER)
        a.bush(14, 43, 0, 5.0, LEAF_DEEP)
        _lamp_post(a, 4.0, 50.5, 0, 27, WOOD_DARK, arm=0)
        return

    if v == 1:
        # terracotta roof, cream walls, front wing with big arched porch
        _win_l(a, V1, -33, -16, 14, 32, frame=STONE[2], shutters=shut, warm=False)
        _win_r(a, U1, -34, -18, 14, 32, frame=STONE[1], shutters=shut, warm=True)
        _win_r(a, U1, -10, 6, 14, 32, frame=STONE[1], shutters=shut, warm=False)
        _win_l(a, V1, -34, -18, zf + 10, top - 7, frame=STONE[2], shutters=shut, warm=True)
        _win_l(a, V1, -10, 4, zf + 10, top - 7, frame=STONE[2], shutters=shut, warm=False)
        _win_r(a, U1, -32, -16, zf + 10, top - 7, frame=STONE[1], shutters=shut, warm=True)
        _win_r(a, U1, -8, 8, zf + 10, top - 7, frame=STONE[1], shutters=shut, warm=False)
        # corner balcony wrapping +u face with slim awning
        a.box(U1, U1 + 10, -18, 6, zf - 1.0, zf + 2.4, STONE)
        a.rail_right(U1 + 10, -18, 6, zf + 2.4, h=10.0, slab=True)
        a.planter(U1 + 3.0, U1 + 7.0, -15, 3, zf + 2.4, 4.5, TERRA, LEAF, SUNFLOWER)
        a.flower_pot(U1 + 4.5, -16.5, zf + 2.4, 2.6, TERRA, PINK_BLOOM)
        # single-storey front kitchen wing on +v face (extends left)
        a.box(-8, 34, V1, 32, 0, 38, wall)
        a.box(-9.2, 35.2, V1 - 1.2, 33.2, 38, 40.4, STONE)
        a.ground_diamond(13, 23, 18, 7, LAWN[0], z=40.7)
        a.bush(2, 23, 40.4, 4.6, LEAF)
        a.bush(24, 22, 40.4, 4.4, LEAF_DEEP, SUNFLOWER)
        _win_l(a, 32, 18, 30, 12, 28, frame=STONE[2], shutters=shut, warm=True)
        _door_left(a, 32, 2, 15, 4, 30, pal=ROSE, frame=STONE[2], arched=True)
        a.awning_left(-1, 17, V1 + .4, 10.5 + V1, 36, 30, SAGE[0], IVORY[0], stripes=5, valance=3.4, support=WOOD_DARK)
        # hip roof over wing
        a.hip_roof(-8, 34, V1, 32, 40.4, 53.0, 3.2, roof, ridge='u', inset=10.0)
        a.hip_roof(U0, U1, V0, V1, top, top + 27, 5.5, roof, ridge='u', inset=13.0)
        # octagonal-ish corner turret finial on the roof corner
        _garden_wall(a, 34, 48, 47.5, 51.0)
        _garden_wall(a, 48, 51.5, 14, 48.0)
        _garden_wall(a, 48, 51.5, -36, 2)
        a.tree(-42, 38, 0, h=24, r=13, pal=LEAF, bloom=PINK_BLOOM, shadow_col=(196, 186, 192))
        a.palm(44, -24, 0, h=48, r=15, lean=0.3)
        a.bush(30, 43, 0, 5.6, LEAF, PINK_BLOOM)
        a.bush(44, 42, 0, 5.4, LEAF_DEEP)
        a.flower_pot(24, 35.5, 0, 3.2, TERRA, SUNFLOWER)
        return

    # variant 2: three-storey charcoal-roof townhouse with stacked balconies
    z2 = 76
    _door_left(a, V1, -4, 8, 4, 30, pal=WOOD, frame=STONE[2])
    _win_l(a, V1, -33, -16, 14, 32, frame=STONE[2], shutters=shut, warm=False)
    _win_l(a, V1, 11, 17, 14, 32, frame=STONE[2], shutters=shut, warm=True)
    _win_r(a, U1, -34, -18, 14, 32, frame=STONE[1], shutters=shut, warm=True)
    _win_r(a, U1, -10, 6, 14, 32, frame=STONE[1], shutters=shut, warm=False)
    for lvl, zz in enumerate((zf, z2)):
        _win_l(a, V1, -34, -18, zz + 10, zz + 28, frame=STONE[2], shutters=shut, warm=(lvl == 0))
        _door_left(a, V1, -6, 6, zz + 5, zz + 28, pal=TEAL, frame=STONE[2])
        _win_r(a, U1, -32, -16, zz + 10, zz + 28, frame=STONE[1], shutters=shut, warm=(lvl == 1))
        _win_r(a, U1, -8, 8, zz + 10, zz + 28, frame=STONE[1], shutters=shut, warm=False)
        a.box(-12, 12, V1, V1 + 9.5, zz - 1.0, zz + 2.4, STONE)
        a.rail_left(V1 + 9.5, -12, 12, zz + 2.4, h=10.0, glass=(GLASS[1], GLASS[2]), slab=True)
        a.planter(-11, -3, V1 + 4.5, V1 + 8.5, zz + 2.4, 4.5, TERRA, LEAF, SUNFLOWER if lvl == 0 else PINK_BLOOM)
        a.flower_pot(8.5, V1 + 6.0, zz + 2.4, 2.6, TERRA, SUNFLOWER)
        # small right-side juliet balcony
        a.box(U1, U1 + 6.0, -8, 8, zz - 0.8, zz + 2.0, STONE)
        a.rail_right(U1 + 6.0, -8, 8, zz + 2.0, h=8.5, slab=True)
    # rooftop room + charcoal roof
    a.box(-30, 2, -32, -4, top, top + 22, wall)
    a.win_left(-4 + .2, -24, -14, top + 6, top + 17, warm=True, night=True, frame=STONE[2])
    a.hip_roof(-40, 20, -40, 14, top, top + 27, 5.5, roof, ridge='u', inset=14.0)
    a.hip_roof(-33, 5, -35, -1, top + 22, top + 38, 3.2, roof, ridge='v', inset=7.0)
    # garden walls and planting
    _garden_wall(a, -12, -2, 47.5, 51.0)
    _garden_wall(a, 2, 48, 47.5, 51.0)
    _garden_wall(a, 48, 51.5, -4, 47.5)
    _garden_wall(a, -2, 0.4, 46.5, 51.5, h=13.5, cap=TERRA)
    _garden_wall(a, 1.6, 4.0, 46.5, 51.5, h=13.5, cap=TERRA)
    a.palm(-47, 38, 0, h=56, r=16, lean=0.4)
    a.tree(41, 31, 0, h=21, r=12, pal=LEAF, bloom=PINK_BLOOM, shadow_col=(196, 186, 192))
    a.bush(-20, 43, 0, 5.6, LEAF, SUNFLOWER)
    a.bush(15, 43, 0, 5.0, LEAF_DEEP)
    a.bush(44, 42, 0, 5.0, LEAF)
    _lamp_post(a, 4.0, 50.5, 0, 27, WOOD_DARK)


def _rumah_c(a, variant):
    """Split-level charcoal-roof house with L-wing, timber porch and garden."""
    v = variant % 3
    roof = (CHARCOAL, TERRA, SAGE)[v]
    wall = (STONE, IVORY, CREAM)[v]
    accent = (WOOD, TEAL, JADE_WALL)[v]
    shut = (JADE_WALL, TERRA, TEAL)[v]

    _house_base(a, lawns=((-48, 4, 24, 48), (16, 48, 18, 48), (26, 48, -22, 8)),
                paths=((4, 18, 32, 49, PAVE_COOL[0]),))
    if v == 0:
        # tall back block (charcoal hip roof)
        a.box(-44, 4, -44, 2, 0, 66, wall)
        a.poly([(-44, 2.2, 0), (4, 2.2, 0), (4, 2.2, 10), (-44, 2.2, 10)], accent[1])
        a.poly([(4.2, -44, 0), (4.2, 2, 0), (4.2, 2, 10), (4.2, -44, 10)], accent[0])
        _win_l(a, 2, -38, -24, 14, 32, frame=STONE[2], shutters=shut, warm=True)
        _win_l(a, 2, -20, -6, 14, 32, frame=STONE[2], shutters=shut, warm=False)
        _win_l(a, 2, -38, -24, 42, 58, frame=STONE[2], shutters=shut, warm=False)
        _win_l(a, 2, -20, -6, 42, 58, frame=STONE[2], shutters=shut, warm=True)
        _win_r(a, 4, -38, -22, 14, 32, frame=STONE[1], shutters=shut, warm=True)
        _win_r(a, 4, -38, -22, 42, 58, frame=STONE[1], shutters=shut, warm=False)
        # small roof dormer/chimney behind
        a.box(-38, -30, -34, -26, 66, 88, CREAM)
        a.box(-39.4, -28.6, -35.4, -24.6, 88, 91, roof)
        a.hip_roof(-44, 4, -44, 2, 66, 96, 5.5, roof, ridge='u', inset=13.0)
        # lower front wing with steep gable toward +v
        a.box(-12, 36, 2, 34, 0, 38, wall)
        a.poly([(-12, 34.2, 0), (36, 34.2, 0), (36, 34.2, 8), (-12, 34.2, 8)], GREIGE[1])
        a.poly([(36.2, 2, 0), (36.2, 34, 0), (36.2, 34, 8), (36.2, 2, 8)], shade(GREIGE[0], 0.9))
        _win_l(a, 34, -9, 4, 12, 28, frame=STONE[2], shutters=shut, warm=True)
        _door_left(a, 34, 14, 26, 4, 28, pal=accent, frame=STONE[2])
        _win_r(a, 36, 6, 22, 12, 28, frame=STONE[1], shutters=shut, warm=True)
        # gable wall triangle toward +v with teal glazing + timber band
        a.gable_roof(-12, 36, 2, 34, 38, 64, 5.0, roof, ridge='v', gable_pal=wall,
                    gable_band=accent[1], attic_win=None)
        # attic window in gable (manual)
        a.arch_left(34.3, 6.5, 17.5, 43, 53, GLASS[1], trim=accent[0], trim_w=2.0, inner=None, glass_hi=GLASS[2], night_lit=True)
        a.line([(6.5, 34.4, 43), (17.5, 34.4, 43)], accent[0], 1.4)
        # timber porch on +v of wing
        a.box(10, 30, 34, 44, 0, 4, STONE)
        a.box(11, 29, 44, 46.5, 0, 2.6, GREIGE)
        a.box(13, 15.2, 41.5, 43.8, 4, 31, WOOD)
        a.box(26.8, 29.0, 41.5, 43.8, 4, 31, WOOD)
        for pv in (35.5, 39.5, 43.5):
            a.box(9.5, 30.5, pv, pv + 2.0, 30.2, 32.2, WOOD_DARK)
        a.box(8.8, 31.2, 42.6, 44.6, 31.8, 33.6, WOOD)
        a.bush(29.2, 43.0, 18.0, 4.6, LEAF, SUNFLOWER)
        # garden walls
        _garden_wall(a, 3, 12, 47.5, 51.0)
        _garden_wall(a, 20, 48, 47.5, 51.0)
        _garden_wall(a, 48, 51.5, -28, 48)
        _garden_wall(a, 12, 14.4, 46.5, 51.5, h=13.0, cap=TERRA)
        _garden_wall(a, 17.6, 20.0, 46.5, 51.5, h=13.0, cap=TERRA)
        a.tree(-42, 32, 0, h=25, r=13.5, pal=LEAF_DEEP, bloom=PINK_BLOOM, shadow_col=(194, 186, 192))
        a.palm(42, -20, 0, h=48, r=15, lean=0.35)
        a.bush(30, 42, 0, 6.0, LEAF, SUNFLOWER)
        a.bush(43, 38, 0, 5.2, LEAF_DEEP)
        a.bush(41, 28, 0, 4.8, LEAF)
        _lamp_post(a, 20.0, 50.5, 0, 26, WOOD_DARK)
        return

    if v == 1:
        # terracotta gable ridge along u on tall block; wing on +u side
        a.box(-44, 0, -42, 10, 0, 64, wall)
        a.poly([(-44, 10.2, 0), (0, 10.2, 0), (0, 10.2, 10), (-44, 10.2, 10)], accent[1])
        a.poly([(0.2, -42, 0), (0.2, 10, 0), (0.2, 10, 10), (0.2, -42, 10)], accent[0])
        _win_l(a, 10, -38, -24, 14, 32, frame=STONE[2], shutters=shut, warm=False)
        _win_l(a, 10, -20, -6, 14, 32, frame=STONE[2], shutters=shut, warm=True)
        _win_l(a, 10, -38, -24, 42, 56, frame=STONE[2], shutters=shut, warm=True)
        _win_l(a, 10, -20, -6, 42, 56, frame=STONE[2], shutters=shut, warm=False)
        # gable to +u end (ridge u): triangle + slope
        a.gable_roof(-44, 0, -42, 10, 64, 94, 5.0, roof, ridge='u', gable_pal=wall, gable_band=accent[0])
        a.arch_right(0.3, -22, -10, 69, 80, GLASS_DEEP[1], trim=accent[0], trim_w=2.0, night_lit=True)
        a.line([(0.4, -22, 69), (0.4, -10, 69)], accent[0], 1.4)
        # L wing toward +u with sage lean-to roof
        a.box(0, 38, -4, 34, 0, 36, wall)
        a.poly([(0, 34.2, 0), (38, 34.2, 0), (38, 34.2, 8), (0, 34.2, 8)], GREIGE[1])
        a.poly([(38.2, -4, 0), (38.2, 34, 0), (38.2, 34, 8), (38.2, -4, 8)], shade(GREIGE[0], 0.9))
        _win_l(a, 34, 4, 18, 12, 26, frame=STONE[2], shutters=shut, warm=True)
        _door_left(a, 34, 23, 34, 4, 27, pal=accent, frame=STONE[2], arched=True)
        _win_r(a, 38, 8, 22, 12, 26, frame=STONE[1], shutters=shut, warm=False)
        a.hip_roof(0, 38, -4, 34, 36, 52, 4.0, roof, ridge='u', inset=11.0)
        # porch on +v at wing's left
        a.box(-6, 16, 34, 43, 0, 4, STONE)
        a.box(-5, 15, 43, 45.5, 0, 2.6, GREIGE)
        a.box(-3.4, -1.2, 40.6, 42.8, 4, 30, CREAM)
        a.box(11.2, 13.4, 40.6, 42.8, 4, 30, CREAM)
        a.awning_left(-6, 16, 34.5, 44.0, 33, 28.5, TERRA[0], IVORY[0], stripes=5, valance=3.2, support=WOOD_DARK)
        # curved stepping stones path
        for i, (uu, vv) in enumerate(((5, 45.5), (7.5, 47.5), (11, 48.5))):
            a.poly([(uu - 3, vv - 2.4, .5), (uu + 3, vv - 2.4, .5), (uu + 3, vv + 2.4, .5), (uu - 3, vv + 2.4, .5)], PAVE_COOL[0])
        _garden_wall(a, 18, 48, 47.5, 51.0)
        _garden_wall(a, 48, 51.5, 12, 48)
        _garden_wall(a, 48, 51.5, -28, -2)
        a.palm(-42, 26, 0, h=52, r=16, lean=0.45)
        a.tree(32, 40, 0, h=20, r=11, pal=LEAF, bloom=PINK_BLOOM, shadow_col=(194, 186, 192))
        a.bush(-14, 41, 0, 5.6, LEAF, SUNFLOWER)
        a.bush(42, 41, 0, 5.0, LEAF_DEEP)
        a.bush(42, -16, 0, 5.2, LEAF, SUNFLOWER)
        _lamp_post(a, 17.0, 50.5, 0, 25, WOOD_DARK)
        return

    # variant 2: sage gable roofs, cream walls; two stepped blocks with wraparound porch
    a.box(-44, -2, -42, 6, 0, 60, wall)
    a.poly([(-44, 6.2, 0), (-2, 6.2, 0), (-2, 6.2, 10), (-44, 6.2, 10)], accent[1])
    a.poly([(-1.8, -42, 0), (-1.8, 6, 0), (-1.8, 6, 10), (-1.8, -42, 10)], accent[0])
    _win_l(a, 6, -38, -26, 14, 30, frame=STONE[2], shutters=shut, warm=True)
    _win_l(a, 6, -22, -10, 14, 30, frame=STONE[2], shutters=shut, warm=False)
    _win_l(a, 6, -38, -26, 40, 54, frame=STONE[2], shutters=shut, warm=False)
    _win_l(a, 6, -22, -10, 40, 54, frame=STONE[2], shutters=shut, warm=True)
    a.hip_roof(-44, -2, -42, 6, 60, 86, 5.2, roof, ridge='v', inset=12.0)
    # front lower block with gable end toward +u
    a.box(-14, 34, -12, 30, 0, 38, wall)
    a.poly([(-14, 30.2, 0), (34, 30.2, 0), (34, 30.2, 8), (-14, 30.2, 8)], GREIGE[1])
    a.poly([(34.2, -12, 0), (34.2, 30, 0), (34.2, 30, 8), (34.2, -12, 8)], shade(GREIGE[0], 0.9))
    _win_l(a, 30, -10, 4, 12, 26, frame=STONE[2], shutters=shut, warm=True)
    _win_l(a, 30, 9, 26, 12, 26, frame=STONE[2], shutters=shut, warm=False)
    _win_r(a, 34, -6, 10, 12, 26, frame=STONE[1], shutters=shut, warm=True)
    _door_right(a, 34, 15, 26, 4, 27, pal=accent, frame=STONE[1])
    a.gable_roof(-14, 34, -12, 30, 38, 62, 5.0, roof, ridge='u', gable_pal=wall, gable_band=accent[0])
    a.arch_right(34.2, 1, 11, 43, 52, GLASS_DEEP[1], trim=accent[0], trim_w=1.9, night_lit=True)
    a.line([(34.3, 1, 43), (34.3, 11, 43)], accent[0], 1.3)
    # porch on +u face
    a.box(34, 44, 10, 30, 0, 4, STONE)
    a.box(44, 46.5, 11, 29, 0, 2.6, GREIGE)
    a.box(41.5, 43.8, 11.6, 13.8, 4, 31, CREAM)
    a.box(41.5, 43.8, 26.2, 28.4, 4, 31, CREAM)
    a.box(41.2, 43.8, 9.5, 30.5, 30, 32.6, CREAM)
    a.hip_roof(34, 45, 8, 32, 32, 39, 2.6, roof, ridge='v')
    _garden_wall(a, 8, 22, 47.5, 51.0)
    _garden_wall(a, 30, 48, 47.5, 51.0)
    _garden_wall(a, 48, 51.5, 14, 48)
    _garden_wall(a, 48, 51.5, -26, 2)
    a.tree(-42, 32, 0, h=24, r=13, pal=LEAF, bloom=PINK_BLOOM, shadow_col=(194, 186, 192))
    a.palm(42, -18, 0, h=48, r=15, lean=0.3)
    a.bush(22, 43, 0, 5.4, LEAF, SUNFLOWER)
    a.bush(40, 42, 0, 5.6, LEAF_DEEP)
    a.bush(43, 36, 0, 4.6, LEAF)
    _lamp_post(a, 28.0, 50.5, 0, 26, WOOD_DARK)


def _rumah_d(a, variant):
    """Compact coastal cottage: terracotta gable, porch awning, garden wall."""
    v = variant % 3
    roof = (TERRA, SAGE, CHARCOAL)[v]
    wall = (CREAM, IVORY, STONE)[v]
    accent = (TEAL, WOOD, JADE_WALL)[v]
    shut = (TEAL, TERRA, ROSE)[v]
    _house_base(a, lawns=((-48, -18, 26, 48), (18, 48, 28, 48), (28, 48, -32, 14)),
                paths=((1, 15, 36, 49, PAVE_COOL[0]),))
    U0, U1, V0, V1 = -36, 22, -40, 16
    a.ground_diamond(U1 + 7, -10, 7, 40, (204, 190, 190), z=.15)
    a.box(U0, U1, V0, V1, 0, 42, wall)
    a.poly([(U0, V1 + .2, 0), (U1, V1 + .2, 0), (U1, V1 + .2, 8), (U0, V1 + .2, 8)], accent[1] if v == 2 else GREIGE[1])
    a.poly([(U1 + .2, V0, 0), (U1 + .2, V1, 0), (U1 + .2, V1, 8), (U1 + .2, V0, 8)], accent[0] if v == 2 else shade(GREIGE[0], 0.9))

    if v == 0:
        # gable facing +v with big arched window; small tower pop-up at right
        _win_l(a, V1, -30, -14, 13, 29, frame=STONE[2], shutters=shut, warm=True)
        _win_l(a, V1, -10, -2, 13, 29, frame=STONE[2], shutters=shut, warm=False)
        _door_left(a, V1, 2, 13, 4, 28, pal=accent, frame=STONE[2], arched=True)
        _win_r(a, U1, -34, -19, 13, 29, frame=STONE[1], shutters=shut, warm=False)
        # low pop-up tower (mixed height) on right back
        a.box(U1 - 4, U1 + 6, V0 - 2, V0 + 9, 42, 60, wall)
        a.poly([(U1 - 4, V0 + 9.2, 42), (U1 + 6, V0 + 9.2, 42), (U1 + 6, V0 + 9.2, 52), (U1 - 4, V0 + 9.2, 52)], GLASS[1])
        a.hip_roof(U1 - 4, U1 + 6, V0 - 2, V0 + 9, 60, 68, 2.2, roof, ridge='u', inset=4.5)
        # main gable, ridge along v (gable end sunlit), eave overhang
        a.gable_roof(U0, U1, V0, V1, 42, 70, 5.2, roof, ridge='v', gable_pal=wall, gable_band=accent[0])
        a.arch_left(V1 + .35, -8.5, 1.5, 46, 55, GLASS[1], trim=accent[0], trim_w=2.0, night_lit=True)
        a.line([(-8.5, V1 + .4, 46), (1.5, V1 + .4, 46)], accent[0], 1.3)
        # porch with striped awning + posts
        a.box(-4, 20, 16, 30, 0, 4, STONE)
        a.box(-3, 19, 30, 33, 0, 2.6, GREIGE)
        a.box(-2.6, -0.4, 28.2, 30.4, 4, 30, CREAM)
        a.box(18.4, 20.6, 28.2, 30.4, 4, 30, CREAM)
        a.awning_left(-4, 21, 16.6, 31.5, 34, 29.2, TERRA[0], IVORY[0], stripes=6, valance=3.4, support=WOOD_DARK)
        a.box(-4, 21, 28.0, 30.6, 29.2, 31.4, CREAM)
        a.flower_pot(21.5, 27.5, 0, 3.0, TERRA, SUNFLOWER)
        # garden walls with gap + lantern posts
        _garden_wall(a, -10, 0.0, 47.5, 51.0)
        _garden_wall(a, 16.0, 48, 47.5, 51.0)
        _garden_wall(a, 48, 51.5, -30, 48)
        _garden_wall(a, 0.0, 2.4, 46.5, 51.5, h=13.5, cap=TERRA)
        _garden_wall(a, 13.6, 16.0, 46.5, 51.5, h=13.5, cap=TERRA)
        a.tree(-43, 38, 0, h=21, r=12, pal=LEAF, bloom=SUNFLOWER, shadow_col=(196, 186, 192))
        a.palm(42, -22, 0, h=44, r=14, lean=0.3)
        a.bush(28, 42, 0, 5.6, LEAF, PINK_BLOOM)
        a.bush(42, 34, 0, 5.2, LEAF_DEEP)
        a.bush(-13, 44, 0, 4.4, LEAF_SUN, SUNFLOWER)
        _lamp_post(a, 16.0, 50.5, 0, 26, WOOD_DARK)
        return

    if v == 1:
        # sage gable ridge along u (slope toward +v), L-wing on +u; two heights
        _win_l(a, V1, -30, -15, 13, 29, frame=STONE[2], shutters=shut, warm=False)
        _door_left(a, V1, -6, 6, 4, 28, pal=accent, frame=STONE[2])
        _win_l(a, V1, 10, 17, 13, 29, frame=STONE[2], shutters=shut, warm=True)
        _win_r(a, U1, -34, -18, 13, 29, frame=STONE[1], shutters=shut, warm=True)
        a.gable_roof(U0, U1, V0, V1, 42, 70, 5.2, roof, ridge='u', gable_pal=wall, gable_band=accent[0])
        # side wing toward +u, lower, gable facing +v
        a.box(U1, 42, -8, 30, 0, 34, wall)
        a.poly([(U1, 30.2, 0), (42, 30.2, 0), (42, 30.2, 8), (U1, 30.2, 8)], GREIGE[1])
        a.poly([(42.2, -8, 0), (42.2, 30, 0), (42.2, 30, 8), (42.2, -8, 8)], shade(GREIGE[0], 0.9))
        _win_l(a, 30, 27, 38, 11, 25, frame=STONE[2], shutters=shut, warm=True)
        _win_r(a, 42, 4, 20, 11, 25, frame=STONE[1], shutters=shut, warm=False)
        a.gable_roof(U1, 42, -8, 30, 34, 52, 4.0, roof, ridge='v', gable_pal=wall, gable_band=accent[0])
        # porch with sunflower/ivory awning on +v
        a.box(-10, 12, 16, 30, 0, 4, STONE)
        a.box(-9, 11, 30, 33, 0, 2.6, GREIGE)
        a.box(-8.6, -6.4, 28.2, 30.4, 4, 30, CREAM)
        a.box(9.4, 11.6, 28.2, 30.4, 4, 30, CREAM)
        a.box(-10, 13, 28.0, 30.6, 29.2, 31.4, CREAM)
        a.awning_left(-10, 13, 16.6, 31.5, 34, 29.0, SAGE[0], IVORY[0], stripes=6, valance=3.4, support=WOOD_DARK)
        a.flower_pot(13.5, 27.5, 0, 3.0, TERRA, SUNFLOWER)
        _garden_wall(a, -12, -3, 47.5, 51.0)
        _garden_wall(a, 7, 48, 47.5, 51.0)
        _garden_wall(a, 48, 51.5, 14, 48)
        _garden_wall(a, 48, 51.5, -30, 0)
        _garden_wall(a, -3, -0.6, 46.5, 51.5, h=13.5, cap=TERRA)
        _garden_wall(a, 4.6, 7.0, 46.5, 51.5, h=13.5, cap=TERRA)
        a.tree(-43, 36, 0, h=22, r=12.5, pal=LEAF_DEEP, bloom=PINK_BLOOM, shadow_col=(196, 186, 192))
        a.bush(26, 42, 0, 5.4, LEAF, SUNFLOWER)
        a.bush(42, 40, 0, 5.4, LEAF_DEEP)
        a.palm(43, -22, 0, h=46, r=14, lean=0.3)
        _lamp_post(a, 7.0, 50.5, 0, 26, WOOD_DARK)
        return

    # variant 2: charcoal steep gable, stone cottage with jade base + timber dormer
    _win_l(a, V1, -30, -15, 13, 29, frame=STONE[2], shutters=shut, warm=True)
    _win_l(a, V1, -10, -2, 13, 29, frame=STONE[2], shutters=shut, warm=False)
    _door_left(a, V1, 2, 13, 4, 28, pal=accent, frame=STONE[2])
    _win_r(a, U1, -34, -18, 13, 29, frame=STONE[1], shutters=shut, warm=True)
    _win_r(a, U1, -10, 4, 13, 29, frame=STONE[1], shutters=shut, warm=False)
    # taller rear gable block behind
    a.box(-32, -8, -40, -22, 42, 62, wall)
    a.win_left(-21.8, -28, -18, 48, 58, warm=True, night=True, frame=STONE[2])
    a.gable_roof(-32, -8, -40, -22, 62, 82, 3.6, roof, ridge='u', gable_pal=wall, gable_band=accent[0])
    a.gable_roof(U0, U1, V0, V1, 42, 72, 5.2, roof, ridge='v', gable_pal=wall, gable_band=accent[0])
    a.arch_left(V1 + .35, -8.5, 1.5, 46, 56, GLASS[1], trim=accent[0], trim_w=2.0, night_lit=True)
    a.line([(-8.5, V1 + .4, 46), (1.5, V1 + .4, 46)], accent[0], 1.3)
    # porch pergola with hanging plants
    a.box(-4, 20, 16, 30, 0, 4, STONE)
    a.box(-3, 19, 30, 33, 0, 2.6, GREIGE)
    for pu in (-2.0, 18.0):
        a.box(pu, pu + 2.2, 28.2, 30.4, 4, 33, WOOD)
    for pv in (15.5, 20.5, 25.5, 30.2):
        a.box(-4.4, 20.6, pv, pv + 2.0, 32.2, 34.2, WOOD_DARK)
    a.bush(-0.5, 29.2, 19.5, 4.6, LEAF, PINK_BLOOM)
    a.bush(18.0, 29.2, 16.5, 4.2, LEAF_DEEP, SUNFLOWER)
    _garden_wall(a, -10, 0.0, 47.5, 51.0)
    _garden_wall(a, 16.0, 48, 47.5, 51.0)
    _garden_wall(a, 48, 51.5, -30, 48)
    _garden_wall(a, 0.0, 2.4, 46.5, 51.5, h=13.5, cap=JADE_WALL)
    _garden_wall(a, 13.6, 16.0, 46.5, 51.5, h=13.5, cap=JADE_WALL)
    a.tree(-43, 36, 0, h=22, r=12.5, pal=LEAF, bloom=PINK_BLOOM, shadow_col=(196, 186, 192))
    a.bush(28, 42, 0, 5.6, LEAF, SUNFLOWER)
    a.bush(42, 34, 0, 5.2, LEAF_DEEP)
    a.palm(42, -22, 0, h=42, r=14, lean=-0.2)
    _lamp_post(a, 16.0, 50.5, 0, 26, WOOD_DARK)


# ═════════════════════════════════════════════════════════════════════════════
#  Rooftop furniture helpers
# ═════════════════════════════════════════════════════════════════════════════
def _parapet(a, u0, u1, v0, v1, z, hgt=5.5, pal=STONE, t=2.4):
    a.box(u0 - t, u1 + t, v1 - t * 0.45, v1 + t, z, z + hgt, pal)
    a.box(u1 - t * 0.45, u1 + t, v0 - t, v1 + t, z, z + hgt, pal)
    a.line([(u0 - t, v1 + t, z + hgt + .2), (u1 + t, v1 + t, z + hgt + .2)], mix(pal[2], (255, 255, 255), 0.35), 0.8)
    a.line([(u1 + t, v0 - t, z + hgt + .2), (u1 + t, v1 + t, z + hgt + .2)], mix(pal[2], (255, 255, 255), 0.25), 0.8)


def _pergola(a, u0, u1, v0, v1, z, hgt=13.0, pal=WOOD, slats=None):
    for (pu, pv) in ((u0, v0), (u1 - 1.8, v0), (u0, v1 - 1.8), (u1 - 1.8, v1 - 1.8)):
        a.box(pu, pu + 1.8, pv, pv + 1.8, z, z + hgt, pal)
    a.box(u0 - 1.0, u1 + 1.0, v0 - 1.0, v0 + 1.4, z + hgt, z + hgt + 2.0, pal)
    a.box(u0 - 1.0, u1 + 1.0, v1 - 1.4, v1 + 1.0, z + hgt, z + hgt + 2.0, pal)
    n = slats or max(3, int(round((v1 - v0) / 6.0)))
    for i in range(n):
        pv = v0 + (v1 - v0 - 1.8) * i / max(1, n - 1)
        a.box(u0 - 1.4, u1 + 1.4, pv, pv + 1.8, z + hgt + 2.0, z + hgt + 3.6, WOOD_DARK)


def _tank(a, u, v, z, r=6.5, h=13.0, pal=STONE):
    a.cylinder(u, v, z, r, h, pal, stripes=True)
    a.ellipse2(u - v, (u + v) * 0.5 - z - h, r * 0.3, r * 0.15, WOOD_DARK[1])


def _roof_clutter(a, u0, u1, v0, v1, z, accent, flower, seed=0, perg=True, tank=True, solar=True):
    if solar:
        a.solar_panel(u0, u0 + (u1 - u0) * 0.46, v0, v0 + (v1 - v0) * 0.36, z + 1.2, tilt=4.0)
    if perg:
        pu0, pu1 = u1 - (u1 - u0) * 0.46, u1 - 2.0
        pv0, pv1 = v0 + (v1 - v0) * 0.14, v0 + (v1 - v0) * 0.56
        _pergola(a, pu0, pu1, pv0, pv1, z + 0.8, 12.0)
        a.bush((pu0 + pu1) * 0.5 - 2, (pv0 + pv1) * 0.5, z + 0.8, 4.8, LEAF, flower)
    if tank:
        tx, tv = u0 + (u1 - u0) * 0.72, v1 - (v1 - v0) * 0.28
        _tank(a, tx, tv, z + 0.8, r=5.6, h=12.0)


# ═════════════════════════════════════════════════════════════════════════════
#  Apartemen — mixed-use street-front apartment with stepped balconies
# ═════════════════════════════════════════════════════════════════════════════
def _apartemen(a, variant):
    v = variant % 3
    a.slab_base(pal=PLAZA, edge=6.0, joints=32)
    a.lawn(-63, 62, 15, 15, LAWN, z=0.35)
    a.lawn(62, 62, 15, 15, LAWN_DARK, z=0.35)
    a.lawn(62, -63, 15, 15, LAWN, z=0.35)
    flower = (PINK_BLOOM, SUNFLOWER, SUNFLOWER)[v]

    if v in (0, 1):
        nfl = 5 if v == 0 else 6
        top = 40 + nfl * 30
        accent = TERRA if v == 0 else SAGE
        wall = IVORY if v == 0 else CREAM
        seed = 11 + v * 13
        wf = 1 if v == 0 else 2
        wh = 28
        wing_top = 62 if v == 0 else 90
        U0, U1, V0, V1 = -70, 14, -72, 10
        a.ground_diamond(U1 + 10, -22, 10, 56, (206, 194, 198), z=0.12)
        a.box(U0, U1, V0, V1, 0, top, wall)
        # plinth and ground-floor cornice
        a.poly([(U0, V1 + .25, 0), (U1, V1 + .25, 0), (U1, V1 + .25, 9), (U0, V1 + .25, 9)], accent[1])
        a.poly([(U1 + .25, V0, 0), (U1 + .25, V1, 0), (U1 + .25, V1, 9), (U1 + .25, V0, 9)], accent[0])
        a.poly([(U0, V1 + .25, 35), (U1, V1 + .25, 35), (U1, V1 + .25, 40), (U0, V1 + .25, 40)], STONE[2])
        a.poly([(U1 + .25, V0, 35), (U1 + .25, V1, 35), (U1 + .25, V1, 40), (U1 + .25, V0, 40)], STONE[1])
        # ground-floor arcade on +v
        for i, (ua, ub) in enumerate(((-66, -48), (-42, -24), (-18, 0))):
            a.arch_left(V1 + .3, ua, ub, 4, 21, GLASS[1] if i == 1 else GLASS_DEEP[1],
                        trim=STONE[2], trim_w=2.6, glass_hi=GLASS[0] if i == 1 else GLASS[2],
                        night_lit=(i == 1))
        # glass lobby doors inside the middle arch
        a.win_left(V1 + .36, -34.0, -29.6, 4, 20, warm=True, night=True, frame=WOOD_DARK[1])
        a.win_left(V1 + .36, -28.8, -24.4, 4, 20, warm=True, night=True, frame=WOOD_DARK[1])
        # arcade on +u
        for i, (va, vb) in enumerate(((-68, -50), (-44, -26), (-20, -2))):
            a.arch_right(U1 + .3, va, vb, 4, 21, GLASS_DEEP[1] if i != 2 else GLASS_DEEP[0],
                         trim=STONE[1], trim_w=2.6, night_lit=(i == 2))
        # two awnings over corner shops
        a.awning_left(-68, -46, V1 + .5, V1 + 10.0, 34.5, 28.8, accent[0], IVORY[0], stripes=5, valance=3.4, support=WOOD_DARK)
        a.awning_right(-70, -48, U1 + .5, U1 + 10.0, 33.8, 28.4, accent[0], IVORY[0], stripes=5, valance=3.2, support=WOOD_DARK)
        # lobby canopy
        a.box(-44, -22, V1, V1 + 12.0, 32, 35.5, accent)
        a.box(-43.0, -40.8, V1 + 9.4, V1 + 11.6, 4, 32, CREAM)
        a.box(-25.2, -23.0, V1 + 9.4, V1 + 11.6, 4, 32, CREAM)
        # residential floors
        for fl in range(nfl):
            zb = 40 + fl * 30
            sp = accent[0] if fl % 2 == 0 else STONE[2]
            sp_r = accent[1] if fl % 2 == 0 else STONE[1]
            a.poly([(U0, V1 + .25, zb + .4), (U1, V1 + .25, zb + .4), (U1, V1 + .25, zb + 4.8), (U0, V1 + .25, zb + 4.8)], sp)
            a.poly([(U1 + .25, V0, zb + .4), (U1 + .25, V1, zb + .4), (U1 + .25, V1, zb + 4.8), (U1 + .25, V0, zb + 4.8)], sp_r)
            a.line([(U0, V1 + .3, zb + 4.9), (U1, V1 + .3, zb + 4.9)], mix(sp, (255, 255, 255), 0.35), 0.6)
            a.windows_left(V1 + .22, U0 + 5, U1 - 5, zb + 8, zb + 24.5, 4, 1, seed=seed + fl * 3,
                           mx=2.4, mz=1.8, frame=STONE[2], day_mod=5, night_mod=2)
            a.windows_right(U1 + .22, V0 + 5, V1 - 5, zb + 8, zb + 24.5, 4, 1, seed=seed + 17 + fl * 3,
                            mx=2.4, mz=1.8, frame=STONE[1], day_mod=5, night_mod=2)
        # corner pilaster
        a.box(U1 - 1.0, U1 + 1.9, V1 - 1.0, V1 + 1.9, 9, top, accent)
        # vertical jade garden on the sunlit face
        ju0, ju1 = (-2.0, 11.0) if v == 0 else (-3.0, 11.5)
        a.poly([(ju0, V1 + .35, 45), (ju1, V1 + .35, 45), (ju1, V1 + .35, top - 7), (ju0, V1 + .35, top - 7)], JADE_DEEP[1])
        a.line([(ju0, V1 + .4, 45), (ju0, V1 + .4, top - 7)], STONE[2], 1.0)
        a.line([(ju1, V1 + .4, 45), (ju1, V1 + .4, top - 7)], STONE[2], 1.0)
        cols_u = (ju0 + 3.2, (ju0 + ju1) * 0.5, ju1 - 3.0)
        for iz, zz in enumerate(range(48, top - 10, 11)):
            for iu, uu in enumerate(cols_u):
                pl = (LEAF, LEAF_DEEP, LEAF_SUN)[(iz + iu) % 3]
                a.bush(uu, V1 + 1.8, zz + (2.5 if (iz + iu) % 2 else 0), r=4.3 if iu != 1 else 4.9,
                       pal=pl, bloom=flower if (iz * 2 + iu) % 4 == 0 else None)
        # stepped balconies on the shaded +u face
        combos = ([0, 2], [1, 3], [0, 3], [1, 2], [2, 3], [0, 1])
        for fl in range(nfl):
            zb = 40 + fl * 30
            for ci in combos[(fl + v) % len(combos)]:
                va = V0 + ci * (V1 - V0) / 4.0 + 2.2
                vb = V0 + (ci + 1) * (V1 - V0) / 4.0 - 2.2
                a.box(U1, U1 + 8.6, va, vb, zb + 3.2, zb + 6.2, STONE)
                a.rail_right(U1 + 8.6, va, vb, zb + 6.2, h=8.4, slab=True)
                a.box(U1 + 5.0, U1 + 8.6, va + 2.0, vb - 2.0, zb + 6.2, zb + 8.7, CREAM)
                wspan = (vb - va) - 7.0
                a.bush(U1 + 6.8, va + 3.5, zb + 8.7, r=4.0, pal=LEAF, bloom=flower)
                if wspan > 5:
                    a.bush(U1 + 6.8, va + 3.5 + wspan, zb + 8.7, r=3.6, pal=LEAF_DEEP)
        # main roof garden
        _parapet(a, U0, U1, V0, V1, top, 6.0, accent)
        a.poly([(U0 + 2.5, V0 + 2.5, top + .2), (U1 - 2.5, V0 + 2.5, top + .2),
                (U1 - 2.5, V1 - 2.5, top + .2), (U0 + 2.5, V1 - 2.5, top + .2)], GREIGE[2])
        p_u0, p_u1, p_v0, p_v1 = U0 + 8, U0 + 38, V0 + 8, V0 + 34
        a.box(p_u0, p_u1, p_v0, p_v1, top, top + 24, wall)
        a.windows_left(p_v1 + .1, p_u0 + 5, p_u1 - 5, top + 7, top + 19, 2, 1, seed=seed + 41, mx=2.0, mz=2.0,
                       frame=STONE[2], day_mod=4, night_mod=2)
        a.windows_right(p_u1 + .1, p_v0 + 5, p_v1 - 5, top + 7, top + 19, 2, 1, seed=seed + 43, mx=2.0, mz=2.0,
                        frame=STONE[1], day_mod=4, night_mod=2)
        a.box(p_u0 - 1.2, p_u1 + 1.2, p_v0 - 1.2, p_v1 + 1.2, top + 24, top + 27, accent)
        a.solar_panel(U0 + 46, U0 + 68, V0 + 8, V0 + 24, top + 1.2, tilt=4)
        _pergola(a, -25, -2, -28, -8, top + 1.0, 12.5)
        a.bush(-21, -17, top + 1.0, 5.0, LEAF, flower)
        a.bush(-9, -22, top + 1.0, 4.6, LEAF_DEEP)
        _tank(a, U0 + 61, V0 + 36, top + 1.0, r=6.6, h=13.0)
        a.planter(U0 + 4, U1 - 8, V1 - 5.2, V1 - 2.2, top, hgt=4.0, pal=CREAM, hedge=LEAF, bloom=flower, z_gap=1.4)

        # stepped front wing with roof terrace
        WU0, WU1, WV0, WV1 = 6, 64, 4, 60
        a.box(WU0, WU1, WV0, WV1, 0, wing_top, wall)
        a.poly([(WU0, WV1 + .25, 0), (WU1, WV1 + .25, 0), (WU1, WV1 + .25, 8), (WU0, WV1 + .25, 8)], accent[1])
        a.poly([(WU1 + .25, WV0, 0), (WU1 + .25, WV1, 0), (WU1 + .25, WV1, 8), (WU1 + .25, WV0, 8)], accent[0])
        a.poly([(WU0, WV1 + .25, 30), (WU1, WV1 + .25, 30), (WU1, WV1 + .25, 34), (WU0, WV1 + .25, 34)], STONE[2])
        a.poly([(WU1 + .25, WV0, 30), (WU1 + .25, WV1, 30), (WU1 + .25, WV1, 34), (WU1 + .25, WV0, 34)], STONE[1])
        # wing ground floor shops
        a.win_left(WV1 + .22, 12, 28, 6, 25, warm=False, night=True, frame=STONE[2])
        a.win_left(WV1 + .22, 32, 48, 6, 25, warm=True, night=True, frame=STONE[2])
        _door_left(a, WV1, 51, 60, 4, 27, pal=TEAL, frame=STONE[2])
        a.awning_left(10, 31, WV1 + .5, WV1 + 9.6, 32, 26.4, accent[0], IVORY[0], stripes=5, valance=3.4, support=WOOD_DARK)
        a.win_right(WU1 + .22, 10, 28, 6, 25, warm=True, night=True, frame=STONE[1])
        _door_right(a, WU1, 32, 43, 4, 27, pal=TEAL, frame=STONE[1])
        a.win_right(WU1 + .22, 46, 57, 6, 25, warm=False, night=True, frame=STONE[1])
        a.awning_right(8, 30, WU1 + .5, WU1 + 9.6, 31, 26.0, accent[0], IVORY[0], stripes=5, valance=3.2, support=WOOD_DARK)
        # wing upper floors
        for lv in range(wf):
            zb = 32 + lv * wh
            sp = accent[0] if lv % 2 == 0 else STONE[2]
            sp_r = accent[1] if lv % 2 == 0 else STONE[1]
            a.poly([(WU0, WV1 + .25, zb + .4), (WU1, WV1 + .25, zb + .4), (WU1, WV1 + .25, zb + 4.4), (WU0, WV1 + .25, zb + 4.4)], sp)
            a.poly([(WU1 + .25, WV0, zb + .4), (WU1 + .25, WV1, zb + .4), (WU1 + .25, WV1, zb + 4.4), (WU1 + .25, WV0, zb + 4.4)], sp_r)
            a.windows_left(WV1 + .22, 10, 48, zb + 8, zb + 23.5, 3, 1, seed=seed + 71 + lv * 5, mx=2.2, mz=1.8,
                           frame=STONE[2], day_mod=5, night_mod=2)
            a.windows_right(WU1 + .22, 8, 58, zb + 8, zb + 23.5, 3, 1, seed=seed + 83 + lv * 5, mx=2.2, mz=1.8,
                            frame=STONE[1], day_mod=5, night_mod=2)
            a.box(12, 38, WV1, WV1 + 8.0, zb + 3.2, zb + 6.2, STONE)
            a.rail_left(WV1 + 8.0, 12, 38, zb + 6.2, h=8.2, slab=True)
            a.planter(14, 28, WV1 + 4.2, WV1 + 7.2, zb + 6.2, hgt=4.0, pal=CREAM, hedge=LEAF, bloom=flower, z_gap=1.3)
            a.flower_pot(33.5, WV1 + 5.6, zb + 6.2, 2.5, TERRA, flower)
        # wing roof terrace
        _parapet(a, WU0, WU1, WV0, WV1, wing_top, 5.5, accent)
        a.poly([(WU0 + 2.4, WV0 + 2.4, wing_top + .2), (WU1 - 2.4, WV0 + 2.4, wing_top + .2),
                (WU1 - 2.4, WV1 - 2.4, wing_top + .2), (WU0 + 2.4, WV1 - 2.4, wing_top + .2)], PAVE_COOL[0])
        a.lawn(22, 16, 11, 8, LAWN, z=wing_top + 0.45)
        _pergola(a, 10, 34, 8, 24, wing_top + 0.6, 12.0)
        a.bush(16, 14, wing_top + 0.6, 5.0, LEAF, flower)
        a.bush(28, 19, wing_top + 0.6, 4.6, LEAF_DEEP)
        a.parasol(47, 43, wing_top + 0.5, r=13.0, col_a=accent, col_b=IVORY)
        a.cafe_set(47, 43, wing_top + 0.5, r=9.5, umbrella=False)
        a.planter(38, 60, WV1 - 5.2, WV1 - 2.2, wing_top, hgt=4.0, pal=CREAM, hedge=LEAF, bloom=flower, z_gap=1.3)
        a.planter(WU1 - 5.2, WU1 - 2.2, 26, 48, wing_top, hgt=4.0, pal=CREAM, hedge=LEAF_DEEP, bloom=flower, z_gap=1.3)
        _tank(a, 17, 43, wing_top + 0.6, r=5.8, h=12.0)
        # site planting
        a.palm(-72, 64, 0, h=54, r=16, lean=0.45)
        a.tree(74, 72, 0, h=22, r=12, pal=LEAF, bloom=flower, shadow_col=(196, 186, 190))
        a.bush(-50, 74, 0, 5.6, LEAF, flower)
        a.bush(72, -72, 0, 5.4, LEAF_DEEP)
        a.bush(50, 76, 0, 5.0, LEAF)
        a.bush(74, 46, 0, 5.2, LEAF_DEEP, flower)
        _lamp_post(a, -38, 78, 0, 28, WOOD_DARK)
        _lamp_post(a, 64, 66, 0, 28, WOOD_DARK)
        return

    # variant 2: three stepped masses, charcoal trims, lush planted terraces
    accent = CHARCOAL
    AU0, AU1, AV0, AV1 = -68, -6, -72, -10
    atop = 36 + 6 * 30
    a.ground_diamond(8, -36, 14, 48, (206, 194, 198), z=0.12)
    a.box(AU0, AU1, AV0, AV1, 0, atop, CREAM)
    a.poly([(AU0, AV1 + .25, 0), (AU1, AV1 + .25, 0), (AU1, AV1 + .25, 9), (AU0, AV1 + .25, 9)], accent[1])
    a.poly([(AU1 + .25, AV0, 0), (AU1 + .25, AV1, 0), (AU1 + .25, AV1, 9), (AU1 + .25, AV0, 9)], accent[0])
    a.poly([(AU0, AV1 + .25, 32), (AU1, AV1 + .25, 32), (AU1, AV1 + .25, 36.5), (AU0, AV1 + .25, 36.5)], STONE[2])
    a.poly([(AU1 + .25, AV0, 32), (AU1 + .25, AV1, 32), (AU1 + .25, AV1, 36.5), (AU1 + .25, AV0, 36.5)], STONE[1])
    for i, (ua, ub) in enumerate(((-64, -48), (-44, -28), (-24, -12))):
        a.arch_left(AV1 + .3, ua, ub, 4, 18, GLASS_DEEP[1] if i != 1 else GLASS[1], trim=STONE[2], trim_w=2.4,
                    glass_hi=GLASS[2] if i != 1 else GLASS[0], night_lit=(i == 1))
    a.win_left(AV1 + .36, -37, -33.4, 4, 18, warm=True, night=True, frame=WOOD_DARK[1])
    a.win_left(AV1 + .36, -32.6, -29.0, 4, 18, warm=True, night=True, frame=WOOD_DARK[1])
    a.awning_left(-66, -46, AV1 + .5, AV1 + 10.0, 33.5, 28.2, TERRA[0], IVORY[0], stripes=5, valance=3.2, support=WOOD_DARK)
    for fl in range(6):
        zb = 36 + fl * 30
        a.poly([(AU0, AV1 + .25, zb + .4), (AU1, AV1 + .25, zb + .4), (AU1, AV1 + .25, zb + 4.8), (AU0, AV1 + .25, zb + 4.8)], STONE[2])
        a.poly([(AU1 + .25, AV0, zb + .4), (AU1 + .25, AV1, zb + .4), (AU1 + .25, AV1, zb + 4.8), (AU1 + .25, AV0, zb + 4.8)], STONE[1])
        a.windows_left(AV1 + .22, AU0 + 4, AU1 - 4, zb + 8, zb + 24.5, 3, 1, seed=201 + fl * 3, mx=2.2, mz=1.8,
                       frame=STONE[2], day_mod=5, night_mod=2)
        a.windows_right(AU1 + .22, AV0 + 4, AV1 - 4, zb + 8, zb + 24.5, 3, 1, seed=217 + fl * 3, mx=2.2, mz=1.8,
                        frame=STONE[1], day_mod=5, night_mod=2)
    a.box(AU1 - 1.0, AU1 + 1.9, AV1 - 1.0, AV1 + 1.9, 9, atop, accent)
    _parapet(a, AU0, AU1, AV0, AV1, atop, 6.0, accent)
    a.poly([(AU0 + 2.5, AV0 + 2.5, atop + .2), (AU1 - 2.5, AV0 + 2.5, atop + .2),
            (AU1 - 2.5, AV1 - 2.5, atop + .2), (AU0 + 2.5, AV1 - 2.5, atop + .2)], GREIGE[2])
    a.box(AU0 + 8, AU0 + 36, AV0 + 8, AV0 + 32, atop, atop + 23, CREAM)
    a.windows_left(AV0 + 32.1, AU0 + 13, AU0 + 31, atop + 7, atop + 18, 2, 1, seed=233, mx=2.0, mz=2.0, frame=STONE[2], day_mod=4, night_mod=2)
    a.box(AU0 + 6.8, AU0 + 37.2, AV0 + 6.8, AV0 + 33.2, atop + 23, atop + 26, accent)
    _pergola(a, AU0 + 42, AU0 + 58, AV0 + 12, AV0 + 32, atop + 1.0, 12.0)
    a.bush(AU0 + 47, AV0 + 20, atop + 1.0, 4.8, LEAF, flower)
    a.solar_panel(AU0 + 40, AU0 + 58, AV0 + 40, AV0 + 56, atop + 1.2, tilt=4)
    _tank(a, AU1 - 8, AV0 + 12, atop + 1.0, r=6.2, h=12.0)

    # mid block B with full planted terraces
    BU0, BU1, BV0, BV1 = -6, 56, -42, 18
    btop = 34 + 2 * 30
    a.box(BU0, BU1, BV0, BV1, 0, btop, IVORY)
    a.poly([(BU0, BV1 + .25, 0), (BU1, BV1 + .25, 0), (BU1, BV1 + .25, 9), (BU0, BV1 + .25, 9)], accent[1])
    a.poly([(BU1 + .25, BV0, 0), (BU1 + .25, BV1, 0), (BU1 + .25, BV1, 9), (BU1 + .25, BV0, 9)], accent[0])
    a.poly([(BU0, BV1 + .25, 30), (BU1, BV1 + .25, 30), (BU1, BV1 + .25, 34), (BU0, BV1 + .25, 34)], STONE[2])
    a.poly([(BU1 + .25, BV0, 30), (BU1 + .25, BV1, 30), (BU1 + .25, BV1, 34), (BU1 + .25, BV0, 34)], STONE[1])
    # ground floor shops
    a.win_left(BV1 + .22, 0, 17, 6, 25, warm=True, night=True, frame=STONE[2])
    _door_left(a, BV1, 21, 32, 4, 26, pal=TEAL, frame=STONE[2])
    a.win_left(BV1 + .22, 36, 52, 6, 25, warm=False, night=True, frame=STONE[2])
    a.awning_left(-2, 19, BV1 + .5, BV1 + 9.6, 31.5, 26.4, TERRA[0], IVORY[0], stripes=5, valance=3.4, support=WOOD_DARK)
    a.win_right(BU1 + .22, -36, -20, 6, 25, warm=True, night=True, frame=STONE[1])
    _door_right(a, BU1, -8, 4, 4, 26, pal=TEAL, frame=STONE[1])
    a.win_right(BU1 + .22, 8, 16, 6, 25, warm=False, night=True, frame=STONE[1])
    # upper floors + planted balconies
    for lv in range(2):
        zb = 34 + lv * 30
        a.poly([(BU0, BV1 + .25, zb + .4), (BU1, BV1 + .25, zb + .4), (BU1, BV1 + .25, zb + 4.8), (BU0, BV1 + .25, zb + 4.8)], accent[0] if lv == 0 else STONE[2])
        a.poly([(BU1 + .25, BV0, zb + .4), (BU1 + .25, BV1, zb + .4), (BU1 + .25, BV1, zb + 4.8), (BU1 + .25, BV0, zb + 4.8)], accent[1] if lv == 0 else STONE[1])
        a.windows_left(BV1 + .22, BU0 + 4, BU1 - 6, zb + 8, zb + 24.5, 4, 1, seed=251 + lv * 7, mx=2.2, mz=1.8,
                       frame=STONE[2], day_mod=5, night_mod=2)
        a.windows_right(BU1 + .22, BV0 + 4, BV1 - 4, zb + 8, zb + 24.5, 4, 1, seed=263 + lv * 7, mx=2.2, mz=1.8,
                        frame=STONE[1], day_mod=5, night_mod=2)
        a.box(BU1, BU1 + 9.4, BV0 + 2, BV1 - 2, zb + 2.8, zb + 6.0, STONE)
        a.rail_right(BU1 + 9.4, BV0 + 2, BV1 - 2, zb + 6.0, h=8.4, slab=True)
        a.planter(BU1 + 4.8, BU1 + 9.0, BV0 + 5, BV1 - 5, zb + 6.0, hgt=4.4, pal=TERRA, hedge=LEAF if lv == 0 else LEAF_SUN, bloom=flower, z_gap=1.6)
        a.bush(BU1 + 6.8, BV0 + 12, zb + 6.0, 5.4, LEAF_DEEP, flower)
        a.bush(BU1 + 6.8, BV1 - 12, zb + 6.0, 5.0, LEAF, flower)
        # trailing vine over the rail
        for vv in (BV0 + 14, BV0 + 24, BV0 + 34, BV0 + 44, BV1 - 10):
            a.circle2((BU1 + 9.8) - vv, (BU1 + 9.8 + vv) * 0.5 - zb - 4.0, 3.0, LEAF[1])
            a.circle2((BU1 + 9.8) - vv - 0.6, (BU1 + 9.8 + vv) * 0.5 - zb - 5.2, 1.8, LEAF[2])
    # jade vertical garden strip on +v
    a.poly([(BU1 - 12, BV1 + .35, 40), (BU1 - 2, BV1 + .35, 40), (BU1 - 2, BV1 + .35, btop - 6), (BU1 - 12, BV1 + .35, btop - 6)], JADE_DEEP[1])
    for iz, zz in enumerate(range(43, btop - 8, 11)):
        for iu, uu in enumerate((BU1 - 9.2, BU1 - 4.8)):
            a.bush(uu, BV1 + 1.8, zz + (2.4 if (iz + iu) % 2 else 0), r=4.2, pal=(LEAF, LEAF_DEEP, LEAF_SUN)[(iz + iu) % 3],
                   bloom=flower if iz % 3 == 0 else None)
    # B roof terrace
    _parapet(a, BU0, BU1, BV0, BV1, btop, 5.5, accent)
    a.poly([(BU0 + 2.4, BV0 + 2.4, btop + .2), (BU1 - 2.4, BV0 + 2.4, btop + .2),
            (BU1 - 2.4, BV1 - 2.4, btop + .2), (BU0 + 2.4, BV1 - 2.4, btop + .2)], PAVE_COOL[0])
    a.lawn(BU0 + 18, BV0 + 18, 11, 9, LAWN, z=btop + 0.45)
    _pergola(a, BU0 + 6, BU0 + 30, BV0 + 6, BV0 + 24, btop + 0.6, 12.5)
    a.bush(BU0 + 12, BV0 + 12, btop + 0.6, 5.0, LEAF, flower)
    a.bush(BU0 + 24, BV0 + 18, btop + 0.6, 4.6, LEAF_DEEP)
    a.parasol(BU0 + 46, BV0 + 32, btop + 0.5, r=12.5, col_a=SAGE, col_b=IVORY)
    a.cafe_set(BU0 + 46, BV0 + 32, btop + 0.5, r=9.0, umbrella=False)
    _tank(a, BU1 - 10, BV0 + 10, btop + 0.6, r=6.0, h=12.0)
    a.planter(BU0 + 4, BU1 - 10, BV1 - 5.2, BV1 - 2.2, btop, hgt=4.0, pal=CREAM, hedge=LEAF, bloom=flower, z_gap=1.3)

    # low front wing C: street cafe with terracotta awning + roof terrace
    CU0, CU1, CV0, CV1 = 14, 66, 24, 64
    ctop = 34
    a.box(CU0, CU1, CV0, CV1, 0, ctop, CREAM)
    a.poly([(CU0, CV1 + .25, 0), (CU1, CV1 + .25, 0), (CU1, CV1 + .25, 8), (CU0, CV1 + .25, 8)], TERRA[1])
    a.poly([(CU1 + .25, CV0, 0), (CU1 + .25, CV1, 0), (CU1 + .25, CV1, 8), (CU1 + .25, CV0, 8)], TERRA[0])
    a.win_left(CV1 + .22, 19, 38, 6, 25, warm=True, night=True, frame=STONE[2])
    _door_left(a, CV1, 42, 52, 4, 26, pal=TERRA, frame=STONE[2], arched=True)
    a.win_left(CV1 + .22, 55, 62, 8, 22, warm=False, night=True, frame=STONE[2])
    a.awning_left(17, 41, CV1 + .5, CV1 + 9.8, 32.0, 26.4, TERRA[0], IVORY[0], stripes=6, valance=3.4, support=WOOD_DARK)
    a.win_right(CU1 + .22, 30, 46, 6, 25, warm=True, night=True, frame=STONE[1])
    _door_right(a, CU1, 48, 58, 4, 26, pal=TEAL, frame=STONE[1])
    _parapet(a, CU0, CU1, CV0, CV1, ctop, 5.2, STONE)
    a.poly([(CU0 + 2.4, CV0 + 2.4, ctop + .2), (CU1 - 2.4, CV0 + 2.4, ctop + .2),
            (CU1 - 2.4, CV1 - 2.4, ctop + .2), (CU0 + 2.4, CV1 - 2.4, ctop + .2)], PAVE_WARM[0])
    a.lawn(28, 34, 9, 8, LAWN, z=ctop + 0.45)
    a.parasol(39, 48, ctop + 0.5, r=12.5, col_a=TERRA, col_b=IVORY)
    a.cafe_set(39, 48, ctop + 0.5, r=9.0, umbrella=False)
    a.parasol(55, 36, ctop + 0.5, r=11.5, col_a=SUNFLOWER, col_b=IVORY)
    a.cafe_set(55, 36, ctop + 0.5, r=8.5, umbrella=False)
    a.planter(46, 62, CV1 - 5.0, CV1 - 2.0, ctop, hgt=4.0, pal=CREAM, hedge=LEAF, bloom=flower, z_gap=1.3)
    a.bush(22, 50, ctop + 0.4, 5.2, LEAF, flower)
    _tank(a, 22, 30, ctop + 0.5, r=5.4, h=11.0)

    # site planting
    a.palm(-72, 62, 0, h=56, r=16, lean=0.45)
    a.tree(76, 74, 0, h=22, r=12, pal=LEAF, bloom=flower, shadow_col=(196, 186, 190))
    a.bush(-52, 76, 0, 5.6, LEAF, flower)
    a.bush(74, -72, 0, 5.2, LEAF_DEEP)
    a.bush(50, 78, 0, 5.0, LEAF, flower)
    a.bush(-36, 60, 0, 4.8, LEAF_SUN, flower)
    _lamp_post(a, -40, 78, 0, 28, WOOD_DARK)
    _lamp_post(a, 66, 68, 0, 28, WOOD_DARK)


# ═════════════════════════════════════════════════════════════════════════════
#  KafeKota — street-front cafe / shop-house with awning and terrace
# ═════════════════════════════════════════════════════════════════════════════
def _kafe_kota(a, variant):
    v = variant % 3
    a.slab_base(pal=PLAZA, edge=5.5, joints=24)
    a.lawn(-50, -48, 12, 12, LAWN, z=0.35)
    a.lawn(48, 46, 13, 12, LAWN, z=0.35)

    if v == 0:
        # two-storey cafe + upper apartment, sage parapet, sunflower awning
        U0, U1, V0, V1 = -54, 14, -56, 10
        ztop = 62
        a.ground_diamond(U1 + 7, -12, 7, 44, (206, 194, 198), z=0.12)
        a.box(U0, U1, V0, V1, 0, ztop, IVORY)
        a.poly([(U0, V1 + .25, 0), (U1, V1 + .25, 0), (U1, V1 + .25, 9), (U0, V1 + .25, 9)], JADE_WALL[1])
        a.poly([(U1 + .25, V0, 0), (U1 + .25, V1, 0), (U1 + .25, V1, 9), (U1 + .25, V0, 9)], JADE_WALL[0])
        a.poly([(U0, V1 + .25, 29), (U1, V1 + .25, 29), (U1, V1 + .25, 33), (U0, V1 + .25, 33)], TERRA[0])
        a.poly([(U1 + .25, V0, 29), (U1 + .25, V1, 29), (U1 + .25, V1, 33), (U1 + .25, V0, 33)], TERRA[1])
        # ground floor: arched shop window + door + small window
        a.arch_left(V1 + .3, -47, -25, 6, 20, GLASS[1], trim=WOOD, trim_w=2.8, glass_hi=GLASS[0], night_lit=True)
        a.win_left(V1 + .36, -41, -31, 6.5, 14, warm=True, night=True, frame=WOOD_DARK[1])
        for k in range(3):
            _cafe_pendant(a, -44 + k * 5.4, V1 + .4, 25.5)
        _door_left(a, V1, -16, -5, 4, 27, pal=JADE_WALL, frame=STONE[2], arched=True)
        a.win_left(V1 + .22, 0, 11, 9, 25, warm=True, night=True, frame=STONE[2])
        # +u face: side windows and door
        a.arch_right(U1 + .3, -48, -30, 6, 19, GLASS_DEEP[1], trim=STONE[1], trim_w=2.6, night_lit=True)
        a.win_right(U1 + .22, -22, -8, 9, 25, warm=False, night=True, frame=STONE[1])
        _door_right(a, U1, -4, 6, 4, 27, pal=WOOD, frame=STONE[1])
        # big striped awning on +v
        a.awning_left(-50, 13, V1 + .6, V1 + 13.5, 31.5, 25.2, SUNFLOWER[0], IVORY[0], stripes=8, valance=3.6, support=WOOD_DARK)
        # small sage awning on +u side window
        a.awning_right(-50, -28, U1 + .6, U1 + 9.0, 30.5, 25.6, SAGE[0], IVORY[0], stripes=5, valance=3.0, support=WOOD_DARK)
        # hanging sign with cup icon
        sx, sy = a.q(U1 - 1.0, V1 + 12.5, 19.5)
        a.line2([(sx - 8, sy - 11), (sx + 4, sy - 11)], WOOD_DARK[1], 1.8)
        a.line2([(sx - 3, sy - 11), (sx - 3, sy - 6)], WOOD_DARK[1], 1.3)
        a.line2([(sx + 2, sy - 11), (sx + 2, sy - 6)], WOOD_DARK[1], 1.3)
        _sign_board(a, sx, sy, 15, 13, col=CREAM, trim=JADE_WALL, icon='cup')
        # upper floor: balcony, french door, windows with wood shutters
        a.box(-46, -6, V1, V1 + 11.0, 31.6, 34.8, STONE)
        a.rail_left(V1 + 11.0, -46, -6, 34.8, h=9.2, glass=(GLASS[1], GLASS[2]), slab=True)
        _door_left(a, V1 + .2, -41, -29, 38, 57, pal=TEAL, frame=STONE[2])
        a.win_left(V1 + .2, -23, -10, 39, 55, warm=True, night=True, frame=STONE[2])
        _shutters_left(a, V1, -23, -10, 39, 55, WOOD, w=4.4)
        a.win_left(V1 + .2, 1, 10, 39, 55, warm=False, night=True, frame=STONE[2])
        _shutters_left(a, V1, 1, 10, 39, 55, WOOD, w=3.8)
        a.planter(-45, -33, V1 + 6.4, V1 + 9.6, 34.8, hgt=4.2, pal=TERRA, hedge=LEAF, bloom=SUNFLOWER, z_gap=1.4)
        a.flower_pot(-13, V1 + 8.2, 34.8, 2.6, TERRA, PINK_BLOOM)
        a.win_right(U1 + .2, -50, -36, 39, 55, warm=True, night=True, frame=STONE[1])
        _shutters_right(a, U1, -50, -36, 39, 55, WOOD, w=4.2)
        a.win_right(U1 + .2, -24, -10, 39, 55, warm=False, night=True, frame=STONE[1])
        _shutters_right(a, U1, -24, -10, 39, 55, WOOD, w=4.2)
        a.win_right(U1 + .2, 0, 8, 39, 55, warm=False, night=True, frame=STONE[1])
        # sage parapet + roof garden
        _parapet(a, U0, U1, V0, V1, ztop, 6.0, SAGE)
        a.poly([(U0 + 2.4, V0 + 2.4, ztop + .2), (U1 - 2.4, V0 + 2.4, ztop + .2),
                (U1 - 2.4, V1 - 2.4, ztop + .2), (U0 + 2.4, V1 - 2.4, ztop + .2)], GREIGE[2])
        # tiny stair bulkhead with sage roof + rooftop tank, pergola, plants
        a.box(U0 + 8, U0 + 28, V0 + 8, V0 + 26, ztop, ztop + 17, CREAM)
        a.hip_roof(U0 + 8, U0 + 28, V0 + 8, V0 + 26, ztop + 17, ztop + 24, 2.4, SAGE, ridge='u', inset=6.0)
        _tank(a, U0 + 40, V0 + 14, ztop + 0.8, r=5.4, h=11.0)
        _pergola(a, -22, 0, V0 + 10, V0 + 32, ztop + 0.8, 11.0)
        a.bush(-17, V0 + 20, ztop + 0.8, 4.8, LEAF, SUNFLOWER)
        a.bush(-5, V0 + 26, ztop + 0.8, 4.4, LEAF_DEEP)
        a.planter(U0 + 4, U1 - 8, V1 - 5.0, V1 - 2.0, ztop, hgt=4.0, pal=CREAM, hedge=LEAF, bloom=SUNFLOWER, z_gap=1.3)
        # side kitchen extension with roof terrace
        a.box(U1, 42, -26, 6, 0, 34, IVORY)
        a.poly([(U1, 6.2, 0), (42, 6.2, 0), (42, 6.2, 8), (U1, 6.2, 8)], JADE_WALL[1])
        a.win_right(42.2, -20, -4, 8, 24, warm=True, night=True, frame=STONE[1])
        _parapet(a, U1, 42, -26, 6, 34, 4.6, SAGE)
        a.ground_diamond(27, -10, 5.5, 12, LAWN[0], z=34.4)
        a.bush(24, -18, 34.4, 4.6, LEAF, SUNFLOWER)
        a.bush(36, -4, 34.4, 4.4, LEAF_DEEP, PINK_BLOOM)
        a.flower_pot(22, 0, 34.4, 2.6, TERRA, SUNFLOWER)
        # street terrace
        a.cafe_set(42, 26, 0, r=10.5, umbrella=True, col_a=SUNFLOWER, col_b=IVORY)
        a.cafe_set(56, 8, 0, r=10.0, umbrella=True, col_a=TERRA, col_b=IVORY)
        a.planter(32, 62, 46, 50, 0, hgt=7.0, pal=STONE, hedge=LEAF, bloom=SUNFLOWER, z_gap=2.0)
        a.planter(58, 62, 2, 44, 0, hgt=7.0, pal=STONE, hedge=LEAF_DEEP, bloom=PINK_BLOOM, z_gap=2.0)
        a.bush(-46, 36, 0, 5.4, LEAF, SUNFLOWER)
        a.tree(44, -44, 0, h=21, r=11.5, pal=LEAF, bloom=PINK_BLOOM, shadow_col=(196, 186, 192))
        a.palm(-58, 44, 0, h=46, r=15, lean=0.4)
        _lamp_post(a, -24, 42, 0, 26, WOOD_DARK)
        return

    if v == 1:
        # three-storey shophouse-cafe, charcoal hip roof, terracotta awning
        U0, U1, V0, V1 = -52, 12, -58, 6
        ztop = 92
        a.ground_diamond(U1 + 7, -18, 7, 44, (206, 194, 198), z=0.12)
        a.box(U0, U1, V0, V1, 0, ztop, CREAM)
        a.poly([(U0, V1 + .25, 0), (U1, V1 + .25, 0), (U1, V1 + .25, 9), (U0, V1 + .25, 9)], TERRA[1])
        a.poly([(U1 + .25, V0, 0), (U1 + .25, V1, 0), (U1 + .25, V1, 9), (U1 + .25, V0, 9)], TERRA[0])
        for zz in (30, 60):
            a.poly([(U0, V1 + .25, zz), (U1, V1 + .25, zz), (U1, V1 + .25, zz + 3.4), (U0, V1 + .25, zz + 3.4)], STONE[2])
            a.poly([(U1 + .25, V0, zz), (U1 + .25, V1, zz), (U1 + .25, V1, zz + 3.4), (U1 + .25, V0, zz + 3.4)], STONE[1])
        # ground floor cafe
        a.arch_left(V1 + .3, -46, -24, 6, 20, GLASS[1], trim=WOOD, trim_w=2.8, glass_hi=GLASS[0], night_lit=True)
        _door_left(a, V1, -15, -4, 4, 26, pal=TERRA, frame=STONE[2], arched=True)
        a.win_left(V1 + .22, 0, 9, 9, 24, warm=True, night=True, frame=STONE[2])
        a.awning_left(-49, 12, V1 + .6, V1 + 13.0, 31.0, 25.0, TERRA[0], IVORY[0], stripes=8, valance=3.4, support=WOOD_DARK)
        a.arch_right(U1 + .3, -50, -32, 6, 19, GLASS_DEEP[1], trim=STONE[1], trim_w=2.6, night_lit=True)
        a.win_right(U1 + .22, -24, -10, 9, 24, warm=False, night=True, frame=STONE[1])
        _door_right(a, U1, -5, 4, 4, 25, pal=WOOD, frame=STONE[1])
        a.awning_right(-52, -28, U1 + .6, U1 + 8.6, 30.0, 25.2, SAGE[0], IVORY[0], stripes=5, valance=3.0, support=WOOD_DARK)
        # projecting vertical sign at the corner
        a.box(U1 - 6.0, U1 - 4.2, V1, V1 + 2.2, 44, 62, CHARCOAL)
        sx, sy = a.q(U1 + 2.0, V1 + 2.4, 54)
        a.line2([(sx - 10, sy - 8), (sx, sy - 8)], WOOD_DARK[1], 1.6)
        _sign_board(a, sx, sy, 14, 17, col=CREAM, trim=TERRA, icon='cup')
        # upper floors: windows + juliet balconies
        for fl in range(2):
            zb = 32 + fl * 30
            a.windows_left(V1 + .22, U0 + 6, U1 - 10, zb + 9, zb + 24, 3, 1, seed=311 + fl * 5, mx=2.2, mz=1.8,
                           frame=STONE[2], day_mod=5, night_mod=2)
            _shutters_left(a, V1, U0 + 6 + 2.2, U0 + 6 + (U1 - U0 - 16) / 3 - 2.2, zb + 9, zb + 24, WOOD, w=3.6)
            a.windows_right(U1 + .22, V0 + 8, V1 - 4, zb + 9, zb + 24, 3, 1, seed=323 + fl * 5, mx=2.2, mz=1.8,
                            frame=STONE[1], day_mod=5, night_mod=2)
            a.box(U1, U1 + 6.4, V0 + 22, V1 - 14, zb + 3.5, zb + 6.0, STONE)
            a.rail_right(U1 + 6.4, V0 + 22, V1 - 14, zb + 6.0, h=8.0, slab=True)
            a.planter(U1 + 3.4, U1 + 6.0, V0 + 25, V1 - 17, zb + 6.0, hgt=3.8, pal=TERRA, hedge=LEAF, bloom=SUNFLOWER, z_gap=1.2)
            a.box(U0 + 8, U0 + 26, V1, V1 + 6.2, zb + 3.2, zb + 5.6, STONE)
            a.rail_left(V1 + 6.2, U0 + 8, U0 + 26, zb + 5.6, h=8.0, slab=True)
            a.flower_pot(U0 + 12, V1 + 4.4, zb + 5.6, 2.4, TERRA, PINK_BLOOM)
            a.flower_pot(U0 + 22, V1 + 4.4, zb + 5.6, 2.4, TERRA, SUNFLOWER)
        # charcoal hip roof with eave
        a.box(U0 - 1.4, U1 + 1.4, V0 - 1.4, V1 + 1.4, ztop, ztop + 4.0, CHARCOAL)
        a.hip_roof(U0, U1, V0, V1, ztop + 4.0, ztop + 20.0, 4.0, CHARCOAL, ridge='u', inset=14.0)
        # small dormer over the street
        a.box(U0 + 30, U0 + 46, V0 + 32, V0 + 48, ztop + 6, ztop + 18, CREAM)
        a.win_left(V0 + 48.2, U0 + 34, U0 + 42, ztop + 9, ztop + 16, warm=True, night=True, frame=STONE[2])
        a.hip_roof(U0 + 30, U0 + 46, V0 + 32, V0 + 48, ztop + 18, ztop + 24, 2.2, CHARCOAL, ridge='u', inset=5.0)
        # low side wing with roof terrace
        a.box(U1, 36, -36, -8, 0, 34, CREAM)
        a.poly([(U1, -7.8, 0), (36, -7.8, 0), (36, -7.8, 8), (U1, -7.8, 8)], TERRA[1])
        a.win_right(36.2, -30, -16, 8, 24, warm=True, night=True, frame=STONE[1])
        _parapet(a, U1, 36, -36, -8, 34, 4.6, CHARCOAL)
        a.ground_diamond(24, -22, 5.0, 10, LAWN[0], z=34.4)
        a.bush(20, -28, 34.4, 4.4, LEAF, SUNFLOWER)
        a.bush(29, -17, 34.4, 4.2, LEAF_DEEP)
        # street terrace + planters
        a.cafe_set(30, 24, 0, r=10.5, umbrella=True, col_a=TERRA, col_b=IVORY)
        a.cafe_set(48, 10, 0, r=10.0, umbrella=True, col_a=SAGE, col_b=IVORY)
        a.cafe_set(46, 40, 0, r=9.5, umbrella=True, col_a=SUNFLOWER, col_b=IVORY)
        a.planter(24, 60, 58, 62, 0, hgt=7.0, pal=STONE, hedge=LEAF, bloom=PINK_BLOOM, z_gap=2.0)
        a.planter(60, 64, 2, 58, 0, hgt=7.0, pal=STONE, hedge=LEAF_DEEP, bloom=SUNFLOWER, z_gap=2.0)
        a.tree(-44, -30, 0, h=22, r=11.5, pal=LEAF, bloom=PINK_BLOOM, shadow_col=(196, 186, 192))
        a.palm(-56, 26, 0, h=48, r=15, lean=0.4)
        a.bush(-38, 34, 0, 5.2, LEAF, SUNFLOWER)
        a.bush(16, 48, 0, 5.2, LEAF, SUNFLOWER)
        _lamp_post(a, -10, 42, 0, 26, WOOD_DARK)
        return

    # variant 2: wide bungalow cafe with terracotta gable, dormer, sage/ivory awning
    U0, U1, V0, V1 = -56, 24, -52, 14
    a.ground_diamond(U1 + 7, -20, 7, 46, (206, 194, 198), z=0.12)
    a.box(U0, U1, V0, V1, 0, 34, STONE_WALL)
    a.poly([(U0, V1 + .25, 0), (U1, V1 + .25, 0), (U1, V1 + .25, 9), (U0, V1 + .25, 9)], JADE_WALL[1])
    a.poly([(U1 + .25, V0, 0), (U1 + .25, V1, 0), (U1 + .25, V1, 9), (U1 + .25, V0, 9)], JADE_WALL[0])
    a.arch_left(V1 + .3, -50, -28, 6, 22, GLASS[1], trim=WOOD, trim_w=2.8, glass_hi=GLASS[0], night_lit=True)
    a.win_left(V1 + .36, -44, -34, 6.5, 15, warm=True, night=True, frame=WOOD_DARK[1])
    for k in range(3):
        _cafe_pendant(a, -47 + k * 5.6, V1 + .4, 27.5)
    _door_left(a, V1, -18, -6, 4, 28, pal=TEAL, frame=STONE[2])
    a.win_left(V1 + .22, 0, 14, 9, 25, warm=True, night=True, frame=STONE[2])
    a.win_right(U1 + .22, -44, -28, 9, 25, warm=True, night=True, frame=STONE[1])
    a.win_right(U1 + .22, -20, -6, 9, 25, warm=False, night=True, frame=STONE[1])
    a.win_right(U1 + .22, 0, 10, 9, 25, warm=False, night=True, frame=STONE[1])
    # gable roof facing +v, with timber band + dormer + chimney
    a.box(U0 + 14, U0 + 24, V0 + 10, V0 + 20, 34, 54, CREAM)
    a.box(U0 + 13, U0 + 25, V0 + 9, V0 + 21, 54, 57, TERRA)
    a.gable_roof(U0, U1, V0, V1, 34, 60, 5.0, TERRA, ridge='v', gable_pal=STONE_WALL, gable_band=WOOD)
    # gable arch window + timber cross
    a.arch_left(V1 + .35, -12, 2, 41, 51, GLASS[1], trim=WOOD, trim_w=2.2, glass_hi=GLASS[0], night_lit=True)
    a.line([(-12, V1 + .4, 42), (2, V1 + .4, 42)], WOOD, 1.4)
    # wide sage/ivory awning across the front
    a.awning_left(-52, 20, V1 + .6, V1 + 13.5, 33.5, 26.6, SAGE[0], IVORY[0], stripes=9, valance=3.8, support=WOOD_DARK)
    # round cafe sign on the gable
    sx, sy = a.q(-24, V1 + 4.0, 43)
    a.line2([(sx, sy - 13), (sx, sy - 7)], WOOD_DARK[1], 1.8)
    _sign_board(a, sx, sy, 17, 15, col=CREAM, trim=JADE_WALL, icon='cup')
    # dormer on the slope
    a.box(U0 + 30, U0 + 46, V0 + 32, V0 + 48, 52, 66, STONE_WALL)
    a.win_left(V0 + 48.2, U0 + 34, U0 + 42, 55, 63, warm=True, night=True, frame=STONE[2])
    a.gable_roof(U0 + 30, U0 + 46, V0 + 32, V0 + 48, 66, 74, 2.2, TERRA, ridge='v', gable_pal=STONE_WALL)
    # terrace garden on the right with low wall, parasols and palms
    a.cafe_set(40, 30, 0, r=10.5, umbrella=True, col_a=SAGE, col_b=IVORY)
    a.cafe_set(54, 10, 0, r=10.0, umbrella=True, col_a=SUNFLOWER, col_b=IVORY)
    a.cafe_set(36, 50, 0, r=9.5, umbrella=True, col_a=TERRA, col_b=IVORY)
    _garden_wall(a, 26, 62, 60, 63, h=8.0, wall=STONE, cap=JADE_WALL)
    _garden_wall(a, 60, 63, 12, 62, h=8.0, wall=STONE, cap=JADE_WALL)
    _garden_wall(a, -40, 4, 56, 59, h=8.0, wall=STONE, cap=JADE_WALL)
    a.planter(30, 44, 54, 57, 0, hgt=4.0, pal=CREAM, hedge=LEAF, bloom=SUNFLOWER, z_gap=1.4)
    a.palm(-60, 42, 0, h=52, r=16, lean=0.4)
    a.tree(54, -38, 0, h=22, r=12, pal=LEAF, bloom=PINK_BLOOM, shadow_col=(196, 186, 192))
    a.bush(-46, 42, 0, 5.6, LEAF, PINK_BLOOM)
    a.bush(58, 48, 0, 5.4, LEAF_DEEP, SUNFLOWER)
    a.bush(12, 48, 0, 4.8, LEAF_SUN, SUNFLOWER)
    _lamp_post(a, 4, 54, 0, 26, WOOD_DARK)


def _cafe_pendant(a, u, v, z):
    """Tiny pendant lamp hanging inside an arched cafe window."""
    sx, sy = a.q(u, v, z)
    a.line2([(sx, sy - 5.0), (sx, sy)], WOOD_DARK[1], 0.8)
    a.circle2(sx, sy + 1.2, 1.9, WARM_HI)
    a.circle2(sx - 0.5, sy + 0.7, 0.8, (255, 252, 238))
    a.circle2(sx, sy + 1.2, 1.7, (255, 224, 150, 120), lights=True)


# ═════════════════════════════════════════════════════════════════════════════
#  MenaraLengkung — curved terraced sea-glass HQ, coral roof, rooftop helipad
# ═════════════════════════════════════════════════════════════════════════════
def _curved_tier(a, u0, u1, v0, v1, r, z0, z1, floors, seed=0, slab=5.6, ov=2.4,
                 slab_pal=STONE, n=10, day_mod=7, night_mod=4):
    """Rounded-front curtain-wall tier with white slab bands and warm panes."""
    fh = (z1 - z0) / floors
    uc, vc = u1 - r, v1 - r
    for f in range(floors):
        zb = z0 + f * fh
        zt = zb + fh
        zg = zt - slab
        # ---- flat +v (sunlit) curtain wall ----
        a.poly([(u0, v1, zb), (uc, v1, zb), (uc, v1, zg), (u0, v1, zg)], GLASS_SEA[1])
        a.poly([(u0, v1, zb), (u0 + (uc - u0) * 0.38, v1, zb), (u0 + (uc - u0) * 0.56, v1, zg), (u0 + (uc - u0) * 0.18, v1, zg)], GLASS_SEA[0])
        a.poly([(u0 + (uc - u0) * 0.60, v1, zb), (u0 + (uc - u0) * 0.70, v1, zb), (u0 + (uc - u0) * 0.86, v1, zg), (u0 + (uc - u0) * 0.76, v1, zg)], GLASS_SEA[2])
        # ---- arc corner ----
        for i in range(n):
            ta = 90.0 * i / n
            tb = 90.0 * (i + 1) / n
            tm = (ta + tb) * 0.5
            p0 = (uc + r * math.cos(math.radians(ta)), vc + r * math.sin(math.radians(ta)))
            p1 = (uc + r * math.cos(math.radians(tb)), vc + r * math.sin(math.radians(tb)))
            base = mix(GLASS_DEEP[1], GLASS_SEA[1], (tm / 90.0) ** 0.85)
            if 48 <= tm <= 78:
                base = mix(base, GLASS_SEA[2], 0.42)
            elif 12 <= tm <= 30:
                base = mix(base, GLASS_SEA[0], 0.35)
            if f % 2 == 0:
                base = mix(base, (255, 255, 255), 0.05)
            a.poly([(p0[0], p0[1], zb), (p1[0], p1[1], zb), (p1[0], p1[1], zg), (p0[0], p0[1], zg)], base)
            # soft curved highlight rising with the building
            hl = 0.35 if ((i + f * 2) % 5 == 1) else 0.16
            a.poly([(p0[0], p0[1], zb + (zg - zb) * 0.18), (p1[0], p1[1], zb + (zg - zb) * 0.18),
                    (p1[0], p1[1], zg - (zg - zb) * 0.05), (p0[0], p0[1], zg - (zg - zb) * 0.05)],
                   mix(base, GLASS_SEA[2], hl))
        # ---- flat +u (shaded) curtain wall ----
        a.poly([(u1, v0, zb), (u1, vc, zb), (u1, vc, zg), (u1, v0, zg)], GLASS_DEEP[1])
        a.poly([(u1, v0 + (vc - v0) * 0.34, zb), (u1, v0 + (vc - v0) * 0.46, zb),
                (u1, v0 + (vc - v0) * 0.66, zg), (u1, v0 + (vc - v0) * 0.54, zg)], GLASS_DEEP[0])
        a.poly([(u1, v0, zb), (u1, v0 + (vc - v0) * 0.16, zb), (u1, v0 + (vc - v0) * 0.10, zg), (u1, v0, zg)], GLASS_DEEP[3])
        # ---- mullions + warm panes on flat faces ----
        nv = max(2, int(round(max(12.0, uc - u0) / 11.0)))
        nu = max(2, int(round(max(12.0, vc - v0) / 11.0)))
        for ci in range(nv):
            ua = u0 + (uc - u0) * ci / nv + 0.9
            ub = u0 + (uc - u0) * (ci + 1) / nv - 0.9
            hsh = _hash(seed + 11, f, ci)
            day = (hsh % day_mod) == 1
            night = day or ((hsh % night_mod) == 2)
            if night:
                zb2, zt2 = zb + 1.4, zg - 1.2
                if day:
                    a.poly([(ua, v1 + .12, zb2), (ub, v1 + .12, zb2), (ub, v1 + .12, zt2), (ua, v1 + .12, zt2)], WARM)
                    a.poly([(ua, v1 + .14, zt2 - (zt2 - zb2) * .3), (ub, v1 + .14, zt2 - (zt2 - zb2) * .3), (ub, v1 + .14, zt2), (ua, v1 + .14, zt2)], WARM_HI)
                a.lpoly([(ua, v1 + .12, zb2), (ub, v1 + .12, zb2), (ub, v1 + .12, zt2), (ua, v1 + .12, zt2)], LIT if day else (255, 200, 116, 158))
            if ci > 0:
                uu = u0 + (uc - u0) * ci / nv
                a.line([(uu, v1 + .1, zb), (uu, v1 + .1, zg)], slab_pal[2], 0.7)
        for ci in range(nu):
            va = v0 + (vc - v0) * ci / nu + 0.9
            vb = v0 + (vc - v0) * (ci + 1) / nu - 0.9
            hsh = _hash(seed + 29, f, ci)
            day = (hsh % day_mod) == 2
            night = day or ((hsh % night_mod) == 3)
            if night:
                zb2, zt2 = zb + 1.4, zg - 1.2
                if day:
                    a.poly([(u1 + .12, va, zb2), (u1 + .12, vb, zb2), (u1 + .12, vb, zt2), (u1 + .12, va, zt2)], WARM_DEEP)
                    a.poly([(u1 + .14, va, zt2 - (zt2 - zb2) * .3), (u1 + .14, vb, zt2 - (zt2 - zb2) * .3), (u1 + .14, vb, zt2), (u1 + .14, va, zt2)], WARM)
                a.lpoly([(u1 + .12, va, zb2), (u1 + .12, vb, zb2), (u1 + .12, vb, zt2), (u1 + .12, va, zt2)], LIT if day else (255, 188, 106, 150))
            if ci > 0:
                vv = v0 + (vc - v0) * ci / nu
                a.line([(u1 + .1, vv, zb), (u1 + .1, vv, zg)], slab_pal[1], 0.7)
        # arc mullions + occasional lit pane
        for i in range(n):
            ta = 90.0 * i / n
            p = (uc + (r + 0.12) * math.cos(math.radians(ta)), vc + (r + 0.12) * math.sin(math.radians(ta)))
            a.line([(p[0], p[1], zb), (p[0], p[1], zg)], mix(slab_pal[1], slab_pal[2], 0.4), 0.65)
            if i % 2 == 0:
                tb = 90.0 * (i + 1) / n
                q1 = (uc + (r + 0.14) * math.cos(math.radians(ta + 1.6)), vc + (r + 0.14) * math.sin(math.radians(ta + 1.6)))
                q2 = (uc + (r + 0.14) * math.cos(math.radians(tb - 1.6)), vc + (r + 0.14) * math.sin(math.radians(tb - 1.6)))
                hsh = _hash(seed + 53, f, i)
                day = (hsh % (day_mod + 2)) == 1
                night = day or ((hsh % night_mod) == 2)
                if night:
                    zb2, zt2 = zb + 1.6, zg - 1.4
                    if day:
                        a.poly([(q1[0], q1[1], zb2), (q2[0], q2[1], zb2), (q2[0], q2[1], zt2), (q1[0], q1[1], zt2)], WARM)
                    a.lpoly([(q1[0], q1[1], zb2), (q2[0], q2[1], zb2), (q2[0], q2[1], zt2), (q1[0], q1[1], zt2)], LIT if day else (255, 196, 112, 152))
        a.line([(u0, v1 + .1, zg), (uc, v1 + .1, zg)], slab_pal[1], 1.0)
        a.line([(u1 + .1, v0, zg), (u1 + .1, vc, zg)], slab_pal[1], 1.0)
        # ---- overhanging floor slab ----
        a.side_front(u0, u1 + ov, v0, v1 + ov, r + ov, zg, zt, slab_pal[0], slab_pal[1], n=n)
        a.poly([(u, v, zt) for u, v in fr_pts(u0, u1 + ov, v0, v1 + ov, r + ov, n=n)], slab_pal[2])
        a.line([(u0, v1 + ov, zt + .1), (u1 + ov, v1 + ov, zt + .1)], mix(slab_pal[2], (255, 255, 255), 0.45), 0.9)
        a.line([(u1 + ov, v0, zt + .1), (u1 + ov, v1 + ov, zt + .1)], mix(slab_pal[2], (255, 255, 255), 0.35), 0.9)
    return u1 + ov, v1 + ov, r + ov


def _helipad_wing(a, cu, cv, R, hgt, floors=2, seed=0):
    """Low round glass drum with a rooftop helipad, ring railing and a tiny chopper."""
    x0, y0 = cu - cv, (cu + cv) * 0.5
    rx, ry = R * 1.4142, R * 0.7071
    top = y0 - hgt
    # body
    a.cylinder(cu, cv, 0, R, hgt, CREAM)
    # glass band wrapping the drum
    gy = top + hgt * 0.58
    gh = hgt * 0.30
    a.rect2(x0, gy, rx * 1.78, gh, GLASS_DEEP[1])
    a.rect2(x0 - rx * 0.48, gy, rx * 0.62, gh, GLASS_SEA[1])
    a.rect2(x0 - rx * 0.12, gy, rx * 0.20, gh, GLASS_SEA[2])
    a.rect2(x0 + rx * 0.62, gy, rx * 0.27, gh, GLASS_DEEP[0])
    for k in range(-3, 4):
        a.line2([(x0 + rx * 0.86 * k / 3.2, gy - gh * 0.5), (x0 + rx * 0.86 * k / 3.2, gy + gh * 0.5)], STONE[2], 0.7)
    for k, off in enumerate((-0.62, -0.28, 0.18, 0.52)):
        if (k + seed) % 2 == 0:
            wx = x0 + rx * off
            a.rect2(wx, gy + gh * 0.02, rx * 0.2, gh * 0.84, WARM)
            a.rect2(wx, gy + gh * 0.02, rx * 0.2, gh * 0.84, LIT, lights=True)
    # pad deck ring
    a.ellipse2(x0, top, rx + 1.5, ry + 1.0, STONE[1])
    a.ellipse2(x0, top - 1.6, rx + 1.5, ry + 1.0, STONE[2])
    prx, pry = rx * 0.88, ry * 0.86
    a.ellipse2(x0, top - 2.0, prx, pry, JADE_DEEP[1])
    a.ellipse2(x0 - prx * 0.14, top - 2.0 - pry * 0.12, prx * 0.74, pry * 0.72, JADE[0])
    a.ellipse2(x0 - prx * 0.34, top - 2.0 - pry * 0.26, prx * 0.34, pry * 0.30, JADE[2])
    a.ring2(x0, top - 2.0, prx * 0.78, pry * 0.78, STONE[2], 1.6)
    a.ring2(x0, top - 2.0, prx * 0.96, pry * 0.96, GOLD[0], 1.3)
    # helipad H in plan orientation (arms along v, bar along u)
    zz = hgt + 0.4
    for (ua, va, ub, vb) in ((-5.2, -7.5, -5.2, 7.5), (5.2, -7.5, 5.2, 7.5), (-5.2, 0, 5.2, 0)):
        a.line([(cu + ua, cv + va, zz), (cu + ub, cv + vb, zz)], STONE[2], 2.6)
    # low pad railing ring
    a.ring2(x0, top - 3.8, rx + 1.0, ry + 0.6, mix(STONE[2], GLASS[2], 0.4), 0.9)
    for k in range(8):
        ang = math.pi * (0.12 + 0.76 * k / 7)
        a.line2([(x0 - math.cos(ang) * (rx + 0.6), top - 2.6 + math.sin(ang) * (ry + 0.4)),
                 (x0 - math.cos(ang) * (rx + 0.6), top - 4.2 + math.sin(ang) * (ry + 0.4))], STONE[2], 0.8)
    # tiny stylised helicopter resting on the pad
    hx, hy = x0 + 4.5, top - 4.6
    a.ellipse2(hx + 2.0, hy + 3.4, 9.0, 2.9, (40, 70, 86))
    a.line2([(hx - 8.5, hy + 2.4), (hx + 8.5, hy + 2.4)], WOOD_DARK[1], 1.4)
    a.line2([(hx - 7.0, hy + 2.4), (hx - 7.4, hy + 4.2)], WOOD_DARK[1], 1.2)
    a.line2([(hx + 7.2, hy + 2.4), (hx + 7.8, hy + 4.2)], WOOD_DARK[1], 1.2)
    a.ellipse2(hx, hy, 6.4, 4.1, SUNFLOWER[1])
    a.ellipse2(hx - 0.8, hy - 1.0, 5.2, 3.0, SUNFLOWER[0])
    a.ellipse2(hx - 1.8, hy - 1.8, 2.4, 1.2, SUNFLOWER[2])
    a.ellipse2(hx + 2.0, hy - 0.6, 2.6, 2.0, GLASS_DEEP[1])
    a.ellipse2(hx + 1.4, hy - 1.2, 1.3, 0.9, GLASS[2])
    a.line2([(hx + 5.2, hy + 0.4), (hx + 14.0, hy - 1.0)], SUNFLOWER[1], 2.0)
    a.line2([(hx + 12.0, hy - 3.4), (hx + 14.2, hy + 0.6)], SUNFLOWER[0], 1.6)
    a.line2([(hx - 15.0, hy - 5.2), (hx + 15.0, hy - 5.2)], (64, 72, 94), 1.7)
    a.line2([(hx, hy - 5.2), (hx, hy - 3.6)], WOOD_DARK[1], 1.6)


def _menara_lengkung(a, variant):
    v = variant % 3
    a.slab_base(pal=PLAZA, edge=7.0, joints=38)
    a.lawn(88, 88, 12, 12, LAWN, z=0.35)
    a.lawn(-86, 90, 12, 11, LAWN_DARK, z=0.35)
    a.lawn(90, -84, 11, 12, LAWN, z=0.35)
    seed = 70 + v * 9
    if v == 0:
        pod = (-92, 46, -86, 54, 54, 58, 2)
        mid = (-64, 40, -70, 24, 38)
        up = (-50, 24, -58, 8, 30)
        F2, F3 = 5, 2
        hp = (-34, 78, 27, 44)
        rw = (40, 86, -38, 22, 34, 1)
    elif v == 1:
        pod = (-90, 48, -88, 52, 52, 58, 2)
        mid = (-62, 42, -68, 26, 36)
        up = (-46, 20, -56, 2, 26)
        F2, F3 = 6, 3
        hp = (-34, 78, 26, 46)
        rw = (42, 86, -40, 20, 58, 2)
    else:
        pod = (-96, 52, -80, 58, 56, 58, 2)
        mid = (-58, 50, -68, 34, 40)
        up = (-52, 34, -60, 24, 32)
        F2, F3 = 4, 2
        hp = (-46, 78, 26, 42)
        rw = (48, 88, -32, 26, 34, 1)
    z_pod = pod[5]
    z_up = z_pod + F2 * 26
    z_top = z_up + F3 * 26
    # ---- podium ----
    a.ground_diamond(pod[1] + 8, (pod[2] + pod[4]) * 0.5, 8, 46, (206, 194, 200), z=0.12)
    _curved_tier(a, pod[0], pod[1], pod[2], pod[3], pod[4], 0, z_pod, pod[6], seed=seed, slab=7.0, ov=3.0, slab_pal=STONE)
    # podium entrance canopy & steps at the curved corner
    cu_c, cv_c = pod[1] - 12, pod[3] + 4
    a.box(pod[1] - 26, pod[1] - 2, pod[3] + 2, pod[3] + 12, 27, 31, CORAL)
    a.box(pod[1] - 25.0, pod[1] - 22.8, pod[3] + 9.6, pod[3] + 11.8, 0, 27, STONE[2])
    a.box(pod[1] - 5.2, pod[1] - 3.0, pod[3] + 9.6, pod[3] + 11.8, 0, 27, STONE[2])
    a.win_left(pod[3] + .35, pod[1] - 20, pod[1] - 13, 2, 25, warm=True, night=True, frame=WOOD_DARK[1])
    a.win_left(pod[3] + .35, pod[1] - 12, pod[1] - 5, 2, 25, warm=True, night=True, frame=WOOD_DARK[1])
    # podium roof terrace (front-right of the tower) before the mid tier goes on
    pz = z_pod
    a.lawn(pod[1] - 22, pod[3] - 12, 8, 6, LAWN, z=pz + 0.45)
    a.parasol(pod[1] - 14, pod[3] - 6, pz + 0.5, r=11.0, col_a=CORAL, col_b=IVORY)
    a.cafe_set(pod[1] - 14, pod[3] - 6, pz + 0.5, r=8.0, umbrella=False)
    a.planter(pod[1] - 34, pod[1] - 14, pod[3] - 2.2, pod[3] - 0.2, pz, hgt=3.6, pal=CREAM, hedge=LEAF, bloom=SUNFLOWER, z_gap=1.2)
    a.solar_panel(pod[0] + 6, pod[0] + 24, pod[3] - 26, pod[3] - 12, pz + 1.2, tilt=3.5)
    # ---- mid tier ----
    if v == 0:
        mid_top_pal = CORAL
    elif v == 1:
        mid_top_pal = CORAL
    else:
        mid_top_pal = CORAL
    a.box(mid[0] + 2, mid[1] - 2, mid[2] + 2, mid[3] - 2, z_pod, z_pod + 4, STONE)
    _curved_tier(a, mid[0], mid[1], mid[2], mid[3], mid[4], z_pod, z_up, F2, seed=seed + 3, slab=5.6, ov=2.4)
    # exposed coral roof deck around upper tier
    a.poly([(u, v, z_up + 0.25) for u, v in fr_pts(mid[0] + 1.0, mid[1] + 0.8, mid[2] + 1.0, mid[3] + 0.8, mid[4] + 0.6, n=10)], mid_top_pal[2])
    a.solar_panel(mid[0] + 12, mid[0] + 34, mid[3] - 24, mid[3] - 10, z_up + 1.2, tilt=4.0)
    a.planter(mid[0] + 40, mid[1] - 14, mid[3] - 5.0, mid[3] - 2.4, z_up + 0.2, hgt=3.4, pal=CREAM, hedge=LEAF, bloom=SUNFLOWER, z_gap=1.1)
    # ---- upper tier ----
    _curved_tier(a, up[0], up[1], up[2], up[3], up[4], z_up, z_top, F3, seed=seed + 7, slab=5.8, ov=2.6)
    # coral crown + glass lantern
    e_u1, e_v1, e_r = up[1] + 2.6, up[3] + 2.6, up[4] + 2.6
    a.side_front(up[0] - 1.0, up[1] + 3.6, up[2] - 1.0, up[3] + 3.6, up[4] + 3.4, z_top, z_top + 5.2, CORAL[0], CORAL[1], n=10)
    a.poly([(u, v, z_top + 5.2) for u, v in fr_pts(up[0] - 1.0, up[1] + 3.6, up[2] - 1.0, up[3] + 3.6, up[4] + 3.4, n=10)], CORAL[2])
    a.poly([(u, v, z_top + 5.4) for u, v in fr_pts(up[0] + 4.0, up[1] - 2.0, up[2] + 4.0, up[3] - 2.0, up[4] - 2.0, n=10)], CORAL[0])
    a.line([(up[0] - 1.0, up[3] + 3.6, z_top + 5.4), (up[1] + 3.6, up[3] + 3.6, z_top + 5.4)], mix(CORAL[2], (255, 255, 255), 0.45), 1.0)
    # glass lantern crowning the roof
    lc_u, lc_v = (up[0] + up[1]) * 0.5 - 2.0, (up[2] + up[3]) * 0.5 + 2.0
    lx, ly = lc_u - lc_v, (lc_u + lc_v) * 0.5 - z_top - 5.4
    a.ellipse2(lx, ly, 24.0, 11.5, CORAL[1])
    a.cylinder(lc_u, lc_v, z_top + 5.6, 13.0, 7.0, (GLASS_SEA[0], GLASS_DEEP[1], GLASS_SEA[2]))
    a.ellipse2(lx - 4.0, ly - 8.6, 10.5, 4.2, GLASS_SEA[2])
    a.ellipse2(lx + 3.0, ly - 6.6, 12.0, 4.8, GLASS_SEA[0])
    for k in (-1, 0, 1):
        a.line2([(lx + k * 7.5, ly - 7.4), (lx + k * 8.5, ly - 9.4)], STONE[2], 0.8)
    a.rect2(lx, ly - 4.2, 18.0, 3.6, LIT, lights=True)
    a.box(up[0] + 6, up[0] + 20, up[2] + 8, up[2] + 19, z_top + 5.4, z_top + 7.2, GOLD)
    # ---- low right wing with roof terrace ----
    r0, r1, rv0, rv1, rz, rfl = rw
    a.box(r0, r1, rv0, rv1, 0, rz, CREAM)
    a.poly([(r0, rv1 + .25, 0), (r1, rv1 + .25, 0), (r1, rv1 + .25, 8), (r0, rv1 + .25, 8)], CORAL[1])
    a.poly([(r1 + .25, rv0, 0), (r1 + .25, rv1, 0), (r1 + .25, rv1, 8), (r1 + .25, rv0, 8)], CORAL[0])
    for fl in range(rfl):
        zb = 8 + fl * ((rz - 8) / rfl)
        zt = zb + (rz - 8) / rfl - 4.0
        a.windows_left(rv1 + .22, r0 + 5, r1 - 5, zb + 3, zt, 3, 1, seed=seed + 91 + fl * 3, mx=1.3, mz=1.6, frame=STONE[2], day_mod=5, night_mod=2)
        a.windows_right(r1 + .22, rv0 + 5, rv1 - 5, zb + 3, zt, 3, 1, seed=seed + 97 + fl * 3, mx=1.3, mz=1.6, frame=STONE[1], day_mod=5, night_mod=2)
    _parapet(a, r0, r1, rv0, rv1, rz, 4.8, STONE)
    a.poly([(r0 + 2.4, rv0 + 2.4, rz + .2), (r1 - 2.4, rv0 + 2.4, rz + .2),
            (r1 - 2.4, rv1 - 2.4, rz + .2), (r0 + 2.4, rv1 - 2.4, rz + .2)], CORAL[2])
    # glass stair lantern + green roof on the right wing
    a.box(r0 + 26, r0 + 40, rv0 + 6, rv0 + 18, rz, rz + 9, STONE)
    a.win_left(rv0 + 18.2, r0 + 29, r0 + 37, rz + 2, rz + 7, warm=True, night=True, frame=STONE[2])
    a.win_right(r0 + 40.2, rv0 + 8, rv0 + 16, rz + 2, rz + 7, warm=True, night=True, frame=STONE[1])
    a.planter(r0 + 6, r1 - 6, rv1 - 5.0, rv1 - 2.4, rz, hgt=3.6, pal=CREAM, hedge=LEAF, bloom=SUNFLOWER, z_gap=1.2)
    a.bush(r0 + 10, rv0 + 12, rz + 0.4, 4.8, LEAF, SUNFLOWER)
    a.bush(r1 - 12, rv0 + 14, rz + 0.4, 4.6, LEAF_DEEP)
    # ---- helipad wing in front-left ----
    _helipad_wing(a, hp[0], hp[1], hp[2], hp[3], seed=seed)
    # ---- site: paths, palms, lamps ----
    a.ground_diamond(-40, 92, 34, 6, PAVE_WARM[0], z=0.42)
    a.palm(-94, 88, 0, h=58, r=17, lean=0.4)
    a.tree(90, 88, 0, h=24, r=13, pal=LEAF, bloom=PINK_BLOOM, shadow_col=(196, 186, 192))
    a.palm(92, -72, 0, h=50, r=15, lean=-0.2)
    a.bush(-12, 104, 0, 5.6, LEAF, SUNFLOWER)
    a.bush(70, 96, 0, 5.4, LEAF_DEEP)
    a.bush(-80, 66, 0, 5.0, LEAF)
    a.bush(98, 12, 0, 5.2, LEAF_DEEP, SUNFLOWER)
    _lamp_post(a, -66, 98, 0, 30, WOOD_DARK)
    _lamp_post(a, 58, 92, 0, 30, WOOD_DARK)
    _lamp_post(a, 96, -50, 0, 30, WOOD_DARK)


# ═════════════════════════════════════════════════════════════════════════════
#  PencakarLangit — stepped glass tower with sky gardens and white fins
# ═════════════════════════════════════════════════════════════════════════════
def _glass_block(a, U0, U1, V0, V1, z0, z1, floors, seed, fins=True, fin_step=11.0,
                 frame=(STONE[2], STONE[1]), spandrel=None, cols_min=2, day_mod=7, night_mod=3,
                 inset=2.0, top_pad=3.2, bot_pad=2.4):
    """Curtain-wall tower block: mosaic glass panes, mullions, vertical fins."""
    a.poly([(U0, V1, z0), (U1, V1, z0), (U1, V1, z1), (U0, V1, z1)], frame[0])
    a.poly([(U1, V0, z0), (U1, V1, z0), (U1, V1, z1), (U1, V0, z1)], frame[1])
    fh = (z1 - z0) / floors
    nv = max(cols_min, int(round((U1 - U0 - 2 * inset) / 10.0)))
    nu = max(cols_min, int(round((V1 - V0 - 2 * inset) / 10.0)))
    for f in range(floors):
        zb = z0 + f * fh
        zt = zb + fh
        a.windows_left(V1 + .14, U0 + inset, U1 - inset, zb + bot_pad, zt - top_pad, nv, 1,
                       seed=seed + f * 5, mx=1.0, mz=0.8, frame=None, day_mod=day_mod, night_mod=night_mod)
        a.windows_right(U1 + .14, V0 + inset, V1 - inset, zb + bot_pad, zt - top_pad, nu, 1,
                        seed=seed + 31 + f * 5, mx=1.0, mz=0.8, frame=None, day_mod=day_mod, night_mod=night_mod)
        if spandrel is not None:
            a.poly([(U0, V1 + .18, zb), (U1, V1 + .18, zb), (U1, V1 + .18, zb + 2.6), (U0, V1 + .18, zb + 2.6)], spandrel[0])
            a.poly([(U1 + .18, V0, zb), (U1 + .18, V1, zb), (U1 + .18, V1, zb + 2.6), (U1 + .18, V0, zb + 2.6)], spandrel[1])
    if fins:
        k = U0 + fin_step * 0.75
        while k < U1 - 0.8:
            a.box(k - 0.65, k + 0.65, V1, V1 + 1.8, z0, z1, frame[0])
            k += fin_step
        k = V0 + fin_step * 0.75
        while k < V1 - 0.8:
            a.box(U1, U1 + 1.8, k - 0.65, k + 0.65, z0, z1, frame[1])
            k += fin_step
    a.box(U1 - 0.9, U1 + 1.6, V1 - 0.9, V1 + 1.6, z0, z1, frame[0])
    a.line([(U0, V1 + .2, z1), (U1, V1 + .2, z1)], mix(frame[0], (255, 255, 255), 0.4), 0.8)


def _sky_garden(a, U0, U1, V0, V1, z, seed=0, flower=SUNFLOWER, tree=True, thick=5.4, band=6.0):
    """Overhanging planted terrace slab wrapping the +v and +u faces."""
    a.box(U0 - 2.6, U1 + 2.6, V0 - 2.6, V1 + 2.6, z, z + thick, STONE)
    zt = z + thick
    a.poly([(U0 - 1.6, V1 + 1.8, zt + .2), (U1 + 1.8, V1 + 1.8, zt + .2),
            (U1 + 1.8, V1 - band + 1.8, zt + .2), (U0 - 1.6, V1 - band + 1.8, zt + .2)], LAWN[0])
    a.poly([(U1 + 1.8, V0 - 1.6, zt + .2), (U1 + 1.8, V1 - band + 1.2, zt + .2),
            (U1 - band + 1.8, V1 - band + 1.2, zt + .2), (U1 - band + 1.8, V0 - 1.6, zt + .2)], LAWN_DARK[0])
    a.line([(U0 - 1.6, V1 + 1.9, zt + .25), (U1 + 1.8, V1 + 1.9, zt + .25)], LEAF[2], 0.9)
    a.line([(U1 + 1.9, V0 - 1.6, zt + .25), (U1 + 1.9, V1 + 1.8, zt + .25)], LEAF[2], 0.9)
    nb = max(2, int(round((U1 - U0) / 13.0)))
    for i in range(nb):
        uu = U0 + (U1 - U0) * (i + 0.5) / nb
        a.bush(uu, V1 - band * 0.5 + 1.6, zt + 0.6, r=4.4 if i % 2 == 0 else 3.9,
               pal=(LEAF, LEAF_DEEP, LEAF_SUN)[(i + seed) % 3], bloom=flower if i % 3 == 0 else None)
    nb2 = max(2, int(round((V1 - V0) / 13.0)))
    for i in range(nb2):
        vv = V0 + (V1 - V0) * (i + 0.5) / nb2
        a.bush(U1 - band * 0.5 + 1.6, vv, zt + 0.6, r=4.2 if i % 2 == 0 else 3.7,
               pal=(LEAF_DEEP, LEAF, LEAF_SUN)[(i + seed) % 3], bloom=flower if i % 4 == 1 else None)
    for i in range(nb):
        uu = U0 + (U1 - U0) * (i + 0.25) / nb
        a.circle2(uu - (V1 + 2.2), (uu + V1 + 2.2) * 0.5 - z - 2.2, 2.2, LEAF[1])
        a.circle2(uu - (V1 + 2.2) - 0.8, (uu + V1 + 2.2) * 0.5 - z - 3.4, 1.4, LEAF[2])
    for i in range(nb2):
        vv = V0 + (V1 - V0) * (i + 0.3) / nb2
        a.circle2((U1 + 2.2) - vv, (U1 + 2.2 + vv) * 0.5 - z - 2.2, 2.2, LEAF_DEEP[1])
        a.circle2((U1 + 2.2) - vv + 0.7, (U1 + 2.2 + vv) * 0.5 - z - 3.3, 1.3, LEAF[0])
    if tree:
        a.tree(U1 + 0.6, V1 - 1.0, zt + 0.3, h=18.0, r=9.0, pal=LEAF, bloom=flower, shadow=False)
    return zt


def _pencakar_langit(a, variant):
    v = variant % 3
    a.slab_base(pal=PLAZA, edge=6.5, joints=28)
    a.lawn(-68, 66, 13, 13, LAWN, z=0.35)
    a.lawn(66, 66, 13, 13, LAWN_DARK, z=0.35)
    a.lawn(66, -66, 13, 13, LAWN, z=0.35)
    flower = (SUNFLOWER, PINK_BLOOM, SUNFLOWER)[v]
    accent = (JADE_WALL, CORAL, TERRA)[v]
    wall = (STONE, CREAM, IVORY)[v]

    if v == 0:
        P0, P1, PV0, PV1, pz = -68, 44, -68, 40, 42
        a.ground_diamond(P1 + 8, -14, 8, 46, (206, 194, 200), z=0.12)
        a.box(P0, P1, PV0, PV1, 0, pz, wall)
        a.poly([(P0, PV1 + .25, 0), (P1, PV1 + .25, 0), (P1, PV1 + .25, 8), (P0, PV1 + .25, 8)], GREIGE[1])
        a.poly([(P1 + .25, PV0, 0), (P1 + .25, PV1, 0), (P1 + .25, PV1, 8), (P1 + .25, PV0, 8)], GREIGE[0])
        a.windows_left(PV1 + .2, P0 + 5, P1 - 5, 10, 37, 5, 2, seed=401, mx=2.2, mz=2.4, frame=STONE[2], day_mod=6, night_mod=2)
        a.windows_right(P1 + .2, PV0 + 5, PV1 - 5, 10, 37, 5, 2, seed=419, mx=2.2, mz=2.4, frame=STONE[1], day_mod=6, night_mod=2)
        a.box(P1 - 24, P1 - 4, PV1, PV1 + 12, 28, 31.5, accent)
        a.box(P1 - 23, P1 - 20.8, PV1 + 9.4, PV1 + 11.6, 0, 28, STONE[2])
        a.box(P1 - 7.2, P1 - 5.0, PV1 + 9.4, PV1 + 11.6, 0, 28, STONE[2])
        a.win_left(PV1 + .34, P1 - 21, P1 - 15, 4, 27, warm=True, night=True, frame=WOOD_DARK[1])
        a.win_left(PV1 + .34, P1 - 14, P1 - 8, 4, 27, warm=True, night=True, frame=WOOD_DARK[1])
        _parapet(a, P0, P1, PV0, PV1, pz, 5.4, STONE)
        a.poly([(P0 + 2.4, PV0 + 2.4, pz + .2), (P1 - 2.4, PV0 + 2.4, pz + .2),
                (P1 - 2.4, PV1 - 2.4, pz + .2), (P0 + 2.4, PV1 - 2.4, pz + .2)], PAVE_COOL[0])
        a.lawn(P1 - 20, PV1 - 12, 9, 6, LAWN, z=pz + 0.45)
        a.planter(P1 - 36, P1 - 8, PV1 - 3.2, PV1 - 1.0, pz, hgt=3.6, pal=CREAM, hedge=LEAF, bloom=flower, z_gap=1.2)
        a.planter(P0 + 8, P0 + 26, PV1 - 4.0, PV1 - 1.6, pz, hgt=3.6, pal=CREAM, hedge=LEAF_DEEP, bloom=flower, z_gap=1.2)
        a.bush(P0 + 36, PV1 - 8, pz + 0.4, 4.6, LEAF_SUN, flower)
        a.solar_panel(P0 + 8, P0 + 28, PV0 + 8, PV0 + 22, pz + 1.2, tilt=4.0)
        a.bush(P0 + 14, PV1 - 14, pz + 0.4, 5.0, LEAF, flower)
        a.bush(P1 - 34, PV0 + 16, pz + 0.4, 4.8, LEAF_DEEP)
        T0, T1, TV0, TV1 = -50, 22, -58, 14
        z1 = pz + 5 * 30
        _glass_block(a, T0, T1, TV0, TV1, pz, z1, 5, seed=427, fin_step=10.5, frame=(STONE[2], STONE[1]),
                     spandrel=(STONE[2], STONE[1]), cols_min=4)
        zg = _sky_garden(a, T0, T1, TV0, TV1, z1, seed=1, flower=flower)
        S0, S1, SV0, SV1 = -42, 8, -50, 2
        z2 = zg + 4 * 30
        _glass_block(a, S0, S1, SV0, SV1, zg, z2, 4, seed=443, fin_step=12.5, frame=(STONE[2], STONE[1]),
                     spandrel=(STONE[2], STONE[1]), cols_min=3)
        _parapet(a, S0, S1, SV0, SV1, z2, 5.2, STONE)
        a.poly([(u, v, z2 + .2) for u, v in rr_pts(S0 + 2.4, S1 - 2.4, SV0 + 2.4, SV1 - 2.4, 8, 5)], LAWN[0])
        a.bush(S0 + 12, SV1 - 8, z2 + 0.5, 4.8, LEAF, flower)
        a.bush(S0 + 24, SV0 + 12, z2 + 0.5, 4.4, LEAF_DEEP)
        a.box(S0 + 30, S0 + 48, SV0 + 8, SV0 + 24, z2, z2 + 15, wall)
        a.win_left(SV0 + 24.2, S0 + 34, S0 + 44, z2 + 4, z2 + 12, warm=True, night=True, frame=STONE[2])
        a.win_right(S0 + 48.2, SV0 + 11, SV0 + 21, z2 + 4, z2 + 12, warm=False, night=True, frame=STONE[1])
        a.box(S0 + 28.6, S0 + 49.4, SV0 + 6.6, SV0 + 25.4, z2 + 15, z2 + 18, accent)
        mx, my = a.q(S0 + 48, SV0 + 16, z2 + 18)
        a.line2([(mx, my), (mx, my - 24)], STONE[1], 2.0)
        a.line2([(mx - 0.8, my), (mx - 0.8, my - 24)], STONE[2], 0.8)
        a.circle2(mx, my - 25.5, 2.4, CORAL[0])
        a.circle2(mx, my - 25.5, 1.6, LAMP, lights=True)
        _tower_site(a, flower, hh=87.5, palm_x=-72.0, lamp_x=-30.0)
    elif v == 1:
        P0, P1, PV0, PV1, pz = -62, 46, -66, 42, 40
        a.ground_diamond(P1 + 8, -12, 8, 46, (206, 194, 200), z=0.12)
        a.box(P0, P1, PV0, PV1, 0, pz, wall)
        a.poly([(P0, PV1 + .25, 0), (P1, PV1 + .25, 0), (P1, PV1 + .25, 8), (P0, PV1 + .25, 8)], CORAL[1])
        a.poly([(P1 + .25, PV0, 0), (P1 + .25, PV1, 0), (P1 + .25, PV1, 8), (P1 + .25, PV0, 8)], CORAL[0])
        a.windows_left(PV1 + .2, P0 + 5, P1 - 5, 10, 35, 5, 2, seed=501, mx=2.2, mz=2.4, frame=STONE[2], day_mod=6, night_mod=2)
        a.windows_right(P1 + .2, PV0 + 5, PV1 - 5, 10, 35, 5, 2, seed=519, mx=2.2, mz=2.4, frame=STONE[1], day_mod=6, night_mod=2)
        a.box(P1 - 22, P1 - 4, PV1, PV1 + 11, 28, 31.5, CORAL)
        a.box(P1 - 21, P1 - 18.8, PV1 + 8.6, PV1 + 10.8, 0, 28, STONE[2])
        a.box(P1 - 7.2, P1 - 5.0, PV1 + 8.6, PV1 + 10.8, 0, 28, STONE[2])
        a.win_left(PV1 + .34, P1 - 19, P1 - 13.5, 4, 27, warm=True, night=True, frame=WOOD_DARK[1])
        a.win_left(PV1 + .34, P1 - 12.5, P1 - 7, 4, 27, warm=True, night=True, frame=WOOD_DARK[1])
        _parapet(a, P0, P1, PV0, PV1, pz, 5.4, STONE)
        a.poly([(P0 + 2.4, PV0 + 2.4, pz + .2), (P1 - 2.4, PV0 + 2.4, pz + .2),
                (P1 - 2.4, PV1 - 2.4, pz + .2), (P0 + 2.4, PV1 - 2.4, pz + .2)], PAVE_COOL[0])
        a.lawn(P1 - 20, PV1 - 11, 9, 6, LAWN, z=pz + 0.45)
        a.planter(P1 - 38, P1 - 6, PV1 - 3.2, PV1 - 1.0, pz, hgt=3.6, pal=CREAM, hedge=LEAF, bloom=flower, z_gap=1.2)
        a.planter(P0 + 8, P0 + 26, PV1 - 4.0, PV1 - 1.6, pz, hgt=3.6, pal=CREAM, hedge=LEAF_DEEP, bloom=flower, z_gap=1.2)
        a.bush(P0 + 36, PV1 - 8, pz + 0.4, 4.6, LEAF_SUN, flower)
        a.solar_panel(P0 + 8, P0 + 26, PV0 + 8, PV0 + 22, pz + 1.2, tilt=4.0)
        a.bush(P0 + 14, PV1 - 16, pz + 0.4, 5.0, LEAF, flower)
        T0, T1, TV0, TV1 = -44, 20, -56, 12
        z1 = pz + 5 * 32
        _glass_block(a, T0, T1, TV0, TV1, pz, z1, 5, seed=533, fin_step=11.0, frame=(STONE[2], STONE[1]),
                     spandrel=(STONE[2], STONE[1]), cols_min=4)
        zg1 = _sky_garden(a, T0, T1, TV0, TV1, z1, seed=2, flower=flower)
        S0, S1, SV0, SV1 = -36, 4, -48, 0
        z2 = zg1 + 4 * 31
        _glass_block(a, S0, S1, SV0, SV1, zg1, z2, 4, seed=547, fin_step=11.5, frame=(STONE[2], STONE[1]),
                     spandrel=(STONE[2], STONE[1]), cols_min=3)
        zg2 = _sky_garden(a, S0, S1, SV0, SV1, z2, seed=3, flower=flower, band=5.0)
        L0, L1, LV0, LV1 = -28, -8, -40, -20
        z3 = zg2 + 2 * 25
        _glass_block(a, L0, L1, LV0, LV1, zg2, z3, 2, seed=563, fins=False, frame=(STONE[2], STONE[1]),
                     spandrel=None, cols_min=2, day_mod=5, night_mod=2)
        a.box(L0 - 2.0, L1 + 2.0, LV0 - 2.0, LV1 + 2.0, z3, z3 + 5.0, STONE)
        a.poly([(L0, LV0, z3 + 5.2), (L1, LV0, z3 + 5.2), (L1, LV1, z3 + 5.2), (L0, LV1, z3 + 5.2)], CORAL[2])
        a.box(L0 + 3, L1 - 3, LV0 + 3, LV1 - 3, z3 + 5.0, z3 + 11.0, CORAL)
        a.box(L0 + 1.6, L1 - 1.6, LV0 + 1.6, LV1 - 1.6, z3 + 11.0, z3 + 13.4, CORAL[2])
        mx, my = a.q((L0 + L1) * 0.5, (LV0 + LV1) * 0.5, z3 + 13.4)
        a.line2([(mx, my), (mx, my - 26)], STONE[1], 2.2)
        a.line2([(mx - 0.8, my), (mx - 0.8, my - 26)], STONE[2], 0.8)
        a.circle2(mx, my - 27.5, 2.5, CORAL[0])
        a.circle2(mx, my - 27.5, 1.7, LAMP, lights=True)
        _tower_site(a, flower, hh=87.5, palm_x=-72.0, lamp_x=-30.0)
    else:
        P0, P1, PV0, PV1, pz = -70, 38, -70, 46, 40
        a.ground_diamond(P1 + 8, -14, 8, 48, (206, 194, 200), z=0.12)
        a.box(P0, P1, PV0, PV1, 0, pz, wall)
        a.poly([(P0, PV1 + .25, 0), (P1, PV1 + .25, 0), (P1, PV1 + .25, 9), (P0, PV1 + .25, 9)], accent[1])
        a.poly([(P1 + .25, PV0, 0), (P1 + .25, PV1, 0), (P1 + .25, PV1, 9), (P1 + .25, PV0, 9)], accent[0])
        a.windows_left(PV1 + .2, P0 + 5, P1 - 5, 11, 36, 5, 2, seed=601, mx=2.2, mz=2.4, frame=STONE[2], day_mod=6, night_mod=2)
        a.windows_right(P1 + .2, PV0 + 5, PV1 - 5, 11, 36, 5, 2, seed=619, mx=2.2, mz=2.4, frame=STONE[1], day_mod=6, night_mod=2)
        a.box(P1 - 28, P1 - 4, PV1, PV1 + 10, 26, 29.5, TERRA)
        a.win_left(PV1 + .34, P1 - 26, P1 - 19, 4, 26, warm=True, night=True, frame=WOOD_DARK[1])
        a.win_left(PV1 + .34, P1 - 18, P1 - 11, 4, 26, warm=True, night=True, frame=WOOD_DARK[1])
        a.win_left(PV1 + .34, P1 - 10, P1 - 5.5, 4, 26, warm=False, night=True, frame=WOOD_DARK[1])
        _parapet(a, P0, P1, PV0, PV1, pz, 5.4, STONE)
        a.poly([(u, v, pz + .2) for u, v in rr_pts(P0 + 2.6, P1 - 2.6, PV0 + 2.6, PV1 - 2.6, 10, 5)], PAVE_WARM[0])
        a.lawn(P0 + 22, PV1 - 16, 12, 8, LAWN, z=pz + 0.45)
        a.tree(P0 + 24, PV1 - 20, pz + 0.4, h=19, r=9.5, pal=LEAF, bloom=flower, shadow=False)
        a.planter(P0 + 38, P0 + 62, PV1 - 3.4, PV1 - 1.0, pz, hgt=3.6, pal=CREAM, hedge=LEAF_DEEP, bloom=flower, z_gap=1.2)
        a.planter(P0 + 6, P0 + 18, PV1 - 4.4, PV1 - 2.0, pz, hgt=3.6, pal=CREAM, hedge=LEAF, bloom=flower, z_gap=1.2)
        a.bush(P0 + 32, PV1 - 8, pz + 0.4, 4.6, LEAF_SUN, flower)
        a.solar_panel(P0 + 46, P0 + 64, PV0 + 8, PV0 + 22, pz + 1.2, tilt=4.0)
        T0, T1, TV0, TV1 = -54, 24, -62, 20
        z1 = pz + 4 * 34
        _glass_block(a, T0, T1, TV0, TV1, pz, z1, 4, seed=631, fin_step=12.0, frame=(STONE[2], STONE[1]),
                     spandrel=(TERRA[2], TERRA[1]), cols_min=5, top_pad=3.6, bot_pad=3.2)
        zg = _sky_garden(a, T0, T1, TV0, TV1, z1, seed=4, flower=flower, band=8.0, thick=6.0)
        S0, S1, SV0, SV1 = -44, 2, -54, 8
        z2 = zg + 3 * 32
        _glass_block(a, S0, S1, SV0, SV1, zg, z2, 3, seed=643, fin_step=12.5, frame=(STONE[2], STONE[1]),
                     spandrel=(TERRA[2], TERRA[1]), cols_min=4, top_pad=3.6, bot_pad=3.2)
        _parapet(a, S0, S1, SV0, SV1, z2, 5.2, STONE)
        a.poly([(u, v, z2 + .2) for u, v in rr_pts(S0 + 2.4, S1 - 2.4, SV0 + 2.4, SV1 - 2.4, 8, 5)], LAWN[0])
        _pergola(a, S0 + 8, S0 + 30, SV0 + 8, SV0 + 26, z2 + 0.6, 12.0)
        a.bush(S0 + 13, SV0 + 16, z2 + 0.6, 4.8, LEAF, flower)
        a.bush(S0 + 27, SV0 + 30, z2 + 0.6, 4.4, LEAF_DEEP, flower)
        a.box(S0 + 34, S1 - 4, SV0 + 8, SV0 + 26, z2, z2 + 16, wall)
        a.win_left(SV0 + 26.2, S0 + 38, S1 - 8, z2 + 4, z2 + 12, warm=True, night=True, frame=STONE[2])
        a.win_right(S1 - 3.8, SV0 + 11, SV0 + 23, z2 + 4, z2 + 12, warm=False, night=True, frame=STONE[1])
        a.box(S0 + 32.6, S1 - 2.6, SV0 + 6.6, SV0 + 27.4, z2 + 16, z2 + 19, accent)
        a.box(S0 + 36, S1 - 8, SV0 + 11, SV0 + 22, z2 + 19, z2 + 26, JADE_WALL)
        a.box(S0 + 34.6, S1 - 6.6, SV0 + 9.6, SV0 + 23.4, z2 + 26, z2 + 28.4, STONE[2])
        _tower_site(a, flower, hh=87.5, palm_x=-72.0, lamp_x=-30.0)


# ═════════════════════════════════════════════════════════════════════════════
#  GedungHijau — warm terracotta / timber mid-rise with cascading green terraces
# ═════════════════════════════════════════════════════════════════════════════
def _tower_site(a, flower=PINK_BLOOM, hh=None, palm_x=-76.0, lamp_x=-34.0):
    hh = a.h if hh is None else hh
    px = -hh + 16.0 if palm_x is None else palm_x
    a.palm(px, hh - 22, 0, h=52, r=16, lean=0.4)
    a.tree(hh - 20, hh - 20, 0, h=22, r=12, pal=LEAF, bloom=flower, shadow_col=(194, 186, 190))
    a.bush(hh - 22, -hh + 18, 0, 5.4, LEAF_DEEP, flower)
    a.bush(-hh + 30, hh - 10, 0, 5.2, LEAF, flower)
    a.bush(hh - 8, 16, 0, 5.0, LEAF_DEEP)
    a.bush(-52, hh - 8, 0, 4.8, LEAF_SUN, flower)
    _lamp_post(a, lamp_x, hh - 6, 0, 28, WOOD_DARK)
    _lamp_post(a, hh - 30, hh - 30, 0, 28, WOOD_DARK)


def _warm_block(a, U0, U1, V0, V1, floors, seed, wall, accent, flower,
                ground=36.0, fh=30.0, balc=True, awn=True, louver=True, cols_scale=1.0):
    if floors <= 0:
        z1 = ground
    else:
        z1 = ground + floors * fh
    a.box(U0, U1, V0, V1, 0, z1, wall)
    # plinth
    a.poly([(U0, V1 + .25, 0), (U1, V1 + .25, 0), (U1, V1 + .25, 9), (U0, V1 + .25, 9)], accent[1])
    a.poly([(U1 + .25, V0, 0), (U1 + .25, V1, 0), (U1 + .25, V1, 9), (U1 + .25, V0, 9)], accent[0])
    nv = max(2, int(round((U1 - U0) / 17.0 * cols_scale)))
    nu = max(2, int(round((V1 - V0) / 17.0 * cols_scale)))
    # ground-floor beam + glazing bays
    a.poly([(U0, V1 + .25, 29), (U1, V1 + .25, 29), (U1, V1 + .25, 34), (U0, V1 + .25, 34)], accent[0])
    a.poly([(U1 + .25, V0, 29), (U1 + .25, V1, 29), (U1 + .25, V1, 34), (U1 + .25, V0, 34)], accent[1])
    a.poly([(U0, V1 + .25, 34), (U1, V1 + .25, 34), (U1, V1 + .25, 36), (U0, V1 + .25, 36)], STONE[2])
    a.poly([(U1 + .25, V0, 34), (U1 + .25, V1, 34), (U1 + .25, V1, 36), (U1 + .25, V0, 36)], STONE[1])
    a.windows_left(V1 + .2, U0 + 6, U1 - 6, 6, 29, nv, 1, seed=seed + 3, mx=2.4, mz=1.4,
                   frame=WOOD_DARK[1], day_mod=4, night_mod=2)
    a.windows_right(U1 + .2, V0 + 6, V1 - 6, 6, 29, nu, 1, seed=seed + 7, mx=2.4, mz=1.4,
                    frame=WOOD_DARK[1], day_mod=4, night_mod=2)
    for k in range(nv + 1):
        uu = U0 + 6 + (U1 - U0 - 12) * k / nv
        a.box(uu - 1.3, uu + 1.3, V1, V1 + 1.7, 0, 33, accent)
    for k in range(nu + 1):
        vv = V0 + 6 + (V1 - V0 - 12) * k / nu
        a.box(U1, U1 + 1.7, vv - 1.3, vv + 1.3, 0, 33, accent)
    if awn and nv >= 2:
        bw = (U1 - U0 - 12) / nv
        a.awning_left(U0 + 4.4, U0 + 4.4 + bw * 1.0, V1 + .5, V1 + 9.0, 29.2, 24.0, accent[0], IVORY[0],
                      stripes=max(3, int(round(bw / 6.0))), valance=3.0, support=WOOD_DARK)
    # upper floors
    for f in range(max(0, floors)):
        zb = ground + f * fh
        a.poly([(U0, V1 + .25, zb), (U1, V1 + .25, zb), (U1, V1 + .25, zb + 3.4), (U0, V1 + .25, zb + 3.4)], accent[0] if f % 2 == 0 else STONE[2])
        a.poly([(U1 + .25, V0, zb), (U1 + .25, V1, zb), (U1 + .25, V1, zb + 3.4), (U1 + .25, V0, zb + 3.4)], accent[1] if f % 2 == 0 else STONE[1])
        a.windows_left(V1 + .22, U0 + 5, U1 - 5, zb + 8, zb + 24, nv, 1, seed=seed + 11 + f * 5, mx=2.2, mz=1.8,
                       frame=STONE[2], day_mod=5, night_mod=2)
        a.windows_right(U1 + .22, V0 + 5, V1 - 5, zb + 8, zb + 24, nu, 1, seed=seed + 23 + f * 5, mx=2.2, mz=1.8,
                        frame=STONE[1], day_mod=5, night_mod=2)
        # timber louver screen over the right-most upper bay
        if louver:
            lu0 = U1 - 5 - (U1 - U0 - 10) / nv
            lu1 = U1 - 5
            for k in range(1, 5):
                uu = lu0 + (lu1 - lu0) * k / 5.0
                a.box(uu - 0.65, uu + 0.65, V1, V1 + 1.8, zb + 7, zb + 25, WOOD)
            a.box(lu0 - 0.8, lu1 + 0.8, V1, V1 + 2.1, zb + 24.0, zb + 26.0, WOOD_DARK)
        # flower boxes under alternating +v windows
        for ci in range(0, max(0, nv - 1), 2):
            ua = U0 + 5 + (U1 - U0 - 10) * ci / nv + 2.2
            ub = U0 + 5 + (U1 - U0 - 10) * (ci + 1) / nv - 2.2
            a.box(ua, ub, V1, V1 + 3.2, zb + 4.2, zb + 6.8, CREAM)
            a.bush((ua + ub) * 0.5 - (ub - ua) * 0.24, V1 + 2.2, zb + 6.8, r=3.6, pal=LEAF, bloom=flower)
            a.bush((ua + ub) * 0.5 + (ub - ua) * 0.2, V1 + 2.2, zb + 6.8, r=3.3, pal=LEAF_DEEP)
        # deep planted balconies wrapping the +u face
        if balc and f >= 0:
            va0, vb0 = V0 + 4, V1 - 4
            a.box(U1, U1 + 7.2, va0, vb0, zb + 3.4, zb + 6.4, STONE)
            a.rail_right(U1 + 7.2, va0, vb0, zb + 6.4, h=8.6, slab=False)
            a.box(U1 + 3.8, U1 + 7.0, va0 + 2.4, vb0 - 2.4, zb + 6.4, zb + 9.0, CREAM)
            nbs = max(2, int(round((vb0 - va0 - 8) / 12.0)))
            for k in range(nbs):
                vv = va0 + 4.5 + (vb0 - va0 - 9) * (k + 0.5) / nbs
                a.bush(U1 + 5.4, vv, zb + 9.0, r=4.3 if k % 2 == 0 else 3.8,
                       pal=(LEAF, LEAF_DEEP, LEAF_SUN)[(k + f + seed) % 3], bloom=flower if k % 2 == 0 else None)
            for k in range(nbs + 1):
                vv = va0 + 3 + (vb0 - va0 - 6) * k / nbs
                a.circle2((U1 + 7.6) - vv, (U1 + 7.6 + vv) * 0.5 - zb - 5.2, 2.0, LEAF[1])
                a.circle2((U1 + 7.6) - vv + 0.6, (U1 + 7.6 + vv) * 0.5 - zb - 6.3, 1.3, LEAF[2])
    _parapet(a, U0, U1, V0, V1, z1, 5.2, accent)
    return z1


def _green_roof(a, U0, U1, V0, V1, z, flower, seed=0, perg=True, tree=True, solar=True,
                cafe=False, tank=False):
    """Lush roof garden laid inside an existing parapet at height z."""
    a.poly([(u, v, z + .2) for u, v in rr_pts(U0 + 2.6, U1 - 2.6, V0 + 2.6, V1 - 2.6, 7, 5)], PAVE_WARM[0])
    a.poly([(u, v, z + .3) for u, v in rr_pts(U0 + 7, U1 - 11, V0 + 7, V1 - 9, 6, 5)], LAWN[0])
    # subtle lawn stripes
    for i in range(4):
        vv = V0 + 9 + (V1 - V0 - 20) * i / 4.0
        a.poly([(U0 + 9, vv, z + .35), (U1 - 13, vv, z + .35),
                (U1 - 13, vv + (V1 - V0 - 20) / 8.0, z + .35), (U0 + 9, vv + (V1 - V0 - 20) / 8.0, z + .35)], LAWN[1])
    if perg:
        _pergola(a, U0 + 9, U0 + 28, V0 + 9, V0 + 25, z + 0.6, 12.0)
        a.bush(U0 + 15, V0 + 16, z + 0.6, 4.8, LEAF, flower)
        a.bush(U0 + 23, V0 + 21, z + 0.6, 4.4, LEAF_DEEP)
    if tree:
        a.tree(U1 - 18, V0 + 16, z + 0.4, h=19.0, r=9.5, pal=LEAF, bloom=flower, shadow=False)
    if solar:
        a.solar_panel(U1 - 26, U1 - 6, V1 - 13, V1 - 5.2, z + 1.0, tilt=3.5)
    if cafe:
        a.parasol(U1 - 20, V1 - 17, z + 0.5, r=11.0, col_a=flower, col_b=IVORY)
        a.cafe_set(U1 - 20, V1 - 17, z + 0.5, r=8.0, umbrella=False)
    if tank:
        _tank(a, U0 + 8, V1 - 12, z + 0.6, r=5.2, h=11.0)
    a.planter(U0 + 8, U1 - 8, V1 - 4.6, V1 - 2.0, z, hgt=3.4, pal=CREAM, hedge=LEAF, bloom=flower, z_gap=1.1)


def _gedung_hijau(a, variant):
    v = variant % 3
    a.slab_base(pal=PLAZA, edge=6.0, joints=30)
    a.lawn(-72, 70, 12, 12, LAWN, z=0.35)
    a.lawn(72, 70, 12, 12, LAWN_DARK, z=0.35)
    a.lawn(72, -70, 12, 12, LAWN, z=0.35)
    flower = (SUNFLOWER, PINK_BLOOM, SUNFLOWER)[v]
    accent = (TERRA, SAGE, WOOD)[v]
    wall = (IVORY, CREAM, CREAM)[v]

    if v == 0:
        A = (-80, -8, -74, -8, 6, 30.0)
        B = (-8, 52, -60, 10, 4, 30.0)
        C = (6, 66, 10, 62, 2, 30.0)
        fcol, seed = ((LEAF, LEAF_DEEP, LEAF_SUN), 701)
    elif v == 1:
        A = (-78, -10, -76, -10, 7, 30.0)
        B = (-10, 46, -62, 8, 5, 30.0)
        C = (2, 58, 8, 60, 2, 30.0)
        fcol, seed = ((LEAF_SUN, LEAF, LEAF_DEEP), 731)
    else:
        A = (-82, -6, -74, -6, 7, 28.5)
        B = (-6, 54, -64, 8, 2, 30.0)
        C = (0, 68, 8, 64, 4, 30.0)
        fcol, seed = ((LEAF_DEEP, LEAF_SUN, LEAF), 761)

    # cast shade on the plaza
    a.ground_diamond(58, 24, 14, 52, (206, 194, 198), z=0.12)
    # ---- block A: tall back-left ----
    U0, U1, V0, V1, nfl, fh = A
    zA = _warm_block(a, U0, U1, V0, V1, nfl, seed, wall, accent, flower, ground=36.0, fh=fh)
    _green_roof(a, U0, U1, V0, V1, zA, flower, seed=seed, perg=True, tree=True, solar=True, cafe=False, tank=True)
    # ---- block B: mid-right ----
    U0, U1, V0, V1, nfl, fh = B
    zB = _warm_block(a, U0, U1, V0, V1, nfl, seed + 17, wall, accent, flower, ground=36.0, fh=fh)
    _green_roof(a, U0, U1, V0, V1, zB, flower, seed=seed + 17, perg=True, tree=True, solar=True, cafe=True, tank=False)
    # ---- block C: low front street wing ----
    U0, U1, V0, V1, nfl, fh = C
    zC = _warm_block(a, U0, U1, V0, V1, nfl, seed + 29, wall, accent, flower, ground=36.0, fh=fh)
    _green_roof(a, U0, U1, V0, V1, zC, flower, seed=seed + 29, perg=True, tree=True, solar=True, cafe=True, tank=False)
    # a few extra bushes spilling over the C roof edge toward the plaza
    for k in range(3):
        uu = U0 + 12 + (U1 - U0 - 26) * k / 2.4
        a.bush(uu, V1 + 2.8, zC + 4.2, r=4.2, pal=LEAF if k % 2 == 0 else LEAF_DEEP, bloom=flower)
    _tower_site(a, flower, hh=90.0, palm_x=-74.0, lamp_x=-28.0)


# ═════════════════════════════════════════════════════════════════════════════
#  Masjid — cream + jade Indonesian mosque with bulb dome, crescent, minarets
# ═════════════════════════════════════════════════════════════════════════════
def _crescent_pts(x, y, R, cut=0.42, cut_y=-0.12, cr=0.86, n=10):
    """Outline polygon of a crescent opening to the upper right."""
    dx, dy = cut * R, cut_y * R
    d = math.hypot(dx, dy)
    a = (d * d + R * R - (cr * R) ** 2) / (2 * d)
    h = math.sqrt(max(0.0, R * R - a * a))
    ux, uy = dx / d, dy / d
    px, py = -uy, ux
    I1 = (x + a * ux + h * px, y + a * uy + h * py)
    I2 = (x + a * ux - h * px, y + a * uy - h * py)
    a1 = math.atan2(I1[1] - y, I1[0] - x)
    a2 = math.atan2(I2[1] - y, I2[0] - x)
    if (a2 - a1) % (2 * math.pi) < math.pi:
        a1, a2 = a2, a1
    span = (a2 - a1) % (2 * math.pi)
    outer = [(x + R * math.cos(a1 + span * i / n), y + R * math.sin(a1 + span * i / n)) for i in range(n + 1)]
    c2x, c2y = x + dx, y + dy
    b1 = math.atan2(I2[1] - c2y, I2[0] - c2x)
    b2 = math.atan2(I1[1] - c2y, I1[0] - c2x)
    target = math.atan2(-dy, -dx)
    e = b2
    while e < b1:
        e += 2 * math.pi
    chosen = e
    for cand in (e, e - 2 * math.pi, e + 2 * math.pi):
        lo, hi = (b1, cand) if cand >= b1 else (cand, b1)
        t = target
        while t < lo:
            t += 2 * math.pi
        if t <= hi:
            chosen = cand
            break
    inner = [(c2x + cr * R * math.cos(b1 + (chosen - b1) * i / n),
              c2y + cr * R * math.sin(b1 + (chosen - b1) * i / n)) for i in range(n + 1)]
    return outer + inner[1:-1]


def _bulb_dome(a, cu, cv, z, r, H, finial=True, fin_scale=1.0, dome_scale=1.0,
               body=(70, 162, 132), dark=(40, 106, 106), hi=(132, 208, 174), spec=(198, 240, 212)):
    """Smooth jade bulb / onion dome with shading gores, gold finial and crescent."""
    x0 = cu - cv
    yb = (cu + cv) * 0.5 - z
    rx0, ry0 = r * 1.4142, r * 0.7071

    def rad(t):
        t = max(0.0, min(1.0, t))
        return r * ((1.0 - t ** 1.65) ** 0.72) * (1.0 + 0.17 * math.sin(math.pi * min(1.0, t / 0.62)))

    ts = [i / 26.0 for i in range(27)]
    outline = [(x0 - rx0, yb)]
    for i in range(1, 12):
        th = math.pi - math.pi * i / 12
        outline.append((x0 + rx0 * math.cos(th), yb + ry0 * math.sin(th)))
    outline.append((x0 + rx0, yb))
    outline += [(x0 + rad(t) * 1.4142, yb - H * t) for t in ts[1:]]
    outline += [(x0 - rad(t) * 1.4142, yb - H * t) for t in reversed(ts[1:-1])]
    a.poly2(outline, body)
    # shaded right flank
    sh = [(x0 + rx0, yb)]
    sh += [(x0 + rad(t) * 1.4142, yb - H * t) for t in ts[1:]]
    sh += [(x0 + rad(t) * 1.4142 * 0.24, yb - H * t) for t in reversed(ts[:-1])]
    sh += [(x0 + rx0 * 0.24, yb + ry0 * 0.97), (x0 + rx0 * 0.72, yb + ry0 * 0.70)]
    a.poly2(sh, dark)
    # sunlit left flank band
    hl = []
    for t in ts[2:-3]:
        hl.append((x0 - rad(t) * 1.4142, yb - H * t))
    for t in reversed(ts[2:-3]):
        hl.append((x0 - rad(t) * 1.4142 * 0.60, yb - H * t))
    a.poly2(hl, hi)
    # specular streak upper-left
    sp = []
    for t in ts[7:18]:
        sp.append((x0 - rad(t) * 1.4142 * 0.82, yb - H * t))
    for t in reversed(ts[7:18]):
        sp.append((x0 - rad(t) * 1.4142 * 0.52, yb - H * t))
    a.poly2(sp, spec)
    # gore / meridian lines
    for phi in (30, 64, 108, 142, 168):
        cp, sp_ = math.cos(math.radians(phi)), math.sin(math.radians(phi))
        pts = []
        for t in ts:
            rr = rad(t) * dome_scale
            pts.append((x0 + rr * 1.4142 * cp, yb - H * t + rr * 0.7071 * sp_))
        a.line2(pts, mix(dark, body, 0.25) if cp > 0 else mix(body, hi, 0.3), 0.7 if cp > 0 else 0.55)
    # base rim highlight
    for i in range(1, 12):
        th = math.pi - math.pi * i / 12
        px, py = x0 + rx0 * 0.98 * math.cos(th), yb + ry0 * 0.98 * math.sin(th)
        if i > 1:
            a.line2([prev, (px, py)], mix(body, spec, 0.45) if i > 6 else mix(body, dark, 0.25), 1.1)
        prev = (px, py)
    if finial:
        fs = fin_scale
        yt = yb - H
        a.line2([(x0, yt + 1), (x0, yt - 7 * fs)], GOLD_DEEP[1], 1.7 * fs)
        a.line2([(x0 - 0.5, yt + 1), (x0 - 0.5, yt - 7 * fs)], GOLD[2], 0.7 * fs)
        a.circle2(x0, yt - 5.0 * fs, 3.0 * fs, GOLD[1])
        a.circle2(x0, yt - 5.0 * fs, 2.1 * fs, GOLD[0])
        a.circle2(x0 - 0.7 * fs, yt - 5.6 * fs, 1.0 * fs, GOLD[2])
        cy = yt - 14.0 * fs
        crescent = _crescent_pts(x0, cy, 7.6 * fs)
        a.poly2(crescent, GOLD[0])
        a.poly2(crescent, LAMP, lights=True)


def _minaret(a, cu, cv, z0=8.0, glow=True, extra=0.0):
    """Slim cream minaret with jade bands, two balconies/galleries, lantern cap."""
    # base block
    a.box(cu - 8.6, cu + 8.6, cv - 8.6, cv + 8.6, z0, z0 + 22, CREAM)
    a.box(cu - 9.6, cu + 9.6, cv - 9.6, cv + 9.6, z0 + 22, z0 + 25.5, JADE_WALL)
    # shaft
    s_top = z0 + 114
    a.box(cu - 5.2, cu + 5.2, cv - 5.2, cv + 5.2, z0 + 25.5, s_top, CREAM)
    for zz in (z0 + 40, z0 + 62, z0 + 84, z0 + 102):
        a.box(cu - 5.7, cu + 5.7, cv - 5.7, cv + 5.7, zz, zz + 2.8, JADE_WALL)
        a.arch_left(cv + 5.3, cu - 2.5, cu + 2.5, zz - 9.5, zz - 2.0, GLASS_DEEP[1], trim=JADE_WALL, trim_w=1.1, n=5, night_lit=glow)
        a.arch_right(cu + 5.3, cv - 2.5, cv + 2.5, zz - 9.5, zz - 2.0, GLASS_DEEP[1], trim=JADE_WALL, trim_w=1.1, n=5, night_lit=glow)
    # corbels under main gallery
    for k in (-6.0, 0.0, 6.0):
        a.box(cu + k - 1.0, cu + k + 1.0, cv + 5.2, cv + 8.0, s_top - 5.5, s_top, STONE[2])
        a.box(cu + 5.2, cu + 8.0, cv + k - 1.0, cv + k + 1.0, s_top - 5.5, s_top, STONE[1])
    # main gallery slab
    gz = s_top
    a.box(cu - 10.0, cu + 10.0, cv - 10.0, cv +10.0, gz, gz + 4.2, STONE)
    a.poly([(cu - 10.0, cv + 10.2, gz + .4), (cu + 10.0, cv + 10.2, gz + .4), (cu + 10.0, cv + 10.2, gz + 1.8), (cu - 10.0, cv + 10.2, gz + 1.8)], JADE_WALL[0])
    a.poly([(cu + 10.2, cv - 10.0, gz + .4), (cu + 10.2, cv + 10.0, gz + .4), (cu + 10.2, cv + 10.0, gz + 1.8), (cu + 10.2, cv - 10.0, gz + 1.8)], JADE_WALL[1])
    # upper shaft
    u_top = gz + 34 + extra
    a.box(cu - 3.7, cu + 3.7, cv - 3.7, cv + 3.7, gz + 4.2, u_top, CREAM)
    a.arch_left(cv + 3.85, cu - 2.0, cu + 2.0, gz + 12, gz + 19, GLASS_DEEP[1], trim=JADE_WALL, trim_w=0.9, n=5, night_lit=glow)
    a.arch_right(cu + 3.85, cv - 2.0, cv + 2.0, gz + 12, gz + 19, GLASS_DEEP[1], trim=JADE_WALL, trim_w=0.9, n=5, night_lit=glow)
    # main gallery railing (drawn over shaft so the balcony ring is visible)
    for (uu, vv) in ((cu - 10.0, cv + 10.0), (cu - 3.4, cv + 10.0), (cu + 3.4, cv + 10.0), (cu + 10.0, cv + 10.0),
                     (cu + 10.0, cv - 10.0), (cu + 10.0, cv - 3.4), (cu + 10.0, cv + 3.4)):
        a.box(uu - 0.8, uu + 0.8, vv - 0.8, vv + 0.8, gz + 4.2, gz + 13.0, STONE[2])
    a.box(cu - 10.0, cu + 10.0, cv + 9.4, cv + 10.6, gz + 12.2, gz + 13.6, JADE_WALL[0])
    a.box(cu + 9.4, cu + 10.6, cv - 10.0, cv + 10.0, gz + 12.2, gz + 13.6, JADE_WALL[1])
    a.box(cu - 10.0, cu + 10.0, cv + 9.4, cv + 10.6, gz + 7.8, gz + 8.8, STONE[2])
    a.box(cu + 9.4, cu + 10.6, cv - 10.0, cv + 10.0, gz + 7.8, gz + 8.8, STONE[1])
    # small upper balcony
    bz = u_top - 3.0
    a.box(cu - 6.0, cu + 6.0, cv - 6.0, cv + 6.0, bz, bz + 2.8, STONE)
    for (uu, vv) in ((cu - 6.0, cv + 6.0), (cu + 6.0, cv + 6.0), (cu + 6.0, cv - 6.0)):
        a.box(uu - 0.7, uu + 0.7, vv - 0.7, vv + 0.7, bz + 2.8, bz + 9.0, STONE[2])
    a.box(cu - 6.0, cu + 6.0, cv + 5.4, cv + 6.4, bz + 8.2, bz + 9.4, JADE_WALL[0])
    a.box(cu + 5.4, cu + 6.4, cv - 6.0, cv + 6.0, bz + 8.2, bz + 9.4, JADE_WALL[1])
    # lantern pavilion with arched openings
    pz = u_top
    a.box(cu - 4.6, cu + 4.6, cv - 4.6, cv + 4.6, pz, pz + 14.0, CREAM)
    for k in (-2.4, 2.4):
        a.arch_left(cv + 4.75, cu + k - 2.2, cu + k + 2.2, pz + 2.0, pz + 8.6, JADE_DEEP[1], trim=STONE[2], trim_w=1.0, n=5, night_lit=glow)
        a.arch_right(cu + 4.75, cv + k - 2.2, cv + k + 2.2, pz + 2.0, pz + 8.6, JADE_DEEP[1], trim=STONE[1], trim_w=1.0, n=5, night_lit=glow)
    a.box(cu - 5.6, cu + 5.6, cv - 5.6, cv + 5.6, pz + 14.0, pz + 17.2, JADE_WALL)
    a.box(cu - 4.4, cu + 4.4, cv - 4.4, cv + 4.4, pz + 17.2, pz + 19.0, STONE[2])
    _bulb_dome(a, cu, cv, pz + 19.0, 4.9, 14.0, finial=True, fin_scale=0.62,
               body=(78, 168, 136), dark=(44, 112, 108), hi=(140, 214, 180), spec=(202, 242, 216))


def _masjid(a, variant):
    v = variant % 3
    a.slab_base(pal=PLAZA, edge=8.0, joints=36)
    jade = (JADE_WALL, JADE_DEEP, JADE_WALL)[v]
    # outer garden corners on the lower slab
    a.lawn(112, 110, 10, 10, LAWN, z=0.35)
    a.lawn(-112, 110, 10, 10, LAWN_DARK, z=0.35)
    a.lawn(110, -112, 10, 10, LAWN, z=0.35)
    # raised cream platform
    PX0, PX1, PY0, PY1, pz = -102, 94, -102, 96, 8.0
    a.ground_diamond(PX1 + 8, 10, 8, 72, (206, 194, 200), z=0.12)
    a.box(PX0, PX1, PY0, PY1, 0, pz, CREAM)
    a.box(PX0 - 1.6, PX1 + 1.6, PY1 - 1.2, PY1 + 2.0, 0, pz + 1.6, STONE)
    a.box(PX1 - 1.2, PX1 + 2.0, PY0 - 1.6, PY1 + 2.0, 0, pz + 1.6, STONE)
    # platform forecourt lawns
    a.lawn(58, 58, 25, 25, LAWN, z=pz + 0.45)
    a.lawn(-78, 76, 13, 13, LAWN_DARK, z=pz + 0.45)
    a.ground_diamond(58, 58, 20, 3.0, PAVE_WARM[0], z=pz + 0.5)
    a.ground_diamond(58, 58, 3.0, 20, PAVE_WARM[0], z=pz + 0.5)
    # reflecting pool in front of the porch
    a.box(-52, -4, 52, 86, pz, pz + 3.0, STONE)
    a.poly([(-49.5, 83.5, pz + 3.2), (-6.5, 83.5, pz + 3.2), (-6.5, 54.5, pz + 3.2), (-49.5, 54.5, pz + 3.2)], GLASS[1])
    a.poly([(-46, 80, pz + 3.3), (-22, 80, pz + 3.3), (-14, 58, pz + 3.3), (-38, 58, pz + 3.3)], GLASS[0])
    a.poly([(-19, 80, pz + 3.35), (-12, 80, pz + 3.35), (-8, 58, pz + 3.35), (-15, 58, pz + 3.35)], GLASS[2])
    a.poly([(-44, 64, pz + 3.36), (-11, 64, pz + 3.36), (-11, 57, pz + 3.36), (-44, 57, pz + 3.36)], GLASS_DEEP[1])
    # small centre fountain jet bowl
    a.cylinder(-28, 69.5, pz + 3.0, 5.0, 5.0, STONE)
    a.ellipse2(-28 - 69.5, (-28 + 69.5) * 0.5 - pz - 8.2, 6.5, 3.0, GLASS[2])
    a.ellipse2(-28 - 69.5 - 1.0, (-28 + 69.5) * 0.5 - pz - 8.8, 3.2, 1.4, (226, 248, 242))
    # ---- main prayer hall ----
    U0, U1, V0, V1 = -82, 22, -84, 20
    HZ = 104.0
    a.box(U0, U1, V0, V1, pz, HZ, CREAM)
    # jade dado band
    a.poly([(U0, V1 + .25, pz), (U1, V1 + .25, pz), (U1, V1 + .25, pz + 17), (U0, V1 + .25, pz + 17)], jade[1])
    a.poly([(U1 + .25, V0, pz), (U1 + .25, V1, pz), (U1 + .25, V1, pz + 17), (U1 + .25, V0, pz + 17)], jade[0])
    a.line([(U0, V1 + .3, pz + 17), (U1, V1 + .3, pz + 17)], jade[2], 1.0)
    # cornice band
    a.poly([(U0, V1 + .28, 92), (U1, V1 + .28, 92), (U1, V1 + .28, 104), (U0, V1 + .28, 104)], STONE[2])
    a.poly([(U1 + .28, V0, 92), (U1 + .28, V1, 92), (U1 + .28, V1, 104), (U1 + .28, V0, 104)], STONE[1])
    a.poly([(U0, V1 + .32, 92), (U1, V1 + .32, 92), (U1, V1 + .32, 95), (U0, V1 + .32, 95)], jade[0])
    a.poly([(U1 + .32, V0, 92), (U1 + .32, V1, 92), (U1 + .32, V1, 95), (U1 + .32, V0, 95)], jade[1])
    a.poly([(U0, V1 + .32, 100.5), (U1, V1 + .32, 100.5), (U1, V1 + .32, 102.2), (U0, V1 + .32, 102.2)], GOLD_DEEP[1])
    a.poly([(U1 + .32, V0, 100.5), (U1 + .32, V1, 100.5), (U1 + .32, V1, 102.2), (U1 + .32, V0, 102.2)], GOLD_DEEP[0])
    # tall arched windows on +v (sunlit) face
    for (ua, ub) in ((-76, -64), (-58, -46), (-4, 8)):
        a.arch_left(V1 + .34, ua, ub, 28, 68, GLASS_DEEP[1], trim=jade, trim_w=2.6, glass_hi=GLASS[2], night_lit=True)
        a.line([(ua - 2.6, V1 + .4, 28), (ub + 2.6, V1 + .4, 28)], GOLD_DEEP[1], 1.4)
    # arched windows on +u (shaded) face
    for (va, vb) in ((-76, -64), (-56, -44), (-36, -24), (-16, -4)):
        a.arch_right(U1 + .34, va, vb, 28, 68, GLASS_DEEP[1], trim=jade, trim_w=2.6, night_lit=True)
        a.line([(U1 + .4, va - 2.6, 28), (U1 + .4, vb + 2.6, 28)], GOLD_DEEP[0], 1.4)
    if v != 1:
        a.arch_right(U1 + .34, 2, 14, pz, 38, JADE_DEEP[1], trim=GOLD_DEEP, trim_w=2.8, night_lit=True)
        a.box(U1, U1 + 9.0, 0, 16, pz, pz + 2.2, STONE)
        a.box(U1 + 9.0, U1 + 12.0, 1.5, 14.5, pz, pz + 1.2, STONE)
    # ---- colonnaded arched porch (serambi) on the sunlit face ----
    PV0, PV1 = 20.0, 43.0
    a.box(-48, -8, V1, 47.5, pz, pz + 4.0, STONE)
    a.box(-48, -8, 47.5, 51.0, 4.0, pz + 1.4, STONE)
    a.box(-48, -8, 51.0, 53.5, 4.0, pz - 1.2, GREIGE)
    # The entry is in the centre arch, not a second set of luminous doors
    # drawn through the canopy from the wall behind the porch.
    col_u = (-46.0, -33.0, -20.0, -7.0)
    for i in range(3):
        ua, ub = col_u[i] + 1.8, col_u[i + 1] - 1.8
        a.poly([(ua, PV1 + .55, pz + 4), (ub, PV1 + .55, pz + 4), (ub, PV1 + .55, 60), (ua, PV1 + .55, 60)], CREAM[0])
        a.arch_left(PV1 + .65, ua + 1.8, ub - 1.8, pz + 4, 43.5, GLASS_DEEP[1] if i != 1 else JADE_DEEP[1],
                    trim=STONE[2], trim_w=1.8, glass_hi=GLASS_DEEP[2] if i != 1 else None, night_lit=True)
    for uc in col_u:
        a.box(uc - 1.9, uc + 1.9, PV1 - 2.6, PV1 + 1.0, pz + 4, 61, CREAM)
        a.box(uc - 2.4, uc + 2.4, PV1 - 3.0, PV1 + 1.4, pz + 4, pz + 13, STONE[2])
        a.box(uc - 2.5, uc + 2.5, PV1 - 3.1, PV1 + 1.5, 56.5, 60.5, STONE[2])
        a.box(uc - 2.1, uc + 2.1, PV1 - 2.8, PV1 + 1.2, 46.0, 48.2, GOLD_DEEP[1])
    # Matching cornice and a tiled central roof over the entrance.
    a.box(-50.5,-5.5,V1,46.5,60.5,66.5,CREAM)
    a.box(-51.5,-4.5,20.0,47.5,66.5,68.5,jade)
    a.line([(-51.5,47.6,64),(-4.5,47.6,64)],GOLD[1],1.5)
    # hanging warm lanterns inside the porch (attached under the roof)
    for pu in (-39.5, -26.5, -13.5):
        sx, sy = a.q(pu, PV1 - 2.5, 54.0)
        a.line2([(sx, sy - 7), (sx, sy - 1.5)], WOOD_DARK[1], 1.1)
        a.circle2(sx, sy, 2.6, GOLD[1])
        a.circle2(sx, sy, 2.0, WARM_HI)
        a.circle2(sx - 0.5, sy - 0.5, 0.8, (255, 252, 238))
        a.circle2(sx, sy, 2.1, LAMP, lights=True)
    # ---- variant massing additions ----
    if v == 1:
        # side prayer wing along the shaded +u face
        W0, W1, WV0, WV1, WZ = 22.0, 42.0, -72.0, 8.0, 36.0
        a.box(W0, W1, WV0, WV1, pz, WZ, CREAM)
        a.poly([(W0, WV1 + .25, pz), (W1, WV1 + .25, pz), (W1, WV1 + .25, pz + 12), (W0, WV1 + .25, pz + 12)], jade[1])
        a.poly([(W1 + .25, WV0, pz), (W1 + .25, WV1, pz), (W1 + .25, WV1, pz + 12), (W1 + .25, WV0, pz + 12)], jade[0])
        a.poly([(W0, WV1 + .25, WZ - 5), (W1, WV1 + .25, WZ - 5), (W1, WV1 + .25, WZ), (W0, WV1 + .25, WZ)], STONE[2])
        a.poly([(W1 + .25, WV0, WZ - 5), (W1 + .25, WV1, WZ - 5), (W1 + .25, WV1, WZ), (W1 + .25, WV0, WZ)], STONE[1])
        for (va, vb) in ((-64, -48), (-40, -24), (-16, 0)):
            a.arch_right(W1 + .34, va, vb, pz + 2, 26, GLASS_DEEP[1], trim=jade, trim_w=2.2, night_lit=True)
        a.arch_left(WV1 + .34, 26, 38, pz + 2, 26, GLASS_DEEP[1], trim=jade, trim_w=2.2, glass_hi=GLASS[2], night_lit=True)
        _parapet(a, W0, W1, WV0, WV1, WZ, 4.6, jade)
        a.ground_diamond(32, -32, 6.4, 28, LAWN[0], z=WZ + 0.35)
        a.bush(31, -54, WZ + 0.4, 4.6, LEAF, SUNFLOWER)
        a.bush(32, -28, WZ + 0.4, 4.4, LEAF_DEEP)
        a.bush(33, -4, WZ + 0.4, 4.2, LEAF, PINK_BLOOM)
        a.box(W1, W1 + 8.5, 0, 14, pz, pz + 2.2, STONE)
        a.box(W1 + 8.5, W1 + 11.5, 1.5, 12.5, pz - 2.0, pz + 1.2, STONE)
    dome_r, dome_h = ((33.0, 60.0), (32.5, 64.0), (33.5, 58.0))[v]
    # ---- jade bulb dome on drum + collar ----
    du, dv = -30.0, -32.0
    a.cylinder(du, dv, HZ, 35.5, 11.0, CREAM, stripes=False)
    # drum windows
    dx0 = du - dv
    dyb = (du + dv) * 0.5 - HZ
    drx, dry = 35.5 * 1.4142, 35.5 * 0.7071
    for k in (-0.78, -0.52, -0.26, 0.0, 0.26, 0.52, 0.78):
        wx = dx0 + k * drx * 0.92
        wy = dyb + dry * math.sqrt(max(0.0, 1.0 - (k * 0.92) ** 2)) - 7.2
        wc = GLASS_DEEP[1] if abs(k) > 0.1 else GLASS_DEEP[0]
        a.rect2(wx, wy, 3.0, 6.0, wc, radius=1.2)
        a.circle2(wx, wy - 2.9, 1.5, wc)
        if (v + int(round((k + 1) * 10))) % 3 != 1:
            a.rect2(wx, wy, 2.2, 5.2, (255, 196, 108, 190), lights=True)
            a.circle2(wx, wy - 2.6, 1.1, (255, 214, 140, 200), lights=True)
    col_r = dome_r + 1.6
    a.cylinder(du, dv, HZ + 11.0, col_r, 8.0, jade)
    a.ellipse2(dx0, dyb - 19.0, col_r * 1.45, col_r * 0.72, jade[2])
    a.ellipse2(dx0 - 9.0, dyb - 20.5, col_r * 0.78, col_r * 0.36, mix(jade[2], (255, 255, 255), 0.35))
    _bulb_dome(a, du, dv, HZ + 19.0, dome_r, dome_h, finial=True, fin_scale=1.25)
    # roof parapet trim + corner finials (silhouette varies by variant)
    a.poly([(U0 - 1.4, V1 + 1.4, HZ), (U1 + 1.4, V1 + 1.4, HZ), (U1 + 1.4, V1 + 1.4, HZ + 3.6), (U0 - 1.4, V1 + 1.4, HZ + 3.6)], CREAM[0])
    a.poly([(U1 + 1.4, V0 - 1.4, HZ), (U1 + 1.4, V1 + 1.4, HZ), (U1 + 1.4, V1 + 1.4, HZ + 3.6), (U1 + 1.4, V0 - 1.4, HZ + 3.6)], CREAM[1])
    a.poly([(U0 - 1.4, V1 + 1.5, HZ + 2.0), (U1 + 1.4, V1 + 1.5, HZ + 2.0), (U1 + 1.4, V1 + 1.5, HZ + 3.4), (U0 - 1.4, V1 + 1.5, HZ + 3.4)], jade[0])
    a.poly([(U1 + 1.5, V0 - 1.4, HZ + 2.0), (U1 + 1.5, V1 + 1.4, HZ + 2.0), (U1 + 1.5, V1 + 1.4, HZ + 3.4), (U1 + 1.5, V0 - 1.4, HZ + 3.4)], jade[1])
    # Keep the main dome silhouette clear between the two freestanding minarets.
    m_extra = (0.0, 15.0, -8.0)[v]
    _minaret(a, -88.0, 68.0, pz, extra=m_extra)
    _minaret(a, 68.0, -88.0, pz, extra=m_extra)
    # variant forecourt accent: planter beds flanking the steps
    if v == 0:
        a.planter(-58, -46, 48, 52, pz, hgt=5.0, pal=CREAM, hedge=LEAF, bloom=SUNFLOWER, z_gap=1.4)
        a.planter(-4, 8, 55, 59, pz, hgt=5.0, pal=CREAM, hedge=LEAF_DEEP, bloom=PINK_BLOOM, z_gap=1.4)
    else:
        a.planter(-58, -46, 48, 52, pz, hgt=5.0, pal=CREAM, hedge=LEAF, bloom=PINK_BLOOM, z_gap=1.4)
        a.planter(-4, 8, 55, 59, pz, hgt=5.0, pal=CREAM, hedge=LEAF_DEEP, bloom=SUNFLOWER, z_gap=1.4)
        a.planter(-44, -12, 88, 92, pz, hgt=5.0, pal=CREAM, hedge=LEAF_SUN, bloom=SUNFLOWER, z_gap=1.4) if v == 2 else None
    # ---- forecourt planting ----
    a.palm(36, 84, pz + 0.4, h=54, r=16, lean=0.35, shadow_col=(176, 166, 190))
    a.palm(86, 38, pz + 0.4, h=50, r=15, lean=-0.25, shadow_col=(176, 166, 190))
    a.tree(58, 60, pz + 0.45, h=20, r=10.5, pal=LEAF, bloom=PINK_BLOOM, shadow=False)
    a.bush(40, 40, pz + 0.45, 5.0, LEAF, SUNFLOWER)
    a.bush(76, 76, pz + 0.45, 5.2, LEAF_DEEP, PINK_BLOOM)
    a.bush(74, 42, pz + 0.45, 4.6, LEAF, SUNFLOWER)
    a.bush(42, 74, pz + 0.45, 4.6, LEAF_SUN)
    a.bush(-66, 70, pz + 0.45, 4.8, LEAF_DEEP, PINK_BLOOM)
    # low forecourt garden walls with jade caps
    _garden_wall(a, 80, 90, 30, 33.5, z=pz, h=8.0, wall=CREAM, cap=jade)
    _garden_wall(a, 30, 33.5, 80, 90, z=pz, h=8.0, wall=CREAM, cap=jade)
    _lamp_post(a, 4.0, 90.0, pz, 28, WOOD_DARK)
    _lamp_post(a, 88.0, 26.0, pz, 28, WOOD_DARK)
    _lamp_post(a, -54.0, 90.0, pz, 26, WOOD_DARK)
    _lamp_post(a, 90.0, -50.0, pz, 26, WOOD_DARK)
    # outer slab foreground planting
    a.palm(114, 104, 0, h=44, r=14, lean=0.25, shadow_col=(186, 176, 196))
    a.bush(100, 104, 0, 5.6, LEAF, SUNFLOWER)
    a.bush(-108, 94, 0, 5.2, LEAF_DEEP)
    a.bush(102, -106, 0, 5.0, LEAF, PINK_BLOOM)


# ═════════════════════════════════════════════════════════════════════════════
#  Stadion — oval stadium with sunken striped football pitch, stands, canopy
# ═════════════════════════════════════════════════════════════════════════════
def _super_pt(a, b, th, p=4.0):
    c, s = math.cos(th), math.sin(th)
    e = 2.0 / p
    return (a * (1 if c >= 0 else -1) * abs(c) ** e, b * (1 if s >= 0 else -1) * abs(s) ** e)


def _stadium_canopy(a, th0, th1, z_out, z_in, top_cols, fascia, a1=228.0, b1=216.0, a2=178.0, b2=164.0,
                    n=14, posts=True):
    # support columns under the far stand roof
    if posts:
        for thd in (th0 + (th1 - th0) * 0.2, th0 + (th1 - th0) * 0.5, th0 + (th1 - th0) * 0.8):
            pu, pv = _super_pt(198.0, 188.0, math.radians(thd), 4.0)
            a.box(pu - 2.0, pu + 2.0, pv - 2.0, pv + 2.0, 36.0, z_in - 1.0, STONE)
    for i in range(n):
        t0 = math.radians(th0 + (th1 - th0) * i / n)
        t1 = math.radians(th0 + (th1 - th0) * (i + 1) / n)
        o0, o1 = _super_pt(a1, b1, t0), _super_pt(a1, b1, t1)
        i0, i1 = _super_pt(a2, b2, t0), _super_pt(a2, b2, t1)
        tc = top_cols[i % 2]
        # outer fascia band
        a.poly([(o0[0], o0[1], z_out), (o1[0], o1[1], z_out), (o1[0], o1[1], z_out - 4.6), (o0[0], o0[1], z_out - 4.6)], fascia[1])
        # roof shell
        a.poly([(o0[0], o0[1], z_out), (o1[0], o1[1], z_out), (i1[0], i1[1], z_in), (i0[0], i0[1], z_in)], tc)
        # brighter near-inner lip + shadow under outer fascia
        a.poly([(o0[0], o0[1], z_out + 0.2), (o1[0], o1[1], z_out + 0.2), (o1[0], o1[1], z_out - 1.2), (o0[0], o0[1], z_out - 1.2)], fascia[0])
        a.line([(i0[0], i0[1], z_in + .1), (i1[0], i1[1], z_in + .1)], mix(tc, (255, 255, 255), 0.45), 1.0)
    for i in range(0, n + 1, 2):
        th = math.radians(th0 + (th1 - th0) * i / n)
        o = _super_pt(a1, b1, th, 4.0)
        inn = _super_pt(a2, b2, th, 4.0)
        a.line([(o[0], o[1], z_out + .25), (inn[0], inn[1], z_in + .25)], mix(top_cols[0], fascia[0], 0.35), 1.1)


def _stadium_pitch(a, z, c_light=(120, 198, 116), c_dark=(92, 174, 108)):
    U, V = 140.0, 96.0
    # mown stripes
    bands = 10
    for i in range(bands):
        u0 = -U + 2 * U * i / bands
        u1 = -U + 2 * U * (i + 1) / bands
        col = c_light if i % 2 == 0 else c_dark
        a.poly([(u0, -V, z), (u1, -V, z), (u1, V, z), (u0, V, z)], col)
        # faint lengthwise sheen on alternating bands
        if i % 4 == 1:
            a.poly([(u0, -V, z + .03), (u0 + (u1 - u0) * 0.45, -V, z + .03),
                    (u0 + (u1 - u0) * 0.45, V, z + .03), (u0, V, z + .03)], mix(col, (255, 255, 255), 0.09))
    # pitch surround kerb
    a.line([(-U, -V, z + .05), (U, -V, z + .05), (U, V, z + .05), (-U, V, z + .05)], (70, 132, 96), 2.0, closed=True)
    # markings
    lc = (250, 247, 236)
    zm = z + 0.16
    ub, vb = U - 2.0, V - 2.0
    a.line([(-ub, -vb, zm), (ub, -vb, zm), (ub, vb, zm), (-ub, vb, zm)], lc, 1.7, closed=True)
    a.line([(0, -vb, zm), (0, vb, zm)], lc, 1.6)
    circ = [(22 * math.cos(2 * math.pi * i / 28), 22 * math.sin(2 * math.pi * i / 28), zm) for i in range(28)]
    a.line(circ, lc, 1.6, closed=True)
    a.poly([(-1.7, -1.7, zm), (1.7, -1.7, zm), (1.7, 1.7, zm), (-1.7, 1.7, zm)], lc)
    for s in (-1, 1):
        u_in = s * (ub - 32.0)
        a.line([(u_in, -43, zm), (s * ub, -43, zm), (s * ub, 43, zm), (u_in, 43, zm)], lc, 1.6, closed=True)
        ug = s * (ub - 11.0)
        a.line([(ug, -18, zm), (s * ub, -18, zm), (s * ub, 18, zm), (ug, 18, zm)], lc, 1.5, closed=True)
        sp = s * (ub - 22.0)
        a.poly([(sp - 1.6, -1.6, zm), (sp + 1.6, -1.6, zm), (sp + 1.6, 1.6, zm), (sp - 1.6, 1.6, zm)], lc)
        arc = []
        for i in range(9):
            t = math.radians(-50 + 100 * i / 8)
            arc.append((sp - s * 18.0 * math.cos(t), 18.0 * math.sin(t), zm))
        a.line(arc, lc, 1.5)
    for su in (-1, 1):
        for sv in (-1, 1):
            cu, cv = su * (ub - 0.4), sv * (vb - 0.4)
            arc = []
            for i in range(6):
                t = math.radians(90 * i / 5)
                arc.append((cu - su * 6.5 * math.cos(t), cv - sv * 6.5 * math.sin(t), zm))
            a.line(arc, lc, 1.3)
    # goals
    for s in (-1, 1):
        gu = s * (ub - 0.5)
        pcol = (252, 250, 242)
        depth = 2.6 * (-s)
        for sv in (-1, 1):
            a.line([(gu, sv * 9.0, z + .2), (gu, sv * 9.0, z + 11.0)], pcol, 2.0)
            a.line([(gu + depth, sv * 9.0, z + .2), (gu + depth, sv * 9.0, z + 7.0)], mix(pcol, (150, 160, 182), 0.4), 1.0)
            a.line([(gu, sv * 9.0, z + 11.0), (gu + depth, sv * 9.0, z + 7.0)], pcol, 1.2)
        a.line([(gu, -9.0, z + 11.0), (gu, 9.0, z + 11.0)], pcol, 2.0)
        for k in range(-2, 3):
            a.line([(gu, k * 3.6, z + 11.0), (gu + depth, k * 3.6, z + 7.0)], mix(pcol, (156, 166, 186), 0.45), 0.55)


def _floodlight(a, u, v, zbase, h, lit=True):
    a.box(u - 2.4, u + 2.4, v - 2.4, v + 2.4, zbase, zbase + 3.4, STONE)
    x, y = a.q(u, v, zbase + 3.4)
    y -= h
    a.line2([(x, y + h - 3), (x, y + 2)], STONE[1], 3.0)
    a.line2([(x - 0.9, y + h - 3), (x - 0.9, y + 2)], STONE[2], 1.1)
    # ladder-ish cross ties
    for k in (0.3, 0.55, 0.8):
        a.line2([(x - 2.2, y + 2 + h * k), (x + 2.2, y + 2 + h * k)], STONE[2], 0.9)
    # lamp panel (seen from the field side)
    px, py = x, y - 1.0
    a.poly2([(px - 12.0, py - 5.5), (px + 12.0, py - 5.5), (px + 14.0, py + 4.5), (px - 14.0, py + 4.5)], CHARCOAL[1])
    a.poly2([(px - 10.6, py - 4.2), (px + 10.6, py - 4.2), (px + 12.2, py + 3.2), (px - 12.2, py + 3.2)], (255, 248, 222))
    for row in range(2):
        for col in range(4):
            lx = px - 8.2 + col * 5.5 + (row * 0.6)
            ly = py - 1.8 + row * 3.6
            a.circle2(lx, ly, 1.5, (255, 250, 226))
            if lit:
                a.circle2(lx, ly, 1.65, (255, 232, 168, 210), lights=True)
    a.poly2([(px - 9.0, py + 4.5), (px + 9.0, py + 4.5), (px + 3.0, py + 8.0), (px - 3.0, py + 8.0)], STONE[1])


def _stadion(a, variant):
    v = variant % 3
    a.slab_base(pal=PAVE_WARM, edge=8.0, joints=56)
    # corner garden plazas
    a.lawn(-206, 204, 22, 22, LAWN, z=0.35)
    a.lawn(204, 204, 22, 22, LAWN_DARK, z=0.35)
    a.lawn(204, -208, 22, 22, LAWN, z=0.35)
    a.lawn(-208, -206, 18, 18, LAWN_DARK, z=0.35)
    # entrance walkways
    a.ground_diamond(-170, 168, 26, 4.5, PAVE_COOL[0], z=0.42)
    a.ground_diamond(168, 168, 26, 4.5, PAVE_COOL[0], z=0.42)
    a.ground_diamond(168, -170, 26, 4.5, PAVE_COOL[0], z=0.42)
    a.ground_diamond(-170, -168, 26, 4.5, PAVE_COOL[0], z=0.42)

    U0, U1, V0, V1, R = -234.0, 234.0, -222.0, 222.0, 120.0
    zR = 48.0
    # palette variants
    if v == 0:
        seat_a, seat_b, track = TERRA, IVORY, (224, 138, 106)
        top_cols = (STONE[2], mix(STONE[2], STONE[1], 0.42), STONE[2])
        fascia = (CORAL[0], CORAL[1])
        band_pal, gate_pal = TERRA, JADE_WALL
        banner_cols = (CORAL[0], JADE[0], SUNFLOWER[0])
        can_spans = [(138, 312)]
    elif v == 1:
        seat_a, seat_b, track = SAGE, IVORY, (222, 142, 110)
        top_cols = (CORAL[2], mix(CORAL[2], CORAL[0], 0.45), CORAL[0])
        fascia = (STONE[2], STONE[1])
        band_pal, gate_pal = SAGE, CORAL
        banner_cols = (SAGE[0], CORAL[0], IVORY[0])
        can_spans = [(134, 316)]
    else:
        seat_a, seat_b, track = SUNFLOWER, IVORY, (220, 136, 106)
        top_cols = (JADE[2], mix(JADE[2], JADE[0], 0.45), JADE[0])
        fascia = (CORAL[0], CORAL[1])
        band_pal, gate_pal = JADE_WALL, TERRA
        banner_cols = (JADE[0], TERRA[0], SUNFLOWER[0])
        can_spans = [(158, 292)]
    # soft cast shade on plaza
    a.ground_diamond(102, 18, 18, 96, (204, 192, 196), z=0.12)

    # ---- far-side site planting (behind the bowl) ----
    a.palm(-206, -160, 0, h=42, r=13, lean=0.2)
    a.palm(214, -206, 0, h=48, r=15, lean=-0.2)
    a.bush(-160, -224, 0, 5.6, LEAF_DEEP, PINK_BLOOM)
    a.bush(160, -224, 0, 5.4, LEAF, SUNFLOWER)
    a.bush(-226, 160, 0, 5.4, LEAF_SUN)
    a.bush(226, -160, 0, 5.4, LEAF_DEEP, SUNFLOWER)
    _lamp_post(a, -180, -206, 0, 30, WOOD_DARK)
    _lamp_post(a, 180, -214, 0, 30, WOOD_DARK)

    # ---- outer bowl facade ----
    a.side_rr(U0, U1, V0, V1, R, 0.0, 13.0, band_pal[1], shade(band_pal[0], 0.92), n=14)
    a.side_rr(U0, U1, V0, V1, R, 13.0, 35.0, CREAM[0], CREAM[1], n=14)
    a.side_rr(U0, U1, V0, V1, R, 35.0, zR, band_pal[0], band_pal[1], n=14)
    # facade band lines
    rim_pts = rr_pts(U0, U1, V0, V1, R, 14)
    for zz, col, ww in ((13.0, mix(band_pal[2], (255, 255, 255), 0.3), 1.0), (35.0, mix(gate_pal[0], (255, 255, 255), 0.25), 1.1)):
        for i in range(len(rim_pts)):
            p0, p1 = rim_pts[i], rim_pts[(i + 1) % len(rim_pts)]
            if (p0[0] + p0[1]) + (p1[0] + p1[1]) < 0:
                continue
            a.line([(p0[0], p0[1], zz), (p1[0], p1[1], zz)], col, ww)
    # entrance gates + banners on the flat faces
    for gv in ((-86, -56), (30, 60)):
        a.arch_left(V1 + .35, gv[0], gv[1], 2, 25, JADE_DEEP[1], trim=gate_pal, trim_w=3.2, glass_hi=GLASS_DEEP[2], night_lit=True)
        a.poly([(gv[0] - 3.6, V1 + .4, 2), (gv[1] + 3.6, V1 + .4, 2), (gv[1] + 3.6, V1 + .4, 5.2), (gv[0] - 3.6, V1 + .4, 5.2)], STONE[2])
    for gu in ((-86, -56), (30, 60)):
        a.arch_right(U1 + .35, gu[0], gu[1], 2, 25, JADE_DEEP[1], trim=gate_pal, trim_w=3.2, night_lit=True)
        a.poly([(U1 + .4, gu[0] - 3.6, 2), (U1 + .4, gu[1] + 3.6, 2), (U1 + .4, gu[1] + 3.6, 5.2), (U1 + .4, gu[0] - 3.6, 5.2)], STONE[1])
    # vertical banners attached to the facade
    for i, bu in enumerate((-100, -20, 84)):
        col = banner_cols[i % 3]
        a.poly([(bu, V1 + .45, 24), (bu + 13, V1 + .45, 24), (bu + 13, V1 + .45, 42), (bu, V1 + .45, 42)], col)
        a.poly([(bu + 8.5, V1 + .5, 24), (bu + 13, V1 + .5, 24), (bu + 13, V1 + .5, 42), (bu + 8.5, V1 + .5, 42)], shade(col, 0.86))
        a.line([(bu + 6.5, V1 + .55, 28), (bu + 6.5, V1 + .55, 38)], mix(col, (255, 255, 255), 0.55), 1.4)
    for i, bv in enumerate((-98, -18, 86)):
        col = banner_cols[(i + 1) % 3]
        a.poly([(U1 + .45, bv, 24), (U1 + .45, bv + 13, 24), (U1 + .45, bv + 13, 42), (U1 + .45, bv, 42)], shade(col, 0.88))
        a.line([(U1 + .5, bv + 6.5, 28), (U1 + .5, bv + 6.5, 38)], mix(col, (255, 255, 255), 0.4), 1.3)
    # outer rim deck
    a.top_rr(U0, U1, V0, V1, R, zR, STONE[2], n=14)
    a.line([(u, vv, zR + .15) for u, vv in rr_pts(U0 - 1.0, U1 + 1.0, V0 - 1.0, V1 + 1.0, R + 1.0, 14)], mix(STONE[2], (255, 255, 255), 0.45), 1.3, closed=True)
    # diamond-pattern rim paving hint near the front gates
    for (su, sv) in ((-186, 190), (190, 186), (192, -190), (-190, -188)):
        a.ground_diamond(su, sv, 12, 4, PAVE_COOL[1], z=zR + 0.2) if (su + sv) > 0 else None

    # ---- concentric seating tiers ----
    tiers = (
        (20.0, 100.0, 40.0, seat_a[2], mix(seat_a[0], seat_a[2], 0.3), mix(seat_a[1], seat_a[0], 0.35)),
        (38.0, 82.0, 31.0, seat_b[2], mix(seat_b[0], seat_b[2], 0.35), mix(seat_b[1], (255, 255, 255), 0.2)),
        (56.0, 64.0, 22.0, seat_a[2], mix(seat_a[0], seat_a[2], 0.3), mix(seat_a[1], seat_a[0], 0.35)),
    )
    for (ins, rr, zz, c_top, c_row1, c_row2) in tiers:
        u0, u1, v0, v1 = U0 + ins, U1 - ins, V0 + ins, V1 - ins
        a.top_rr(u0, u1, v0, v1, rr, zz, c_top, n=10)
        # seat-row arcs
        a.line([(u, vv, zz + .15) for u, vv in rr_pts(u0 + 6, u1 - 6, v0 + 6, v1 - 6, rr - 6, 10)], c_row1, 1.5, closed=True)
        a.line([(u, vv, zz + .15) for u, vv in rr_pts(u0 + 12, u1 - 12, v0 + 12, v1 - 12, max(4.0, rr - 12), 10)], c_row2, 1.5, closed=True)
        # thin front lip highlight
        a.line([(u, vv, zz + .2) for u, vv in rr_pts(u0, u1, v0, v1, rr, 10)], mix(c_top, (255, 255, 255), 0.4), 0.8, closed=True)
    # ---- apron / running track ring ----
    ins, rr, zt = 72.0, 50.0, 13.0
    au0, au1, av0, av1 = U0 + ins, U1 - ins, V0 + ins, V1 - ins
    a.top_rr(au0, au1, av0, av1, rr, zt, track, n=10)
    for k, colr in ((0, (250, 232, 214)), (1, (244, 216, 196))):
        ins_k = 6.0 + k * 6.0
        a.line([(u, vv, zt + .15) for u, vv in rr_pts(au0 + ins_k, au1 - ins_k, av0 + ins_k, av1 - ins_k, rr - ins_k, 10)], colr, 1.0, closed=True)
    a.line([(u, vv, zt + .18) for u, vv in rr_pts(au0 + 16.0, au1 - 16.0, av0 + 16.0, av1 - 16.0, rr - 16.0, 10)], (248, 236, 222), 1.3, closed=True)
    # infield surround between track and pitch
    a.ground_diamond(0, 0, 158, 126, (104, 178, 114), z=zt + .12)
    a.ground_diamond(0, 0, 152, 118, LAWN[0], z=zt + .2)
    # ---- sunken striped pitch with markings + goals ----
    _stadium_pitch(a, -4.0)
    # ---- shade canopy over the far stands ----
    for (th0, th1) in can_spans:
        _stadium_canopy(a, th0, th1, 62.0, 55.0, top_cols, fascia,
                        a1=226.0, b1=214.0, a2=176.0, b2=162.0, n=max(5, int(round((th1 - th0) / 12.0))))
    # ---- floodlight masts ----
    for (mu, mv) in ((-194, 182), (194, -182), (-222, -58), (-58, -214)):
        _floodlight(a, mu, mv, 46.0, 88.0, lit=True)
    # ---- foreground site planting ----
    a.palm(-214, 212, 0, h=52, r=16, lean=0.4)
    a.tree(212, 210, 0, h=23, r=12.5, pal=LEAF, bloom=PINK_BLOOM, shadow_col=(196, 186, 192))
    a.bush(-160, 224, 0, 6.0, LEAF, SUNFLOWER)
    a.bush(160, 224, 0, 5.8, LEAF_DEEP, PINK_BLOOM)
    a.bush(226, 160, 0, 5.8, LEAF, SUNFLOWER)
    _lamp_post(a, -186, 206, 0, 30, WOOD_DARK)
    _lamp_post(a, 208, 178, 0, 30, WOOD_DARK)


# ═════════════════════════════════════════════════════════════════════════════
#  Dispatcher (remaining building families appended below)
# ═════════════════════════════════════════════════════════════════════════════
BUILDERS = {
    "RumahA": (_rumah_a, 200),
    "RumahB": (_rumah_b, 250),
    "RumahC": (_rumah_c, 250),
    "RumahD": (_rumah_d, 230),
    "Apartemen": (_apartemen, 350),
    "KafeKota": (_kafe_kota, 290),
    "MenaraLengkung": (_menara_lengkung, 360),
    "PencakarLangit": (_pencakar_langit, 470),
    "GedungHijau": (_gedung_hijau, 340),
    "Masjid": (_masjid, 330),
    "Stadion": (_stadion, 330),
}


def make_sprite(kind, variant=0):
    """Render the model, night lights, ground anchor and projected shadow.

    kind     one of WIDTHS; variant is taken modulo 3 (0, 1, 2 are distinct).
    Returns two same-sized SRCALPHA surfaces (tightly cropped, transparent
    background) and the ground-centre anchor inside both.  The light surface is
    transparent except for warm illuminated window panes, lamp globes, floodlights
    and door glass aligned with the daylight art; composite it after night tint.
    """
    fn, hint = BUILDERS[kind]
    a = Art(WIDTHS[kind], hint)
    fn(a, variant % 3)
    return a.finish()
