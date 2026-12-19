"""Reversible elevated train. Cars use local tangents and share the track's arc length."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from functools import lru_cache
from src.renderer.people import person

import math
import random

import pygame

try:  # pygame-ce / pygame 2 ship gfxdraw; fall back to native drawing if not.
    from pygame import gfxdraw as _gfx
except Exception:  # pragma: no cover
    _gfx = None


# ═════════════════════════════════════════════════════════════════════════════
#  Dimensions (true ground units / world vertical units)
# ═════════════════════════════════════════════════════════════════════════════

TRACK_EXT = 180.0          # track length beyond each terminal station centre
RESERVED_HALF = 128.0      # reserved corridor half width (true)
CROSS_CLEAR = 110.0        # clear pier zone around each street crossing

DECK_Z = 54.0              # top of viaduct deck slab
DECK_BOT = 47.0
DECK_HALF = 24.0
BALLAST_Z = 55.5
SLEEPER_Z = 56.9
RAIL_TOP = 58.5
RAIL_N = 10.2
RAIL_HALF_W = 1.2
WALK_Z = 58.5              # platform top (= rail top)

PLAT_HALF = 158.0          # platform half length (train footprint is +-143)
PLAT_BACK = (19.0, 64.0)   # +N side platform
PLAT_FRONT = (-58.0, -19.0)
CANOPY_N = (16.0, 67.0)
CANOPY_DS = 152.0
CANOPY_EAVE_Z = 86.5
CANOPY_RIDGE_Z = 90.5
CANOPY_FASCIA_BOT = 82.3
CLOCK_DS = 0.0
CLOCK_N = 58.8
CLOCK_Z = 102.6
CLOCK_R = 8.0
STAIR_DS = (15.0, 49.0)
STAIR_N0 = 64.0
STAIR_N1 = 123.0
STAIR_STEPS = 13
PLAZA_N = (64.0, 128.0)
PLAZA_DS = 170.0

# Train
CAR_L = 84.0
CAR_NOSE = 9.0
CAR_GAP = 8.0
CAR_STEP = CAR_L + CAR_GAP          # centre-to-centre spacing of the 3 cars
TRAIN_HALF = CAR_STEP + CAR_L * 0.5 + CAR_NOSE   # 143
TRAIN_HW = 15.5
BODY_Z0 = 61.0
BODY_Z1 = 90.5
ROOF_Z = 92.8

# Motion
V_MAX = 250.0
ACCEL = 82.0
BRAKE = 104.0
DWELL_MID = 5.4
DWELL_TERMINAL = 7.6
DWELL_INITIAL = 3.2
DOOR_CYCLE = 2.0

# Sort keys (offsets from station centre world-y) for optional depth filtering
KEY_BACK_UNDER = 0.0
KEY_BACK_SUPER = 0.0
KEY_FRONT = 14.0

# ═════════════════════════════════════════════════════════════════════════════
#  Palette
# ═════════════════════════════════════════════════════════════════════════════

IVORY_HI = (255, 250, 238)
IVORY = (250, 243, 228)
IVORY_MID = (238, 229, 212)
STONE = (226, 214, 194)
STONE_DK = (196, 185, 174)
STONE_SHADE = (182, 178, 202)      # cool lavender-grey shadow
STONE_SHADE_DK = (150, 147, 180)
PLUM = (94, 84, 98)
METAL = (74, 82, 92)
METAL_HI = (118, 128, 136)

TEAL_DK = (54, 92, 100)
TEAL_GLASS = (86, 158, 166)
TEAL_GLASS_HI = (150, 206, 206)
TEAL_GLASS_LO = (56, 112, 122)

JADE = (62, 142, 102)
FERN = (96, 174, 120)
LEAF_HI = (142, 200, 136)
LEAF_DK = (44, 112, 86)

TERRA = (212, 110, 74)
TERRA_HI = (230, 134, 94)
TERRA_DK = (166, 84, 64)
TERRA_SHADE = (178, 94, 74)

SAFFRON = (244, 180, 68)
SAFFRON_HI = (253, 206, 104)
SAFFRON_DK = (208, 142, 56)

CORAL = (232, 108, 86)
CORAL_HI = (246, 138, 112)
CORAL_DK = (182, 84, 72)

WARM_LIGHT = (255, 236, 176)
WARM_CORE = (255, 250, 226)
WARM_GLOW = (255, 202, 110)
COOL_GLASS_NIGHT = (255, 194, 100)

STEEL = (212, 214, 220)
STEEL_MID = (154, 156, 168)
STEEL_DK = (104, 106, 122)
RAIL_COL = (214, 214, 220)

TIMBER = (204, 150, 94)
TIMBER_HI = (224, 174, 114)
TIMBER_DK = (150, 106, 76)

# Train livery
TR_IVORY = (252, 245, 232)
TR_IVORY_SH = (212, 204, 204)
TR_SAFFRON = (246, 181, 66)
TR_SAFFRON_HI = (253, 205, 102)
TR_SAFFRON_SH = (206, 142, 56)
TR_CORAL = (232, 106, 84)
TR_SKIRT = (96, 84, 96)
TR_ROOF = (246, 238, 224)
TR_ROOF_SH = (204, 196, 196)
TR_GLASS = (56, 104, 116)
TR_GLASS_HI = (136, 190, 194)
TR_GLASS_LO = (40, 80, 96)
TR_DOOR = (64, 118, 128)
TR_DOOR_HI = (108, 164, 170)

# Station style presets (order = airport, central, waterfront)
STYLES = (
    {   # 0 — Airport: glass & saffron
        'key': 'airport',
        'canopy_roof': (140, 196, 200),
        'canopy_band': (168, 216, 216),
        'canopy_band2': (124, 180, 188),
        'canopy_frame': (52, 96, 104),
        'canopy_fascia': (244, 186, 76),
        'canopy_fascia_hi': (255, 222, 136),
        'canopy_shadow': (88, 132, 140),
        'col': (244, 236, 220),
        'col_sh': (190, 186, 204),
        'col_collar': (66, 132, 142),
        'strut': (58, 98, 106),
        'accent': SAFFRON,
        'accent_dk': SAFFRON_DK,
        'accent_hi': SAFFRON_HI,
        'ring': (204, 140, 52),
        'ring_hi': (252, 204, 104),
        'pennant': CORAL,
    },
    {   # 1 — Central: terracotta tiles, ivory & jade
        'key': 'central',
        'canopy_roof': (212, 110, 74),
        'canopy_band': (228, 128, 88),
        'canopy_band2': (198, 98, 68),
        'canopy_frame': (142, 72, 58),
        'canopy_fascia': (150, 78, 62),
        'canopy_fascia_hi': (246, 234, 214),
        'canopy_shadow': (150, 78, 62),
        'col': (246, 236, 216),
        'col_sh': (190, 184, 202),
        'col_collar': (198, 98, 70),
        'strut': (126, 72, 62),
        'accent': TERRA,
        'accent_dk': TERRA_DK,
        'accent_hi': TERRA_HI,
        'ring': (172, 86, 62),
        'ring_hi': (234, 142, 100),
        'pennant': JADE,
    },
    {   # 2 — Waterfront: coral canvas & teal frames
        'key': 'waterfront',
        'canopy_roof': (250, 228, 176),
        'canopy_band': (236, 132, 102),
        'canopy_band2': (255, 240, 204),
        'canopy_frame': (52, 100, 104),
        'canopy_fascia': (232, 112, 88),
        'canopy_fascia_hi': (255, 236, 204),
        'canopy_shadow': (120, 112, 140),
        'col': (244, 236, 220),
        'col_sh': (182, 180, 202),
        'col_collar': (64, 126, 132),
        'strut': (52, 100, 104),
        'accent': CORAL,
        'accent_dk': CORAL_DK,
        'accent_hi': CORAL_HI,
        'ring': (190, 88, 74),
        'ring_hi': (250, 152, 124),
        'pennant': SAFFRON,
    },
)

# ═════════════════════════════════════════════════════════════════════════════
#  Lazy caches (fonts, sprites, glows) — nothing allocated at import time
# ═════════════════════════════════════════════════════════════════════════════

_GLOW_SPRITES = {}
_BEAM_SPRITES = {}


def _mix(a, b, t):
    """Linear blend of two RGB tuples (t clamped 0..1)."""
    if t <= 0.0:
        return a
    if t >= 1.0:
        return b
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


def _mul(col, f):
    return (
        max(0, min(255, int(col[0] * f))),
        max(0, min(255, int(col[1] * f))),
        max(0, min(255, int(col[2] * f))),
    )


@lru_cache(maxsize=24)
def _sign(name, px):
    if not pygame.font.get_init():
        pygame.font.init()
    letters = pygame.font.Font(None,px).render(name.upper(),True,(42,61,56))
    w,h = letters.get_size()
    panel = pygame.Surface((w+px,h+px//2),pygame.SRCALPHA)
    pygame.draw.rect(panel,(254,247,222),panel.get_rect(),border_radius=max(1,px//5))
    panel.blit(letters,letters.get_rect(center=panel.get_rect().center))
    return panel


def _get_glow(radius_px, color=WARM_GLOW, level=1.0):
    """Cached soft radial glow sprite (small alpha surface, built once per size)."""
    r = max(2, min(64, int(round(radius_px))))
    lv = max(1, min(4, int(round(level * 4.0))))
    key = (r, color, lv)
    spr = _GLOW_SPRITES.get(key)
    if spr is not None:
        return spr
    if len(_GLOW_SPRITES) > 64:
        _GLOW_SPRITES.clear()
    size = r * 2 + 2
    spr = pygame.Surface((size, size), pygame.SRCALPHA)
    cx = cy = size // 2
    steps = 5
    gain = lv / 4.0
    for i in range(steps, 0, -1):
        t = i / steps
        rr = max(1, int(r * t))
        a = int(min(215, (150 * (1.0 - t) ** 1.1 + 32) * gain))
        if a > 0:
            pygame.draw.circle(spr, (color[0], color[1], color[2], a), (cx, cy), rr)
    # bright inner core so lamps survive a strong night tint overlay
    pygame.draw.circle(spr, (min(255, color[0] + 20), min(255, color[1] + 34), min(255, color[2] + 60),
                             int(min(230, 205 * gain))), (cx, cy), max(1, int(r * 0.24)))
    _GLOW_SPRITES[key] = spr
    return spr


def _blit_glow(surf, cx, cy, radius_px, intensity, color=WARM_GLOW):
    """Blit a soft cached glow centred on (cx, cy)."""
    if intensity <= 0.04 or radius_px < 1.0:
        return
    r = radius_px * (0.55 + 0.45 * intensity)
    if r < 1.2:
        return
    spr = _get_glow(r, color, intensity)
    surf.blit(spr, (int(round(cx - spr.get_width() * 0.5)), int(round(cy - spr.get_height() * 0.5))))


_BEAM_ROT = {}


def _get_beam_x(length_px, color=(255, 238, 184)):
    """Cached soft headlight cone sprite pointing +x."""
    key = (length_px, color)
    spr = _BEAM_SPRITES.get(key)
    if spr is not None:
        return spr
    if len(_BEAM_SPRITES) >= 4:
        _BEAM_SPRITES.clear()
    w = length_px + 6
    h = max(14, int(length_px * 0.46))
    spr = pygame.Surface((w, h), pygame.SRCALPHA)
    cy = h // 2
    layers = 5
    for i in range(layers):
        t0 = i / layers
        reach = int(length_px * (1.0 - t0 * 0.82))
        spread = int(h * 0.5 * (1.0 - t0 * 0.62))
        alpha = int(15 + 14 * t0)
        col = (color[0], color[1], color[2], alpha)
        pts = [(1, cy), (1 + reach, cy - spread), (1 + reach, cy + spread)]
        pygame.draw.polygon(spr, col, pts)
    _BEAM_SPRITES[key] = spr
    return spr


def _blit_track_beam(surf, cx, cy, length_px, ang_rad, intensity, color=(255, 238, 184)):
    """Blit a soft headlight cone centred on (cx, cy), pointing along ang_rad."""
    if intensity <= 0.08 or length_px < 10.0:
        return
    length_px = max(12, min(240, int(round(length_px / 12.0)) * 12))
    deg = round(math.degrees(ang_rad) * 2.0) / 2.0
    key = (length_px, deg, color)
    spr = _BEAM_ROT.get(key)
    if spr is None:
        base = _get_beam_x(length_px, color)
        spr = pygame.transform.rotate(base, -deg) if abs(deg) > 0.4 else base
        if len(_BEAM_ROT) >= 4:
            _BEAM_ROT.clear()
        _BEAM_ROT[key] = spr
    surf.blit(spr, (int(round(cx - spr.get_width() * 0.5)), int(round(cy - spr.get_height() * 0.5))))


# ═════════════════════════════════════════════════════════════════════════════
#  Drawing primitives (native fast paths + antialiased silhouettes)
# ═════════════════════════════════════════════════════════════════════════════

def _poly(surf, col, pts, aa=False):
    if aa and _gfx is not None and len(pts) >= 3:
        _gfx.filled_polygon(surf, pts, col)
        _gfx.aapolygon(surf, pts, col)
    else:
        pygame.draw.polygon(surf, col, pts)


def _line(surf, col, p0, p1, width=1.0, aa=False):
    w = int(round(width))
    if w <= 1:
        if aa:
            pygame.draw.aaline(surf, col, p0, p1)
        else:
            pygame.draw.line(surf, col, p0, p1)
    else:
        pygame.draw.line(surf, col, p0, p1, w)


def _circle(surf, cx, cy, r, col, aa=True, ring=None):
    if r <= 0.35:
        return
    ix, iy = int(round(cx)), int(round(cy))
    if r < 1.5:
        surf.fill(col, (ix, iy, 1, 1))
        return
    ir = max(1, int(round(r)))
    if aa and _gfx is not None:
        _gfx.filled_circle(surf, ix, iy, ir, col)
        if ring is not None:
            _gfx.aacircle(surf, ix, iy, ir, ring)
    else:
        pygame.draw.circle(surf, col, (ix, iy), ir)
        if ring is not None:
            pygame.draw.circle(surf, ring, (ix, iy), ir, 1)


def _ellipse(surf, cx, cy, rx, ry, col):
    if rx <= 0.4 or ry <= 0.4:
        return
    if _gfx is not None and rx >= 1.6 and ry >= 1.6:
        n = 14
        pts = [
            (cx + math.cos(i * 6.283185 / n) * rx, cy + math.sin(i * 6.283185 / n) * ry)
            for i in range(n)
        ]
        _gfx.filled_polygon(surf, pts, col)
        _gfx.aapolygon(surf, pts, col)
    else:
        pygame.draw.ellipse(surf, col, (int(cx - rx), int(cy - ry), max(2, int(rx * 2)), max(2, int(ry * 2))))


class _Frame:
    """Fast affine iso-metre → screen point mapper for the corridor."""

    __slots__ = ('x0', 'y0', 'sx', 'sy', 'nx', 'ny', 'sc')

    def __init__(self, x0, y0, esx, esy, enx, eny, sc):
        self.x0 = x0
        self.y0 = y0
        self.sx = esx
        self.sy = esy
        self.nx = enx
        self.ny = eny
        self.sc = sc

    def pt(self, s, n=0.0, z=0.0):
        return (self.x0 + self.sx * s + self.nx * n,
                self.y0 + self.sy * s + self.ny * n - self.sc * z)


class _RouteFrame:
    def __init__(self,path,ox,oy,sc):
        self.path,self.ox,self.oy,self.sc = path,ox,oy,sc
        self.samples = {}

    def pt(self,s,n=0,z=0):
        pose = self.samples.get(s)
        if pose is None:
            pose = self.samples[s] = self.path.pose(s)
        (x,y),(dx,dy) = pose
        return self.ox+(x+n*dy)*self.sc,self.oy+(y-n*dx*.5-z)*self.sc

    def tangent(self,s):
        (x,y),(dx,dy) = self.path.pose(s)
        z = self.sc
        return _Frame(self.ox+(x-s*dx)*z,self.oy+(y-s*dy*.5)*z,
                      dx*z,dy*z*.5,dy*z,-dx*z*.5,z)


def _f_n0(f, s0, s1, n, z0, z1):
    """Quad on the n=n0 face spanning s0..s1, z0..z1 (lit left face)."""
    return [f.pt(s0, n, z0), f.pt(s1, n, z0), f.pt(s1, n, z1), f.pt(s0, n, z1)]


def _f_s1(f, s, n0, n1, z0, z1):
    """Quad on the s=s1 face spanning n0..n1, z0..z1 (shadow right face)."""
    return [f.pt(s, n0, z0), f.pt(s, n1, z0), f.pt(s, n1, z1), f.pt(s, n0, z1)]


def _f_top(f, s0, s1, n0, n1, z):
    return [f.pt(s0, n0, z), f.pt(s1, n0, z), f.pt(s1, n1, z), f.pt(s0, n1, z)]


def _f_slope(f, s0, s1, n0, n1, z_n0, z_n1):
    """Quad on a plane that rises linearly from z_n0 at n0 to z_n1 at n1."""
    return [f.pt(s0, n0, z_n0), f.pt(s1, n0, z_n0), f.pt(s1, n1, z_n1), f.pt(s0, n1, z_n1)]


def _f_s1_at(f, s_eave, n0, n1, z_eave, s_ridge, n_ridge, z_ridge):
    """Visible hip/end triangle of a roof: eave edge at s_eave rising to ridge."""
    return [f.pt(s_eave, n0, z_eave), f.pt(s_eave, n1, z_eave), f.pt(s_ridge, n_ridge, z_ridge)]


def _box(surf, f, s0, s1, n0, n1, z0, z1, c_top, c_left, c_right, aa=False, top=True):
    """Axis-aligned cuboid in corridor coordinates: left(n0) + right(s1) + top."""
    _poly(surf, c_left, _f_n0(f, s0, s1, n0, z0, z1), aa)
    _poly(surf, c_right, _f_s1(f, s1, n0, n1, z0, z1), aa)
    if top:
        _poly(surf, c_top, _f_top(f, s0, s1, n0, n1, z1), aa)


# ═════════════════════════════════════════════════════════════════════════════
#  Deterministic passenger tables
# ═════════════════════════════════════════════════════════════════════════════

_SHIRTS = (
    (230, 104, 84), (62, 146, 152), (244, 186, 72), (92, 168, 120),
    (238, 226, 208), (158, 116, 176), (244, 148, 88), (86, 122, 180),
    (214, 96, 118), (70, 128, 104),
)
_SKINS = ((242, 204, 172), (216, 168, 128), (178, 128, 98), (250, 216, 188))
_HAIRS = ((64, 50, 54), (94, 66, 52), (38, 36, 48), (132, 98, 66))
_PANTS = ((74, 76, 96), (92, 82, 90), (62, 82, 96), (112, 94, 82))


def _make_people(seed, positions, count):
    rng = random.Random(seed)
    pool = list(positions)
    rng.shuffle(pool)
    out = []
    for i in range(min(count, len(pool))):
        ds, n = pool[i]
        walking = rng.random() < 0.42
        out.append({
            'ds': ds + rng.uniform(-3.0, 3.0),
            'n': n + rng.uniform(-1.2, 1.2),
            'shirt': _SHIRTS[(i + seed) % len(_SHIRTS)],
            'skin': _SKINS[(i + seed * 3) % len(_SKINS)],
            'hair': _HAIRS[(i * 2 + seed) % len(_HAIRS)],
            'pants': _PANTS[(i + seed) % len(_PANTS)],
            'walk': walking,
            'amp': rng.uniform(9.0, 20.0) if walking else 0.0,
            'w': rng.uniform(0.16, 0.26) if walking else rng.uniform(0.7, 1.2),
            'phase': rng.uniform(0.0, 6.283),
            'bag': rng.random() < 0.3,
            'scale': rng.uniform(0.92, 1.08),
        })
    return out


_BACK_PAX_SPOTS = [
    (-144, 31), (-122, 27), (-98, 45), (-72, 33), (-54, 25), (-30, 50),
    (-10, 31), (10, 27), (30, 46), (58, 29), (78, 38), (98, 26),
    (122, 31), (142, 47), (70, 53), (38, 24),
]
_FRONT_PAX_SPOTS = [
    (-142, -31), (-124, -42), (-100, -34), (-70, -30), (-44, -29), (-16, -42),
    (-2, -31), (62, -30), (74, -41), (96, -43), (120, -32), (146, -31),
    (84, -51), (108, -50),
]


# ═════════════════════════════════════════════════════════════════════════════
#  Railway
# ═════════════════════════════════════════════════════════════════════════════

class Railway:
    """Elevated local intercity rail shuttle: airport → central → waterfront."""

    def __init__(self, city):
        self.stations = city['rail_stops']
        self.path = city['rail_path']
        self._stop_s = self.path.stops
        self._cross_s = [self.path.closest(p) for p in city['rail_crossings']]
        self.n_stops = len(self.stations)
        self.total = self.path.length
        self.xs,self.ys = zip(*self.path.points)
        self._pax,self._pax_front = [],[]
        self._time = 0.0
        self.minutes = 600
        self._cache = {}
        self._deck_key = self._deck = None
        self._scale = None
        self._car_cache = {}
        self._build_piers()
        self._build_lamps()
        for i in range(self.n_stops):
            self._pax.append(_make_people(101 + i * 37, _BACK_PAX_SPOTS, 10))
            self._pax_front.append(_make_people(211 + i * 41, _FRONT_PAX_SPOTS, 8))

        # Initial motion state: dwelling at the first terminal, doors about to open.
        self._cur = 0
        self._target = 1
        self._mode = 'dwell'
        self._dwell_total = DWELL_INITIAL
        self._door_open = 0.0
        self.position = 0.0
        self.speed = 0.0
        self.dwell = DWELL_INITIAL
        self.direction = 1

    # ── Geometry helpers (world track coords) ──────────────────────────────

    def _build_piers(self):
        """Place piers evenly inside allowed intervals: never within +-110 of a
        crossing, never inside a station footprint (station bents take over)."""
        lo = -TRACK_EXT + 18.0
        hi = self.total + TRACK_EXT - 18.0
        blocked = []
        margin_st = PLAT_HALF + 12.0
        for st in self._stop_s:
            blocked.append((st - margin_st, st + margin_st))
        for cs in self._cross_s:
            blocked.append((cs - (CROSS_CLEAR + 3.0), cs + (CROSS_CLEAR + 3.0)))
        blocked.sort()
        allowed = []
        cursor = lo
        for a, b in blocked:
            if b <= cursor:
                continue
            if a > cursor:
                allowed.append((cursor, min(a, hi)))
            cursor = max(cursor, b)
            if cursor >= hi:
                break
        if cursor < hi:
            allowed.append((cursor, hi))

        piers = []
        for a, b in allowed:
            length = b - a
            if length < 26.0:
                continue
            n = max(1, int(math.ceil(length / 122.0)))
            for i in range(n):
                piers.append(a + (i + 0.5) * length / n)
        self._pier_s = piers

    def _build_lamps(self):
        """Viaduct lamp posts outside station zones, alternating sides."""
        lamps = []
        spacing = 92.0
        k0 = int(math.floor((-TRACK_EXT + 24.0) / spacing))
        k1 = int(math.ceil((self.total + TRACK_EXT - 24.0) / spacing))
        for k in range(k0, k1 + 1):
            s = k * spacing
            if s < -TRACK_EXT + 26.0 or s > self.total + TRACK_EXT - 26.0:
                continue
            if any(abs(s - st) < PLAT_HALF + 14.0 for st in self._stop_s):
                continue
            # all on the +N (background) side so a passing train correctly occludes them
            lamps.append((s, 1))
        self._lamp_s = lamps

    # ── Simulation ──────────────────────────────────────────────────────────

    def update(self, dt):
        """Advance the shuttle simulation by dt seconds (robust to large dt)."""
        try:
            dt = float(dt)
        except Exception:
            return
        if dt <= 0.0:
            return
        self._time += dt
        remaining = min(dt, 6.0)
        while remaining > 1e-9:
            step = 0.05 if remaining > 0.05 else remaining
            remaining -= step
            self._step(step)

    def _step(self, step):
        if self._mode == 'dwell':
            self.dwell = max(0.0, self.dwell - step)
            elapsed = self._dwell_total - self.dwell
            want_open = 1.0 if (elapsed > 0.35 and self.dwell > 0.85) else 0.0
            if self._door_open < want_open:
                self._door_open = min(want_open, self._door_open + step * DOOR_CYCLE)
            else:
                self._door_open = max(want_open, self._door_open - step * DOOR_CYCLE * 0.86)
            if self.dwell <= 1e-9:
                # Depart: terminals reverse, middle stations keep heading.
                if self._cur == 0:
                    self.direction = 1
                elif self._cur == self.n_stops - 1:
                    self.direction = -1
                nxt = self._cur + self.direction
                if 0 <= nxt < self.n_stops:
                    self._target = nxt
                    self._mode = 'move'
                else:  # pragma: no cover - defensive, should not happen
                    self._target = self._cur
                self._door_open = 0.0
            return

        # Moving toward self._target.
        self.dwell = 0.0
        self._door_open = max(0.0, self._door_open - step * DOOR_CYCLE * 0.86)
        target_s = self._stop_s[self._target]
        dist = (target_s - self.position) * self.direction
        if dist <= 1e-6:
            self._arrive()
            return
        v_brake = math.sqrt(2.0 * BRAKE * dist)
        desired = V_MAX if v_brake > V_MAX else v_brake
        if self.speed < desired:
            self.speed = min(desired, self.speed + ACCEL * step)
        else:
            self.speed = max(desired, self.speed - BRAKE * step)
        move = self.speed * step
        if move >= dist:
            self.position = target_s
            self._arrive()
        else:
            self.position += self.direction * move

    def _arrive(self):
        self._cur = self._target
        self.speed = 0.0
        self._mode = 'dwell'
        terminal = (self._cur == 0 or self._cur == self.n_stops - 1)
        self._dwell_total = DWELL_TERMINAL if terminal else DWELL_MID
        self.dwell = self._dwell_total
        self._door_open = 0.0

    # ── State helpers for presentation ──────────────────────────────────────

    def _station_state(self, idx):
        if self._mode == 'dwell' and self._cur == idx:
            return 'open' if self._door_open > 0.5 else 'stop'
        if self._mode == 'move' and self._target == idx:
            dist = (self._stop_s[idx] - self.position) * self.direction
            if dist < 260.0:
                return 'arriving'
        return 'idle'

    def station_lights(self,surf,cam,buildings):
        # Fixed lights share the window mask, so dusk fades them in after
        # the grade instead of tinting the glowing lamps grey-blue.
        sc = cam.zoom
        path = _RouteFrame(self.path,*cam.world_to_screen(0,0),sc)
        for idx,s in enumerate(self._stop_s):
            if not self._station_visible(path,s,sc,cam.sw,cam.sh):
                continue
            f = path.tangent(s)
            hall = f.pt(s-86,-123,14)
            if sc>.18 and not buildings.occluded(*hall):
                self._hall_night_windows(surf,f,s,idx,sc,1,-123)
            for ds in self._FRONT_LAMP_DS:
                x,y = f.pt(s+ds,-52.6,73.6)
                if not buildings.occluded(x,y):
                    _blit_glow(surf,x,y,20*sc+3,1,WARM_GLOW)
                    _circle(surf,x,y,max(1,1.7*sc),(255,239,177))
            for ds in (18,46):
                x,y = f.pt(s+ds,-124.6,23.9)
                if not buildings.occluded(x,y):
                    _blit_glow(surf,x,y,17*sc+3,1,WARM_GLOW)
                    _circle(surf,x,y,max(1,1.6*sc),(255,224,147))

    def train_lights(self,screen,cam,light,buildings):
        if self._deck_key is None or light<.12:
            return
        sc = cam.zoom
        f = _RouteFrame(self.path,*cam.world_to_screen(0,0),sc)
        lead = self.position+self.direction*TRAIN_HALF
        x,y = f.pt(lead,-7,69)
        if not buildings.occluded(x,y):
            _blit_glow(screen,x,y,18*sc+4,light,WARM_GLOW)
            _circle(screen,x,y,max(1,1.5*sc),(255,235,180))
        if sc<.24:
            return
        color = _mix((74,108,117),(255,210,122),light)
        for car in (-1,0,1):
            s = self.position+car*CAR_STEP
            frame = f.tangent(s)
            for left,right in self._WIN_SPANS:
                x,y = frame.pt(s+(left+right)*.5,-TRAIN_HW,82)
                if not buildings.occluded(x,y):
                    _poly(screen,color,_f_n0(frame,s+left+.6,s+right-.6,-TRAIN_HW,81,84.7))

    def _nonstation_intervals(self, s_lo, s_hi):
        out = []
        cur = s_lo
        for st in self._stop_s:
            a = st - PLAT_HALF - 2.0
            b = st + PLAT_HALF + 2.0
            if b <= cur or a >= s_hi:
                continue
            if a > cur:
                out.append((cur, min(a, s_hi)))
            cur = max(cur, b)
        if cur < s_hi:
            out.append((cur, s_hi))
        return out

    def _draw_piers(self, surf, f, sc, lod, s_lo, s_hi):
        for ps in self._pier_s:
            if ps < s_lo - 14.0 or ps > s_hi + 14.0:
                continue
            if lod == 0:
                _box(surf, f, ps - 5.0, ps + 5.0, -5.6, 5.6, 0.0, 42.6,
                     IVORY_MID, (232, 224, 208), (172, 168, 194), top=False)
                _box(surf, f, ps - 9.0, ps + 9.0, -19.0, 19.0, 42.6, 48.7,
                     IVORY_MID, (220, 212, 198), (158, 156, 184), top=False)
                continue

            if lod >= 2:
                # footing
                _box(surf, f, ps - 8.6, ps + 8.6, -9.2, 9.2, 0.0, 3.4,
                     (226, 218, 204), (228, 220, 206), (172, 168, 192), aa=True)
            # slim shaft
            _box(surf, f, ps - 4.7, ps + 4.7, -5.6, 5.6, 3.4, 42.6,
                 IVORY_MID, (236, 228, 212), (176, 172, 198), aa=(lod >= 2), top=False)
            # terracotta identity band
            _poly(surf, (206, 110, 78), _f_n0(f, ps - 4.7, ps + 4.7, -5.6, 31.6, 35.8))
            _poly(surf, (166, 86, 68), _f_s1(f, ps + 4.7, -5.6, 5.6, 31.6, 35.8))
            # hammerhead cap
            _box(surf, f, ps - 9.0, ps + 9.0, -19.0, 19.0, 42.6, 48.7,
                 IVORY_MID, (224, 216, 202), (160, 158, 186), aa=(lod >= 2), top=False)
            if lod >= 2 and sc >= 0.55:
                # slim highlight edge on the cap face
                _line(surf, (246, 240, 226), f.pt(ps - 9.0, -19.0, 48.2), f.pt(ps + 9.0, -19.0, 48.2), 1, True)

    def _draw_viaduct(self,surf,f,sc,lod,lo,hi,night):
        self._draw_piers(surf,f,sc,lod,lo,hi)
        # Use the same cross sections for the parapet, ballast, sleepers and
        # both rails. No joins between affine sprites on the bends.
        def cross_sections(a,b):
            positions = self.path.stations
            i,j = bisect_right(positions,a),bisect_left(positions,b)
            return [a,*positions[i:j],b]

        sections = cross_sections(lo,hi)
        def ribbon(col,n0,z0,n1,z1):
            points = [f.pt(s,n0,z0) for s in sections]
            points.extend(f.pt(s,n1,z1) for s in reversed(sections))
            pygame.draw.polygon(surf,col,points)
        ribbon((182,166,161),-24,47,-24,54)
        ribbon((209,107,70),-24,50,-24,52)
        ribbon((239,230,208),-24,54,24,54)
        ribbon((149,141,130),-15,54,15,55.5)
        if lod:
            gap = 13 if lod==2 else 26
            for s in range(math.ceil(lo/gap)*gap,math.floor(hi),gap):
                _line(surf,(107,90,78),f.pt(s,-14,56),f.pt(s,14,56),max(1,sc*3))
            for a,b in self._nonstation_intervals(lo,hi):
                for n in (-23,23):
                    pts = [f.pt(s,n,65) for s in cross_sections(a,b)]
                    pygame.draw.aalines(surf,(72,101,102),False,pts)
                    for s in range(math.ceil(a/38)*38,math.floor(b),38):
                        _line(surf,(74,104,108),f.pt(s,n,54),f.pt(s,n,65),max(1,sc*1.5))
        for n in (-RAIL_N,RAIL_N):
            if lod:
                ribbon((76,83,94),n-1.6,56,n-1.6,RAIL_TOP)
                ribbon((211,216,214),n-1.6,RAIL_TOP,n+1.6,RAIL_TOP)
            else:
                pygame.draw.aalines(surf,RAIL_COL,False,[f.pt(s,n,RAIL_TOP) for s in sections])
        for end in (-TRACK_EXT+5,self.total+TRACK_EXT-5):
            if lo <= end <= hi:
                _box(surf,f,end-3,end+3,-12,12,56,65,CORAL_HI,CORAL,CORAL_DK)
        for s,side in self._lamp_s:
            if lo <= s <= hi:
                base,tip = f.pt(s,side*22,55),f.pt(s,side*22,74)
                if lod:
                    _line(surf,(78,90,91),base,tip,max(1,sc*1.6))
                if night:
                    _blit_glow(surf,tip[0],tip[1],13*sc+4,night,WARM_GLOW)
                    _circle(surf,tip[0],tip[1],max(1,sc*2),(255,237,184))

    # ── Station: ground hall, plaza, stairs, portal (under layer) ───────────

    _HALL_DS = (-128.0, -44.0)

    def _draw_ground_tree(self, surf, f, st_s, ds, n, sc, lod, seed=0):
        bx, by = f.pt(st_s + ds, n, 0.8)
        h = 26.0
        top_y = by - h * sc
        trunk = (122, 88, 68)
        if lod >= 1:
            _line(surf, trunk, (bx, by), (bx + 0.8 * sc, top_y + 9.5 * sc), max(1.0, 2.1 * sc))
            _line(surf, (154, 112, 82), (bx - 0.5 * sc, by), (bx + 0.3 * sc, top_y + 9.5 * sc), 1.0)
        r = 9.6 * sc
        if lod == 0:
            _circle(surf, bx, top_y + 11 * sc, r, JADE, aa=False)
            return
        if seed & 1:
            blobs = ((-6.2, 11.0, 6.6, LEAF_DK), (5.8, 10.6, 6.4, JADE),
                     (-1.0, 7.6, 7.6, FERN), (0.6, 13.6, 6.2, LEAF_HI))
        else:
            blobs = ((-5.6, 10.4, 6.5, JADE), (6.0, 11.6, 6.3, FERN),
                     (0.6, 8.2, 7.4, LEAF_DK), (-0.4, 13.8, 6.4, LEAF_HI))
        for dx, dy, rr, col in blobs:
            _ellipse(surf, bx + dx * sc, top_y + dy * sc, rr * sc, rr * 0.86 * sc, col)
        if lod >= 2:
            _ellipse(surf, bx - 1.6 * sc, top_y + 15.0 * sc, 3.4 * sc, 2.6 * sc, (176, 214, 146))

    def _draw_hall(self, surf, f, st_s, style_i, sc, lod, n0, n1):
        """Ground-level station hall on the foreground (-N) side of the station."""
        style_i %= 3
        st = STYLES[style_i]
        S = lambda ds: st_s + ds
        ds0, ds1 = self._HALL_DS
        nmid = n0 + (n1 - n0) * 0.5
        aa = lod >= 1

        if style_i % 3 == 2:
            # ── Waterfront: open timber/steel pavilion with striped roof ──
            # front posts
            posts = (-126.0, -104.0, -86.0, -66.0, -46.0)
            for pd in posts:
                _box(surf, f, S(pd) - 1.6, S(pd) + 1.6, n0 + 0.4, n0 + 3.6, 0.8, 24.2,
                     st['col'], st['col'], st['col_sh'], aa=(lod >= 2), top=False)
                _poly(surf, st['col_collar'], _f_n0(f, S(pd) - 1.7, S(pd) + 1.7, n0 + 0.35, 2.6, 5.4))
            # kiosk core
            k0, k1 = -112.0, -58.0
            kn0, kn1 = n0 + 8.0, n0 + 32.0
            _box(surf, f, S(k0), S(k1), kn0, kn1, 0.8, 14.6,
                 (236, 224, 202), (242, 230, 206), (190, 184, 202), aa=aa, top=False)
            _poly(surf, (206, 110, 78), _f_n0(f, S(k0), S(k1), kn0, 0.8, 4.0))
            _poly(surf, (218, 122, 90), _f_s1(f, S(k1), kn0, kn1, 0.8, 4.0))
            # teal glass band
            _poly(surf, TEAL_GLASS, _f_n0(f, S(-107.0), S(-63.0), kn0, 8.6, 13.6), aa=aa)
            _poly(surf, TEAL_GLASS_HI, _f_n0(f, S(-104.0), S(-96.0), kn0, 10.6, 13.2))
            _poly(surf, (204, 108, 82), _f_n0(f, S(k0), S(k1), kn0, 6.6, 8.6))
            if lod >= 1:
                for md in (-94.0, -80.0, -66.0):
                    _line(surf, (238, 228, 208), f.pt(S(md), kn0, 8.6), f.pt(S(md), kn0, 13.6), 1)
            # slim roof eave + hip roof with coral stripes
            _poly(surf, (62, 102, 106), _f_n0(f, S(ds0 - 4), S(ds1 + 4), n0 - 2, 23.0, 24.8), aa=aa)
            _poly(surf, CORAL, _f_n0(f, S(ds0 - 4), S(ds1 + 4), n0 - 2, 23.6, 24.3))
            ea, eb = S(ds0 - 4), S(ds1 + 4)
            na, nb = n0 - 2.0, n1 + 2.0
            ze, zr = 24.6, 34.2
            ra, rb = S(-114.0), S(-58.0)
            # hip roof faces
            _poly(surf, (250, 231, 184), [f.pt(ea, na, ze), f.pt(eb, na, ze), f.pt(rb, nmid, zr), f.pt(ra, nmid, zr)], aa=aa)
            _poly(surf, (206, 190, 174), _f_s1_at(f, eb, na, nb, ze, rb, nmid, zr), aa=aa)
            # coral stripes on the front slope (central span)
            stripes = ((-108.0, -100.0), (-92.0, -84.0), (-76.0, -68.0))
            for a_ds, b_ds in stripes:
                _poly(surf, (236, 132, 102),
                      [f.pt(S(a_ds), na, ze + 0.02), f.pt(S(b_ds), na, ze + 0.02),
                       f.pt(S(b_ds), nmid, zr + 0.02), f.pt(S(a_ds), nmid, zr + 0.02)], aa=True)
            if lod >= 1:
                _line(surf, (52, 96, 100), f.pt(ra, nmid, zr + 0.15), f.pt(rb, nmid, zr + 0.15), max(1.0, 1.6 * sc))
            return

        # ── Airport (modern glass hall) & Central (heritage hall) ──────────
        wall_h = 24.0 if (style_i % 3 == 0) else 27.0
        wall_l = (249, 242, 227) if (style_i % 3 == 0) else (247, 238, 220)
        wall_r = (202, 196, 212) if (style_i % 3 == 0) else (196, 188, 204)
        _poly(surf, wall_l, _f_n0(f, S(ds0), S(ds1), n0, 0.8, wall_h), aa=aa)
        _poly(surf, wall_r, _f_s1(f, S(ds1), n0, n1, 0.8, wall_h), aa=aa)
        # base plinth
        plinth_l = (222, 212, 196) if (style_i % 3 == 0) else (214, 116, 82)
        plinth_r = (180, 176, 198) if (style_i % 3 == 0) else (166, 86, 68)
        _poly(surf, plinth_l, _f_n0(f, S(ds0), S(ds1), n0, 0.8, 4.2))
        _poly(surf, plinth_r, _f_s1(f, S(ds1), n0, n1, 0.8, 4.2))

        if style_i % 3 == 0:
            # Airport: two broad glass bays + sliding door
            for a_ds, b_ds in ((-120.0, -102.0), (-96.0, -78.0)):
                _poly(surf, TEAL_GLASS, _f_n0(f, S(a_ds), S(b_ds), n0, 6.0, 21.0), aa=aa)
                _poly(surf, (60, 120, 132), _f_n0(f, S(a_ds), S(b_ds), n0, 6.0, 8.2))
                if lod >= 1:
                    _poly(surf, TEAL_GLASS_HI, _f_n0(f, S(a_ds + 2.0), S(a_ds + 6.4), n0, 15.6, 20.0))
                    _poly(surf, TEAL_GLASS_HI, _f_n0(f, S(b_ds - 6.0), S(b_ds - 3.2), n0, 9.8, 20.0))
                    _line(surf, (250, 242, 226), f.pt(S((a_ds + b_ds) * 0.5), n0, 6.0),
                          f.pt(S((a_ds + b_ds) * 0.5), n0, 21.0), max(1.0, 1.5 * sc))
            # door bay
            _poly(surf, (94, 162, 170), _f_n0(f, S(-65.0), S(-51.0), n0, 4.2, 18.4), aa=aa)
            _poly(surf, CORAL, _f_n0(f, S(-67.0), S(-65.0), n0, 4.2, 19.6))
            _poly(surf, CORAL, _f_n0(f, S(-51.0), S(-49.0), n0, 4.2, 19.6))
            _poly(surf, CORAL, _f_n0(f, S(-67.0), S(-49.0), n0, 18.4, 19.8))
            if lod >= 1:
                _line(surf, (58, 104, 112), f.pt(S(-58.0), n0, 4.2), f.pt(S(-58.0), n0, 18.4), 1.6 * sc)
            # flat modern roof with overhang, saffron fascia, glass skylight
            r0, r1 = S(ds0 - 4.0), S(ds1 + 4.0)
            rn0, rn1 = n0 - 4.0, n1 + 4.0
            _poly(surf, (246, 238, 222), _f_n0(f, r0, r1, rn0, 24.0, 27.8), aa=aa)
            _poly(surf, STONE_SHADE, _f_s1(f, r1, rn0, rn1, 24.0, 27.8), aa=aa)
            _poly(surf, (250, 243, 230), _f_top(f, r0, r1, rn0, rn1, 27.8), aa=aa)
            _poly(surf, SAFFRON, _f_n0(f, r0, r1, rn0 - 0.02, 25.2, 27.4))
            _poly(surf, SAFFRON_HI, _f_top(f, r0, r1, rn0, rn0 + 1.4, 27.84))
            # skylight lantern
            sk0 = n0 + 10.0
            _poly(surf, (120, 184, 190), _f_top(f, S(-114.0), S(-58.0), sk0, n0 + 28.0, 27.86))
            _poly(surf, (96, 164, 172), _f_n0(f, S(-100.0), S(-72.0), n0 + 11.0, 27.8, 35.6), aa=aa)
            _poly(surf, (64, 122, 134), _f_s1(f, S(-72.0), n0 + 11.0, n0 + 27.0, 27.8, 35.6), aa=aa)
            _poly(surf, (252, 246, 234), _f_top(f, S(-100.0), S(-72.0), n0 + 11.0, n0 + 27.0, 35.6), aa=aa)
            _poly(surf, SAFFRON, _f_top(f, S(-98.0), S(-74.0), nmid, nmid + 2.2, 35.66))
            if lod >= 1:
                for md in (-94.0, -86.0, -78.0):
                    _line(surf, (240, 232, 216), f.pt(S(md), n0 + 11.0, 27.8), f.pt(S(md), n0 + 11.0, 35.6), max(1.0, 1.3 * sc))
        else:
            # Central heritage hall: pilasters, arched windows, terracotta hip roof
            for pd in (-126.0, -123.0, -99.0, -75.0, -51.0, -47.5):
                _poly(surf, (253, 246, 232), _f_n0(f, S(pd), S(pd + 2.6), n0, 4.2, wall_h))
            for a_ds, b_ds in ((-118.0, -101.0), (-94.0, -77.0)):
                _poly(surf, (66, 134, 144), _f_n0(f, S(a_ds), S(b_ds), n0, 8.0, 21.2), aa=aa)
                _poly(surf, (88, 154, 162), _f_n0(f, S(a_ds + 1.6), S(b_ds - 1.6), n0, 18.4, 21.2))
                _poly(surf, (44, 98, 112), _f_n0(f, S(a_ds), S(b_ds), n0, 8.0, 10.0))
                if lod >= 1:
                    _line(surf, (250, 240, 222), f.pt(S((a_ds + b_ds) * 0.5), n0, 8.0),
                          f.pt(S((a_ds + b_ds) * 0.5), n0, 21.2), max(1.0, 1.6 * sc))
                    _line(surf, (250, 240, 222), f.pt(S(a_ds), n0, 15.2), f.pt(S(b_ds), n0, 15.2), 1.0)
            # arched doorway
            _poly(surf, (58, 120, 132), _f_n0(f, S(-66.0), S(-52.0), n0, 4.2, 18.6), aa=aa)
            _poly(surf, CORAL, _f_n0(f, S(-68.0), S(-66.0), n0, 4.2, 20.4))
            _poly(surf, CORAL, _f_n0(f, S(-52.0), S(-50.0), n0, 4.2, 20.4))
            _poly(surf, CORAL, _f_n0(f, S(-68.0), S(-50.0), n0, 18.6, 20.6))
            _line(surf, (250, 242, 226), f.pt(S(-59.0), n0, 4.2), f.pt(S(-59.0), n0, 18.6), max(1.0, 1.4 * sc))
            # cornice + hip roof
            r0, r1 = S(ds0 - 4.0), S(ds1 + 4.0)
            rn0, rn1 = n0 - 4.0, n1 + 4.0
            _poly(surf, (248, 238, 216), _f_n0(f, r0, r1, rn0, 25.6, 28.8), aa=aa)
            _poly(surf, (194, 186, 204), _f_s1(f, r1, rn0, rn1, 25.6, 28.8), aa=aa)
            _poly(surf, JADE, _f_n0(f, r0, r1, rn0 - 0.02, 26.2, 27.0))
            ra, rb = S(-110.0), S(-58.0)
            ze, zr = 28.6, 45.2
            _poly(surf, (222, 120, 82), [f.pt(r0, rn0, ze), f.pt(r1, rn0, ze), f.pt(rb, nmid, zr), f.pt(ra, nmid, zr)], aa=aa)
            _poly(surf, (178, 92, 72), _f_s1_at(f, r1, rn0, rn1, ze, rb, nmid, zr), aa=aa)
            # ridge cap
            _poly(surf, (236, 142, 100), _f_n0(f, ra, rb, nmid - 1.0, zr, zr + 1.7))
            _poly(surf, (190, 100, 76), _f_top(f, ra, rb, nmid - 1.0, nmid + 1.0, zr + 1.7))
            if lod >= 2:
                for k_t in (0.22, 0.44, 0.66, 0.86):
                    _line(surf, (188, 94, 68),
                          f.pt(r0 + (ra - r0) * k_t, rn0 + (nmid - rn0) * k_t, ze + (zr - ze) * k_t),
                          f.pt(r1 + (rb - r1) * k_t, rn0 + (nmid - rn0) * k_t, ze + (zr - ze) * k_t), 1, True)
            # small jade-capped roof dormer
            _box(surf, f, S(-92.0), S(-80.0), nmid - 3.0, nmid + 4.0, 44.0, 48.6,
                 TERRA_HI, TERRA, TERRA_SHADE, aa=(lod >= 2), top=False)
            _poly(surf, JADE, _f_s1(f, S(-80.0), nmid - 1.6, nmid + 2.6, 45.6, 47.8))
            _poly(surf, TERRA_HI, [(f.pt(S(-94.0), nmid - 3.0, 48.6)), (f.pt(S(-78.0), nmid - 3.0, 48.6)),
                                   (f.pt(S(-84.0), nmid + 0.5, 51.2)), (f.pt(S(-88.0), nmid + 0.5, 51.2))])

    def _draw_station_under(self, surf, f, idx, st_s, name, sc, lod):
        """Ground-level work drawn before the viaduct: support bents + back garden."""
        S = lambda ds: st_s + ds

        # ── support bents carrying both platforms (tucked under the deck) ──
        bent_offs = (-132.0, -66.0, 0.0, 66.0, 132.0) if lod >= 1 else (-110.0, 0.0, 110.0)
        for bo in bent_offs:
            sb = S(bo)
            for cn in (-42.0, 0.0, 42.0):
                if lod == 0:
                    _poly(surf, (230, 222, 206), _f_n0(f, sb - 3.0, sb + 3.4, cn - 3.4, 0.0, 46.0))
                    _poly(surf, (172, 168, 194), _f_s1(f, sb + 3.4, cn - 3.4, cn + 3.4, 0.0, 46.0))
                else:
                    if lod >= 2:
                        _box(surf, f, sb - 6.2, sb + 6.2, cn - 6.2, cn + 6.2, 0.0, 3.2,
                             STONE, (226, 218, 204), (172, 168, 192), aa=True, top=False)
                    _box(surf, f, sb - 3.6, sb + 3.6, cn - 3.8, cn + 3.8, 3.2, 46.0,
                         IVORY_MID, (230, 222, 206), (172, 168, 194), aa=(lod >= 2), top=False)
                    _poly(surf, (206, 110, 78), _f_n0(f, sb - 3.6, sb + 3.6, cn - 3.8, 34.0, 37.6))
                    _poly(surf, (166, 86, 68), _f_s1(f, sb + 3.6, cn - 3.8, cn + 3.8, 34.0, 37.6))
            # hammerhead cross beam under the platform slabs
            _poly(surf, (222, 214, 200), _f_n0(f, sb - 4.6, sb + 4.6, -58.0, 46.0, 52.8), aa=(lod >= 2))
            _poly(surf, (168, 164, 190), _f_s1(f, sb + 4.6, -58.0, 64.0, 46.0, 52.8), aa=(lod >= 2))
            _poly(surf, (236, 228, 212), _f_top(f, sb - 4.6, sb + 4.6, -58.0, 64.0, 52.8))

        # ── pocket garden strip on the +N side (peeks around the platform) ──
        g0, g1 = S(-168.0), S(168.0)
        _poly(surf, (224, 208, 176), _f_top(f, g0, g1, 66.0, 128.0, 0.7), aa=(lod >= 1))
        _poly(surf, (124, 194, 114), _f_top(f, g0 + 8.0, g1 - 8.0, 70.0, 124.0, 0.82), aa=(lod >= 1))
        if lod >= 1:
            _poly(surf, (148, 208, 126), _f_top(f, S(118.0), S(162.0), 74.0, 120.0, 0.88))
            self._draw_ground_tree(surf, f, st_s, 160.0, 88.0, sc, lod, seed=idx + 1)
            self._draw_ground_tree(surf, f, st_s, 152.0, 112.0, sc, lod - 1, seed=idx)

    # ── Station: platforms, canopy, clock, furniture (super layer) ──────────

    _CANOPY_COLS = (-132.0, -80.0, -28.0, 36.0, 92.0, 140.0)
    _BACK_BENCH_DS = (-112.0, -64.0, 64.0, 112.0)
    _BACK_PLANTER_DS = (-138.0, -86.0, 86.0, 138.0)
    _FRONT_BENCH_DS = (-126.0, -36.0, 76.0, 120.0)
    _FRONT_PLANTER_DS = (-140.0, -114.0, -16.0, 58.0, 98.0, 140.0)
    _FRONT_LAMP_DS = (-148.0, -104.0, -44.0, 4.0, 56.0, 110.0, 146.0)

    def _draw_bench(self, surf, f, sc, lod, s_a, s_b, n_a, n_b, nb0, nb1):
        _box(surf, f, s_a, s_b, n_a, n_b, 59.6, 62.0,
             TIMBER_HI, TIMBER, TIMBER_DK, aa=(lod >= 2))
        _box(surf, f, s_a, s_b, nb0, nb1, 61.4, 67.2,
             TIMBER_HI, TIMBER, TIMBER_DK, aa=(lod >= 2))
        if lod >= 2:
            for sd in (s_a + 1.8, s_b - 1.8):
                _line(surf, (62, 100, 106), f.pt(sd, n_a + 0.8, 58.5), f.pt(sd, n_a + 0.8, 62.0),
                      max(1.0, 1.5 * sc))
                _line(surf, (62, 100, 106), f.pt(sd, n_a + 0.8, 62.0), f.pt(sd, n_a + 2.4, 64.6),
                      max(1.0, 1.3 * sc))

    def _draw_planter(self, surf, f, sc, lod, s_a, s_b, n0, n1, seed=0):
        _box(surf, f, s_a, s_b, n0, n1, 58.5, 62.4,
             (208, 116, 84), (214, 124, 90), (166, 90, 72), aa=(lod >= 2))
        _poly(surf, (122, 96, 78), _f_top(f, s_a + 1.4, s_b - 1.4, n0 + 1.4, n1 - 1.4, 62.44))
        if lod == 0:
            return
        mid_s = (s_a + s_b) * 0.5
        mid_n = (n0 + n1) * 0.5
        bx, by = f.pt(mid_s, mid_n, 62.4)
        if seed & 1:
            blobs = ((-6.0, 3.4, 4.7, LEAF_DK), (0.6, 5.8, 5.4, JADE),
                     (6.2, 3.6, 4.5, FERN), (-1.2, 2.4, 4.4, FERN), (2.4, 6.8, 3.4, LEAF_HI))
        else:
            blobs = ((-5.8, 3.8, 4.5, JADE), (0.8, 6.0, 5.2, LEAF_DK),
                     (6.4, 3.0, 4.6, LEAF_HI), (-1.6, 2.8, 4.3, FERN), (-2.8, 6.4, 3.4, JADE))
        for ox, oz, rr, col in blobs:
            _ellipse(surf, bx + ox * sc, by - oz * sc, rr * sc, rr * 0.86 * sc, col)
        if lod >= 2:
            _circle(surf, bx - 4.2 * sc, by - 6.0 * sc, 1.15 * sc, CORAL_HI)
            _circle(surf, bx + 4.4 * sc, by - 5.4 * sc, 1.1 * sc, SAFFRON_HI)
            _circle(surf, bx + 0.4 * sc, by - 8.6 * sc, 1.2 * sc, (214, 228, 176))

    def _draw_railing(self, surf, f, sc, lod, s_a, s_b, n_r, gaps, z0=WALK_Z, height=7.4,
                      post_gap=21.0, col_gl=(174, 206, 204)):
        if lod < 1 or s_b - s_a < 3.0:
            return
        segs = [(s_a, s_b)]
        for ga, gb in gaps:
            nxt = []
            for x0, x1 in segs:
                if gb <= x0 or ga >= x1:
                    nxt.append((x0, x1))
                    continue
                if ga > x0:
                    nxt.append((x0, ga))
                if gb < x1:
                    nxt.append((gb, x1))
            segs = nxt
        for x0, x1 in segs:
            if x1 - x0 < 3.0:
                continue
            k0 = math.ceil((x0 + 1.0) / post_gap) * post_gap
            posts = [x0 + 0.9]
            k = k0
            while k < x1 - 3.0:
                if k > posts[-1] + 4.0:
                    posts.append(k)
                k += post_gap
            posts.append(x1 - 0.9)
            # glass infill panels (street lod)
            if lod >= 2:
                for i in range(len(posts) - 1):
                    pa, pb = posts[i] + 1.4, posts[i + 1] - 1.4
                    if pb - pa < 2.5:
                        continue
                    col = col_gl if (i & 1) == 0 else _mul(col_gl, 0.95)
                    _poly(surf, col, [f.pt(pa, n_r - 0.35, z0 + 1.2), f.pt(pb, n_r - 0.35, z0 + 1.2),
                                      f.pt(pb, n_r - 0.35, z0 + height - 1.3), f.pt(pa, n_r - 0.35, z0 + height - 1.3)])
                    _line(surf, (206, 228, 224), f.pt(pa + 0.8, n_r - 0.35, z0 + height - 1.2),
                          f.pt(pb - 0.8, n_r - 0.35, z0 + height - 1.2), 1.0)
            # posts
            pw = max(1.0, 1.15 * sc)
            for ps in posts:
                _line(surf, (62, 96, 102), f.pt(ps, n_r, z0), f.pt(ps, n_r, z0 + height + 0.3),
                      pw, aa=(pw <= 1.2 and lod >= 2))
            # timber-capped teal top rail
            _poly(surf, (66, 102, 108), _f_n0(f, x0, x1, n_r - 0.55, z0 + height - 0.9, z0 + height + 0.2))
            _poly(surf, (106, 138, 138), _f_top(f, x0, x1, n_r - 0.55, n_r + 0.45, z0 + height + 0.2))
            _poly(surf, (48, 80, 88), _f_s1(f, x1, n_r - 0.55, n_r + 0.45, z0 + height - 0.9, z0 + height + 0.2))

    def _draw_station_super(self, surf, f, idx, st_s, sc, lod):
        st = STYLES[idx % 3]
        S = lambda ds: st_s + ds
        aa = lod >= 1
        pb0, pb1 = S(-PLAT_HALF), S(PLAT_HALF)

        # ── back platform slab (+N side) ───────────────────────────────────
        bn0, bn1 = PLAT_BACK
        _poly(surf, (236, 225, 206), _f_n0(f, pb0, pb1, bn0, 53.2, WALK_Z), aa=aa)
        _poly(surf, (196, 190, 200), _f_n0(f, pb0, pb1, bn0, 53.2, 54.7))
        _poly(surf, (232, 166, 72), _f_n0(f, pb0, pb1, bn0, WALK_Z - 1.5, WALK_Z))
        _poly(surf, (184, 180, 202), _f_s1(f, pb1, bn0, bn1, 53.2, WALK_Z), aa=aa)
        _poly(surf, (248, 240, 225), _f_top(f, pb0, pb1, bn0, bn1, WALK_Z), aa=aa)
        _poly(surf, (244, 190, 86), _f_top(f, pb0 + 1.0, pb1 - 1.0, 19.9, 23.2, WALK_Z + 0.015))
        _poly(surf, (232, 222, 206), _f_top(f, pb0, pb1, 60.6, bn1, WALK_Z + 0.012))
        if lod >= 2:
            for ds in range(-142, 143, 32):
                _line(surf, (231, 222, 206), f.pt(S(ds), 24.5, WALK_Z + 0.02), f.pt(S(ds), 60.0, WALK_Z + 0.02), 1)
            if sc >= 0.7:
                k = -148.0
                while k <= 148.0:
                    _poly(surf, (226, 166, 66), _f_top(f, S(k) - 1.25, S(k) + 1.25, 20.8, 22.4, WALK_Z + 0.03))
                    k += 8.0

        # ── front platform slab (-N side) ──────────────────────────────────
        fn0, fn1 = PLAT_FRONT
        _poly(surf, (236, 225, 206), _f_n0(f, pb0, pb1, fn0, 53.2, WALK_Z), aa=aa)
        _poly(surf, (194, 188, 202), _f_n0(f, pb0, pb1, fn0, 53.2, 54.7))
        _poly(surf, (228, 160, 72), _f_n0(f, pb0, pb1, fn0, WALK_Z - 1.5, WALK_Z))
        _poly(surf, (184, 180, 202), _f_s1(f, pb1, fn0, fn1, 53.2, WALK_Z), aa=aa)
        _poly(surf, (248, 240, 225), _f_top(f, pb0, pb1, fn0, fn1, WALK_Z), aa=aa)
        _poly(surf, (244, 190, 86), _f_top(f, pb0 + 1.0, pb1 - 1.0, -23.2, -19.9, WALK_Z + 0.015))
        _poly(surf, (232, 222, 206), _f_top(f, pb0, pb1, fn0, -54.2, WALK_Z + 0.012))
        if lod >= 2:
            for ds in range(-142, 143, 32):
                _line(surf, (231, 222, 206), f.pt(S(ds), -54.8, WALK_Z + 0.02), f.pt(S(ds), -24.5, WALK_Z + 0.02), 1)
            if sc >= 0.7:
                k = -148.0
                while k <= 148.0:
                    _poly(surf, (226, 166, 66), _f_top(f, S(k) - 1.25, S(k) + 1.25, -22.4, -20.8, WALK_Z + 0.03))
                    k += 8.0

        # ── back railing (gap at stairs) ───────────────────────────────────
        self._draw_railing(surf, f, sc, lod, S(-PLAT_HALF + 3.0), S(PLAT_HALF - 3.0), 63.4,
                           [(S(9.0), S(55.0))])

        # ── canopy columns + struts ────────────────────────────────────────
        cols = self._CANOPY_COLS
        if lod == 0:
            for dc in (-132.0, -80.0, -28.0, 36.0, 92.0, 140.0):
                _line(surf, st['col_sh'], f.pt(S(dc), 57.0, 58.5), f.pt(S(dc), 57.0, 86.1), max(1.0, 2.2 * sc))
        else:
            for dc in cols:
                s_c = S(dc)
                _box(surf, f, s_c - 2.0, s_c + 2.0, 55.0, 59.0, 58.5, 61.2,
                     st['col'], st['col'], st['col_sh'], aa=(lod >= 2))
                _box(surf, f, s_c - 1.35, s_c + 1.35, 55.65, 58.35, 61.2, 86.2,
                     st['col'], st['col'], st['col_sh'], aa=(lod >= 2), top=False)
                _box(surf, f, s_c - 1.9, s_c + 1.9, 55.2, 58.8, 61.4, 63.4,
                     st['accent_hi'], st['col_collar'], _mix(st['col_collar'], PLUM, 0.35), aa=(lod >= 2))
                _box(surf, f, s_c - 1.9, s_c + 1.9, 55.2, 58.8, 83.6, 86.0,
                     st['col'], st['col'], st['col_sh'], aa=(lod >= 2), top=False)
                # diagonal strut to the canopy eave + short drop bracket
                sw = max(1.0, 1.5 * sc)
                _line(surf, st['strut'], f.pt(s_c, 56.4, 83.2), f.pt(s_c, 20.6, 85.3), sw, aa=(sw <= 1.2))
                _line(surf, st['strut'], f.pt(s_c, 56.4, 86.2), f.pt(s_c, 56.4, 83.2), sw + 0.6)

        # ── canopy roof ────────────────────────────────────────────────────
        ra, rb = S(-CANOPY_DS), S(CANOPY_DS)
        rn0, rn1 = CANOPY_N
        ze, zr = CANOPY_EAVE_Z, CANOPY_RIDGE_Z
        zn1 = lambda n: ze + (n - rn0) * (zr - ze) / (rn1 - rn0)

        if lod >= 1:
            # right end face (shadow) first, then top slope
            _poly(surf, st['canopy_shadow'],
                  [f.pt(rb, rn0, CANOPY_FASCIA_BOT), f.pt(rb, rn1, zn1(rn1) - 0.2),
                   f.pt(rb, rn1, zn1(rn1)), f.pt(rb, rn0, ze)], aa=aa)
            _poly(surf, st['canopy_roof'], _f_slope(f, ra, rb, rn0, rn1, ze, zr), aa=aa)
            # contrast bands
            if lod >= 2:
                period, bw = 32.0, 14.0
                ks = range(-4, 5)
            else:
                period, bw = 54.0, 22.0
                ks = range(-2, 3)
            for k in ks:
                a_ds = k * period - bw * 0.5
                b_ds = a_ds + bw
                a_ds = max(a_ds, -CANOPY_DS + 2.0)
                b_ds = min(b_ds, CANOPY_DS - 2.0)
                if b_ds - a_ds > 2.0:
                    _poly(surf, st['canopy_band'],
                          _f_slope(f, S(a_ds), S(b_ds), rn0, rn1, ze, zr), aa=(lod >= 2))
            # fascia at eave edge (n = 16)
            _poly(surf, st['canopy_fascia'],
                  _f_n0(f, ra, rb, rn0, CANOPY_FASCIA_BOT, ze), aa=True)
            _poly(surf, _mix(st['canopy_fascia'], PLUM, 0.30),
                  _f_n0(f, ra, rb, rn0 - 0.02, CANOPY_FASCIA_BOT, CANOPY_FASCIA_BOT + 0.8))
            _poly(surf, st['canopy_fascia_hi'],
                  _f_n0(f, ra, rb, rn0 - 0.03, ze - 0.7, ze + 0.02))
            if lod >= 2:
                for dc in cols:
                    _poly(surf, st['canopy_fascia_hi'],
                          _f_n0(f, S(dc - 3.4), S(dc + 3.4), rn0 - 0.04, 83.8, 85.4))
                # rafters / purlins
                rcols = [-132.0 + 26.0 * k for k in range(11)]
                for dc in cols:
                    if dc not in rcols:
                        rcols.append(dc)
                for dc in rcols:
                    _line(surf, st['canopy_frame'],
                          f.pt(S(dc), rn0 + 0.8, zn1(rn0 + 0.8) + 0.12),
                          f.pt(S(dc), rn1 - 1.0, zn1(rn1 - 1.0) + 0.12), 1.0, aa=True)
                for pn in (29.0, 52.0):
                    _line(surf, st['canopy_frame'], f.pt(ra + 2.0, pn, zn1(pn) + 0.14),
                          f.pt(rb - 2.0, pn, zn1(pn) + 0.14), 1.0, aa=True)
            else:
                for dc in (-120.0, -40.0, 40.0, 120.0):
                    _line(surf, st['canopy_frame'],
                          f.pt(S(dc), rn0 + 1.0, zn1(rn0 + 1.0) + 0.12),
                          f.pt(S(dc), rn1 - 1.0, zn1(rn1 - 1.0) + 0.12), 1.0, aa=True)
        else:
            _poly(surf, st['canopy_roof'], _f_slope(f, ra, rb, rn0, rn1, ze, zr), aa=True)
            _poly(surf, st['canopy_fascia'], _f_n0(f, ra, rb, rn0, CANOPY_FASCIA_BOT, ze))
            _poly(surf, st['canopy_shadow'],
                  [f.pt(rb, rn0, CANOPY_FASCIA_BOT), f.pt(rb, rn1, zn1(rn1) - 0.2),
                   f.pt(rb, rn1, zn1(rn1)), f.pt(rb, rn0, ze)])

        # ── station clock pylon ────────────────────────────────────────────
        c_s = S(CLOCK_DS)
        cx, cy = f.pt(c_s, CLOCK_N, CLOCK_Z)
        R = max(2.2, CLOCK_R * sc)
        if lod == 0:
            _line(surf, st['col_sh'], (cx, cy), f.pt(c_s, CLOCK_N, WALK_Z), max(1.0, 2.4 * sc))
        else:
            for dc in (-6.3, 6.3):
                _box(surf, f, c_s + dc - 1.25, c_s + dc + 1.25, 57.6, 60.0, WALK_Z, 111.0,
                     st['col'], st['col'], st['col_sh'], aa=(lod >= 2), top=False)
            _box(surf, f, c_s - 8.6, c_s + 8.6, 57.5, 60.1, 95.2, 97.4,
                 st['col'], st['col'], st['col_sh'], aa=(lod >= 2))
            _box(surf, f, c_s - 9.4, c_s + 9.4, 56.2, 61.4, 110.8, 114.6,
                 st['accent_hi'], st['accent'], st['accent_dk'], aa=(lod >= 2))
            _line(surf, st['accent_dk'], f.pt(c_s, CLOCK_N, 114.6), f.pt(c_s, CLOCK_N, 118.6),
                  max(1.0, 1.6 * sc))
        # clock face (static rim + ticks; hands are dynamic)
        _circle(surf, cx, cy, R, st['ring'], aa=True)
        _circle(surf, cx, cy, max(1.2, R * 0.82), (255, 248, 234), aa=True)
        if lod >= 1 and sc >= 0.3:
            nt = 12 if lod >= 2 else 4
            step = 12 // nt
            lw = 1.0
            for k in range(0, 12, step):
                ang = math.radians(k * 30.0 - 90.0)
                ca, sa = math.cos(ang), math.sin(ang)
                _line(surf, (104, 90, 96),
                      (cx + ca * R * 0.64, cy + sa * R * 0.64),
                      (cx + ca * R * 0.73, cy + sa * R * 0.73), lw)

        # ── back platform furniture ────────────────────────────────────────
        if lod >= 1:
            for ds in self._BACK_BENCH_DS:
                self._draw_bench(surf, f, sc, lod, S(ds - 10.0), S(ds + 10.0), 46.0, 52.3, 52.3, 53.7)
            for i, ds in enumerate(self._BACK_PLANTER_DS):
                self._draw_planter(surf, f, sc, lod, S(ds - 10.0), S(ds + 10.0), 59.2, 63.2, seed=i + idx * 2)
            # ticket kiosk near the stairs
            kd0, kd1 = S(56.0), S(72.0)
            kn0, kn1 = 48.0, 55.6
            _box(surf, f, kd0, kd1, kn0, kn1, WALK_Z, 68.2,
                 CORAL_HI, CORAL, CORAL_DK, aa=(lod >= 2))
            _poly(surf, (158, 212, 214), _f_n0(f, S(58.2), S(65.8), kn0 - 0.02, 62.6, 66.8))
            _poly(surf, (58, 104, 114), _f_n0(f, S(67.4), S(70.6), kn0 - 0.02, 62.6, 66.8))
            _box(surf, f, S(54.8), S(73.2), 46.8, 56.8, 68.2, 70.2,
                 SAFFRON_HI, SAFFRON, SAFFRON_DK, aa=(lod >= 2))
            # station status indicator housing (lens drawn dynamically)
            _box(surf, f, S(53.0), S(55.0), 59.4, 61.4, WALK_Z, 73.2,
                 (78, 88, 102), (72, 82, 96), (50, 58, 74), top=False)
            _box(surf, f, S(51.6), S(56.4), 57.8, 62.2, 72.8, 78.0,
                 (76, 86, 100), (66, 76, 90), (46, 54, 70), aa=(lod >= 2))

    # ── Station: foreground platform props (front layer) ────────────────────

    def _draw_station_front(self, surf, f, idx, st_s, name, sc, lod):
        """Foreground side: plaza, hall, stairs + portal/sign, platform props, railing."""
        st = STYLES[idx % 3]
        S = lambda ds: st_s + ds
        aa = lod >= 1

        # ── foreground plaza ───────────────────────────────────────────────
        p0, p1 = S(-PLAZA_DS), S(PLAZA_DS)
        pn0, pn1 = -PLAZA_N[1], -PLAZA_N[0]          # (-128, -64)
        _poly(surf, (204, 193, 190), _f_n0(f, p0, p1, pn0, 0.0, 2.3), aa=aa)
        _poly(surf, (186, 180, 198), _f_s1(f, p1, pn0, pn1, 0.0, 2.3), aa=aa)
        _poly(surf, (241, 230, 212), _f_top(f, p0, p1, pn0, pn1, 0.9), aa=aa)
        if lod >= 1:
            _line(surf, (222, 210, 192), f.pt(p0 + 8.0, pn0 + 8.0, 0.92),
                  f.pt(p1 - 8.0, pn0 + 8.0, 0.92), 1, True)
            _poly(surf, (239, 190, 92), _f_top(f, S(-150.0), S(4.0), -84.0, -81.6, 0.94))
            # jade planter beds at the plaza corners
            for a, b, c, d in ((-164.0, -130.0, -126.0, -70.0), (128.0, 164.0, -126.0, -70.0)):
                _poly(surf, (204, 192, 186), _f_top(f, S(a), S(b), c, d, 0.95))
                _poly(surf, (68, 144, 102), _f_top(f, S(a + 2.0), S(b - 2.0), c + 2.0, d - 2.0, 1.02))
                if lod >= 2:
                    _poly(surf, (96, 172, 120), _f_top(f, S(a + 5.0), S(b - 6.0), c + 5.0, d - 8.0, 1.06))
                    _poly(surf, (60, 130, 96), _f_top(f, S(a + 3.0), S(a + 14.0), c + 3.0, c + 12.0, 1.1))
                    _poly(surf, (60, 130, 96), _f_top(f, S(b - 16.0), S(b - 4.0), d - 14.0, d - 4.0, 1.1))

        # ── station hall (foreground landmark) ─────────────────────────────
        hn0, hn1 = -123.0, -87.0
        self._draw_hall(surf, f, st_s, idx, sc, lod, hn0, hn1)

        # plaza trees
        self._draw_ground_tree(surf, f, st_s, -150.0, -72.0, sc, lod, seed=idx + 2)
        self._draw_ground_tree(surf, f, st_s, 84.0, -116.0, sc, lod, seed=idx + 1)
        if lod >= 1:
            self._draw_ground_tree(surf, f, st_s, 144.0, -92.0, sc, lod, seed=idx)

        # ── entrance stairs from the front platform down to the plaza ───────
        sa, sb = S(STAIR_DS[0]), S(STAIR_DS[1])
        n_top = PLAT_FRONT[0]         # -58
        n_bot = -121.0
        run = (n_top - n_bot) / STAIR_STEPS
        rise = (WALK_Z - 1.0) / STAIR_STEPS
        if lod == 0:
            _poly(surf, (240, 231, 214),
                  [f.pt(sa, n_top, WALK_Z), f.pt(sb, n_top, WALK_Z),
                   f.pt(sb, n_bot, 1.0), f.pt(sa, n_bot, 1.0)], aa=True)
            _poly(surf, (178, 174, 198),
                  [f.pt(sb, n_top, 0.9), f.pt(sb, n_top, WALK_Z + 2.2),
                   f.pt(sb, n_bot, 2.6), f.pt(sb, n_bot, 0.9)], aa=True)
        else:
            groups = STAIR_STEPS if lod >= 2 else 5
            for g in range(groups):
                k0 = int(round(g * STAIR_STEPS / groups))
                k1 = int(round((g + 1) * STAIR_STEPS / groups))
                na = n_top - k1 * run
                nb = n_top - k0 * run
                z_top = WALK_Z - k1 * rise
                _poly(surf, (248, 240, 224), _f_top(f, sa, sb, na, nb, z_top))
                if lod >= 2:
                    _poly(surf, (214, 202, 186), _f_top(f, sa, sb, nb - 1.4, nb, z_top + 0.03))
                    _poly(surf, (240, 182, 84), _f_top(f, sa, sb, na, na + 1.2, z_top + 0.04))
                else:
                    _poly(surf, (226, 214, 198), _f_top(f, sa, sb, nb - 1.8, nb, z_top + 0.03))
            # cheek wall (visible right side) with a style-accent stringer band
            _poly(surf, (204, 196, 212),
                  [f.pt(sb, n_top, 0.9), f.pt(sb, n_top, WALK_Z + 2.2),
                   f.pt(sb, n_bot, 2.6), f.pt(sb, n_bot, 0.9)], aa=True)
            _poly(surf, st['accent'],
                  [f.pt(sb, n_top, WALK_Z + 2.2), f.pt(sb, n_top, WALK_Z + 0.3),
                   f.pt(sb, n_bot, 0.9), f.pt(sb, n_bot, 2.6)], aa=True)
            _line(surf, (246, 240, 226), f.pt(sb, n_top, WALK_Z + 2.2), f.pt(sb, n_bot, 2.6), 1.2, aa=True)
            if lod >= 2:
                rw = max(1.0, 1.5 * sc)
                p_t = (sb, n_top - 1.5, WALK_Z + 9.0)
                p_b = (sb, n_bot + 1.5, 10.0)
                _line(surf, (62, 100, 106), f.pt(*p_t), f.pt(*p_b), rw, aa=(rw <= 1.2))
                for t in (0.05, 0.36, 0.68, 0.95):
                    nn_ = (n_top - 1.5) + (n_bot + 1.5 - (n_top - 1.5)) * t
                    zz = (WALK_Z + 2.2) + (2.6 - WALK_Z - 2.2) * t + 1.5
                    zt = (WALK_Z + 9.0) + (10.0 - WALK_Z - 9.0) * t
                    _line(surf, (62, 100, 106), f.pt(sb, nn_, zz), f.pt(sb, nn_, zt), 1.2)

        # ── entrance portal + station name sign at the stair foot ──────────
        pa, pb = S(15.0), S(49.0)
        pn0, pn1 = -127.4, -122.6
        if lod >= 1:
            for da, db in ((15.0, 21.0), (43.0, 49.0)):
                _box(surf, f, S(da), S(db), pn0, pn1, 0.9, 22.2,
                     IVORY_MID, IVORY, STONE_SHADE, aa=(lod >= 2), top=False)
            _box(surf, f, pa - 1.6, pb + 1.6, pn0 + 0.2, pn1 + 1.6, 21.2, 28.0,
                 IVORY, (246, 236, 218), STONE_SHADE, aa=(lod >= 2))
            _poly(surf, st['accent'], _f_n0(f, pa - 1.6, pb + 1.6, pn0 + 0.18, 25.6, 27.2))
            _poly(surf, st['accent_hi'], _f_top(f, pa - 1.6, pb + 1.6, pn0 + 0.2, pn0 + 1.8, 28.04))
            for da, db in ((14.2, 21.8), (42.2, 49.8)):
                _box(surf, f, S(da), S(db), pn0 - 0.4, pn1 + 0.4, 22.2, 24.4,
                     st['accent_hi'], st['accent'], st['accent_dk'], aa=(lod >= 2))
            if lod >= 2:
                sgn = _sign(name,max(16,round(9*sc)))
                sx,sy = f.pt(st_s+32,-124.6,28.4)
                surf.blit(sgn,sgn.get_rect(midbottom=(round(sx),round(sy))))
        else:
            _box(surf, f, pa - 1.6, pb + 1.6, pn0 + 0.2, pn1 + 1.6, 18.0, 25.0,
                 IVORY, (236, 226, 210), STONE_SHADE, top=False)

        # ── front platform furniture (always after the train when drawn live) ─
        if lod >= 1:
            # glass wind shelter at ds -95..-53
            _poly(surf, (176, 208, 206),
                  _f_n0(f, S(-92.0), S(-56.0), -56.0, WALK_Z, 71.6), aa=False)
            _poly(surf, (204, 226, 222),
                  _f_n0(f, S(-92.0), S(-56.0), -56.0, 69.0, 71.4))
            if lod >= 2:
                _poly(surf, (198, 222, 220), _f_n0(f, S(-85.0), S(-78.0), -56.02, 61.6, 69.8))
                _poly(surf, (150, 186, 192),
                      _f_s1(f, S(-56.0), -55.4, -40.0, WALK_Z, 71.6), aa=False)
                _line(surf, (56, 96, 102), f.pt(S(-56.0), -55.0, 71.4), f.pt(S(-56.0), -40.0, 71.4), 1.6 * sc)
            mw = max(1.0, 1.4 * sc)
            for md in (-92.0, -80.0, -68.0, -56.0):
                _line(surf, (58, 96, 102), f.pt(S(md), -56.1, WALK_Z), f.pt(S(md), -56.1, 72.0), mw)
            _box(surf, f, S(-93.0), S(-55.0), -56.6, -55.0, 71.6, 73.4,
                 (106, 140, 142), (62, 100, 106), (48, 80, 88), aa=(lod >= 2))
            for pd in (-92.0, -56.0):
                _box(surf, f, S(pd) - 1.3, S(pd) + 1.3, -40.4, -37.4, WALK_Z, 75.2,
                     st['col'], st['col'], st['col_sh'], aa=(lod >= 2), top=False)
                _box(surf, f, S(pd) - 1.7, S(pd) + 1.7, -40.8, -37.0, 61.2, 63.0,
                     st['accent_hi'], st['col_collar'], _mix(st['col_collar'], PLUM, 0.35))
            rz0, rz1 = 74.8, 77.6
            ra_s, rb_s = S(-96.0), S(-52.0)
            _poly(surf, st['canopy_shadow'],
                  [f.pt(rb_s, -56.0, 71.6), f.pt(rb_s, -37.0, rz1 - 0.2), f.pt(rb_s, -37.0, rz1),
                   f.pt(rb_s, -56.0, rz0)], aa=aa)
            _poly(surf, st['canopy_roof'], _f_slope(f, ra_s, rb_s, -56.0, -37.0, rz0, rz1), aa=aa)
            _poly(surf, st['canopy_fascia'], _f_n0(f, ra_s, rb_s, -56.0, 71.4, rz0), aa=aa)
            _poly(surf, st['canopy_fascia_hi'], _f_n0(f, ra_s, rb_s, -56.05, rz0 - 0.7, rz0 + 0.02))
            if lod >= 2:
                _line(surf, st['canopy_frame'], f.pt(ra_s + 1.5, -55.0, rz0 + 0.5),
                      f.pt(ra_s + 1.5, -38.0, rz1 + 0.4), 1.0, aa=True)
                _line(surf, st['canopy_frame'], f.pt(rb_s - 1.5, -55.0, rz0 + 0.5),
                      f.pt(rb_s - 1.5, -38.0, rz1 + 0.4), 1.0, aa=True)
                _line(surf, st['canopy_band'], f.pt(ra_s + 8.0, -56.0, rz0 + 0.08),
                      f.pt(rb_s - 8.0, -56.0, rz0 + 0.08), max(1.0, 3.0 * sc))
            self._draw_bench(surf, f, sc, lod, S(-82.0), S(-62.0), -50.6, -45.2, -52.2, -50.6)

            for ds in self._FRONT_BENCH_DS:
                self._draw_bench(surf, f, sc, lod, S(ds - 10.0), S(ds + 10.0), -51.9, -45.2, -53.4, -51.9)
            for i, ds in enumerate(self._FRONT_PLANTER_DS):
                self._draw_planter(surf, f, sc, lod, S(ds - 10.0), S(ds + 10.0), -56.0, -49.2, seed=i + 5 + idx)
            for ds in self._FRONT_LAMP_DS:
                base = f.pt(S(ds), -56.0, WALK_Z)
                neck = f.pt(S(ds), -56.0, 74.6)
                tip = f.pt(S(ds), -52.6, 74.6)
                _line(surf, (64, 92, 100), base, neck, max(1.0, 1.5 * sc))
                _line(surf, (64, 92, 100), neck, tip, max(1.0, 1.3 * sc))
                _circle(surf, tip[0], tip[1] + 1.0 * sc, max(1.4, 2.2 * sc), (96, 102, 108), aa=(lod >= 2))
            for ds in (-156.0, 156.0):
                _box(surf, f, S(ds) - 1.4, S(ds) + 1.4, -56.6, -53.8, WALK_Z, 64.6,
                     CORAL_HI, CORAL, CORAL_DK, aa=(lod >= 2))
                _poly(surf, IVORY, _f_top(f, S(ds) - 1.4, S(ds) + 1.4, -56.6, -53.8, 65.4))

        # outer railing, open where the stairs descend (drawn last)
        self._draw_railing(surf, f, sc, lod, S(-PLAT_HALF + 3.0), S(PLAT_HALF - 3.0), -57.4,
                           [(S(10.0), S(54.0))])

    # ── Station dynamic overlays (lights, clock hands, passengers) ───────────

    def _hall_night_windows(self, surf, f, st_s, idx, sc, night_k, n0):
        if night_k <= 0.06:
            return
        k = night_k
        S = lambda ds: st_s + ds
        si = idx % 3
        if si == 2:
            kn0 = n0 + 8.0
            warm = _mix(TEAL_GLASS, COOL_GLASS_NIGHT, 0.9 * k)
            _poly(surf, warm, _f_n0(f, S(-107.0), S(-63.0), kn0, 8.6, 13.6))
            _poly(surf, _mix(warm, WARM_CORE, 0.55 * k), _f_n0(f, S(-104.0), S(-98.0), kn0, 10.0, 13.2))
            _poly(surf, _mix(warm, WARM_CORE, 0.40 * k), _f_n0(f, S(-92.0), S(-88.0), kn0, 10.0, 13.2))
            _poly(surf, _mix(warm, WARM_CORE, 0.40 * k), _f_n0(f, S(-80.0), S(-76.0), kn0, 10.0, 13.2))
            _poly(surf, _mix(warm, WARM_CORE, 0.40 * k), _f_n0(f, S(-70.0), S(-66.0), kn0, 10.0, 13.2))
            return
        if si == 0:
            for a_ds, b_ds in ((-120.0, -102.0), (-96.0, -78.0)):
                _poly(surf, _mix((60, 120, 132), (255, 216, 140), 0.85 * k),
                      _f_n0(f, S(a_ds + 1.2), S(b_ds - 1.2), n0, 6.0, 8.2))
                _poly(surf, _mix((94, 162, 170), COOL_GLASS_NIGHT, 0.88 * k),
                      _f_n0(f, S(a_ds + 1.2), S(b_ds - 1.2), n0, 8.2, 21.0))
                _poly(surf, _mix((150, 206, 206), WARM_CORE, 0.70 * k),
                      _f_n0(f, S(a_ds + 4.0), S(b_ds - 4.0), n0, 18.6, 20.4))
            _poly(surf, _mix((94, 162, 170), COOL_GLASS_NIGHT, 0.88 * k),
                  _f_n0(f, S(-65.0), S(-51.0), n0, 4.2, 18.4))
            _poly(surf, _mix((150, 206, 206), WARM_CORE, 0.70 * k),
                  _f_n0(f, S(-63.6), S(-52.4), n0, 15.6, 17.6))
        elif si == 1:
            for a_ds, b_ds in ((-118.0, -101.0), (-94.0, -77.0)):
                _poly(surf, _mix((66, 134, 144), COOL_GLASS_NIGHT, 0.88 * k),
                      _f_n0(f, S(a_ds + 1.0), S(b_ds - 1.0), n0, 8.0, 21.0))
                _poly(surf, _mix((88, 154, 162), WARM_CORE, 0.72 * k),
                      _f_n0(f, S(a_ds + 2.4), S(b_ds - 2.4), n0, 18.2, 20.8))
                _poly(surf, _mix((66, 134, 144), (255, 212, 134), 0.76 * k),
                      _f_n0(f, S((a_ds + b_ds) * 0.5 - 6.0), S((a_ds + b_ds) * 0.5 + 6.0), n0, 9.0, 20.6))
            _poly(surf, _mix((58, 120, 132), COOL_GLASS_NIGHT, 0.88 * k),
                  _f_n0(f, S(-66.0), S(-52.0), n0, 4.2, 18.6))
            _poly(surf, _mix((118, 170, 170), WARM_CORE, 0.68 * k),
                  _f_n0(f, S(-64.4), S(-53.6), n0, 15.4, 17.4))

    def _draw_pax(self,surf,f,st_s,people,sc,lod,t):
        if not lod:
            return
        bounds = surf.get_rect().inflate(40,72)
        for p in people:
            ds = p['ds']
            if p['walk']:
                phase = p['phase']+t*p['w']
                ds += p['amp']*math.sin(phase)
                forward = 1 if math.cos(phase)>=0 else -1
                axis = forward*f.sx/sc, forward*2*f.sy/sc
                gait = math.sin(ds*.58)
            else:
                # Waiting passengers look at the track from opposite platforms.
                side = -1 if p['n']>0 else 1
                axis = side*f.nx/sc, side*2*f.ny/sc
                gait = 0
            base = f.pt(st_s+ds,p['n'],WALK_Z)
            if bounds.collidepoint(base):
                person(surf,base,axis,sc*p['scale']*.79,gait,p['shirt'],p['skin'],p['hair'],p['pants'],p['bag'])

    def _station_super_dynamic(self, surf, f, idx, st_s, sc, lod, night_k, t):
        st = STYLES[idx % 3]
        S = lambda ds: st_s + ds

        # clock hands, glow, finial + pennant
        cx, cy = f.pt(S(CLOCK_DS), CLOCK_N, CLOCK_Z)
        R = max(2.2, CLOCK_R * sc)
        if night_k > 0.1:
            _blit_glow(surf, cx, cy, R * 2.5, night_k * 0.6, WARM_GLOW)
        if lod >= 1:
            if R >= 3.2:
                mins = self.minutes
                ha = (mins / 720.0) * 6.283185307
                ma = ((mins % 60.0) / 60.0) * 6.283185307
                _line(surf, (70, 60, 74), (cx, cy),
                      (cx + math.sin(ha) * R * 0.42, cy - math.cos(ha) * R * 0.42), max(1.0, R * 0.16))
                _line(surf, (70, 60, 74), (cx, cy),
                      (cx + math.sin(ma) * R * 0.62, cy - math.cos(ma) * R * 0.62), max(1.0, R * 0.10))
                _circle(surf, cx, cy, max(1.0, R * 0.12), st['accent_dk'], aa=False)
            else:
                _circle(surf, cx, cy, max(1.0, R * 0.28), (86, 74, 82), aa=False)
            # finial + fluttering pennant
            fx, fy = f.pt(S(CLOCK_DS), CLOCK_N, 118.9)
            _circle(surf, fx, fy, max(1.1, 1.8 * sc), st['accent_hi'], aa=True)
            fl = math.sin(t * 3.8 + idx * 1.7)
            fl2 = math.sin(t * 3.8 + idx * 1.7 + 1.0)
            top = f.pt(S(CLOCK_DS), CLOCK_N, 117.6)
            tip = f.pt(S(CLOCK_DS) + 7.4, CLOCK_N, 116.2 + fl * 1.0)
            low = f.pt(S(CLOCK_DS), CLOCK_N, 114.2)
            mid = f.pt(S(CLOCK_DS) + 3.4, CLOCK_N, 115.8 + fl2 * 0.8)
            _poly(surf, st['pennant'], [top, tip, mid, low], aa=True)

            # hanging canopy bulbs
            for dc in self._CANOPY_COLS:
                bx, by = f.pt(S(dc), 23.4, 83.8)
                if night_k > 0.1:
                    _blit_glow(surf, bx, by, 15.0 * sc + 4.0, night_k, WARM_GLOW)
                    _circle(surf, bx, by, max(1.3, 2.0 * sc), (255, 247, 212), aa=(lod >= 2))
                else:
                    _circle(surf, bx, by, max(1.1, 1.65 * sc), (255, 244, 214), aa=(lod >= 2))
        elif night_k > 0.12:
            # overview: a short row of warm station lanterns
            for dc in (-132.0, -28.0, 92.0):
                bx, by = f.pt(S(dc), 23.4, 83.8)
                _blit_glow(surf, bx, by, 17.0 * sc + 4.0, night_k, WARM_GLOW)
                _circle(surf, bx, by, max(1.3, 2.0 * sc), (255, 247, 212), aa=False)

        # station status lens
        state = self._station_state(idx)
        lx, ly = f.pt(S(54.0), 57.75, 75.4)
        lr = max(2.0, 2.4 * sc)
        if state == 'open':
            col, gcol, glow = (110, 224, 160), (140, 244, 190), True
        elif state == 'stop':
            col, gcol, glow = (252, 198, 88), WARM_GLOW, True
        elif state == 'arriving':
            blink = math.sin(t * 9.0 + idx * 1.3) > -0.2
            col = (255, 210, 102) if blink else (146, 122, 78)
            gcol, glow = WARM_GLOW, blink
        else:
            col, gcol, glow = (158, 164, 168), WARM_GLOW, False
        if glow and night_k > 0.08:
            _blit_glow(surf, lx, ly, 14.0 * sc + 4.0, night_k, gcol)
        _circle(surf, lx, ly, lr, col, aa=True)
        if lod >= 2 and lr >= 2.5:
            _circle(surf, lx - lr * 0.3, ly - lr * 0.3, lr * 0.34, (255, 250, 238), aa=False)

        # waiting passengers on the back platform
        self._draw_pax(surf, f, st_s, self._pax[idx], sc, lod, t)

    def _station_front_dynamic(self, surf, f, idx, st_s, sc, lod, night_k, t):
        if lod < 1:
            return
        for ds in self._FRONT_LAMP_DS:
            bx, by = f.pt(st_s + ds, -52.6, 73.6)
            if night_k > 0.1:
                _blit_glow(surf, bx, by, 18.0 * sc + 4.0, night_k, WARM_GLOW)
                _circle(surf, bx, by, max(1.4, 2.0 * sc), (255, 247, 212), aa=(lod >= 2))
            else:
                _circle(surf, bx, by, max(1.2, 1.8 * sc), (255, 244, 212), aa=(lod >= 2))
        # warm portal lanterns on the entrance pylons
        for ds in (18.0, 46.0):
            lx, ly = f.pt(st_s + ds, -124.6, 23.9)
            if night_k > 0.08:
                _blit_glow(surf, lx, ly, 13.0 * sc + 3.5, night_k, WARM_GLOW)
                _circle(surf, lx, ly, max(1.2, 1.7 * sc), (255, 247, 212), aa=(lod >= 2))
            else:
                _circle(surf, lx, ly, max(1.1, 1.5 * sc), (255, 244, 212), aa=(lod >= 2))
        self._draw_pax(surf, f, st_s, self._pax_front[idx], sc, lod, t)

    # ── Train ───────────────────────────────────────────────────────────────

    _WIN_SPANS = ((-40.0, -28.6), (-13.6, -1.6), (1.6, 13.6), (28.6, 40.0))
    _DOOR_SPANS = ((-25.0, -16.0), (16.0, 25.0))

    def _draw_car_static(self, surf, f, sc, lod, nk, cs, role, outer_hd):
        """Static part of one car (cached); doors + beacon are drawn live."""
        s0 = cs - CAR_L * 0.5
        s1 = cs + CAR_L * 0.5
        W = TRAIN_HW
        aa = lod >= 1
        has_nose = outer_hd != 0.0
        hd = 1.0 if outer_hd > 0 else -1.0
        visible_front = outer_hd > 0.0
        outer_sgn = 1.0 if outer_hd > 0 else -1.0

        glass = _mix(TR_GLASS, COOL_GLASS_NIGHT, 0.90 * nk)
        glass_lo = _mul(glass, 0.78)
        glass_hi = _mix(TR_GLASS_HI, (255, 232, 168), 0.85 * nk)

        # soft contact shade on the track bed under the car
        if lod >= 2:
            _poly(surf, (152, 132, 118), _f_top(f, s0 - 0.5, s1 + 0.5, -12.6, 12.6, SLEEPER_Z + 0.12))

        # undercarriage / bogies / wheels
        if lod == 0:
            _poly(surf, (76, 72, 88), _f_n0(f, s0 + 3.0, s1 - 3.0, -12.0, 59.0, BODY_Z0))
        else:
            _poly(surf, (72, 70, 86), _f_n0(f, s0 + 2.0, s1 - 2.0, -12.4, 59.2, BODY_Z0))
            _poly(surf, (56, 54, 72), _f_s1(f, s1 - 2.0, -12.4, 12.4, 59.2, BODY_Z0))
            for bs in (cs - 27.0, cs + 27.0):
                if lod >= 2:
                    _poly(surf, (54, 54, 70), _f_n0(f, bs - 8.2, bs + 8.2, -13.5, 58.8, 61.4))
                    _line(surf, (104, 104, 122), f.pt(bs - 7.4, -13.52, 61.0), f.pt(bs + 7.4, -13.52, 61.0), 1)
                    for ws in (bs - 4.8, bs + 4.8):
                        wx_, wy_ = f.pt(ws, -13.6, 59.6)
                        _circle(surf, wx_, wy_, max(1.5, 2.35 * sc), (42, 42, 58), aa=True)
                        _circle(surf, wx_, wy_, max(0.8, 1.05 * sc), (148, 150, 164), aa=False)
                else:
                    _poly(surf, (54, 54, 70), _f_n0(f, bs - 8.0, bs + 8.0, -13.4, 58.8, 61.2))

        # ── near side body (n = -W) ────────────────────────────────────────
        _poly(surf, TR_IVORY, _f_n0(f, s0, s1, -W, BODY_Z0, BODY_Z1), aa=aa)
        _poly(surf, TR_SKIRT, _f_n0(f, s0, s1, -W, BODY_Z0, 62.4))
        _poly(surf, TR_SAFFRON, _f_n0(f, s0, s1, -W, 62.4, 73.0))
        _poly(surf, TR_SAFFRON_HI, _f_n0(f, s0, s1, -W, 72.15, 73.0))
        _poly(surf, TR_CORAL, _f_n0(f, s0, s1, -W, 73.0, 74.2))
        _poly(surf, TR_SAFFRON, _f_n0(f, s0, s1, -W, 88.7, BODY_Z1))

        # windows
        if lod == 0:
            for a_ds, b_ds in ((-39.0, -15.0), (15.0, 39.0)):
                _poly(surf, glass, _f_n0(f, cs + a_ds, cs + b_ds, -W, 76.8, 85.0))
        else:
            for wi, (a_ds, b_ds) in enumerate(self._WIN_SPANS):
                a, b = cs + a_ds, cs + b_ds
                _poly(surf, glass, _f_n0(f, a, b, -W, 76.2, 85.4))
                _poly(surf, glass_lo, _f_n0(f, a, b, -W, 76.2, 77.5))
                if lod >= 2:
                    wd = b_ds - a_ds
                    _poly(surf, glass_hi, _f_n0(f, a + wd * 0.15, a + wd * 0.42, -W, 82.4, 84.6))
                    _poly(surf, _mix(glass, glass_hi, 0.55),
                          [f.pt(a + wd * 0.56, -W, 84.9), f.pt(a + wd * 0.72, -W, 84.9),
                           f.pt(a + wd * 0.50, -W, 78.6), f.pt(a + wd * 0.34, -W, 78.6)])
                    pygame.draw.lines(surf, (104, 102, 116), True,
                                      _f_n0(f, a - 0.55, b + 0.55, -W, 75.65, 85.95), 1)
                    if wi in (0, 3):
                        # seated passenger silhouette
                        sil = _mix(glass, (22, 30, 44), 0.5)
                        hx, hy = f.pt((a + b) * 0.5 - 1.6, -W, 80.2)
                        _circle(surf, hx, hy, max(1.2, 1.6 * sc), sil, aa=False)
                        _poly(surf, sil, _f_n0(f, (a + b) * 0.5 - 4.2, (a + b) * 0.5 + 1.2, -W, 76.3, 78.9))
                else:
                    _poly(surf, glass_hi, _f_n0(f, a + 1.4, b - 3.2, -W, 83.2, 84.6))

        # (doors + LED bars + beacon are drawn live in _draw_car_dynamic)

        # body seam lines + livery roundel
        if lod >= 2:
            for sd in (cs - 9.0, cs + 9.0):
                _line(surf, (228, 218, 206), f.pt(sd, -W, 74.6), f.pt(sd, -W, 89.0), 1)
            for rr_ds in (-34.5, 34.5):
                rx, ry = f.pt(cs + rr_ds, -W, 70.2)
                _circle(surf, rx, ry, max(1.6, 2.3 * sc), TR_CORAL, aa=True)
                _circle(surf, rx, ry, max(0.7, 1.0 * sc), TR_IVORY, aa=False)

        # ── flat end face at s1 (inner ends only; visible cab ends use the nose)
        if not (has_nose and visible_front):
            _poly(surf, TR_IVORY_SH, _f_s1(f, s1, -W, W, BODY_Z0, BODY_Z1), aa=aa)
            _poly(surf, TR_SKIRT, _f_s1(f, s1, -W, W, BODY_Z0, 62.4))
            _poly(surf, TR_SAFFRON_SH, _f_s1(f, s1, -W, W, 62.4, 73.0))
            _poly(surf, CORAL_DK, _f_s1(f, s1, -W, W, 73.0, 74.2))
            _poly(surf, TR_SAFFRON_SH, _f_s1(f, s1, -W, W, 88.7, BODY_Z1))
            if lod >= 1:
                _poly(surf, (84, 86, 102), _f_s1(f, s1 + 0.02, -4.8, 4.8, 63.4, 86.2))
                _poly(surf, _mix(TR_GLASS, COOL_GLASS_NIGHT, 0.55 * nk),
                      _f_s1(f, s1 + 0.04, -3.2, 3.2, 74.6, 82.4))
                _line(surf, (50, 74, 86), f.pt(s1 + 0.05, 0.0, 63.8), f.pt(s1 + 0.05, 0.0, 86.0), 1)
            for mn in (-10.6, 10.6):
                ex, ey = f.pt(s1 + 0.06, mn, 67.4)
                _circle(surf, ex, ey, max(1.2, 1.8 * sc), (188, 106, 94) if lod >= 1 else (168, 96, 88), aa=aa)

        # ── roof ───────────────────────────────────────────────────────────
        _poly(surf, TR_ROOF, _f_top(f, s0, s1, -W, W, BODY_Z1), aa=aa)
        _poly(surf, (226, 216, 204), _f_n0(f, s0 + 1.5, s1 - 1.5, -12.6, BODY_Z1, ROOF_Z))
        _poly(surf, (188, 182, 198), _f_s1(f, s1 - 1.5, -12.6, 12.6, BODY_Z1, ROOF_Z))
        _poly(surf, (250, 243, 232), _f_top(f, s0 + 1.5, s1 - 1.5, -12.6, 12.6, ROOF_Z), aa=aa)
        _poly(surf, TR_CORAL, _f_top(f, s0 + 4.0, s1 - 4.0, -1.7, 1.7, ROOF_Z + 0.02))
        if lod >= 1:
            if role == 'mid':
                pod_centers = (cs - 16.0, cs + 16.0)
            else:
                pod_centers = (cs - outer_sgn * 15.0,)
            for pc in pod_centers:
                _box(surf, f, pc - 7.4, pc + 7.4, -6.6, 6.6, ROOF_Z, ROOF_Z + 2.9,
                     (244, 237, 226), (220, 212, 202), (180, 174, 190), aa=(lod >= 2))
                if lod >= 2:
                    for vn in (-3.2, 0.0, 3.2):
                        _line(surf, (200, 192, 186), f.pt(pc - 5.8, vn, ROOF_Z + 2.94),
                              f.pt(pc + 5.8, vn, ROOF_Z + 2.94), 1)
            if lod >= 2 and has_nose:
                an_s = cs + outer_sgn * 27.0
                _line(surf, (92, 92, 106), f.pt(an_s, 7.0, ROOF_Z), f.pt(an_s, 7.0, ROOF_Z + 6.2),
                      max(1.0, 1.2 * sc))
                ax, ay = f.pt(an_s, 7.0, ROOF_Z + 6.3)
                _circle(surf, ax, ay, max(1.0, 1.2 * sc), TR_CORAL, aa=False)

        # ── cab nose (reversible end) ──────────────────────────────────────
        if has_nose:
            s_end = s1 if hd > 0 else s0
            N = CAR_NOSE
            n_tip = W - 4.3

            def ns(u):
                return s_end + hd * u

            # side profile plane
            _poly(surf, TR_IVORY, [f.pt(ns(0.0), -W, BODY_Z0), f.pt(ns(N), -n_tip, 64.0),
                                   f.pt(ns(N), -n_tip, 82.5), f.pt(ns(0.0), -W, BODY_Z1)], aa=aa)
            _poly(surf, TR_SAFFRON, [f.pt(ns(0.0), -W, 62.4), f.pt(ns(N), -n_tip, 66.2),
                                     f.pt(ns(N), -n_tip, 72.2), f.pt(ns(0.0), -W, 73.0)])
            _poly(surf, TR_SKIRT, [f.pt(ns(0.0), -W, BODY_Z0), f.pt(ns(N), -n_tip, 64.0),
                                   f.pt(ns(N), -n_tip, 66.2), f.pt(ns(0.0), -W, 62.4)])
            _poly(surf, TR_CORAL, [f.pt(ns(0.0), -W, 73.0), f.pt(ns(N), -n_tip, 72.2),
                                   f.pt(ns(N), -n_tip, 73.4), f.pt(ns(0.0), -W, 74.2)])
            _poly(surf, TR_SAFFRON, [f.pt(ns(0.0), -W, 88.7), f.pt(ns(0.0), -W, BODY_Z1),
                                     f.pt(ns(N * 0.5), -W + 4.3 * 0.5, 90.5 - 4.0),
                                     f.pt(ns(N * 0.5), -W + 4.3 * 0.5, 88.0)])

            # hood top
            _poly(surf, TR_IVORY, [f.pt(ns(0.0), -W + 0.3, BODY_Z1), f.pt(ns(0.0), W - 0.3, BODY_Z1),
                                   f.pt(ns(N), n_tip - 0.4, 82.5), f.pt(ns(N), -n_tip + 0.4, 82.5)], aa=aa)
            u0, u1 = 1.2, 8.3
            wu0, wu1 = 13.6, 8.6
            z_u = lambda u: BODY_Z1 - 8.0 * (u / N) + 0.28
            ws_col = _mix(TR_GLASS, COOL_GLASS_NIGHT, 0.82 * nk)
            _poly(surf, ws_col, [f.pt(ns(u0), -wu0, z_u(u0)), f.pt(ns(u0), wu0, z_u(u0)),
                                 f.pt(ns(u1), wu1, z_u(u1)), f.pt(ns(u1), -wu1, z_u(u1))], aa=aa)
            _poly(surf, _mix(ws_col, TR_GLASS_HI, 0.55),
                  [f.pt(ns(u0 + 0.9), -9.8, z_u(u0 + 0.9) + 0.06), f.pt(ns(u0 + 1.5), -5.6, z_u(u0 + 1.5) + 0.06),
                   f.pt(ns(u0 + 3.6), -3.8, z_u(u0 + 3.6) + 0.06), f.pt(ns(u0 + 2.6), -8.6, z_u(u0 + 2.6) + 0.06)])
            # destination LED strip above windshield
            _poly(surf, (52, 66, 80), [f.pt(ns(0.35), -5.8, z_u(0.35) + 0.12), f.pt(ns(0.35), 5.8, z_u(0.35) + 0.12),
                                       f.pt(ns(0.95), 5.2, z_u(0.95) + 0.12), f.pt(ns(0.95), -5.2, z_u(0.95) + 0.12)])
            _poly(surf, (255, 198, 92), [f.pt(ns(0.45), -4.8, z_u(0.45) + 0.15), f.pt(ns(0.45), 4.8, z_u(0.45) + 0.15),
                                         f.pt(ns(0.85), 4.4, z_u(0.85) + 0.15), f.pt(ns(0.85), -4.4, z_u(0.85) + 0.15)])

            # camera-visible front face at the nose tip
            if visible_front:
                s_tip = ns(N)
                _poly(surf, (248, 241, 228), _f_s1(f, s_tip, -n_tip, n_tip, 63.6, 82.5), aa=aa)
                _poly(surf, TR_SKIRT, _f_s1(f, s_tip + 0.02, -n_tip, n_tip, 63.6, 66.2))
                _poly(surf, TR_SAFFRON, _f_s1(f, s_tip + 0.02, -n_tip, n_tip, 66.2, 72.4))
                _poly(surf, TR_SAFFRON_HI, _f_s1(f, s_tip + 0.03, -n_tip, n_tip, 71.6, 72.4))
                _poly(surf, TR_CORAL, _f_s1(f, s_tip + 0.03, -n_tip, n_tip, 72.4, 73.5))
                _poly(surf, ws_col, _f_s1(f, s_tip + 0.04, -9.4, 9.4, 74.4, 81.4), aa=aa)
                _poly(surf, _mix(ws_col, TR_GLASS_HI, 0.5),
                      _f_s1(f, s_tip + 0.05, -7.6, -2.6, 78.6, 80.6))
                _line(surf, (56, 80, 94), f.pt(s_tip + 0.06, 0.0, 74.4), f.pt(s_tip + 0.06, 0.0, 81.4),
                      max(1.0, 1.1 * sc))
                _poly(surf, (236, 228, 216), _f_s1(f, s_tip + 0.06, -10.8, 10.8, 81.6, 82.9))
                if role == 'lead':
                    lamp_ring, lamp_core = (255, 214, 120), WARM_CORE
                else:
                    lamp_ring, lamp_core = (236, 92, 84), (255, 152, 134)
                for ln in (-7.4, 7.4):
                    lx, ly = f.pt(s_tip + 0.08, ln, 69.8)
                    _circle(surf, lx, ly, max(1.7, 2.9 * sc), (86, 72, 82), aa=aa)
                    _circle(surf, lx, ly, max(1.25, 2.25 * sc), lamp_ring, aa=aa)
                    _circle(surf, lx, ly, max(0.8, 1.35 * sc), lamp_core, aa=False)
                _poly(surf, (76, 74, 92), _f_s1(f, s_tip + 0.1, -3.0, 3.0, 63.8, 67.2))
                _poly(surf, (118, 116, 134), _f_s1(f, s_tip + 0.12, -2.0, 2.0, 65.0, 66.2))

            # side lamp on the nose profile (cab light visible in both headings)
            lx, ly = f.pt(ns(N * 0.80), -W + 4.3 * 0.80, 69.4)
            lamp_col = (255, 236, 176) if role == 'lead' else (244, 106, 92)
            _circle(surf, lx, ly, max(1.4, 2.1 * sc), lamp_col, aa=aa)
            if lod >= 2:
                _circle(surf, lx, ly, max(0.7, 1.0 * sc), (255, 250, 232), aa=False)

    def _car_layer(self, sc, lod, nb, role, outer_sign, frame):
        bearing = round(math.atan2(frame.sy*2,frame.sx)*96)
        key = (bearing,lod,nb,role,outer_sign)
        if key in self._car_cache:
            return self._car_cache[key]
        sx,sy = sc*math.cos(bearing/96),sc*math.sin(bearing/96)*.5
        nx,ny = sy*2,sx*.5
        d_half = 53.0 if outer_sign != 0 else 44.0
        n_half = 17.0
        x_min = -(d_half * sx + n_half * nx) - 6.0
        x_max = (d_half * sx + n_half * nx) + 6.0
        y_min = -(d_half * sy + n_half * ny + 101.0 * sc) - 6.0
        y_max = (d_half * sy + n_half * ny - 56.0 * sc) + 6.0
        w = max(4, int(math.ceil(x_max - x_min)) + 2)
        h = max(4, int(math.ceil(y_max - y_min)) + 2)
        aa = 2
        c_surf = pygame.Surface((w*aa,h*aa),pygame.SRCALPHA)
        fl = _Frame(-x_min*aa,-y_min*aa,sx*aa,sy*aa,nx*aa,-ny*aa,sc*aa)
        nk = (0.0,.38,.92)[nb]
        self._draw_car_static(c_surf,fl,sc*aa,lod,nk,0.0,role,float(outer_sign))
        ent = pygame.transform.smoothscale(c_surf,(w,h)), x_min,y_min
        if len(self._car_cache)>=12:
            self._car_cache.pop(next(iter(self._car_cache)))
        self._car_cache[key] = ent
        return ent

    def _draw_car_dynamic(self, surf, f, sc, lod, cs, role, outer_hd, door_open, t, night_k):
        """Live car parts: sliding doors, LED bars, roof beacon."""
        W = TRAIN_HW
        outer_sgn = 1.0 if outer_hd > 0 else -1.0
        if lod == 0:
            for a_ds, b_ds in self._DOOR_SPANS:
                _poly(surf, TR_DOOR, _f_n0(f, cs + a_ds, cs + b_ds, -W, 64.2, 88.2))
            return
        interior = _mix((40, 54, 70), (255, 190, 98), 0.95 * night_k)
        for a_ds, b_ds in self._DOOR_SPANS:
            a, b = cs + a_ds, cs + b_ds
            dc = (a + b) * 0.5
            _poly(surf, (214, 204, 198), _f_n0(f, a - 0.9, b + 0.9, -W, 63.3, 89.0))
            if door_open > 0.02:
                ow = 8.1 * door_open
                _poly(surf, interior, _f_n0(f, dc - ow * 0.5, dc + ow * 0.5, -W, 64.0, 88.2))
                if lod >= 2:
                    _poly(surf, _mix(interior, (92, 104, 112), 0.5),
                          _f_n0(f, dc - ow * 0.5, dc + ow * 0.5, -W, 85.6, 88.2))
            leaf_w = 4.05 * max(0.0, 1.0 - door_open)
            if leaf_w > 0.25:
                for la, lb in ((a + 0.3, a + 0.3 + leaf_w), (b - 0.3 - leaf_w, b - 0.3)):
                    _poly(surf, TR_DOOR, _f_n0(f, la, lb, -W, 64.0, 88.2))
                    _poly(surf, _mix(TR_DOOR_HI, COOL_GLASS_NIGHT, 0.82 * night_k),
                          _f_n0(f, la + 0.42, lb - 0.42, -W, 76.4, 85.0))
                    _poly(surf, TR_CORAL, _f_n0(f, la, lb, -W, 69.2, 70.6))
            if lod >= 2 and door_open < 0.08:
                _line(surf, (46, 80, 92), f.pt(dc, -W, 64.2), f.pt(dc, -W, 88.2), max(1.0, 1.1 * sc))
            # LED bar above the door: coral closed, amber moving, jade open
            if door_open > 0.55:
                led = (122, 232, 166)
            elif door_open > 0.05:
                led = (255, 206, 96)
            else:
                led = (238, 112, 92)
            _poly(surf, (72, 72, 86), _f_n0(f, dc - 2.9, dc + 2.9, -W, 88.9, 90.15))
            _poly(surf, led, _f_n0(f, dc - 2.2, dc + 2.2, -W, 89.15, 89.9))
            if lod >= 2 and night_k > 0.15:
                lx, ly = f.pt(dc, -W, 89.5)
                _blit_glow(surf, lx, ly, 7.0 * sc + 2.5, night_k * 0.8,
                           WARM_GLOW if door_open <= 0.55 else (150, 240, 190))
        if role == 'lead':
            bx, by = f.pt(cs - outer_sgn * 26.0, 4.6, ROOF_Z + 0.9)
            on = math.sin(t * 5.2) > -0.25
            _circle(surf, bx, by, max(1.3, 1.8 * sc),
                    (255, 198, 86) if on else (156, 118, 74), aa=(lod >= 2))
            if on and night_k > 0.12:
                _blit_glow(surf, bx, by, 10.0 * sc + 3.0, night_k * 0.85, WARM_GLOW)

    def _draw_train(self, surf, f, sc, lod, night_k, s_lo, s_hi):
        pos = self.position
        d = 1 if self.direction >= 0 else -1
        door_open = self._door_open
        t = self._time

        cars = [
            (pos - d * CAR_STEP, 'tail', -float(d)),
            (pos, 'mid', 0.0),
            (pos + d * CAR_STEP, 'lead', float(d)),
        ]

        # bellows between cars
        for mid_gap in (pos - d * CAR_STEP * 0.5, pos + d * CAR_STEP * 0.5):
            if mid_gap + 8.0 < s_lo or mid_gap - 8.0 > s_hi:
                continue
            ga, gb = mid_gap - CAR_GAP * 0.5, mid_gap + CAR_GAP * 0.5
            if lod == 0:
                _poly(surf, (84, 78, 94), _f_n0(f, ga, gb, -12.4, 63.6, 86.0))
            else:
                _poly(surf, (86, 78, 92), _f_n0(f, ga, gb, -12.4, 63.6, 86.2), aa=(lod >= 2))
                _poly(surf, (82, 74, 88), _f_top(f, ga, gb, -12.4, 12.4, 86.2))
                _poly(surf, (62, 56, 74), _f_s1(f, gb, -12.4, 12.4, 63.6, 86.2))
                if lod >= 2:
                    for off in (-2.0, 0.0, 2.0):
                        _line(surf, (58, 52, 70), f.pt(mid_gap + off, -12.42, 64.6),
                              f.pt(mid_gap + off, -12.42, 85.4), 1)
                _poly(surf, (64, 60, 78), _f_n0(f, ga, gb, -4.0, 59.6, 63.2))

        # cars back-to-front (ascending s): cached static body + live doors/beacon
        nb = 0 if night_k < 0.15 else (1 if night_k < 0.6 else 2)
        for cs, role, outer_hd in sorted(cars, key=lambda c: c[0]):
            if cs + 58.0 < s_lo or cs - 58.0 > s_hi:
                continue
            frame = f.tangent(cs)
            o_sign = 1 if outer_hd > 0 else (-1 if outer_hd < 0 else 0)
            c_surf, cx_min, cy_min = self._car_layer(sc, lod, nb, role, o_sign, frame)
            cx, cy = f.pt(cs, 0.0, 0.0)
            bx_ = int(round(cx + cx_min))
            by_ = int(round(cy + cy_min))
            surf.blit(c_surf, (bx_, by_))
            self._draw_car_dynamic(surf, frame, sc, lod, cs, role, outer_hd, door_open, t, night_k)

        # ── head / tail light glows + headlight beams ──────────────────────
        if lod >= 1:
            s_head = pos + d * TRAIN_HALF
            s_rear = pos - d * TRAIN_HALF
            if d > 0:
                if night_k > 0.08:
                    for ln in (-7.4, 7.4):
                        lx, ly = f.pt(s_head + 0.1, ln, 69.8)
                        _blit_glow(surf, lx, ly, 19.0 * sc + 5.0, night_k, WARM_GLOW)
                        _circle(surf, lx, ly, max(1.1, 1.7 * sc), (255, 248, 214), aa=(lod >= 2))
                if night_k > 0.12:
                    head = f.tangent(s_head)
                    ang = math.atan2(head.sy,head.sx)
                    ox, oy = f.pt(s_head + 1.0, 0.0, 68.6)
                    reach = 150.0 * sc
                    _blit_track_beam(surf, ox + math.cos(ang) * reach * 0.5,
                                     oy + math.sin(ang) * reach * 0.5, reach, ang, night_k * 0.95)
                if night_k > 0.14:
                    # rear marker peeking on the hidden (up-left) tail
                    rx, ry = f.pt(s_rear + 1.0, -8.4, 68.2)
                    _blit_glow(surf, rx, ry, 8.0 * sc + 3.0, night_k * 0.7, (255, 110, 92))
            else:
                if night_k > 0.08:
                    lx, ly = f.pt(s_head + 0.6, -11.2, 69.4)
                    _blit_glow(surf, lx, ly, 18.0 * sc + 5.0, night_k, WARM_GLOW)
                    _circle(surf, lx, ly, max(1.1, 1.7 * sc), (255, 248, 214), aa=(lod >= 2))
                    for ln in (-7.4, 7.4):
                        rx, ry = f.pt(s_rear + 0.1, ln, 69.8)
                        _blit_glow(surf, rx, ry, 12.0 * sc + 4.0, night_k * 0.9, (255, 112, 92))
                if night_k > 0.12:
                    head = f.tangent(s_head)
                    ang = math.atan2(-head.sy,-head.sx)
                    ox, oy = f.pt(s_head - 1.0, -6.0, 68.6)
                    reach = 145.0 * sc
                    _blit_track_beam(surf, ox + math.cos(ang) * reach * 0.5,
                                     oy + math.sin(ang) * reach * 0.5, reach, ang, night_k * 0.95)
        elif night_k > 0.12:
            # overview: compact headlight / tail glows keep the shuttle readable
            hx, hy = f.pt(pos + d * TRAIN_HALF, -4.0, 68.6)
            _blit_glow(surf, hx, hy, 17.0 * sc + 5.0, night_k, WARM_GLOW)
            _circle(surf, hx, hy, max(1.2, 2.0 * sc), (255, 246, 208), aa=False)
            if d < 0:
                rx, ry = f.pt(pos - d * TRAIN_HALF, -4.0, 68.6)
                _blit_glow(surf, rx, ry, 13.0 * sc + 4.0, night_k * 0.9, (255, 112, 92))

    # ── Station layer cache (static geometry keyed by quantised zoom) ───────

    def _station_layer(self, idx, layer, st_s, name, f, sc, lod):
        zk = int(round(sc * 1000.0))
        key = (idx, layer, zk, lod)
        if key in self._cache:
            return self._cache[key]
        sx, sy = abs(f.sx), abs(f.sy)
        nx, ny = abs(f.nx), abs(f.ny)
        if layer == 'under':
            d_half, n_pos, n_neg, z_top, extra = 174.0, 132.0, 68.0, 36.0, 12.0
        elif layer == 'super':
            d_half, n_pos, n_neg, z_top, extra = 164.0, 72.0, 62.0, 136.0, 12.0
        else:
            d_half, n_pos, n_neg, z_top, extra = 184.0, 64.0, 136.0, 64.0, 76.0
        x_min = -(d_half * sx + n_neg * nx) - extra
        x_max = (d_half * sx + n_pos * nx) + extra
        y_min = -(d_half * sy + n_pos * ny + z_top * sc) - extra - 4.0
        y_max = (d_half * sy + n_neg * ny) + 6.0 * sc + extra
        w = max(4, int(math.ceil(x_max - x_min)) + 2)
        h = max(4, int(math.ceil(y_max - y_min)) + 2)
        aa = 2 if sc < 1.7 else 1
        surf = pygame.Surface((w*aa,h*aa),pygame.SRCALPHA)
        fl = _Frame((-x_min-f.sx*st_s)*aa,(-y_min-f.sy*st_s)*aa,
                    f.sx*aa,f.sy*aa,f.nx*aa,f.ny*aa,f.sc*aa)
        sc *= aa
        if layer == 'under':
            self._draw_station_under(surf, fl, idx, st_s, name, sc, lod)
        elif layer == 'super':
            self._draw_station_super(surf, fl, idx, st_s, sc, lod)
        else:
            self._draw_station_front(surf, fl, idx, st_s, name, sc, lod)
        if aa>1:
            surf = pygame.transform.smoothscale(surf,(w,h))
        self._cache[key] = surf,x_min,y_min
        return self._cache[key]

    @staticmethod
    def _station_visible(f, st_s, sc, W, H):
        cx, cy = f.pt(st_s, 0.0, 0.0)
        hw = 275.0 * sc + 86.0
        top = 258.0 * sc + 40.0
        bot = 152.0 * sc + 40.0
        return not (cx + hw < 0.0 or cx - hw > W or cy - top > H or cy + bot < 0.0)

    # ── Main draw ───────────────────────────────────────────────────────────

    def draw(self,screen,cam,light):
        sc = cam.zoom
        if self._scale != sc:
            self._cache.clear()
            self._car_cache.clear()
            self._deck_key = self._deck = None
            self._scale = sc
        w,h = screen.get_size()
        ox,oy = cam.world_to_screen(0,0)
        f = _RouteFrame(self.path,ox,oy,sc)
        # The route always increases in both projected axes. Cull using the
        # sampled centreline instead of a straight line between the terminals.
        margin = 310+75/sc
        i = max(bisect_left(self.xs,-ox/sc-margin),bisect_left(self.ys,-oy/sc-margin))
        j = min(bisect_right(self.xs,(w-ox)/sc+margin),bisect_right(self.ys,(h-oy)/sc+margin))
        if i>j or j==0 or i==len(self.xs):
            self._deck = self._deck_key = None
            self._cache.clear()
            return
        lo = self.path.stations[i-1] if i else -TRACK_EXT
        hi = self.path.stations[j] if j<len(self.xs) else self.total+TRACK_EXT
        lod = 0 if sc<.24 else 1 if sc<.48 else 2
        visible = []
        for idx,(_,_,name) in enumerate(self.stations):
            s = self._stop_s[idx]
            if self._station_visible(f,s,sc,w,h):
                visible.append((idx,s,name,f.tangent(s)))
        for key in tuple(self._cache):
            if not any(st[0]==key[0] for st in visible):
                del self._cache[key]

        def stations(layer):
            for idx,s,name,frame in visible:
                pic,x0,y0 = self._station_layer(idx,layer,s,name,frame,sc,lod)
                x,y = frame.pt(s)
                screen.blit(pic,(round(x+x0),round(y+y0)))
                if layer=='super':
                    self._station_super_dynamic(screen,frame,idx,s,sc,lod,light,self._time)
                elif layer=='front':
                    self._station_front_dynamic(screen,frame,idx,s,sc,lod,light,self._time)

        stations('under')
        # Leave a small apron around the viewport. A tracking shot only shifts
        # the viaduct until the camera exhausts that apron, not once per pixel.
        key = w,h,round(light*5)
        if self._deck_key==key:
            dx,dy = round(ox-self._deck_x),round(oy-self._deck_y)
        else:
            dx = dy = 0
        if self._deck_key!=key or abs(dx)>68 or abs(dy)>68:
            a,b = f.pt(lo)
            c,d = f.pt(hi)
            bounds = screen.get_rect().inflate(140,140)
            rect = pygame.Rect(a-37*sc-6,b-112*sc-6,c-a+74*sc+14,d-b+136*sc+14).clip(bounds)
            self._deck_key = key
            self._deck_x,self._deck_y = ox,oy
            dx = dy = 0
            self._deck = None
            if rect.w and rect.h:
                surface = pygame.Surface(rect.size,pygame.SRCALPHA)
                base = _RouteFrame(self.path,ox-rect.x,oy-rect.y,sc)
                self._draw_viaduct(surface,base,sc,lod,lo,hi,key[-1]/5)
                self._deck = surface,rect
        if self._deck:
            surface,rect = self._deck
            screen.blit(surface,(rect.x+dx,rect.y+dy))
        stations('super')
        if lo-TRAIN_HALF <= self.position <= hi+TRAIN_HALF:
            self._draw_train(screen,f,sc,lod,light,lo,hi)
        stations('front')
