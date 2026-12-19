"""Lightweight, original isometric art for the coastal miniature.

Everything here is drawn procedurally with pygame primitives (no textures, no
import-time work, no full-screen temporary buffers).  Translucent effects use
either tiny pooled scratch patches or small cached soft-puff sprites.  Oblique
silhouettes receive 1px antialiased strokes at visible zoom levels while the
far overview stays clean and detail-free.

The art is designed for the projected world plane used by the rest of the
project: ``x = u - v``, ``y = (u + v) / 2`` and height ``z`` simply subtracts
from ``y``.  Each craft is built from a local 3D frame ``(forward, right, up)``
so it turns and tilts convincingly at any heading.
"""

import math
import pygame
from src.renderer.humpback import draw_shadow, draw_whale
from assets.components.sunlight import SUN_X, SUN_Y

# ─────────────────────────────────────────────────────────────────────────────
# Cohesive coastal-Indonesian palette (warm sunlit ivory, cool lavender shade,
# fern/jade, terracotta, sunflower, teal glass)
# ─────────────────────────────────────────────────────────────────────────────
IVORY = (246, 237, 217)
IVORY_HI = (255, 251, 240)
IVORY_MID = (232, 222, 204)
STONE_SHADE = (182, 178, 200)
LAVENDER = (142, 144, 178)
LAVENDER_DEEP = (98, 104, 142)
INK = (58, 62, 92)

JADE = (58, 148, 122)
JADE_DEEP = (34, 98, 92)
JADE_LIGHT = (120, 192, 150)
FERN = (88, 156, 104)

TERRACOTTA = (204, 98, 70)
TERRA_HULL = (188, 92, 68)
TERRA_DEEP = (134, 60, 54)
TERRA_LIGHT = (232, 142, 104)

SUNFLOWER = (242, 188, 78)
SUNFLOWER_HI = (255, 224, 136)
SUNFLOWER_DEEP = (198, 138, 46)

TEAL_GLASS = (96, 172, 178)
TEAL_GLASS_DP = (48, 104, 122)
TEAL_GLASS_HI = (164, 222, 220)

CHARCOAL = (56, 60, 82)
SLATE = (88, 98, 126)
WOOD = (164, 118, 84)
WOOD_DARK = (114, 78, 58)
ROPE = (222, 202, 166)
DECK_WOOD = (216, 182, 136)
SAND_WOOD = (226, 196, 152)
DECK_GREY = (204, 196, 182)

WARM_LIGHT = (255, 218, 124)
NAV_RED = (232, 88, 76)
NAV_GREEN = (86, 194, 136)

SAIL = (250, 242, 226)
SAIL_WARM = (248, 224, 170)
SAIL_PALE = (252, 236, 204)

# Accents shared with the simulation module (flags, funnels, livery)
ACCENTS = (TERRACOTTA, SUNFLOWER, JADE, TEAL_GLASS)

CONTAINER_COLS = (
    (198, 96, 70),    # terracotta
    (238, 182, 76),   # sunflower
    (62, 144, 120),   # jade
    (72, 140, 156),   # teal
    (236, 224, 198),  # ivory
    (116, 168, 112),  # fern
)

# Cargo container geometry (also used by the simulation for stack placement)
CONTAINER_L = 31.0
CONTAINER_W = 34.0
CONTAINER_H = 18.0
CONTAINER_COL_R = 18.5
CONTAINER_STEP = 34.5


# ─────────────────────────────────────────────────────────────────────────────
# Small math / colour helpers
# ─────────────────────────────────────────────────────────────────────────────
def clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def mix(a, b, t):
    if t <= 0.0:
        return a
    if t >= 1.0:
        return b
    return (
        int(a[0] + (b[0] - a[0]) * t + 0.5),
        int(a[1] + (b[1] - a[1]) * t + 0.5),
        int(a[2] + (b[2] - a[2]) * t + 0.5),
    )


def shade(c, f):
    if f <= 1.0:
        return (int(c[0] * f), int(c[1] * f), int(c[2] * f))
    return mix(c, (255, 250, 236), f - 1.0)


def cool(c, k=0.3):
    """Push a colour toward the cool lavender-grey shadow family."""
    return mix(c, LAVENDER, k)


def edge(c, k=0.42):
    return mix(c, INK, k)


def _wrap(a):
    while a > math.pi:
        a -= math.tau
    while a < -math.pi:
        a += math.tau
    return a


def make_basis_at(sx, sy, sc, ang, z=0.0, pitch=0.0, roll=0.0):
    """Local 3D frame → screen basis tuple.

    Returns ``(ox, oy, Fx, Fy, Rx, Ry, Ux, Uy)`` already multiplied by zoom.
    ``roll > 0`` drops the right-hand side; ``pitch > 0`` raises the nose.
    """
    # Routes supply projected headings. Undo the isometric squash before
    # finding the perpendicular; apply it only once after pitch and roll.
    dx, dy = math.cos(ang), 2*math.sin(ang)
    k = 1/math.hypot(dx,dy)
    dx,dy = dx*k,dy*k
    cr,sr = math.cos(roll),math.sin(roll)
    cp,sp = math.cos(pitch),math.sin(pitch)
    fx, fy = dx*cp,dy*.5*cp-sp
    rx, ry = -dy*cr+dx*sp*sr,(dx*cr+dy*sp*sr)*.5+cp*sr
    ux, uy = -dy*sr-dx*sp*cr,(dx*sr-dy*sp*cr)*.5-cp*cr
    return sx,sy-z*sc,fx*sc,fy*sc,rx*sc,ry*sc,ux*sc,uy*sc


def make_basis(cam, wx, wy, ang, z=0.0, pitch=0.0, roll=0.0):
    sx, sy = cam.world_to_screen(wx, wy)
    return make_basis_at(sx, sy, cam.zoom, ang, z, pitch, roll)


def P(b, f, r=0.0, h=0.0):
    return (b[0] + f * b[2] + r * b[4] + h * b[6],
            b[1] + f * b[3] + r * b[5] + h * b[7])


def _proj(b, pts):
    ox, oy, Fx, Fy, Rx, Ry, Ux, Uy = b
    return [(ox + f * Fx + r * Rx + h * Ux, oy + f * Fy + r * Ry + h * Uy)
            for f, r, h in pts]


def _mirror_plan(right):
    return right + [(f, -r) for f, r in reversed(right[1:])]


_PLANS = {
    'full': _mirror_plan([(0.50, 0.0), (0.42, 0.16), (0.30, 0.34), (0.14, 0.47),
                          (-0.05, 0.50), (-0.26, 0.48), (-0.42, 0.42), (-0.50, 0.34)]),
    'slim': _mirror_plan([(0.50, 0.0), (0.40, 0.13), (0.26, 0.28), (0.08, 0.42),
                          (-0.12, 0.46), (-0.30, 0.42), (-0.44, 0.34), (-0.50, 0.26)]),
    'cargo': _mirror_plan([(0.50, 0.0), (0.45, 0.20), (0.34, 0.40), (0.18, 0.49),
                           (-0.05, 0.50), (-0.30, 0.49), (-0.46, 0.46), (-0.50, 0.42)]),
}


def _window_color(atmo):
    lit = clamp(float(atmo.get('lights_intensity', 0.0) or 0.0), 0.0, 1.0)
    glow = clamp((lit - 0.12) / 0.68, 0.0, 1.0)
    return mix((128, 198, 202), WARM_LIGHT, glow)


def _lit(atmo):
    return clamp(float(atmo.get('lights_intensity', 0.0) or 0.0), 0.0, 1.0)


# ─────────────────────────────────────────────────────────────────────────────
# Small cached surfaces: pooled scratch patches + soft elliptical puffs
# ─────────────────────────────────────────────────────────────────────────────
class _Pool:
    """Reusable tiny SRCALPHA scratch patches (never full-screen)."""

    def __init__(self):
        self._pool = {}

    def acquire(self, w, h):
        w = ((int(w) + 3) // 4) * 4
        h = ((int(h) + 3) // 4) * 4
        if w < 4:
            w = 4
        if h < 4:
            h = 4
        # quantise to 32px buckets to maximise reuse
        bw = min(1024, ((w + 31) // 32) * 32)
        bh = min(1024, ((h + 31) // 32) * 32)
        key = (bw, bh)
        surf = self._pool.get(key)
        if surf is None:
            if len(self._pool) >= 6 or bw*bh > 90000:
                self._pool.clear()
            surf = pygame.Surface((bw, bh), pygame.SRCALPHA)
            self._pool[key] = surf
        else:
            surf.fill((0, 0, 0, 0))
        return surf


class _Puffs:
    """Soft radial-alpha ellipse sprites, built lazily and cached."""

    def __init__(self):
        self._base = {}
        self._scaled = {}
        self._pixels = 0

    def _base_sprite(self, color):
        surf = self._base.get(color)
        if surf is not None:
            return surf
        w, h = 64, 32
        buf = bytearray(w * h * 4)
        r, g, b = color
        cx, cy = (w - 1) * 0.5, (h - 1) * 0.5
        irx, iry = 1.0 / (w * 0.5), 1.0 / (h * 0.5)
        i = 0
        for y in range(h):
            dy = (y - cy) * iry
            dy2 = dy * dy
            for x in range(w):
                dx = (x - cx) * irx
                d2 = dx * dx + dy2
                if d2 < 1.0:
                    a = 255 * ((1.0 - d2) ** 1.55)
                    if a > 0.5:
                        buf[i] = r
                        buf[i + 1] = g
                        buf[i + 2] = b
                        buf[i + 3] = int(a)
                i += 4
        surf = pygame.image.frombuffer(bytes(buf), (w, h), 'RGBA')
        if not (surf.get_flags() & pygame.SRCALPHA) and pygame.display.get_surface() is not None:
            surf = surf.convert_alpha()  # standard pygame: frombuffer may lack SRCALPHA
        self._base[color] = surf
        return surf

    def get(self, w, h, color, alpha):
        w = max(4, (int(w) // 3) * 3)
        h = max(4, (int(h) // 3) * 3)
        if w > 660:
            w = 660
        if h > 420:
            h = 420
        key = (w,h,color)
        surf = self._scaled.get(key)
        if surf is None:
            # A close splash can be larger than every cloud on the map.
            # Bound their combined footprint, not only the number of entries.
            if len(self._scaled)>=80 or self._pixels+w*h>384*1024:
                self._scaled.clear()
                self._pixels = 0
            surf = pygame.transform.smoothscale(self._base_sprite(color),(w,h))
            self._scaled[key] = surf
            self._pixels += w*h
        surf.set_alpha(round(alpha))
        return surf


# ─────────────────────────────────────────────────────────────────────────────
# Shared primitive builders
# ─────────────────────────────────────────────────────────────────────────────
def _draw_hull(screen, B, plan_name, L, Bm, layers, deck_col, lod, aa_col=None):
    plan = _PLANS[plan_name]
    ox, oy, Fx, Fy, Rx, Ry, Ux, Uy = B
    bx = [ox + f * L * Fx + r * Bm * Rx for f, r in plan]
    by = [oy + f * L * Fy + r * Bm * Ry for f, r in plan]
    # Extrude the hull between waterlines. A stack of detached flat plans
    # leaves open seams, especially when viewing a ship end-on.
    ring = list(zip(bx,by))
    for z,col in layers:
        upper = [(x+z*Ux,y+z*Uy) for x,y in zip(bx,by)]
        if z:
            for i,(a,b) in enumerate(zip(ring,upper)):
                if a[0] < ring[i-1][0]:
                    pygame.draw.polygon(screen,col,[ring[i-1],a,b,upper[i-1]])
        pygame.draw.polygon(screen,col,upper)
        ring = upper
    n = len(plan)
    zt = layers[-1][0]
    dx = (zt + 0.7) * Ux
    dy = (zt + 0.7) * Uy
    k = 0.84
    pygame.draw.polygon(screen, deck_col, [
        (ox + f * L * k * Fx + r * Bm * k * Rx + dx, oy + f * L * k * Fy + r * Bm * k * Ry + dy)
        for f, r in plan
    ])
    if lod >= 1 and aa_col is not None:
        dx = zt * Ux
        dy = zt * Uy
        pygame.draw.aalines(screen, aa_col, True, [(bx[i] + dx, by[i] + dy) for i in range(n)])


def _box(screen, B, fvis, rvis, f0, f1, r0, r1, h0, h1, top, sf, sr, aa_col=None):
    """Axis-aligned local box: visible end face + side face + sunlit top."""
    ox, oy, Fx, Fy, Rx, Ry, Ux, Uy = B

    def pt(f, r, h):
        return (ox + f * Fx + r * Rx + h * Ux, oy + f * Fy + r * Ry + h * Uy)

    ff = f1 if fvis > 0 else f0
    pygame.draw.polygon(screen, sf, [
        pt(ff, r0, h0), pt(ff, r1, h0), pt(ff, r1, h1), pt(ff, r0, h1)])
    rr = r1 if rvis > 0 else r0
    pygame.draw.polygon(screen, sr, [
        pt(f0, rr, h0), pt(f1, rr, h0), pt(f1, rr, h1), pt(f0, rr, h1)])
    top_pts = [pt(f0, r0, h1), pt(f1, r0, h1), pt(f1, r1, h1), pt(f0, r1, h1)]
    pygame.draw.polygon(screen, top, top_pts)
    if aa_col is not None:
        pygame.draw.aalines(screen, aa_col, True, top_pts)


def _windows(screen, B, axis, fixed, a0, a1, h0, h1, count, col, lod, min_w=0.0):
    """Window strip on a box face. axis 'f': band along f at fixed r (and vice versa)."""
    if axis == 'f':
        if lod >= 2 and count > 0 and (a1 - a0) * abs(B[2]) >= count * 2.2:
            cell = (a1 - a0) / count
            gap = cell * 0.26
            for k in range(count):
                s0 = a0 + k * cell + gap
                s1 = a0 + (k + 1) * cell - gap
                pygame.draw.polygon(screen, col, _proj(B, [
                    (s0, fixed, h0), (s1, fixed, h0), (s1, fixed, h1), (s0, fixed, h1)]))
        elif (a1 - a0) * max(abs(B[2]), abs(B[3])) > 1.2:
            pygame.draw.polygon(screen, col, _proj(B, [
                (a0, fixed, h0), (a1, fixed, h0), (a1, fixed, h1), (a0, fixed, h1)]))
    else:
        if lod >= 2 and count > 0 and (a1 - a0) * abs(B[4]) >= count * 2.2:
            cell = (a1 - a0) / count
            gap = cell * 0.26
            for k in range(count):
                s0 = a0 + k * cell + gap
                s1 = a0 + (k + 1) * cell - gap
                pygame.draw.polygon(screen, col, _proj(B, [
                    (fixed, s0, h0), (fixed, s1, h0), (fixed, s1, h1), (fixed, s0, h1)]))
        elif (a1 - a0) * max(abs(B[4]), abs(B[5])) > 1.2:
            pygame.draw.polygon(screen, col, _proj(B, [
                (fixed, a0, h0), (fixed, a1, h0), (fixed, a1, h1), (fixed, a0, h1)]))


def _visible_sides(ang):
    return (1 if math.sin(ang) >= 0.0 else -1, 1 if math.cos(ang) >= 0.0 else -1)


# Shared plan views for the wing surfaces, stabilizers and their shadows.
# Dimensions are in the same unsquashed ground basis as the hulls.
_JET_BODY = ((-114,0),(-107,2.9),(-92,5.3),(-68,8.4),(-49,9.6),(74,9.6),
             (87,9.2),(96,8.2),(105,6.2),(111,4),(114,1.5),(115,0))
_PROP_BODY = ((-78,0),(-68,2.4),(-45,5.8),(-32,6.8),(48,6.8),(59,6.3),
              (68,5.2),(74,3),(77,0))
_JET_WING = ((28,5,-2),(-26,93,3),(-33,98,4),(-41,98,4),(-23,35,0),(-21,6,-2))
_PROP_WING = ((20,3,5),(5,70,6),(0,76,6),(-10,76,6),(-10,4,5))
_JET_TAIL = ((-76,2,3),(-100,34,7),(-111,36,7),(-103,3,3))
_PROP_TAIL = ((-55,1,17),(-70,28,18),(-78,28,18),(-73,1,17))


# ─────────────────────────────────────────────────────────────────────────────
# The artist
# ─────────────────────────────────────────────────────────────────────────────
class CoastalArtist:
    def __init__(self):
        self.pool = _Pool()
        self.puffs = _Puffs()

    # ── generic helpers ────────────────────────────────────────────────────
    def _shadow_patch(self, screen, polys, color, alpha):
        """Blit a soft translucent shadow built from screen-space polygons."""
        if not polys or alpha <= 2:
            return
        minx = miny = 1e9
        maxx = maxy = -1e9
        for poly in polys:
            for x, y in poly:
                if x < minx:
                    minx = x
                elif x > maxx:
                    maxx = x
                if y < miny:
                    miny = y
                elif y > maxy:
                    maxy = y
        W, H = screen.get_size()
        if maxx < 0 or maxy < 0 or minx > W or miny > H:
            return
        x0 = int(math.floor(minx)) - 2
        y0 = int(math.floor(miny)) - 2
        w = int(math.ceil(maxx)) - x0 + 3
        h = int(math.ceil(maxy)) - y0 + 3
        if w <= 2 or h <= 2 or w > 1000 or h > 1000:
            return
        surf = self.pool.acquire(w, h)
        col = (color[0], color[1], color[2], alpha)
        for poly in polys:
            pts = [(x-x0,y-y0) for x,y in poly]
            pygame.draw.polygon(surf,col,pts)
            if w>70:
                pygame.draw.aalines(surf,col,True,pts)
        screen.blit(surf, (x0, y0))

    def _soft_disc(self, screen, cx, cy, radius, color, alpha):
        """Small translucent soft disc (rotor / prop blur)."""
        r = int(radius) + 2
        if r * 2 > 760 or r < 2:
            return
        surf = self.pool.acquire(r * 2, r * 2)
        c = (color[0], color[1], color[2], alpha)
        pygame.draw.circle(surf, c, (r, r), r)
        inner = max(1, int(r * 0.66))
        pygame.draw.circle(surf, c, (r, r), inner)
        screen.blit(surf, (int(cx - r), int(cy - r)))

    def _screen_ring(self, sx, sy, rx, ry, n=20):
        out = []
        for i in range(n):
            a = math.tau * i / n
            out.append((sx + math.cos(a) * rx, sy + math.sin(a) * ry))
        return out

    # ══════════════════════════════════════════════════════════════════════
    # OCEAN LAYER
    # ══════════════════════════════════════════════════════════════════════
    def draw_ocean(self, screen, cam, atmo, t, ships, whale):
        sc = cam.zoom
        if sc < 0.02:
            return
        W, H = screen.get_size()
        lod = 0 if sc < 0.30 else (1 if sc < 0.62 else 2)
        lit = _lit(atmo)

        # 1. Under-surface hints (whale silhouette), ship wakes, whale trail
        if whale is not None:
            self._whale_under(screen, cam, atmo, whale, t, lod, sc, W, H)

        vis_ships = []
        for sh in ships:
            sx, sy = cam.world_to_screen(sh['x'], sh['y'])
            margin = (sh.get('length', 200.0) * 0.9 + 190.0) * sc + 26.0
            if sx < -margin or sx > W + margin or sy < -margin or sy > H + margin:
                continue
            vis_ships.append((sx, sy, sh))
            self._ship_wake(screen, cam, atmo, sh, t, sc, lod, W, H)

        # 2. Painter-sorted vessels + whale
        draw_list = [(sy, 0, sx, sh) for sx, sy, sh in vis_ships]
        if whale is not None and (whale.get('visible') or whale.get('tail_only')):
            wx, wy = cam.world_to_screen(whale['x'], whale['y'])
            margin = 360.0 * sc + 40.0
            if -margin <= wx <= W + margin and -margin <= wy <= H + margin:
                draw_list.append((wy, 1, wx, whale))
        draw_list.sort(key=lambda it: it[0])

        for _, tag, sx, obj in draw_list:
            if tag == 0:
                self._draw_ship(screen, cam, atmo, obj, sx, sc, lod, t, lit)
            else:
                draw_whale(screen,cam,atmo,obj,t)

    # ── Wakes ──────────────────────────────────────────────────────────────
    def _wake_ribbons(self, screen, pts, ratios, half_w, sc, mid, foam, boost, lod):
        """Smooth tapered foam ribbon: wide faded tail fades into a bright core."""
        n = len(pts)
        if n < 2:
            return
        if lod == 0:
            pygame.draw.aalines(screen,mix(mid,foam,.45+boost),False,pts[::2] if n>4 else pts)
            return
        oL = []
        oR = []
        iL = []
        iR = []
        for i in range(n):
            if i == 0:
                dx = pts[1][0] - pts[0][0]
                dy = pts[1][1] - pts[0][1]
            elif i == n - 1:
                dx = pts[-1][0] - pts[-2][0]
                dy = pts[-1][1] - pts[-2][1]
            else:
                dx = pts[i + 1][0] - pts[i - 1][0]
                dy = pts[i + 1][1] - pts[i - 1][1]
            d = max(.00001,math.hypot(dx,2*dy))
            px,py = -2*dy/d,.5*dx/d
            ti = i / (n - 1)            # 0 oldest → 1 newest
            rt = ratios[i]              # ~1 newest → 0 oldest
            tap = min(1.0, 0.16 + i * 0.62)  # pointed faded tail end
            w = half_w * (0.24 + 1.42 * ((1.0 - rt) ** 0.78)) * sc * tap
            wi = w * (0.56 - 0.40 * ti)
            cx, cy = pts[i]
            oL.append((cx + px * w, cy + py * w))
            oR.append((cx - px * w, cy - py * w))
            iL.append((cx + px * wi, cy + py * wi))
            iR.append((cx - px * wi, cy - py * wi))

        def band(L, R, a, b, col):
            if b - a < 1:
                return
            pygame.draw.polygon(screen, col, L[a:b + 1] + R[a:b + 1][::-1])

        if n >= 6 and lod >= 1:
            c1 = n // 3
            c2 = (2 * n) // 3
            band(oL, oR, 0, c1, mix(mid, foam, min(1.0, 0.17 + boost * 0.40)))
            band(iL, iR, 0, c1, mix(mid, foam, min(1.0, 0.40 + boost * 0.45)))
            band(oL, oR, c1, c2, mix(mid, foam, min(1.0, 0.27 + boost * 0.45)))
            band(iL, iR, c1, c2, mix(mid, foam, min(1.0, 0.58 + boost * 0.35)))
            band(oL, oR, c2, n - 1, mix(mid, foam, min(1.0, 0.36 + boost * 0.45)))
            band(iL, iR, c2, n - 1, mix(mid, foam, min(1.0, 0.78 + boost * 0.22)))
            if n - c2 >= 3:
                hi = mix(foam, (255, 255, 255), 0.3)
                pygame.draw.aalines(screen, hi, False, iL[c2::2] if (n - c2) > 8 else iL[c2:])
                pygame.draw.aalines(screen, hi, False, iR[c2::2] if (n - c2) > 8 else iR[c2:])
        elif n >= 5 and lod >= 1:
            c1 = n // 2
            band(oL, oR, 0, c1, mix(mid, foam, min(1.0, 0.24 + boost * 0.45)))
            band(iL, iR, 0, c1, mix(mid, foam, min(1.0, 0.50 + boost * 0.40)))
            band(oL, oR, c1, n - 1, mix(mid, foam, min(1.0, 0.36 + boost * 0.45)))
            band(iL, iR, c1, n - 1, mix(mid, foam, min(1.0, 0.76 + boost * 0.22)))
        else:
            # overview LOD: one soft outer ribbon + one bright core
            band(oL, oR, 0, n - 1, mix(mid, foam, min(1.0, 0.26 + boost * 0.45)))
            band(iL, iR, 0, n - 1, mix(mid, foam, min(1.0, 0.64 + boost * 0.30)))

    def _ship_wake(self, screen, cam, atmo, sh, t, sc, lod, W, H):
        wake = sh.get('wake')
        if not wake or len(wake) < 2:
            return
        life = sh.get('wake_life', 2.4)
        half_w = sh.get('wake_half', 7.0)
        kind = sh['kind']
        mid = atmo.get('ocean_mid', (58, 158, 206))
        foam = atmo.get('ocean_foam', (242, 252, 255))

        if sc < .17:
            # The whole wake is a few pixels wide in the archipelago view.
            pts = [cam.world_to_screen(p[0],p[1]) for p in wake[::2]]
            if len(pts)>1:
                pygame.draw.aalines(screen,mix(mid,foam,.45),False,pts)
            return

        # collect visible points (newest has ratio ~1)
        pts = []
        ratios = []
        for wp in wake:
            age = wp[2]
            if age >= life:
                continue
            sx, sy = cam.world_to_screen(wp[0], wp[1])
            on = (-30 <= sx <= W + 30 and -30 <= sy <= H + 30)
            pts.append((sx, sy) if on else None)
            ratios.append(1.0 - age / life)
        while pts and pts[0] is None:
            pts.pop(0)
            ratios.pop(0)
        while pts and pts[-1] is None:
            pts.pop()
            ratios.pop()
        if len(pts) < 2:
            return
        # split into contiguous on-screen runs
        runs = []
        cur = []
        cur_r = []
        for p, rt in zip(pts, ratios):
            if p is None:
                if len(cur) >= 2:
                    runs.append((cur, cur_r))
                cur = []
                cur_r = []
            else:
                cur.append(p)
                cur_r.append(rt)
        if len(cur) >= 2:
            runs.append((cur, cur_r))

        boost = 0.14 if kind == 'launch' else (0.05 if kind == 'sailboat' else 0.0)
        for cur, cur_r in runs:
            self._wake_ribbons(screen, cur, cur_r, half_w, sc, mid, foam, boost, lod)

        # bow foam V + stern churn (newest point)
        sh_d = sh.get('length', 200.0)
        _,_,tx,ty,nx,ny,_,_ = make_basis_at(0,0,1,sh['ang'])
        sx, sy = cam.world_to_screen(sh['x'], sh['y'])
        if sx < -80 or sx > W + 80 or sy < -80 or sy > H + 80:
            return
        if lod == 0:
            return
        bow_f = sh_d * 0.40
        bwid = sh.get('beam', 60.0) * 0.42
        new_col = mix(mid, foam, 0.62 if kind != 'launch' else 0.76)
        # bow wave arms sweeping back along the hull
        for sgn in (-1.0, 1.0):
            p0 = (sx + (tx * bow_f * 0.86 + nx * sgn * bwid * 0.34) * sc,
                  sy + (ty * bow_f * 0.86 + ny * sgn * bwid * 0.34) * sc)
            p1 = (sx + (tx * bow_f * 0.25 + nx * sgn * bwid * 1.12) * sc,
                  sy + (ty * bow_f * 0.25 + ny * sgn * bwid * 1.12) * sc)
            pygame.draw.line(screen, new_col, p0, p1, max(1, int(round((2.6 if kind != 'launch' else 3.4) * sc))))
        # stern churn
        stx = sx - tx * sh_d * 0.46 * sc
        sty = sy - ty * sh_d * 0.46 * sc
        rr = max(1, int(round(half_w * 0.95 * sc)))
        pygame.draw.circle(screen, mix(mid, foam, 0.72), (int(round(stx)), int(round(sty))), rr)
        if kind == 'launch':
            # bright rooster-tail fan
            rooster = mix(foam, (255, 255, 255), 0.3)
            p_l = (stx + nx * bwid * 0.35 * sc, sty + ny * bwid * 0.35 * sc)
            p_r = (stx - nx * bwid * 0.35 * sc, sty - ny * bwid * 0.35 * sc)
            p_t = (stx - tx * 34.0 * sc, sty - ty * 34.0 * sc - 9.0 * sc)
            pygame.draw.polygon(screen, rooster, [p_l, p_t, p_r])

    # ── Ships ──────────────────────────────────────────────────────────────
    def _draw_ship(self, screen, cam, atmo, sh, sx, sc, lod, t, lit):
        sy = cam.world_to_screen(sh['x'], sh['y'])[1]
        kind = sh['kind']
        phase = sh.get('bob_phase', 0.0)
        bob = math.sin(t * (2.3 if kind == 'launch' else 1.9) + phase) * (2.4 if kind == 'launch' else 2.2)
        bank = sh.get('bank', 0.0) + math.sin(t * 1.25 + phase * 1.7) * 0.016
        pitch = sh.get('pitch', 0.0)
        if kind == 'launch':
            pitch += 0.055 + math.sin(t * 2.6 + phase) * 0.012
        else:
            pitch += math.sin(t * 1.4 + phase * 0.6) * 0.009
        # Reuse a supersampled vessel while it is on a straight course. Keep
        # turns live. The local cache holds at most one small sprite per ship.
        if sc >= .64:
            self._paint_ship(screen,sh,sx,sy-bob*sc,sc,pitch,bank,lod,t,atmo,lit)
            return
        key = round(sh['ang'],3),round(sc*sh['length']),round(lit*6)
        half = math.ceil(sc*max(sh['length']*.79,210))+5
        left = round(sx)-half,round(sy-bob*sc)-half
        cached = sh.get('art')
        if cached and cached[0]==key and sh['_turn']<.04:
            image = cached[1]
        else:
            sprite = pygame.Surface((half*4,half*4),pygame.SRCALPHA)
            self._paint_ship(sprite,sh,half*2,half*2,sc*2,pitch,bank,lod,t,atmo,lit)
            image = pygame.transform.smoothscale(sprite,(half*2,half*2))
            sh['art'] = key,image
        screen.blit(image,left,special_flags=pygame.BLEND_PREMULTIPLIED)

    def _paint_ship(self,screen,sh,sx,sy,sc,pitch,bank,lod,t,atmo,lit):
        kind = sh['kind']
        B = make_basis_at(sx,sy,sc,sh['ang'],pitch=pitch,roll=bank)
        fvis, rvis = _visible_sides(sh['ang'])
        win_c = _window_color(atmo)

        if kind == 'ferry':
            self._ferry(screen, B, sh, fvis, rvis, sc, lod, t, atmo, win_c, lit)
        elif kind == 'cargo':
            self._cargo(screen, B, sh, fvis, rvis, sc, lod, t, atmo, win_c, lit)
        elif kind == 'sailboat':
            self._sailboat(screen, B, sh, fvis, rvis, sc, lod, t, atmo, win_c, lit)
        else:
            self._launch(screen, B, sh, fvis, rvis, sc, lod, t, atmo, win_c, lit)

    def _ferry(self, screen, B, sh, fvis, rvis, sc, lod, t, atmo, win_c, lit):
        L = sh.get('length', 252.0)
        Bm = sh.get('beam', 62.0)
        hh = sh.get('hull_h', 26.0)
        accent = sh.get('accent', TERRACOTTA)
        accent_hi = shade(accent, 1.16)
        layer_cols = [
            (0.0, TERRA_DEEP), (hh * 0.24, IVORY), (hh * 0.64, accent),
            (hh * 0.84, IVORY_HI), (hh, IVORY_HI),
        ]
        if lod == 0:
            layer_cols = [(0.0, TERRA_DEEP), (hh * 0.26, IVORY), (hh * 0.68, accent), (hh, IVORY_HI)]
        # foam cushion at the waterline (under the hull)
        skirt = _proj(B, [((f * L * 1.032), r * Bm * 1.075, 0.4) for f, r in _PLANS['full']])
        pygame.draw.polygon(screen, mix(atmo.get('ocean_mid', (58, 158, 206)),
                                        atmo.get('ocean_foam', (242, 252, 255)), 0.58), skirt)
        _draw_hull(screen, B, 'full', L, Bm, layer_cols, DECK_WOOD, lod, edge(IVORY_HI, 0.34))

        sh_side = cool(IVORY, 0.24)

        # main cabin
        cf0, cf1 = -0.25 * L, 0.15 * L
        cr0, cr1 = -0.29 * Bm, 0.29 * Bm
        ch0, ch1 = hh, hh + 26.0
        _box(screen, B, fvis, rvis, cf0, cf1, cr0, cr1, ch0, ch1,
             IVORY_HI, IVORY, sh_side, edge(IVORY_HI, 0.32) if lod >= 1 else None)
        rf = (cr1 if rvis > 0 else cr0) + rvis * 0.8
        _windows(screen, B, 'f', rf, cf0 + 8, cf1 - 8, ch0 + 11.0, ch0 + 20.0, 7, win_c, lod)
        ff = (cf1 if fvis > 0 else cf0) + fvis * 0.8
        _windows(screen, B, 'r', ff, cr0 + 5, cr1 - 5, ch0 + 11.0, ch0 + 20.0, 2, win_c, lod)
        if lod >= 2:
            for lf in (cf0 + 22.0, cf0 + 46.0):
                px, py = P(B, lf, rf, ch0 + 6.5)
                rr = max(2, int(round(4.0 * sc)))
                pygame.draw.circle(screen, SUNFLOWER, (int(px), int(py)), rr)
                pygame.draw.circle(screen, IVORY_HI, (int(px), int(py)), max(1, rr // 2))

        # wheelhouse (front upper deck)
        wf0, wf1 = 0.02 * L, 0.155 * L
        wr = 0.22 * Bm
        wh0, wh1 = ch1, ch1 + 18.0
        _box(screen, B, fvis, rvis, wf0, wf1, -wr, wr, wh0, wh1,
             IVORY_HI, IVORY, sh_side, edge(IVORY_HI, 0.32) if lod >= 1 else None)
        rf2 = (wr if rvis > 0 else -wr) + rvis * 0.8
        _windows(screen, B, 'f', rf2, wf0 + 6, wf1 - 6, wh0 + 6.0, wh0 + 13.0, 3, win_c, lod)
        ff2 = (wf1 if fvis > 0 else wf0) + fvis * 0.8
        _windows(screen, B, 'r', ff2, -wr + 4, wr - 4, wh0 + 6.0, wh0 + 13.0, 2, win_c, lod)

        # funnel (aft, terracotta with dark cap)
        fn0, fn1 = -0.25 * L, -0.19 * L
        fr = 6.4
        fz0, fz1 = ch1, ch1 + 26.0
        if lod >= 1:
            _box(screen, B, fvis, rvis, fn0, fn1, -fr, fr, fz0, fz1,
                 accent, IVORY, sh_side)
            _box(screen, B, fvis, rvis, fn0 - 0.6, fn1 + 0.6, -fr - 0.8, fr + 0.8,
                 fz1 - 8.0, fz1 - 2.0, accent_hi, accent, shade(accent, 0.8))
            _box(screen, B, fvis, rvis, fn0 - 0.4, fn1 + 0.4, -fr - 0.5, fr + 0.5,
                 fz1 - 2.0, fz1 + 2.0, CHARCOAL, CHARCOAL, SLATE)
        else:
            _box(screen, B, fvis, rvis, fn0, fn1, -fr, fr, fz0, fz1,
                 accent_hi, accent, shade(accent, 0.82))

        # sun awning amidships (posts + terracotta canopy)
        if lod >= 1:
            aw0, aw1 = -0.165 * L, -0.02 * L
            ar = 0.20 * Bm
            az0, az1 = ch1, ch1 + 15.0
            post_w = max(1, int(round(2.6 * sc)))
            for pf in (aw0 + 4.0, aw1 - 4.0):
                for pr in (-ar + 4.0, ar - 4.0):
                    p0 = P(B, pf, pr, az0)
                    p1 = P(B, pf, pr, az1 - 2.0)
                    pygame.draw.line(screen, WOOD_DARK, p0, p1, post_w)
            _box(screen, B, fvis, rvis, aw0, aw1, -ar, ar, az1 - 3.2, az1,
                 accent_hi, accent, shade(accent, 0.82))
            if lod >= 2:
                # sunlit AA canopy edge
                pygame.draw.aalines(screen, mix(accent_hi, IVORY_HI, 0.45), True, _proj(B, [
                    (aw0, -ar, az1), (aw1, -ar, az1), (aw1, ar, az1), (aw0, ar, az1)]))

        # foremast with pennant
        mf = 0.41 * L
        m0 = P(B, mf, 0.0, hh)
        m1 = P(B, mf, 0.0, hh + 32.0)
        pygame.draw.line(screen, WOOD_DARK, m0, m1, max(1, int(round(3.2 * sc))))
        if lod >= 1:
            fp = math.sin(t * 4.4 + sh.get('bob_phase', 0.0)) * 2.6
            pygame.draw.polygon(screen, accent, [
                P(B, mf, 0.0, hh + 32.0), P(B, mf - 19.0, 2.5 + fp, hh + 28.0),
                P(B, mf - 14.0, 1.0, hh + 22.5)])
            # bow rail, antialiased thin ivory stroke
            rail_col = mix(IVORY_HI, LAVENDER, 0.28)
            for sgn in (-1.0, 1.0):
                pygame.draw.aalines(screen, rail_col, False, _proj(B, [
                    (0.47 * L, 0.0, hh + 10.0), (0.39 * L, sgn * 0.19 * Bm, hh + 10.0),
                    (0.29 * L, sgn * 0.34 * Bm, hh + 10.0), (0.18 * L, sgn * 0.43 * Bm, hh + 10.0)]))
        if lit > 0.18:
            glow_r = max(1, int(round(3.4 * sc)))
            pygame.draw.circle(screen, WARM_LIGHT, (int(m1[0]), int(m1[1])), glow_r)
            pygame.draw.circle(screen, (255, 246, 214), (int(m1[0]), int(m1[1])), max(1, glow_r // 2))

    def _cargo(self, screen, B, sh, fvis, rvis, sc, lod, t, atmo, win_c, lit):
        L = sh.get('length', 360.0)
        Bm = sh.get('beam', 92.0)
        hh = sh.get('hull_h', 36.0)
        accent = sh.get('accent', TERRACOTTA)

        layers = [
            (0.0, TERRA_DEEP), (hh * 0.17, CHARCOAL), (hh * 0.54, TERRA_HULL),
            (hh * 0.72, IVORY), (hh * 0.86, IVORY_HI), (hh, IVORY_HI),
        ]
        if lod == 0:
            layers = [(0.0, TERRA_DEEP), (hh * 0.22, TERRA_HULL), (hh * 0.72, IVORY), (hh, IVORY_HI)]
        skirt = _proj(B, [((f * L * 1.028), r * Bm * 1.055, 0.4) for f, r in _PLANS['cargo']])
        pygame.draw.polygon(screen, mix(atmo.get('ocean_mid', (58, 158, 206)),
                                        atmo.get('ocean_foam', (242, 252, 255)), 0.55), skirt)
        _draw_hull(screen, B, 'cargo', L, Bm, layers, DECK_GREY, lod, edge(IVORY_HI, 0.34))

        # raised forecastle
        _box(screen, B, fvis, rvis, 0.255 * L, 0.44 * L, -0.22 * Bm, 0.22 * Bm,
             hh, hh + 8.5, IVORY_HI, IVORY, cool(IVORY, 0.24),
             edge(IVORY_HI, 0.34) if lod >= 1 else None)
        # bow mast
        bm0 = P(B, 0.385 * L, 0.0, hh + 8.5)
        bm1 = P(B, 0.385 * L, 0.0, hh + 34.0)
        pygame.draw.line(screen, WOOD_DARK, bm0, bm1, max(1, int(round(3.0 * sc))))
        if lod >= 1:
            pygame.draw.line(screen, WOOD, bm1, P(B, 0.385 * L, -11.0, hh + 30.0), max(1, int(round(2.2 * sc))))

        # container stacks (sorted far → near in screen space)
        stacks = sh.get('container_stacks') or ()
        deck_z = hh
        items = []
        for bay_i, col_i, cnt, ci in stacks:
            f = -0.285 * L + 19.0 + bay_i * CONTAINER_STEP
            r = CONTAINER_COL_R if col_i > 0 else -CONTAINER_COL_R
            base_y = P(B, f, r, deck_z)[1]
            items.append((base_y, f, r, cnt, ci))
        items.sort(key=lambda it: it[0])
        hl = CONTAINER_L * 0.5
        hw = CONTAINER_W * 0.5
        for _, f, r, cnt, ci in items:
            base_col = CONTAINER_COLS[ci % len(CONTAINER_COLS)]
            for k in range(cnt):
                z0 = deck_z + k * CONTAINER_H
                z1 = z0 + CONTAINER_H - 1.0
                top = shade(base_col, 1.13)
                sf = cool(base_col, 0.10)
                sr = cool(shade(base_col, 0.84), 0.28)
                _box(screen, B, fvis, rvis, f - hl, f + hl, r - hw, r + hw, z0, z1, top, sf, sr)
                if lod >= 2:
                    # corrugation ridge + AA top lip
                    p0 = P(B, f - hl * 0.55, r, z1)
                    p1 = P(B, f + hl * 0.55, r, z1)
                    pygame.draw.aaline(screen, shade(base_col, 0.84), p0, p1)
                    top_pts = _proj(B, [(f - hl, r - hw, z1), (f + hl, r - hw, z1),
                                        (f + hl, r + hw, z1), (f - hl, r + hw, z1)])
                    pygame.draw.aalines(screen, mix(top, IVORY_HI, 0.45), True, top_pts)

        # stern bridge superstructure (stepped tiers)
        sh_side = cool(IVORY, 0.24)
        lf0, lf1 = -0.43 * L, -0.275 * L
        lr = 0.32 * Bm
        _box(screen, B, fvis, rvis, lf0, lf1, -lr, lr, hh, hh + 22.0,
             IVORY_HI, IVORY, sh_side, edge(IVORY_HI, 0.34) if lod >= 1 else None)
        uf0, uf1 = -0.445 * L, -0.30 * L
        ur = 0.40 * Bm
        uh0, uh1 = hh + 22.0, hh + 46.0
        _box(screen, B, fvis, rvis, uf0, uf1, -ur, ur, uh0, uh1,
             IVORY_HI, IVORY, sh_side, edge(IVORY_HI, 0.34) if lod >= 1 else None)
        rf = (ur if rvis > 0 else -ur) + rvis * 0.8
        _windows(screen, B, 'f', rf, uf0 + 8, uf1 - 8, uh0 + 8.0, uh0 + 16.0, 3, win_c, lod)
        ff = (uf1 if fvis > 0 else uf0) + fvis * 0.8
        _windows(screen, B, 'r', ff, -ur + 6, ur - 6, uh0 + 8.0, uh0 + 16.0, 5, win_c, lod)

        # funnel (terracotta with sunflower band + charcoal cap)
        fn0, fn1 = -0.428 * L, -0.372 * L
        fr = 9.0
        fz0, fz1 = uh1, uh1 + 24.0
        if lod >= 1:
            _box(screen, B, fvis, rvis, fn0, fn1, -fr, fr, fz0, fz1,
                 IVORY_HI, IVORY, sh_side)
            _box(screen, B, fvis, rvis, fn0 - 0.5, fn1 + 0.5, -fr - 0.7, fr + 0.7,
                 fz1 - 10.0, fz1 - 3.0, SUNFLOWER_HI, SUNFLOWER, SUNFLOWER_DEEP)
            _box(screen, B, fvis, rvis, fn0 - 0.3, fn1 + 0.3, -fr - 0.5, fr + 0.5,
                 fz1 - 3.0, fz1 + 3.0, CHARCOAL, CHARCOAL, SLATE)
        else:
            _box(screen, B, fvis, rvis, fn0, fn1, -fr, fr, fz0, fz1,
                 accent, accent, shade(accent, 0.82))

        # radar mast
        if lod >= 1:
            r0 = P(B, -0.365 * L, 0.0, uh1)
            r1 = P(B, -0.365 * L, 0.0, uh1 + 22.0)
            pygame.draw.line(screen, WOOD_DARK, r0, r1, max(1, int(round(2.8 * sc))))
            pygame.draw.line(screen, IVORY_HI, P(B, -0.365 * L, -11.0, uh1 + 17.0),
                             P(B, -0.365 * L, 11.0, uh1 + 17.0), max(1, int(round(3.4 * sc))))
        if lit > 0.18:
            r1 = P(B, -0.365 * L, 0.0, uh1 + 24.0)
            rr = max(1, int(round(3.6 * sc)))
            pygame.draw.circle(screen, WARM_LIGHT, (int(r1[0]), int(r1[1])), rr)

    def _sail_poly(self, screen, B, f_mast, throat, peak, clew, tack, belly, phase, t, col, stripe_col,
                   stripe_h=(0.34, 0.50), lod=2, shade_col=None):
        """Curved gaff sail in the local centreline plane with lateral belly."""
        th_f, th_h = throat
        pk_f, pk_h = peak
        cl_f, cl_h = clew
        tk_f, tk_h = tack

        def bulge(u, edge_f, edge_h):
            # lateral belly (r) + woven flutter, plus a gentle aft billow
            flut = math.sin(t * 2.3 + phase + u * 3.1) * 1.7 + math.sin(t * 3.7 + phase * 1.4) * 0.7
            br = (belly + flut) * math.sin(math.pi * u)
            bf = -belly * 0.55 * math.sin(math.pi * u)
            return (edge_f + bf, br, edge_h)

        leech = [bulge(u / 5.0, pk_f + (cl_f - pk_f) * u / 5.0, pk_h + (cl_h - pk_h) * u / 5.0) for u in range(6)]
        foot = [bulge((k / 3.0), cl_f + (tk_f - cl_f) * k / 3.0, cl_h + (tk_h - cl_h) * k / 3.0)
                for k in range(4)]
        luff_top = (th_f, 0.0, th_h)
        luff_bot = (tk_f, 0.0, tk_h)
        outline = [luff_top] + leech + foot[1:] + [luff_bot]
        pts2 = _proj(B, outline)
        pygame.draw.polygon(screen, col, pts2)

        # soft fold shadow along the luff
        fold = [luff_top, (th_f - 10.0, 0.0, th_h - 3.0),
                (tk_f - 12.0, 0.0, tk_h + 8.0), luff_bot]
        pygame.draw.polygon(screen, shade_col if shade_col is not None else mix(col, LAVENDER, 0.22),
                            _proj(B, fold))

        # painted horizontal stripe follows the belly
        if stripe_col is not None:
            u0, u1 = stripe_h
            h0 = pk_h + (cl_h - pk_h) * u0
            h1 = pk_h + (cl_h - pk_h) * u1
            # luff f at height h along throat->tack
            lf0 = th_f + (tk_f - th_f) * ((th_h - h0) / max(1e-5, th_h - tk_h))
            lf1 = th_f + (tk_f - th_f) * ((th_h - h1) / max(1e-5, th_h - tk_h))
            l0, l1 = bulge(u0, pk_f + (cl_f - pk_f) * u0, h0), bulge(u1, pk_f + (cl_f - pk_f) * u1, h1)
            pygame.draw.polygon(screen, stripe_col, _proj(B, [(lf0, 0.0, h0), l0, l1, (lf1, 0.0, h1)]))

        if lod >= 1:
            # antialiased leech & foot contour + sunlit luff highlight
            leech_pts = _proj(B, leech)
            foot_pts = _proj(B, foot)
            pygame.draw.aalines(screen, edge(col, 0.34), False, leech_pts + foot_pts[::-1])
            pygame.draw.aaline(screen, mix(col, IVORY_HI, 0.55), _proj(B, [luff_top])[0], _proj(B, [luff_bot])[0])

    def _sailboat(self, screen, B, sh, fvis, rvis, sc, lod, t, atmo, win_c, lit):
        L = sh.get('length', 196.0)
        Bm = sh.get('beam', 46.0)
        hh = sh.get('hull_h', 20.0)
        accent = sh.get('accent', TERRACOTTA)
        phase = sh.get('bob_phase', 0.0)
        sail_col = sh.get('sail_col', SAIL)
        sail2_col = sh.get('sail2_col', SAIL_WARM)

        layers = [
            (0.0, JADE_DEEP), (hh * 0.26, JADE), (hh * 0.62, IVORY),
            (hh * 0.84, WOOD), (hh, WOOD),
        ]
        if lod == 0:
            layers = [(0.0, JADE_DEEP), (hh * 0.26, JADE), (hh * 0.68, IVORY), (hh, WOOD)]
        skirt = _proj(B, [((f * L * 1.04), r * Bm * 1.10, 0.4) for f, r in _PLANS['slim']])
        pygame.draw.polygon(screen, mix(atmo.get('ocean_mid', (58, 158, 206)),
                                        atmo.get('ocean_foam', (242, 252, 255)), 0.48), skirt)
        _draw_hull(screen, B, 'slim', L, Bm, layers, SAND_WOOD, lod, edge(IVORY, 0.36))

        # low stern cabin
        c0, c1 = -0.37 * L, -0.10 * L
        cr = 0.27 * Bm
        _box(screen, B, fvis, rvis, c0, c1, -cr, cr, hh, hh + 13.0,
             JADE, IVORY, cool(IVORY, 0.26), edge(IVORY_HI, 0.32) if lod >= 1 else None)
        rf = (cr if rvis > 0 else -cr) + rvis * 0.7
        _windows(screen, B, 'f', rf, c0 + 7, c1 - 7, hh + 5.0, hh + 10.0, 2, win_c, lod)
        ff = (c1 if fvis > 0 else c0) + fvis * 0.7
        _windows(screen, B, 'r', ff, -cr + 4, cr - 4, hh + 5.0, hh + 10.0, 1, win_c, lod)

        # curved phinisi prow (thick wooden sweep at the bow)
        prow = [(0.39 * L, 0.0, hh - 2.0), (0.50 * L, 0.0, hh + 7.0),
                (0.60 * L, 0.0, hh + 18.0), (0.68 * L, 0.0, hh + 26.0),
                (0.715 * L, 0.0, hh + 33.0)]
        pw = max(1, int(round(5.4 * sc)))
        pp = _proj(B, prow)
        for i in range(len(pp) - 1):
            pygame.draw.line(screen, WOOD_DARK, pp[i], pp[i + 1], pw)
        if lod >= 1:
            pygame.draw.aalines(screen, WOOD, False, pp)
            pygame.draw.aaline(screen, mix(WOOD, IVORY_HI, 0.5), pp[1], pp[-1])

        # masts
        m_main_f = 0.01 * L
        m_fore_f = 0.265 * L
        main_top_h = hh + 158.0
        fore_top_h = hh + 118.0
        mw = max(1, int(round((4.6 if lod >= 2 else 3.4) * sc)))
        mt0, mt1 = P(B, m_main_f, 0.0, hh - 2.0), P(B, m_main_f + 2.0, 0.0, main_top_h)
        ft0, ft1 = P(B, m_fore_f, 0.0, hh - 2.0), P(B, m_fore_f + 1.2, 0.0, fore_top_h)
        pygame.draw.line(screen, WOOD_DARK, mt0, mt1, mw)
        if lod >= 1:
            pygame.draw.aaline(screen, WOOD, mt0, mt1)
        pygame.draw.line(screen, WOOD_DARK, ft0, ft1, max(1, mw - 1))
        if lod >= 1:
            pygame.draw.aaline(screen, WOOD, ft0, ft1)

        # main gaff sail (ivory with terracotta band + jade band)
        self._sail_poly(
            screen, B, m_main_f,
            throat=(m_main_f - 6.0, main_top_h - 8.0),
            peak=(m_main_f + 13.0, main_top_h),
            clew=(m_main_f - 66.0, hh + 22.0),
            tack=(m_main_f + 3.0, hh + 36.0),
            belly=8.2, phase=phase, t=t, col=sail_col,
            stripe_col=accent if lod >= 1 else None, stripe_h=(0.30, 0.44), lod=lod,
            shade_col=mix(sail_col, LAVENDER, 0.18))

        # fore gaff sail (warm pale sunflower)
        self._sail_poly(
            screen, B, m_fore_f,
            throat=(m_fore_f - 5.0, fore_top_h - 8.0),
            peak=(m_fore_f + 10.0, fore_top_h),
            clew=(m_fore_f - 48.0, hh + 18.0),
            tack=(m_fore_f + 3.0, hh + 28.0),
            belly=6.6, phase=phase + 1.1, t=t, col=sail2_col,
            stripe_col=JADE if lod >= 1 else None, stripe_h=(0.46, 0.60), lod=lod,
            shade_col=mix(sail2_col, LAVENDER, 0.2))

        # jib: bowsprit tip → fore mast top → fore deck
        jib = []
        nib = 4
        for k in range(nib + 1):
            u = k / nib
            fl = math.sin(t * 2.7 + phase + u * 2.6) * 1.3
            f = (0.71 * L) + (m_fore_f - 0.71 * L) * u
            h = (hh + 33.0) + (fore_top_h - 7.0 - (hh + 33.0)) * u
            jib.append((f + 3.0 * math.sin(math.pi * u), (5.4 + fl) * math.sin(math.pi * u), h))
        jib_poly = [(m_fore_f + 8.0, 0.0, hh + 8.0)] + jib[::-1]
        pygame.draw.polygon(screen, SAIL_PALE, _proj(B, jib_poly))
        if lod >= 1:
            pygame.draw.aalines(screen, edge(SAIL_PALE, 0.3), False, _proj(B, jib))
            pygame.draw.polygon(screen, mix(SAIL_PALE, LAVENDER, 0.2),
                                _proj(B, [(m_fore_f + 8.0, 0.0, hh + 8.0), (m_fore_f + 2.0, 0.0, hh + 14.0),
                                          (m_fore_f - 2.0, 0.0, fore_top_h - 10.0), (m_fore_f + 2.0, 0.0, fore_top_h - 9.0)]))

        # rigging
        if lod >= 2:
            rc = mix(ROPE, LAVENDER, 0.25)
            pygame.draw.aalines(screen, rc, False, _proj(B, [
                (m_main_f, 0.0, main_top_h - 2.0), (0.45 * L, 0.0, hh + 12.0), (0.70 * L, 0.0, hh + 32.0)]))
            pygame.draw.aaline(screen, rc, P(B, m_main_f - 4.0, 0.0, main_top_h - 8.0), P(B, -0.44 * L, 0.0, hh + 10.0))
            pygame.draw.aaline(screen, rc, P(B, m_fore_f, 0.0, fore_top_h - 2.0), P(B, 0.45 * L, 0.0, hh + 12.0))

        # fluttering pennants at the mastheads
        if lod >= 1:
            for mf, mh, col, sgn in ((m_main_f + 2.0, main_top_h, accent, 1.0),
                                      (m_fore_f + 1.2, fore_top_h, SUNFLOWER, -1.0)):
                fp = math.sin(t * 4.6 + phase + sgn) * 2.2
                pygame.draw.polygon(screen, col, _proj(B, [
                    (mf, 0.0, mh + 2.0), (mf - 17.0, 1.8 + fp, mh - 1.0), (mf - 12.0, 0.8, mh - 7.0)]))

    def _launch(self, screen, B, sh, fvis, rvis, sc, lod, t, atmo, win_c, lit):
        L = sh.get('length', 118.0)
        Bm = sh.get('beam', 34.0)
        hh = sh.get('hull_h', 15.0)
        variant = int(sh.get('variant', 0)) % 3
        if variant == 0:
            hull_col, stripe = JADE, SUNFLOWER
        elif variant == 1:
            hull_col, stripe = IVORY, TERRACOTTA
        else:
            hull_col, stripe = TERRACOTTA, IVORY_HI
        accent = sh.get('accent', TERRACOTTA)
        phase = sh.get('bob_phase', 0.0)

        layers = [
            (0.0, JADE_DEEP), (hh * 0.26, hull_col), (hh * 0.58, stripe),
            (hh * 0.84, IVORY_HI), (hh, IVORY_HI),
        ]
        if lod == 0:
            layers = [(0.0, JADE_DEEP), (hh * 0.28, hull_col), (hh * 0.66, stripe), (hh, IVORY_HI)]
        skirt = _proj(B, [((f * L * 1.045), r * Bm * 1.11, 0.4) for f, r in _PLANS['slim']])
        pygame.draw.polygon(screen, mix(atmo.get('ocean_mid', (58, 158, 206)),
                                        atmo.get('ocean_foam', (242, 252, 255)), 0.55), skirt)
        _draw_hull(screen, B, 'slim', L, Bm, layers, SAND_WOOD, lod, edge(IVORY_HI, 0.34))

        sh_side = cool(hull_col, 0.24)
        # console + raked teal windshield
        cf0, cf1 = -0.07 * L, 0.09 * L
        cr = 0.27 * Bm
        _box(screen, B, fvis, rvis, cf0, cf1, -cr, cr, hh, hh + 9.5,
             IVORY_HI, IVORY, sh_side, edge(IVORY_HI, 0.32) if lod >= 1 else None)
        ws = _proj(B, [(0.165 * L, -0.235 * Bm, hh + 4.0), (0.165 * L, 0.235 * Bm, hh + 4.0),
                       (0.075 * L, 0.215 * Bm, hh + 15.5), (0.075 * L, -0.215 * Bm, hh + 15.5)])
        pygame.draw.polygon(screen, win_c, ws)
        if lod >= 1:
            pygame.draw.aalines(screen, mix(win_c, IVORY_HI, 0.55), True, ws)

        # sun canopy aft of the console
        if lod >= 1:
            aw0, aw1 = -0.30 * L, -0.08 * L
            ar = 0.26 * Bm
            az0, az1 = hh, hh + 17.0
            pwid = max(1, int(round(2.4 * sc)))
            for pf in (aw0 + 3.5, aw1 - 3.5):
                for pr in (-ar + 3.0, ar - 3.0):
                    pygame.draw.line(screen, WOOD_DARK, P(B, pf, pr, az0), P(B, pf, pr, az1 - 2.0), pwid)
            _box(screen, B, fvis, rvis, aw0, aw1, -ar, ar, az1 - 2.6, az1,
                 SUNFLOWER_HI, SUNFLOWER, SUNFLOWER_DEEP)

        # outboard motor at the transom
        _box(screen, B, fvis, rvis, -0.535 * L, -0.47 * L, -4.2, 4.2, 1.0, hh + 7.0,
             SLATE, CHARCOAL, CHARCOAL)
        if lod >= 2:
            # little skipper + seat
            _box(screen, B, fvis, rvis, -0.13 * L, -0.07 * L, -4.5, 4.5, hh, hh + 10.0,
                 TERRACOTTA, TERRACOTTA, shade(TERRACOTTA, 0.8))
            hx, hy = P(B, -0.10 * L, 0.0, hh + 13.5)
            rr = max(2, int(round(3.3 * sc)))
            pygame.draw.circle(screen, SAND_WOOD, (int(hx), int(hy)), rr)
            pygame.draw.circle(screen, SUNFLOWER, (int(hx), int(hy - rr * 0.5)), max(1, int(rr * 0.95)))
        # pennant staff at the stern
        if lod >= 1:
            sf0 = P(B, -0.44 * L, 0.0, hh)
            sf1 = P(B, -0.44 * L, 0.0, hh + 26.0)
            pygame.draw.line(screen, WOOD_DARK, sf0, sf1, max(1, int(round(2.2 * sc))))
            fp = math.sin(t * 5.2 + phase) * 2.0
            pygame.draw.polygon(screen, accent, _proj(B, [
                (-0.44 * L, 0.0, hh + 26.0), (-0.44 * L - 15.0, 1.5 + fp, hh + 23.0),
                (-0.44 * L - 11.0, 0.7, hh + 18.5)]))
        if lit > 0.18:
            rr = max(1, int(round(3.0 * sc)))
            px, py = P(B, 0.16 * L, 0.0, hh + 18.0)
            pygame.draw.circle(screen, WARM_LIGHT, (int(px), int(py)), rr)

    # ══════════════════════════════════════════════════════════════════════
    # WHALE
    # ══════════════════════════════════════════════════════════════════════
    def _whale_under(self, screen, cam, atmo, w, t, lod, sc, W, H):
        wx, wy = cam.world_to_screen(w['x'], w['y'])
        if wx < -420 * sc - 40 or wx > W + 420 * sc + 40 or wy < -420 * sc - 40 or wy > H + 420 * sc + 40:
            return
        mid = atmo.get('ocean_mid', (58, 158, 206))
        deep = atmo.get('ocean_deep', (36, 126, 178))
        foam = atmo.get('ocean_foam', (242, 252, 255))
        ang = w['ang']

        # underwater silhouette when submerged or cruising
        phase = w.get('phase', 'cruise')
        if phase in ('silent', 'dive'):
            strength = 0.60 if phase == 'silent' else 0.42
            col = mix(mid, deep, strength)
            if phase == 'silent':
                col = mix(col, (26, 44, 78), 0.14)
            draw_shadow(screen,wx,wy,sc,ang,col)
        elif phase == 'breach':
            # soft shadow racing over the sea below the airborne whale
            z = w.get('z', 0.0)
            if z > 12.0:
                contrast = (.53-z/770)*(1-_lit(atmo))
                if contrast>.02:
                    col = mix(mid,deep,contrast)
                    draw_shadow(screen,wx+z*sc*SUN_X,wy+z*sc*SUN_Y,sc,ang,col)

        # A swimmer displaces water laterally. No propeller trail through
        # the airborne shadow or along the submerged animal's back.
        if lod:
            for x,y,age in w['wake']:
                f = age/w['wake_life']
                sx,sy = cam.world_to_screen(x,y)
                r = sc*(29+f*51)
                for sign in (-1,1):
                    foamlet = self.puffs.get(r*.7,r*.26,foam,64*(1-f))
                    screen.blit(foamlet,foamlet.get_rect(center=(sx+sign*.78*r,sy)))

        # ripples (expanding 2:1 water rings)
        for rp in w.get('ripples') or ():
            x, y, age, life, r0, r1, strength = rp
            f = age / life
            if f >= 1.0:
                continue
            sx, sy = cam.world_to_screen(x, y)
            if sx < -200 * sc - 20 or sx > W + 200 * sc + 20 or sy < -200 * sc - 20 or sy > H + 200 * sc + 20:
                continue
            rad = r0 + (r1 - r0) * (f ** 0.62)
            rx = rad * sc
            ry = rx * 0.5
            if rx < 1.5:
                continue
            col = mix(mid, foam, clamp(strength * (1.0 - f) ** 1.35, 0.0, 1.0))
            ring_pts = self._screen_ring(sx, sy, rx, ry, 22 if lod >= 1 else 14)
            if lod >= 1 and rx > 5:
                pygame.draw.aalines(screen, col, True, ring_pts)
                if rx > 12:
                    inner = self._screen_ring(sx, sy, rx * 0.62, ry * 0.62, 16)
                    pygame.draw.aalines(screen, mix(col, mid, 0.45), True, inner)
            else:
                rw = max(1, int(round(2.0 * (1.0 - f) * sc)))
                pygame.draw.ellipse(screen, col, (int(sx - rx), int(sy - ry), max(2, int(rx * 2)), max(2, int(ry * 2))), rw)

        # splash pools & crowns (breach entry and exit)
        for sp in w.get('splashes') or ():
            x, y, age, life, power = sp
            f = age / life
            if f >= 1.0:
                continue
            sx, sy = cam.world_to_screen(x, y)
            if sx < -240 * sc - 30 or sx > W + 240 * sc + 30 or sy < -240 * sc - 30 or sy > H + 240 * sc + 30:
                continue
            grow = f ** 0.5
            rx = power * (30.0 + 86.0 * grow) * sc
            ry = rx * 0.5
            fade = (1-f)**1.4
            pool = self.puffs.get(2.5*rx,2.5*ry,foam,112*fade)
            screen.blit(pool,pool.get_rect(center=(sx,sy)))
            count = 32 if lod else 12
            rise = math.sin(math.pi*min(1,f*1.5))**.85
            mist = self.puffs.get(rx*.44,ry*.45,foam,184*fade)
            froth = self.puffs.get(rx*.4,ry*.84,foam,156*fade) if rise>.03 and lod else None
            for j in range(count):
                a = j*math.tau/count
                wave = .9+.09*math.sin(j*4.13+f*7)
                x,y = sx+wave*rx*math.cos(a),sy+wave*ry*math.sin(a)
                screen.blit(mist,mist.get_rect(center=(x,y)))
                if froth is not None:
                    z = rise*sc*power*(39+23*math.sin(j*2.45))
                    for i in range(1,4):
                        dx = (x-sx)*(.52+.19*i)
                        screen.blit(froth,froth.get_rect(center=(sx+dx,y-z*i/3)))
                    pygame.draw.aaline(screen,mix(mid,foam,fade),(x,y-z*.9),(x,y-z))

    # SKY LAYER (clouds, gulls, helicopter, aircraft)
    # ══════════════════════════════════════════════════════════════════════
    def draw_air_shadows(self,screen,cam,strength,planes,fleet,heli):
        for plane in planes:
            self._plane_shadow(screen,cam,strength,plane,cam.zoom)
        for plane in fleet:
            self._plane_shadow(screen,cam,strength,plane,cam.zoom)
        if heli is not None:
            self._heli_shadow(screen,cam,strength,heli,cam.zoom)

    def draw_apron(self,screen,cam,planes,t,lit):
        for plane in planes:
            if plane['on_field']:
                self._draw_plane(screen,cam,plane,t,lit)

    def draw_sky(self, screen, cam, atmo, t, planes, heli, birds, clouds, local):
        sc = cam.zoom
        if sc < 0.025:
            return
        W, H = screen.get_size()
        lod = 0 if sc < 0.30 else (1 if sc < 0.62 else 2)
        lit = _lit(atmo)

        # The projected shadows are drawn on the ground, not over rooftops.
        self._draw_clouds(screen, cam, atmo, clouds, sc, W, H, lit)

        for b in birds:
            self._draw_bird(screen, cam, atmo, b, t, sc, lod, lit, W, H)

        if heli is not None:
            self._draw_heli(screen, cam, atmo, heli, t, sc, lod, lit, W, H)

        if not local['on_field']:
            self._draw_plane(screen,cam,local,t,lit)
        for pl in planes:
            self._draw_plane(screen,cam,pl,t,lit)

    # ── clouds ─────────────────────────────────────────────────────────────
    def _draw_clouds(self, screen, cam, atmo, clouds, sc, W, H, lit):
        # clouds frame the overview; at close street zoom they fade out entirely so
        # they never veil the city or cost large translucent blits
        if not clouds or sc > 0.72:
            return
        main = atmo.get('cloud_main', (255, 254, 250))
        shade_c = atmo.get('cloud_shade', (220, 232, 246))
        if len(shade_c) > 3:
            shade_c = shade_c[:3]
        hi = mix(main, (255, 252, 244), 0.62 if lit < 0.4 else 0.26)
        zoom_f = clamp(1.14 - 0.95 * sc, 0.10, 1.0)
        puff_get = self.puffs.get
        for cl in clouds:
            sx, sy = cam.world_to_screen(cl['x'], cl['y'])
            rmax = cl.get('radius', 260.0) * sc
            if sx < -rmax - 60 or sx > W + rmax + 60 or sy < -rmax - 60 or sy > H + rmax + 60:
                continue
            for ox, oy, rx, ry, kind in cl['puffs']:
                px = sx + ox * sc
                py = sy + oy * sc
                w = rx * 2.0 * sc
                h = ry * 2.0 * sc
                if kind == 2:
                    w *= 0.66
                    h *= 0.66
                if w < 4.0 or h < 3.0:
                    continue
                if (kind == 0 and w > 250.0) or (kind == 2 and w > 150.0):
                    continue  # large puffs are dropped once the cloud grows close
                if px + w * 0.5 < -4 or px - w * 0.5 > W + 4 or py + h * 0.5 < -4 or py - h * 0.5 > H + 4:
                    continue
                if kind == 0:
                    spr = puff_get(w, h, shade_c, 58 * zoom_f)
                elif kind == 1:
                    spr = puff_get(w, h, main, 66 * zoom_f)
                else:
                    spr = puff_get(w, h, hi, 50 * zoom_f)
                screen.blit(spr, (int(px - spr.get_width() * 0.5), int(py - spr.get_height() * 0.5)))

    # ── gulls ──────────────────────────────────────────────────────────────
    def _draw_bird(self, screen, cam, atmo, b, t, sc, lod, lit, W, H):
        sx, sy = cam.world_to_screen(b['x'], b['y'])
        alt = b.get('alt', 280.0)
        ay = sy - alt * sc
        margin = 70.0 * sc + 16
        if sx < -margin or sx > W + margin or ay < -margin or ay > H + margin:
            return
        B = make_basis_at(sx, sy, sc, b['ang'], z=alt, pitch=0.0, roll=b.get('bank', 0.0))
        size = b.get('size', 1.0)
        ph = b.get('flap_phase', 0.0)
        amp = b.get('flap_amp', 0.8)
        flap = math.sin(ph) * amp
        flap_out = math.sin(ph - 0.72) * amp
        if sc<.15:
            # At 3–7 pixels wide, two stroked wing arcs suffice.
            u = size*22*sc
            pygame.draw.aalines(screen,(245,244,224),False,
                                [(sx-u,ay-flap*u*.53),(sx,ay),(sx+u,ay-flap*u*.47)])
            return
        if lod == 0:
            # overview LOD: minimal silhouette (body dash + two bent wings)
            near_r = 1.0 if math.cos(b['ang']) >= 0.0 else -1.0
            hi = (flap * 8.4 + 1.6) * size
            ho = (flap_out * 10.6 + 1.0) * size
            hi_col = (255, 252, 244) if lit < 0.55 else (212, 222, 246)
            lo_col = (188, 196, 220) if lit < 0.55 else (140, 160, 200)
            for sg, col in ((-near_r, lo_col), (near_r, hi_col)):
                wx0, wy0 = P(B, 5.0 * size, sg * 2.0 * size, 0.4 * size)
                wx1, wy1 = P(B, 1.5 * size, sg * 13.0 * size, hi)
                wx2, wy2 = P(B, -5.5 * size, sg * 27.0 * size, ho)
                wx3, wy3 = P(B, -4.0 * size, sg * 14.0 * size, hi * 0.72)
                wx4, wy4 = P(B, -3.5 * size, sg * 2.0 * size, 0.0)
                pygame.draw.polygon(screen, col, [(wx0, wy0), (wx1, wy1), (wx2, wy2), (wx3, wy3), (wx4, wy4)])
                if sg == near_r:
                    pygame.draw.line(screen, lo_col, P(B, 12.0 * size, 0.0, 0.6 * size), P(B, -11.0 * size, 0.0, 0.0),
                                     max(1, int(round(2.6 * size * sc))))
            return
        bg_hi = (255, 252, 244) if lit < 0.55 else (214, 224, 246)
        bg_lo = (198, 204, 224) if lit < 0.55 else (150, 168, 204)
        tip_col = (66, 72, 98) if lit < 0.55 else (42, 50, 78)
        ink = (86, 92, 118)
        near_r = 1.0 if math.cos(b['ang']) >= 0.0 else -1.0

        # articulated wing points (shoulder → elbow → wrist → tip)
        hi = flap * 8.4 + 1.6
        ho = flap_out * 10.6 + 1.0
        sweep = 2.6 * amp
        wings = {}
        for sg in (-1.0, 1.0):
            pts = [
                (4.2 * size, sg * 2.6 * size, 0.2),
                ((2.6 - sweep * 0.35) * size, sg * 11.0 * size, hi * size),
                ((-0.4 - sweep * 0.8) * size, sg * 19.0 * size, (hi * 0.72 + ho * 0.48) * size),
                ((-6.6 - sweep * 1.25) * size, sg * 27.0 * size, ho * size),
            ]
            wings[sg] = _proj(B, pts)

        sh0, sh1 = _proj(B, [(4.8 * size, 0.0, 0.2), (-11.8 * size, 0.0, 0.0)])
        # body silhouette strip
        body_pts = _proj(B, [
            (13.0 * size, 0.0, 0.4 * size), (8.0 * size, 1.9 * size, 0.8 * size),
            (1.0 * size, 2.7 * size, 0.4 * size), (-6.5 * size, 2.1 * size, 0.1 * size),
            (-12.6 * size, 0.6 * size, 0.0), (-13.4 * size, 0.0, 0.0),
            (-12.6 * size, -0.6 * size, 0.0), (-6.5 * size, -2.1 * size, 0.1 * size),
            (1.0 * size, -2.7 * size, 0.4 * size), (8.0 * size, -1.9 * size, 0.8 * size)])
        tail_pts = _proj(B, [(-11.0 * size, 0.0, 0.0), (-16.8 * size, 3.4 * size, 0.0),
                             (-15.0 * size, 0.0, 0.0), (-16.8 * size, -3.4 * size, 0.0)])

        def wing_polys(sg, col_in, col_tip):
            w = wings[sg]
            # segment widths taper from shoulder to tip; use lateral offset in f for chord
            chord = (5.2 * size, 4.8 * size, 3.6 * size, 1.3 * size)
            polys = []
            for i in range(3):
                a_in = (w[i][0] + chord[i] * B[2] * 0.35, w[i][1] + chord[i] * B[3] * 0.35)
                a_out = (w[i][0] - chord[i] * B[2] * 0.65, w[i][1] - chord[i] * B[3] * 0.65)
                b_in = (w[i + 1][0] + chord[i + 1] * B[2] * 0.35, w[i + 1][1] + chord[i + 1] * B[3] * 0.35)
                b_out = (w[i + 1][0] - chord[i + 1] * B[2] * 0.65, w[i + 1][1] - chord[i + 1] * B[3] * 0.65)
                polys.append(([a_in, b_in, b_out, a_out], col_tip if i == 2 else col_in))
            return polys

        far_sg = -near_r
        near_sg = near_r
        # far wing
        for poly, col in wing_polys(far_sg, bg_lo, tip_col):
            pygame.draw.polygon(screen, col, poly)
        # tail + body
        pygame.draw.polygon(screen, bg_lo, tail_pts)
        pygame.draw.polygon(screen, bg_lo, body_pts)
        body_hi = _proj(B, [(11.5 * size, 0.0, 0.6 * size), (4.0 * size, 0.0, 2.3 * size),
                            (-8.0 * size, 0.0, 1.5 * size), (-11.5 * size, 0.0, 0.2)])
        pygame.draw.polygon(screen, bg_hi, body_hi)
        # head + beak
        hx, hy = P(B, 11.6 * size, 0.0, 1.3 * size)
        hr = max(1, int(round(3.0 * size * sc)))
        pygame.draw.circle(screen, bg_hi, (int(hx), int(hy)), hr)
        bx, by = P(B, 16.2 * size, 0.0, 0.8 * size)
        if sc >= 0.30:
            pygame.draw.polygon(screen, SUNFLOWER, _proj(B, [
                (12.6 * size, 0.9 * size, 1.0 * size), (12.6 * size, -0.9 * size, 1.0 * size),
                (17.6 * size, 0.0, 0.2 * size)]))
        else:
            pygame.draw.circle(screen, SUNFLOWER, (int(bx), int(by)), max(1, hr // 2))
        # near wing
        for poly, col in wing_polys(near_sg, bg_hi, tip_col):
            pygame.draw.polygon(screen, col, poly)

        if lod >= 1:
            w = wings[near_sg]
            chord = (5.2 * size, 4.8 * size, 3.6 * size, 1.3 * size)
            lead = []
            for i in range(4):
                lead.append((w[i][0] + chord[i] * B[2] * 0.35, w[i][1] + chord[i] * B[3] * 0.35))
            pygame.draw.aalines(screen, mix(bg_hi, LAVENDER_DEEP, 0.45), False, lead)
            wf = wings[far_sg]
            lead_f = [(wf[i][0] + chord[i] * B[2] * 0.35, wf[i][1] + chord[i] * B[3] * 0.35) for i in range(4)]
            pygame.draw.aalines(screen, mix(bg_lo, LAVENDER_DEEP, 0.5), False, lead_f)
            if lod >= 2:
                pygame.draw.aalines(screen, ink, False, body_pts[:6])
                # dark wingtip accent
                for sg in (near_sg, far_sg):
                    ww = wings[sg]
                    pygame.draw.aalines(screen, tip_col, False, [ww[2], ww[3]])

    # ── aircraft shadows ───────────────────────────────────────────────────
    def _plane_shadow(self,screen,cam,strength,pl,sc):
        size = pl['size']*sc
        if size<.075:
            return
        x,y = cam.world_to_screen(pl['x'],pl['y'])
        alt = pl['alt']*sc
        x,y = x+alt*SUN_X,y+alt*SUN_Y
        pad = 125*size
        if not -pad<x<screen.get_width()+pad or not -pad<y<screen.get_height()+pad:
            return
        basis = make_basis_at(x,y,size,pl['ang'])
        prop = pl['kind']=='prop'
        body = _PROP_BODY if prop else _JET_BODY
        polys = [[P(basis,f,r) for f,r in body]+[P(basis,f,-r) for f,r in reversed(body)]]
        for plan in ((_PROP_WING,_PROP_TAIL) if prop else (_JET_WING,_JET_TAIL)):
            for side in (-1,1):
                polys.append([P(basis,f,side*r) for f,r,_ in plan])
        alpha = round(strength*(1.25 if pl.get('on_field') else .57))
        self._shadow_patch(screen,polys,(39,54,77),alpha)

    def _heli_shadow(self, screen, cam, strength, hl, sc):
        alt = hl['alt']
        sx, sy = cam.world_to_screen(hl['x']+alt*SUN_X,hl['y']+alt*SUN_Y)
        if sx < -220 * sc or sx > screen.get_width() + 220 * sc or sy < -220 * sc or sy > screen.get_height() + 220 * sc:
            return
        G = make_basis_at(sx,sy,sc,hl['ang'])
        polys = [
            _proj(G, [(48, 0, 0), (34, 14, 0), (-20, 16, 0), (-46, 9, 0), (-46, -9, 0),
                      (-20, -16, 0), (34, -14, 0)]),
            _proj(G, [(-44, 6, 0), (-98, 4, 0), (-124, 3, 0), (-126, 12, 0), (-100, 10, 0), (-44, -6, 0)]),
            _proj(G, [(6, 96, 0), (-10, 96, 0), (-30, -96, 0), (-14, -96, 0)]),
            _proj(G, [(96, 8, 0), (-96, 8, 0), (-96, -8, 0), (96, -8, 0)]),
        ]
        self._shadow_patch(screen,polys,(39,54,77),round(strength*.57))

    # ── helicopter ─────────────────────────────────────────────────────────
    def _draw_heli(self, screen, cam, atmo, hl, t, sc, lod, lit, W, H):
        sx, sy = cam.world_to_screen(hl['x'], hl['y'])
        alt = hl.get('alt', 320.0)
        ay = sy - alt * sc
        margin = 130.0 * sc + 30
        if sx < -margin or sx > W + margin or ay < -margin or ay > H + margin:
            return
        B = make_basis_at(sx, sy, sc, hl['ang'], z=alt,
                          pitch=hl.get('pitch', 0.0), roll=hl.get('bank', 0.0))
        win_c = _window_color(atmo)
        body_col = SUNFLOWER
        body_sh = mix(SUNFLOWER, LAVENDER, 0.24)
        body_dp = SUNFLOWER_DEEP
        body_hi = SUNFLOWER_HI
        ink = edge(body_dp, 0.4)
        fvis, rvis = _visible_sides(hl['ang'])

        # ── landing skids (far, struts, near) ──
        skid_col = CHARCOAL
        skid_hi = SLATE
        sw = max(1, int(round(4.2 * sc)))
        for sg in sorted((-rvis, rvis), key=lambda s: -s):
            p_back = P(B, -26.0, sg * 21.0, -37.0)
            p_front = P(B, 35.0, sg * 21.0, -37.0)
            p_tip = P(B, 44.0, sg * 21.0, -30.0)
            pygame.draw.line(screen, skid_col, p_back, p_front, sw)
            pygame.draw.line(screen, skid_col, p_front, p_tip, sw)
            if lod >= 1 and sg == rvis:
                pygame.draw.aaline(screen, skid_hi, p_back, p_front)
            # struts
            stw = max(1, int(round(2.6 * sc)))
            for sf in (-12.0, 22.0):
                pygame.draw.line(screen, skid_col, P(B, sf, sg * 13.0, -16.0), P(B, sf, sg * 21.0, -36.0), stw)

        # ── tail boom + fin + tail rotor ──
        # tapered tail tube as two layered tubes
        boom_st = [(-36.0, 12.0), (-62.0, 8.5), (-92.0, 5.2), (-122.0, 2.6)]
        self._tube(screen, B, boom_st, 1.0, 2.0, 0.0, body_dp)
        self._tube(screen, B, boom_st, 0.86, 3.0, 0.0, body_col)
        # horizontal stabiliser at tail
        _box(screen, B, fvis, rvis, -120.0, -104.0, -23.0, 23.0, 1.5, 5.0,
             body_hi, body_col, body_sh)
        # vertical fin
        fin = _proj(B, [(-112.0, 0.0, 6.0), (-128.0, 0.0, 38.0), (-140.0, 0.0, 40.0),
                        (-134.0, 0.0, 16.0), (-134.0, 0.0, 2.0)])
        pygame.draw.polygon(screen, TERRACOTTA, fin)
        if lod >= 1:
            pygame.draw.aalines(screen, edge(TERRACOTTA, 0.4), True, fin)
            pygame.draw.aaline(screen, TERRA_LIGHT, _proj(B, [(-112.0, 0.0, 6.0)])[0],
                               _proj(B, [(-128.0, 0.0, 38.0)])[0])
        # tail rotor (spinning blur ring + blade)
        tr_x, tr_y = P(B, -131.0, rvis * 5.0, 26.0)
        tr_r = max(3.0, 15.0 * sc)
        if sc < 1.7:
            self._soft_disc(screen, tr_x, tr_y, tr_r, (236, 242, 250), 44)
        ta = (t * 27.0) % math.pi
        dx, dy = math.cos(ta) * tr_r, math.sin(ta) * tr_r * 0.9
        pygame.draw.line(screen, CHARCOAL, (tr_x - dx, tr_y - dy), (tr_x + dx, tr_y + dy),
                         max(1, int(round(2.8 * sc))))
        pygame.draw.circle(screen, body_dp, (int(tr_x), int(tr_y)), max(1, int(round(2.6 * sc))))

        # ── main pod (teardrop fuselage) ──
        pod_st = [(47.0, 3.5), (40.0, 12.0), (26.0, 19.5), (6.0, 23.0), (-14.0, 21.5),
                  (-32.0, 16.0), (-44.0, 8.0)]
        self._tube(screen, B, pod_st, 1.0, 0.0, 0.0, body_sh)
        self._tube(screen, B, pod_st, 0.90, 2.4, 0.0, body_col)
        self._tube(screen, B, pod_st, 0.38, 8.0, 0.0, body_hi)
        # belly accent stripe
        self._tube(screen, B, pod_st, 0.24, -11.0, 0.0, TERRACOTTA)

        # engine housing on the roof + exhaust
        _box(screen, B, fvis, rvis, -30.0, 6.0, -11.0, 11.0, 20.0, 30.0,
             body_hi, body_col, body_sh, edge(body_dp, 0.35) if lod >= 1 else None)
        if lod >= 1:
            pygame.draw.line(screen, CHARCOAL, P(B, -31.0, 0.0, 24.0), P(B, -44.0, 0.0, 27.0),
                             max(1, int(round(4.2 * sc))))

        # panoramic teal canopy at the nose
        can_st = [(43.0, 3.2), (34.0, 11.5), (22.0, 15.0), (10.0, 13.5)]
        self._tube(screen, B, can_st, 1.0, 4.5, 0.0, TEAL_GLASS_DP)
        self._tube(screen, B, can_st, 0.86, 5.2, 0.0, win_c)
        self._tube(screen, B, can_st, 0.34, 8.6, 0.0, mix(win_c, IVORY_HI, 0.45) if lit < 0.4 else WARM_LIGHT)
        if lod >= 1:
            # windshield frame highlight
            fr_pts = _proj(B, [(44.0, -3.6, 6.5), (35.0, -9.5, 9.0), (24.0, -12.0, 11.0)])
            pygame.draw.aalines(screen, mix(TEAL_GLASS_HI, IVORY_HI, 0.5), False, fr_pts)
            # pod contour AA
            top_line = _proj(B, [(f, 0.0, 2.4 + rad * 0.90) for f, rad in pod_st])
            pygame.draw.aalines(screen, ink, False, top_line)

        # rotor mast + hub + spinning disc + blades
        hub_h = 43.0
        hub_x, hub_y = P(B, 0.0, 0.0, hub_h)
        pad = max(1, int(round(3.4 * sc)))
        pygame.draw.line(screen, CHARCOAL, P(B, 0.0, 0.0, 29.0), (hub_x, hub_y), pad)
        r_len = 96.0
        if sc < 1.65:
            # translucent disc projected in the rotor plane (horizontal local circle)
            ring12 = _proj(B, [(math.cos(a) * r_len, math.sin(a) * r_len, hub_h) for a in
                               (0.0, 0.5236, 1.0472, 1.5708, 2.0944, 2.618, 3.1416, 3.6652, 4.1888, 4.7124, 5.236, 5.7596)])
            minx = min(p[0] for p in ring12) - 3
            maxx = max(p[0] for p in ring12) + 3
            miny = min(p[1] for p in ring12) - 3
            maxy = max(p[1] for p in ring12) + 3
            w = int(maxx - minx)
            h = int(maxy - miny)
            if 4 <= w <= 760 and 4 <= h <= 760:
                patch = self.pool.acquire(w, h)
                local = [(p[0] - minx, p[1] - miny) for p in ring12]
                r_al = int(34 + 18 * lit)
                pygame.draw.polygon(patch, (240, 246, 250, r_al), local)
                pygame.draw.aalines(patch, (255, 255, 255, min(255, r_al + 90)), True, local)
                screen.blit(patch, (int(minx), int(miny)))
        # crisp rotating blades (droop slightly at the tips)
        rotor_a = t * 31.0 + hl.get('rotor_phase', 0.0)
        nb = 4
        bw = max(1, int(round(3.6 * sc)))
        for k in range(nb):
            a = rotor_a + k * math.tau / nb
            c, sn = math.cos(a), math.sin(a)
            p0 = _proj(B, [(c * 14.0, sn * 14.0, hub_h), ])[0]
            p1 = P(B, c * r_len, sn * r_len, hub_h - 2.5)
            # split into 2 segments for a faint droop bend
            pm = P(B, c * r_len * 0.55, sn * r_len * 0.55, hub_h)
            pygame.draw.line(screen, CHARCOAL, p0, pm, bw)
            pygame.draw.line(screen, CHARCOAL, pm, p1, max(1, bw - 1))
            if lod >= 1:
                pygame.draw.aaline(screen, SLATE, pm, p1)
        pygame.draw.circle(screen, body_dp, (int(hub_x), int(hub_y)), max(2, int(round(6.0 * sc))))
        pygame.draw.circle(screen, body_hi, (int(hub_x - 1), int(hub_y - 1)), max(1, int(round(2.4 * sc))))

        # nav / beacon lights
        if lod >= 1 or lit > 0.25:
            blink = (math.sin(t * 5.6) > 0.1)
            if blink:
                rx_, ry_ = P(B, -101.0, 0.0, 12.0)
                rr = max(1, int(round(3.0 * sc)))
                pygame.draw.circle(screen, NAV_RED, (int(rx_), int(ry_)), rr)
            if lit > 0.25:
                ux_, uy_ = P(B, 4.0, 0.0, -21.0)
                pygame.draw.circle(screen, WARM_LIGHT, (int(ux_), int(uy_)), max(1, int(round(2.6 * sc))))

    # ── tube primitive for fuselages / cowlings ────────────────────────────
    @staticmethod
    def _tube(screen, B, stations, k=1.0, h_off=0.0, r_off=0.0, col=(255, 255, 255)):
        if k <= 0.0:
            return
        # The projected cross section remains round when approaching the
        # viewer: use the support of the right/up disc normal to the fuselage.
        x,y = B[3],-B[2]
        a,b = x*B[4]+y*B[5],x*B[6]+y*B[7]
        scale = k/max(1e-8,math.hypot(a,b))
        nx,ny = (a*B[4]+b*B[6])*scale,(a*B[5]+b*B[7])*scale
        top,bot = [],[]
        for f,r in stations:
            cx,cy = P(B,f,r_off,h_off)
            top.append((cx+nx*r,cy+ny*r))
            bot.append((cx-nx*r,cy-ny*r))
        pts = top+bot[::-1]
        pygame.draw.polygon(screen,col,pts)
        pygame.draw.aalines(screen,col,True,pts)

    # ── aircraft ───────────────────────────────────────────────────────────
    def _draw_plane(self,screen,cam,pl,t,lit):
        x,y = cam.world_to_screen(pl['x'],pl['y'])
        y -= pl['alt']*cam.zoom
        scale = pl['size']*cam.zoom
        prop = pl['kind']=='prop'
        radius = math.ceil((91 if prop else 124)*scale)+2
        if not -radius<x<screen.get_width()+radius or not -radius<y<screen.get_height()+radius:
            return
        # Keep at most one small sprite per aircraft. A heading change of
        # less than a fraction of a pixel is invisible on the overview.
        parked = pl.get('state')=='parked'
        shade_level = 0 if pl.get('on_field') else lit
        key = None
        if parked or scale<.22:
            key = (radius,round(math.cos(pl['ang'])*radius*2),round(math.sin(pl['ang'])*radius*2),
                   round(pl['pitch']*radius),round(pl['bank']*radius),round(shade_level*8),parked)
            cached = pl.get('image')
            if cached and cached[0]==key:
                screen.blit(cached[1],(round(x)-radius,round(y)-radius),special_flags=pygame.BLEND_PREMULTIPLIED)
                return
        aa = 4 if radius<=68 else 3 if radius<=130 else 2 if radius<=250 else 1
        size = 2*radius
        if aa>1:
            side = size*aa
            canvas = self.pool.acquire(side,side).subsurface((0,0,side,side))
            centre = radius*aa,radius*aa
        else:
            canvas,centre = screen,(x,y)
        basis = make_basis_at(*centre,scale*aa,pl['ang'],pitch=pl['pitch'],roll=pl['bank'])
        self._airframe(canvas,basis,pl,t,scale*aa,shade_level,prop,parked)
        if aa>1:
            image = pygame.transform.smoothscale(canvas,(size,size))
            if key is not None:
                pl['image'] = key,image
            screen.blit(image,(round(x)-radius,round(y)-radius),special_flags=pygame.BLEND_PREMULTIPLIED)

    def _airframe(self,surface,b,plane,t,k,night,prop,parked):
        side = 1 if math.cos(plane['ang'])>=0 else -1
        color = shade(plane['accent'],1-.28*night)
        paint = mix((251,250,239),(169,184,187),night)
        metal = mix((180,198,198),(94,116,132),night)
        glass = mix((40,77,86),WARM_LIGHT,night)
        high = mix((255,254,250),(199,198,177),night)
        body,wing,tail = (_PROP_BODY,_PROP_WING,_PROP_TAIL) if prop else (_JET_BODY,_JET_WING,_JET_TAIL)
        gear = plane.get('gear',0)
        def face(col,pts,s=1):
            xy = [P(b,f,r*s,h) for f,r,h in pts]
            pygame.draw.polygon(surface,col,xy)
            if k>1.25:
                pygame.draw.aalines(surface,col,True,xy)
        def line(col,a,c,width=1):
            start,end = P(b,*a),P(b,*c)
            thick = round(k*width)
            if thick<=1:
                pygame.draw.aaline(surface,col,start,end)
            else:
                pygame.draw.line(surface,col,start,end,thick)
        def dot(col,f,r,h,sz):
            pygame.draw.circle(surface,col,P(b,f,r,h),max(1,round(sz*k)))
        if gear>.02 and k>.35:
            for f,r in ((52 if prop else 76,0),(-9,10),(-9,-10)):
                h = -6-9*gear
                line(SLATE,(f,r*.65,-4),(f,r,h),1.75)
                dot(CHARCOAL,f,r,h,2.3)
        def engine(s):
            r = s*(28 if prop else 36)
            h = -1 if prop else -7.2
            cowl = ((-15,1),(-7,4.3),(19,5.4),(26,4.2)) if prop else (
                (-8,2.6),(-4,3.7),(0,5.3),(6,6.3),(17,6.8),(21,6.5),(24,5.5))
            self._tube(surface,b,cowl,h_off=h,r_off=r,col=shade(color,.74))
            self._tube(surface,b,cowl,.72,h+1.55,r,color)
            if k>.38:
                front = cowl[-1][0]
                opening = [P(b,front,r+math.cos(i*math.pi/8)*5.2,h+math.sin(i*math.pi/8)*5.2) for i in range(16)]
                if b[3]>-.05*k:
                    pygame.draw.polygon(surface,CHARCOAL,opening)
                    pygame.draw.aalines(surface,metal,True,opening)
                    dot(metal,front,r,h,1.6)
                if not prop:
                    line(metal,(-9,r,h),(-3,r,h),3.6)
                    line(shade(color,1.48),(6,r,h+4),(20,r,h+4),1.45)
                if prop:
                    spin = .35 if parked else plane['phase']+t*29
                    for n in range(4):
                        a = spin+n*math.pi/2
                        line(CHARCOAL,(28,r,h),(28,r+13*math.cos(a),h+13*math.sin(a)),1.5)
                    dot(high,28,r,h,2.1)
        def surfaces(s):
            if s!=side:
                engine(s)
            face(metal,wing,s)
            face(paint,[(f+1,r,h+1.35) for f,r,h in wing],s)
            if prop:
                face(color,((6,68,7),(0,76,7),(-10,76,7),(-10,68,7)),s)
            else:
                face(color,((-26,93,4),(-32,98,5),(-40,98,5),(-37,87,4)),s)
                face(shade(color,.8),((-32,98,5),(-42,101,14),(-47,101,14),(-40,98,5)),s)
                if k>.65:
                    line(metal,(-17,s*11,0),(-33,s*85,4))
                    for r in (30,51,68):
                        line(metal,(-17-.22*r,s*r,r*.04),(-24-.22*r,s*r,r*.04),1.6)
            if s==side:
                engine(s)
            face(paint,tail,s)
            if not parked:
                f,r,h = wing[2]
                dot(NAV_GREEN if s>0 else NAV_RED,f,s*r,h+2,1.85)
        surfaces(-side)
        self._tube(surface,b,body,col=shade(metal,.84))
        self._tube(surface,b,body,.87,1.1,col=paint)
        self._tube(surface,b,body,.43,4 if prop else 5,col=high)
        r = 6.2 if prop else 8.7
        end = 48 if prop else 76
        start = -39 if prop else -65
        line(color,(start,side*r,-1.7),(end,side*r,-1.7),1.75)
        if k>.42:
            for f in range(start+4,end-4,6):
                if abs(f)>7:
                    dot(glass,f,side*r,1.95,1.16)
            for f in (start+1,end-1):
                line(metal,(f,side*r,-2.8),(f,side*r,4.6),2.25)
        nose = 62 if prop else 93
        for s in (-1,1):
            face(CHARCOAL,((nose-3,6.85,4),(nose+5,6,5),(nose+10,.65,5.3),
                            (nose+6,.65,7),(nose-1,5,6.9)),s)
        if prop:
            face(color,((-51,0,5),(-65,0,24),(-74,0,24),(-73,0,2)))
            line(high,(-63,0,14),(-73,0,18),2.8)
        else:
            face(color,((-68,0,6),(-77,0,12),(-97,0,37),(-108,0,37),(-105,0,3),(-86,0,4)))
            face(high,((-86,0,16),(-105,0,28),(-105,0,23),(-92,0,15)))
            face(WARM_LIGHT,((-92,0,13),(-105,0,21),(-105,0,17),(-96,0,12)))
        surfaces(side)
        if not parked and (t*1.34+plane['phase'])%1<.11:
            dot(NAV_RED,4,0,r+1.5,2)
        if gear>.5 and not parked:
            dot(WARM_LIGHT,end+8,0,-4,2)
