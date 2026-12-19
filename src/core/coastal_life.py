"""CoastalLife — lightweight animated coastal life for the isometric miniature.

Public surface (owned by app integration):
    life = CoastalLife(city)
    life.update(dt_seconds)
    life.draw_ocean(screen, cam, atmo)   # layer over the sea / terrain
    life.draw_sky(screen, cam, atmo)     # layer above the city (gulls, aircraft, clouds)

    life.ships   list[dict]   'x', 'y' (projected ground), 'ang' (radians), 'kind', ...
    life.planes  list[dict]   'x', 'y' (projected ground), 'ang', 'alt', 'kind', ...
    life.heli    dict         'x', 'y', 'ang', 'alt', ...
    life.birds   list[dict]   'x', 'y', 'ang', 'alt', ...
    life.clouds  list[dict]
    life.whale   dict         'x', 'y', 'phase', 'cycle', 'z', 'pitch', 'spout', ...

Everything is simulated from ``city['seed']`` with a private RNG, moves
continuously (no teleports, rounded turn-arounds at the lane ends) and stays
close to the lanes in ``city['sea_lanes']``.  Lane 0 belongs to the whale,
every other lane carries one vessel.
"""

import math
import random

from src.core.aviation import Airport
from src.renderer.coastal_art import (
    CoastalArtist, ACCENTS, SAIL, SAIL_PALE, SAIL_WARM,
)

# ── vessel catalogue ────────────────────────────────────────────────────────
# kind: (length, beam, hull height, cruise speed [projected units/s], turn radius, wake half-width, wake life, wake spacing)
_SHIP_DIMS = {
    'ferry':    (252.0, 62.0, 26.0, 88.0, 48.0, 8.2, 3.6, 9.0),
    'cargo':    (360.0, 92.0, 36.0, 66.0, 64.0, 11.5, 4.2, 10.0),
    'sailboat': (196.0, 46.0, 20.0, 58.0, 40.0, 6.2, 3.4, 8.0),
    'launch':   (118.0, 34.0, 15.0, 128.0, 32.0, 6.4, 2.4, 12.0),
}
_SHIP_KINDS = ('ferry', 'cargo', 'sailboat', 'launch', 'ferry', 'sailboat',
               'cargo', 'ferry', 'launch', 'sailboat', 'cargo', 'ferry')
_SHIP_STARTS = (0.30, 0.68, 0.46, 0.22, 0.74, 0.38, 0.58, 0.26, 0.50, 0.66, 0.34, 0.44)

# ── whale choreography ──────────────────────────────────────────────────────
_WHALE_CYCLE = (('cruise', 3.4), ('breach', 3.4), ('dive', 2.6), ('silent', 4.6))
_WHALE_PERIOD = sum(d for _, d in _WHALE_CYCLE)
_WHALE_START = 1.65  # starts mid-spout → visible plume immediately, breach ~1.7 s in


def _clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def _wrap(a):
    while a > math.pi:
        a -= math.tau
    while a < -math.pi:
        a += math.tau
    return a


def _smooth(t):
    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    return t * t * (3.0 - 2.0 * t)


class _LanePath:
    """Closed capsule loop around a sea lane.

    Two straights run parallel to the lane (offset ±r so outbound and return
    traffic stay close to the given line, never touching land) and are joined
    by two gentle semicircular turn-arounds that extend slightly beyond the
    endpoints.  Path length is measured in projected world units.
    """

    __slots__ = ('x0', 'y0', 'x1', 'y1', 'tx', 'ty', 'nx', 'ny', 'length', 'r', 'arc', 'total')

    def __init__(self, p0, p1, radius):
        x0, y0 = float(p0[0]), float(p0[1])
        x1, y1 = float(p1[0]), float(p1[1])
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length < 1e-3:
            dx, dy, length = 1.0, 0.0, 1.0
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        self.tx, self.ty = dx / length, dy / length
        self.nx, self.ny = -self.ty, self.tx
        self.length = length
        self.r = r = max(1.0, min(float(radius), length * 0.16))
        self.arc = math.pi * r
        self.total = 2.0 * length + 2.0 * self.arc

    def at(self, s):
        """Return (x, y, tangent_x, tangent_y, turn) at arc position s."""
        L = self.length
        r = self.r
        total = self.total
        s = s % total
        x0, y0 = self.x0, self.y0
        tx, ty = self.tx, self.ty
        nx, ny = self.nx, self.ny
        if s < L:
            return (x0 + tx * s + nx * r, y0 + ty * s + ny * r, tx, ty, 0.0)
        s -= L
        arc = self.arc
        if s < arc:
            th = s / r
            c, sn = math.cos(th), math.sin(th)
            return (self.x1 + r * (c * nx + sn * tx), self.y1 + r * (c * ny + sn * ty),
                    c * tx - sn * nx, c * ty - sn * ny, 1.0)
        s -= arc
        if s < L:
            return (self.x1 - tx * s - nx * r, self.y1 - ty * s - ny * r, -tx, -ty, 0.0)
        s -= L
        th = math.pi + s / r
        c, sn = math.cos(th), math.sin(th)
        return (x0 + r * (c * nx + sn * tx), y0 + r * (c * ny + sn * ty),
                -sn * nx + c * tx, -sn * ny + c * ty, 1.0)


class _LoopPath:
    """Clockwise rounded-rectangle flight circuit, parameterised by arc length."""

    __slots__ = ('cx', 'cy', 'hw', 'hh', 'r', 'sx', 'sy', 'arc', 'total')

    def __init__(self, cx, cy, hw, hh, r):
        self.cx, self.cy = cx, cy
        self.hw = hw = max(80.0, hw)
        self.hh = hh = max(80.0, hh)
        r = _clamp(r, 20.0, min(hw, hh) * 0.88)
        self.r = r
        self.sx = hw - r
        self.sy = hh - r
        self.arc = 0.5 * math.pi * r
        self.total = 4.0 * self.sx + 4.0 * self.sy + 4.0 * self.arc

    def at(self, s):
        """Return (x, y, tangent_x, tangent_y)."""
        cx, cy = self.cx, self.cy
        r = self.r
        sx, sy = self.sx, self.sy
        arc = self.arc
        s = s % self.total
        # top straight →
        d = 2.0 * sx
        if s < d:
            return (cx - sx + s, cy - self.hh, 1.0, 0.0)
        s -= d
        if s < arc:
            a = -0.5 * math.pi + s / r
            ca, sa = math.cos(a), math.sin(a)
            return (cx + sx + ca * r, cy - sy + sa * r, -sa, ca)
        s -= arc
        # right straight ↓
        d = 2.0 * sy
        if s < d:
            return (cx + self.hw, cy - sy + s, 0.0, 1.0)
        s -= d
        if s < arc:
            a = s / r
            ca, sa = math.cos(a), math.sin(a)
            return (cx + sx + ca * r, cy + sy + sa * r, -sa, ca)
        s -= arc
        # bottom straight ←
        d = 2.0 * sx
        if s < d:
            return (cx + sx - s, cy + self.hh, -1.0, 0.0)
        s -= d
        if s < arc:
            a = 0.5 * math.pi + s / r
            ca, sa = math.cos(a), math.sin(a)
            return (cx - sx + ca * r, cy + sy + sa * r, -sa, ca)
        s -= arc
        # left straight ↑
        d = 2.0 * sy
        if s < d:
            return (cx - self.hw, cy + sy - s, 0.0, -1.0)
        s -= d
        a = math.pi + min(s, arc - 1e-6) / r
        ca, sa = math.cos(a), math.sin(a)
        return (cx - sx + ca * r, cy - sy + sa * r, -sa, ca)


class CoastalLife:
    def __init__(self, city):
        self.seed = city['seed']
        self.bounds = bounds = city['bounds']
        self.min_x, self.min_y, self.max_x, self.max_y = bounds
        self.cx = (self.min_x + self.max_x) * 0.5
        self.cy = (self.min_y + self.max_y) * 0.5
        self.bw = self.max_x - self.min_x
        self.bh = self.max_y - self.min_y

        self.sea_lanes = lanes = city['sea_lanes']

        self.enabled = True
        self.time_sec = 0.0
        self.artist = CoastalArtist()

        self._rng = random.Random(((self.seed * 2654435761) & 0xFFFFFFFF) ^ 0x51EA5EED)
        self._wrng = random.Random(((self.seed * 40503) & 0xFFFFFFFF) ^ 0x0A11CE01)

        self.ships = []
        self.planes = []
        self.birds = []
        self.clouds = []
        self._flocks = []
        self.whale = {}
        self.heli = {}

        self._init_whale(lanes[0])
        self._init_ships(lanes[1:])
        self._init_sky()
        self.airport = Airport(next(b for b in city['buildings'] if b['type']=='Bandara'))
        self._step(0.0)

    # ══════════════════════════════════════════════════════════════════════
    # Construction
    # ══════════════════════════════════════════════════════════════════════
    @staticmethod
    def _seed_wake(wake, s, path, cruise, spacing, life, max_pts=14):
        wake.clear()
        k = 1
        while k <= max_pts:
            age = spacing * k / max(8.0, cruise)
            if age >= life:
                break
            px, py, _, _, _ = path.at(s - spacing * k)
            wake.insert(0, [px, py, age])
            k += 1

    def _init_whale(self, lane):
        rng = self._rng
        proj_len = math.hypot(lane[1][0] - lane[0][0], lane[1][1] - lane[0][1])
        path = _LanePath(lane[0], lane[1], _clamp(proj_len * 0.075, 46.0, 96.0))
        s0 = path.length * (0.30 + rng.uniform(-0.05, 0.05))
        w = {
            'x': 0.0, 'y': 0.0, 'ang': 0.0,
            'phase': 'cruise', 'phase_t': 0.0, 'cycle': 0.0,
            'z': 0.0, 'pitch': 0.0, 'roll': 0.0, 'spout': 0.0,
            'visible': True, 'tail_only': False, 'bank': 0.0,
            'path': path, 's': s0, 'cruise': 50.0,
            'cycle_time': _WHALE_START,
            'bob_phase': rng.uniform(0.0, math.tau),
            'wake': [], 'wake_acc': 0.0, 'wake_spacing': 13.0, 'wake_life': 3.4,
            'ripples': [], 'splashes': [], 'drops': [],
            'ring_timer': 0.8,
        }
        px, py, tx, ty, _ = path.at(s0)
        w['x'], w['y'] = px, py
        w['ang'] = math.atan2(ty, tx)
        self.whale = w

    def _init_ships(self, lanes):
        rng = self._rng
        for i, lane in enumerate(lanes):
            kind = _SHIP_KINDS[i % len(_SHIP_KINDS)]
            L, Bm, hh, cruise, turn_r, wake_half, wake_life, wake_sp = _SHIP_DIMS[kind]
            path = _LanePath(lane[0], lane[1], turn_r * rng.uniform(0.92, 1.12))
            Lp = path.length
            u = _clamp(_SHIP_STARTS[i % len(_SHIP_STARTS)] + rng.uniform(-0.05, 0.05), 0.12, 0.88)
            if i % 2 == 0:
                s0 = u * Lp
            else:
                s0 = Lp + path.arc + (1.0 - u) * Lp
            sh = {
                'kind': kind, 'x': 0.0, 'y': 0.0, 'ang': 0.0,
                'bank': 0.0, 'pitch': 0.0, 'bob_phase': rng.uniform(0.0, math.tau),
                'length': L, 'beam': Bm, 'hull_h': hh,
                'cruise': cruise * rng.uniform(0.94, 1.06),
                'path': path, 's': s0, '_turn': 0.0,
                'accent': ACCENTS[rng.randrange(len(ACCENTS))],
                'variant': i % 3,
                'wake': [], 'wake_acc': 0.0, 'wake_spacing': wake_sp,
                'wake_life': wake_life, 'wake_half': wake_half,
            }
            if kind == 'cargo':
                stacks = []
                for bay in range(5):
                    for col in range(2):
                        cnt = 2 if rng.random() < 0.58 else 1
                        stacks.append((bay, col, cnt, rng.randrange(6)))
                sh['container_stacks'] = stacks
            elif kind == 'sailboat':
                if i % 2 == 0:
                    sh['sail_col'], sh['sail2_col'] = SAIL, SAIL_WARM
                else:
                    sh['sail_col'], sh['sail2_col'] = SAIL_PALE, SAIL
            px, py, tx, ty, _ = path.at(s0)
            sh['x'], sh['y'] = px, py
            sh['ang'] = math.atan2(ty, tx)  # tangent of the outbound / return straight
            self._seed_wake(sh['wake'], s0, path, sh['cruise'], wake_sp, wake_life, 36)
            self.ships.append(sh)

    def _init_sky(self):
        rng = self._rng
        cx, cy, bw, bh = self.cx, self.cy, self.bw, self.bh

        # ── aircraft on two smooth rounded-rectangle circuits ──
        hw1 = max(640.0, bw * 0.42)
        hh1 = max(430.0, bh * 0.38)
        p1 = _LoopPath(cx + bw * 0.02, cy + bh * 0.07, hw1, hh1, min(hw1, hh1) * 0.50)
        hw2 = max(440.0, bw * 0.34)
        hh2 = max(310.0, bh * 0.36)
        p2 = _LoopPath(cx - bw * 0.03, cy + bh * 0.04, hw2, hh2, min(hw2, hh2) * 0.58)
        self.planes = [
            {
                'kind': 'airliner', 'x': 0.0, 'y': 0.0, 'ang': 0.0,
                'alt': 670.0, 'bank': 0.0, 'pitch': 0.0, 'size': 1.0,
                'speed': 168.0, 'path': p1, 's': p1.total * rng.uniform(0.04, 0.18),
                'accent': ACCENTS[rng.randrange(3)], 'phase': rng.uniform(0.0, math.tau),
            },
            {
                'kind': 'prop', 'x': 0.0, 'y': 0.0, 'ang': 0.0,
                'alt': 505.0, 'bank': 0.0, 'pitch': 0.0, 'size': 1.0,
                'speed': 112.0, 'path': p2, 's': p2.total * rng.uniform(0.28, 0.48),
                'accent': ACCENTS[2],
                'prop_phase': rng.uniform(0.0, math.tau), 'phase': rng.uniform(0.0, math.tau),
            },
        ]

        # ── patrol helicopter ──
        hrx = max(340.0, bw * 0.30)
        hry = max(210.0, bh * 0.32)
        self.heli = {
            'x': 0.0, 'y': 0.0, 'ang': 0.0, 'alt': 335.0, 'bank': 0.0, 'pitch': 0.0,
            'cx': cx + bw * 0.08, 'cy': cy + bh * 0.05, 'rx': hrx, 'ry': hry,
            'theta': rng.uniform(0.0, math.tau), 'dir': -1.0,
            'omega': 76.0 / ((hrx + hry) * 0.5),
            'phase': rng.uniform(0.0, math.tau), 'rotor_phase': rng.uniform(0.0, math.tau),
        }

        # ── gull flocks anchored to open-water lanes ──
        n_lanes = len(self.sea_lanes)
        picks = []
        for frac in (0.0, 0.34, 0.67, 1.0):
            idx = min(n_lanes - 1, int(round(frac * (n_lanes - 1))))
            if idx not in picks:
                picks.append(idx)
        for idx in range(n_lanes):
            if len(picks) >= 4:
                break
            if idx not in picks:
                picks.append(idx)
        for fi, li in enumerate(picks[:4]):
            ln = self.sea_lanes[li]
            mx = (ln[0][0] + ln[1][0]) * 0.5
            my = (ln[0][1] + ln[1][1]) * 0.5
            llen = math.hypot(ln[1][0] - ln[0][0], ln[1][1] - ln[0][1])
            rx = _clamp(llen * 0.24, 190.0, 420.0) * rng.uniform(0.9, 1.1)
            ry = rx * rng.uniform(0.44, 0.56)
            direction = 1.0 if fi % 2 == 0 else -1.0
            om = direction * rng.uniform(0.155, 0.205) * (260.0 / max(220.0, rx))
            flock = {
                'cx': mx + rng.uniform(-60.0, 60.0), 'cy': my + rng.uniform(-30.0, 30.0),
                'rx': rx, 'ry': ry, 'omega': om, 'theta0': rng.uniform(0.0, math.tau),
                'alt': rng.uniform(235.0, 335.0), 'dir': direction,
                'phase': rng.uniform(0.0, math.tau),
            }
            self._flocks.append(flock)
            count = rng.randint(5, 7)
            for k in range(count):
                if k == 0:
                    back, lat = 0.0, 0.0
                else:
                    rank = (k + 1) // 2
                    side = 1.0 if k % 2 == 1 else -1.0
                    back = rank * rng.uniform(30.0, 38.0)
                    lat = side * rank * rng.uniform(19.0, 25.0)
                self.birds.append({
                    'x': 0.0, 'y': 0.0, 'alt': 0.0, 'ang': 0.0, 'bank': 0.0,
                    'flock': fi, 'back': back, 'lat': lat,
                    'alt_off': rng.uniform(-14.0, 16.0),
                    'phase': rng.uniform(0.0, math.tau),
                    'flap_phase': rng.uniform(0.0, math.tau),
                    'flap_rate': rng.uniform(6.6, 8.6), 'flap_amp': 0.8,
                    'size': rng.uniform(0.98, 1.28),
                    'weave': rng.uniform(7.0, 13.0),
                })

        # ── soft translucent clouds drifting on a wide halo around the island ──
        ring_x = bw * 0.62 + 340.0
        ring_y = bh * 0.66 + 230.0
        self._cloud_wrap = (self.min_x - 1900.0, self.min_y - 1500.0,
                            self.max_x + 1900.0, self.max_y + 1500.0)
        n_clouds = 7
        for i in range(n_clouds):
            ang = math.tau * (i + 0.20 * rng.random()) / n_clouds + 0.35
            scale = rng.uniform(0.82, 1.28)
            x = cx + math.cos(ang) * (ring_x + rng.uniform(-120.0, 260.0))
            y = cy + math.sin(ang) * (ring_y + rng.uniform(-90.0, 150.0))
            s = scale
            puffs = [
                (6.0 * s, 14.0 * s, 160.0 * s, 42.0 * s, 0),
                (-82.0 * s, 2.0 * s, 104.0 * s, 55.0 * s, 1),
                (6.0 * s, -22.0 * s, 138.0 * s, 72.0 * s, 1),
                (88.0 * s, 4.0 * s, 92.0 * s, 50.0 * s, 1),
                (-36.0 * s, -34.0 * s, 66.0 * s, 40.0 * s, 2),
                (46.0 * s, -42.0 * s, 58.0 * s, 36.0 * s, 2),
            ]
            self.clouds.append({
                'x': x, 'y': y, 'vx': rng.uniform(11.0, 22.0), 'vy': rng.uniform(3.0, 7.5),
                'scale': scale, 'puffs': puffs, 'radius': 270.0 * scale,
            })

    # ══════════════════════════════════════════════════════════════════════
    # Simulation
    # ══════════════════════════════════════════════════════════════════════
    def update(self, dt_seconds):
        dt = float(dt_seconds)
        if not (dt > 0.0):
            self._step(0.0)
            return
        if dt > 1.5:
            dt = 1.5
        while dt > 1e-9:
            step = 0.1 if dt > 0.1 else dt
            self._step(step)
            dt -= step

    def _step(self, dt):
        self.time_sec += dt
        self._step_ships(dt)
        self._step_whale(dt)
        self._step_sky(dt)

    def _step_ships(self, dt):
        t = self.time_sec
        for sh in self.ships:
            path = sh['path']
            s = sh['s']
            # gentle deceleration into the rounded turn-arounds
            _, _, _, _, turn_now = path.at(s)
            _, _, _, _, turn_ahead = path.at(s + sh['cruise'] * 0.45)
            target_turn = 0.5 * (turn_now + turn_ahead)
            sm = sh.get('_turn', 0.0)
            if dt > 0.0:
                sm += (target_turn - sm) * min(1.0, dt * 2.4)
            sh['_turn'] = sm
            speed = sh['cruise'] * (1.0 - 0.40 * sm) * (1.0 + 0.045 * math.sin(t * 0.6 + sh['bob_phase']))
            s_new = (s + speed * dt) % path.total
            sh['s'] = s_new
            x, y, tx, ty, _ = path.at(s_new)
            ang = math.atan2(ty, tx)
            prev = sh['ang']
            if dt > 0.0:
                ang_u = prev + _wrap(ang - prev)
                omega = _wrap(ang_u - prev) / dt
                target_bank = _clamp(omega * 0.85, -0.15, 0.15)
                b = sh['bank']
                sh['bank'] = b + (target_bank - b) * min(1.0, dt * 2.6)
                sh['ang'] = ang_u
            else:
                sh['bank'] = 0.0
                sh['ang'] = ang
            moved = math.hypot(x - sh['x'], y - sh['y'])
            sh['x'], sh['y'] = x, y
            if dt > 0.0:
                wake = sh['wake']
                life = sh['wake_life']
                for wp in wake:
                    wp[2] += dt
                while wake and wake[0][2] >= life:
                    wake.pop(0)
                acc = sh['wake_acc'] + moved
                sp = sh['wake_spacing']
                if acc >= sp:
                    wake.append([x, y, 0.0])
                    acc %= sp
                    if len(wake) > 44:
                        del wake[:len(wake) - 44]
                sh['wake_acc'] = acc

    def _whale_splash(self, w, x, y, power):
        rng = self._wrng
        w['splashes'].append([x, y, 0.0, 1.25, power])
        w['ripples'].append([x, y, 0.0, 2.9, 22.0, 150.0 * power, 0.85])
        w['ripples'].append([x, y, 0.0, 2.3, 12.0, 96.0 * power, 0.95])
        ang = w['ang']
        tx, ty = math.cos(ang), math.sin(ang)
        nx, ny = -ty, tx
        for _ in range(16):
            side = rng.uniform(-1.0, 1.0)
            along = rng.uniform(-0.55, 0.55)
            lat = side * rng.uniform(10.0, 48.0) * power
            px = x + tx * along * 92.0 + nx * lat
            py = y + ty * along * 92.0 + ny * lat
            vx = nx * side * rng.uniform(35.0, 105.0) + tx * along * 40.0
            vy = ny * side * rng.uniform(35.0, 105.0) + ty * along * 40.0
            vz = rng.uniform(120.0, 240.0) * (0.8 + 0.3 * power)
            life = rng.uniform(0.9, 1.5)
            w['drops'].append([px, py, 2.0, vx, vy, vz, 0.0, life])

    def _step_whale(self, dt):
        w = self.whale
        if not w:
            return
        t = self.time_sec
        path = w['path']
        if dt > 0.0:
            w['cycle_time'] = (w['cycle_time'] + dt) % _WHALE_PERIOD
        ct = w['cycle_time']
        acc_t = 0.0
        phase, phase_t, dur = 'cruise', 0.0, 1.0
        for name, d in _WHALE_CYCLE:
            if ct < acc_t + d:
                phase, dur = name, d
                phase_t = (ct - acc_t) / d
                break
            acc_t += d
        else:
            phase_t = 1.0
        prev_phase = w['phase']
        w['phase'] = phase
        w['phase_t'] = phase_t
        w['cycle'] = ct / _WHALE_PERIOD

        # travel along the lane (surges through the breach, eases on turns)
        spd_f = 1.22 if phase == 'breach' else (0.86 if phase == 'dive' else (0.90 if phase == 'cruise' else 1.0))
        _, _, _, _, turn_now = path.at(w['s'])
        speed = w['cruise'] * spd_f * (1.0 - 0.35 * turn_now)
        w['s'] = (w['s'] + speed * dt) % path.total
        x, y, tx, ty, _ = path.at(w['s'])
        ang = math.atan2(ty, tx)
        prev = w['ang']
        if dt > 0.0:
            ang = prev + _wrap(ang - prev)
            omega = _wrap(ang - prev) / dt
            target_bank = _clamp(omega * 0.5, -0.12, 0.12)
            w['bank'] += (target_bank - w['bank']) * min(1.0, dt * 2.0)
        w['ang'] = ang
        moved = math.hypot(x - w['x'], y - w['y'])
        w['x'], w['y'] = x, y

        # pose per phase
        if phase == 'cruise':
            w['visible'] = True
            w['tail_only'] = False
            rise = _smooth(phase_t/.23)
            lift = _smooth((phase_t-.77)/.23)
            bob = math.sin(t*1.8+w['bob_phase'])
            w['z'] = -38+rise*(50+(1-lift)*(1+2.2*bob))
            w['pitch'] = .78*lift+(.04+.035*bob)*(1-lift)*rise
            w['roll'] = (.03*math.sin(t*1.1+w['bob_phase'])+w['bank'])*rise*(1-lift)
            if phase_t < 0.24 or phase_t > 0.94:
                sp = 0.0
            elif phase_t < 0.36:
                sp = _smooth((phase_t - 0.24) / 0.12)
            elif phase_t < 0.80:
                sp = 1.0
            else:
                sp = 1.0 - _smooth((phase_t - 0.80) / 0.14)
            w['spout'] = sp
        elif phase == 'breach':
            w['visible'] = True
            w['tail_only'] = False
            w['spout'] = 0.0
            arc = math.sin(math.pi * phase_t)
            w['z'] = 12.0 + 166.0 * (arc ** 0.94)
            w['pitch'] = 0.78 * math.cos(math.pi * phase_t)
            w['roll'] = 0.10 * math.sin(math.tau * phase_t)
        elif phase == 'dive':
            w['visible'] = False
            w['tail_only'] = True
            w['spout'] = 0.0
            u = phase_t
            w['z'] = 12-176*u**1.15
            w['pitch'] = -.78-.28*math.sin(u*math.pi)
            w['roll'] = .06*math.sin(t*2.4)*math.sin(math.pi*u)
        else:
            w['visible'] = False
            w['tail_only'] = False
            w['spout'] = 0.0
            w['z'] = -164+126*_smooth(phase_t)
            w['pitch'] = -.78*(1-_smooth(phase_t*2))
            w['roll'] = 0.0

        if dt <= 0.0:
            return
        if prev_phase != phase:
            if phase == 'breach':
                self._whale_splash(w, x, y, 1.0)
            elif phase == 'dive':
                self._whale_splash(w, x, y, 1.25)

        # faint surface wake trail
        wake = w['wake']
        life = w['wake_life']
        for wp in wake:
            wp[2] += dt
        while wake and wake[0][2] >= life:
            wake.pop(0)
        if phase=='cruise' and w['z']>0:
            w['wake_acc'] += moved
            if w['wake_acc']>=w['wake_spacing']:
                wake.append([x,y,0.0])
                w['wake_acc'] %= w['wake_spacing']

        # ripple rings + ambient surface hints
        ripples = w['ripples']
        for rp in ripples:
            rp[2] += dt
        if any(rp[2] >= rp[3] for rp in ripples):
            ripples[:] = [rp for rp in ripples if rp[2] < rp[3]]
        w['ring_timer'] -= dt
        if w['ring_timer'] <= 0.0:
            w['ring_timer'] += 1.35 if phase == 'silent' else 1.8
            if phase == 'silent':
                ripples.append([x + self._wrng.uniform(-14.0, 14.0),
                                y + self._wrng.uniform(-7.0, 7.0), 0.0, 2.2, 8.0, 42.0, 0.55])
            elif phase == 'cruise':
                ripples.append([x, y, 0.0, 1.8, 34.0, 78.0, 0.6])

        # splash plumes & ballistic droplets
        splashes = w['splashes']
        for sp in splashes:
            sp[2] += dt
        if any(sp[2] >= sp[3] for sp in splashes):
            splashes[:] = [sp for sp in splashes if sp[2] < sp[3]]
        drops = w['drops']
        for dp in drops:
            dp[6] += dt
            dp[0] += dp[3] * dt
            dp[1] += dp[4] * dt
            dp[2] += dp[5] * dt
            dp[5] -= 430.0 * dt
        if drops and any(dp[6] >= dp[7] or dp[2] <= -8.0 for dp in drops):
            drops[:] = [dp for dp in drops if dp[6] < dp[7] and dp[2] > -8.0]

    def _step_sky(self, dt):
        t = self.time_sec
        self.airport.update(t)

        # aircraft
        for pl in self.planes:
            path = pl['path']
            if dt > 0.0:
                pl['s'] = (pl['s'] + pl['speed'] * dt) % path.total
            x, y, tx, ty = path.at(pl['s'])
            ang = math.atan2(ty, tx)
            prev = pl['ang']
            if dt > 0.0:
                ang_u = prev + _wrap(ang - prev)
                omega = _wrap(ang_u - prev) / dt
                target_bank = _clamp(omega * 1.0, -0.40, 0.40)
                pl['bank'] += (target_bank - pl['bank']) * min(1.0, dt * 2.2)
                target_pitch = 0.035 * math.cos(t * 0.5 + pl['phase'])
                pl['pitch'] += (target_pitch - pl['pitch']) * min(1.0, dt * 1.8)
                pl['ang'] = ang_u
            else:
                pl['ang'] = ang
                pl['bank'] = 0.0
                pl['pitch'] = 0.0
            pl['x'], pl['y'] = x, y
            base_alt = 670.0 if pl['kind'] == 'airliner' else 505.0
            pl['alt'] = (base_alt + 18.0 * math.sin(t * 0.42 + pl['phase'])
                         + 6.0 * math.sin(t * 0.95 + pl['phase'] * 2.0))

        # helicopter
        hl = self.heli
        if hl:
            if dt > 0.0:
                hl['theta'] = (hl['theta'] + hl['dir'] * hl['omega'] * dt) % math.tau
            th = hl['theta']
            rx, ry = hl['rx'], hl['ry']
            x = hl['cx'] + math.cos(th) * rx
            y = hl['cy'] + math.sin(th) * ry
            eps = 0.035
            c2, s2 = math.cos(th + hl['dir'] * eps), math.sin(th + hl['dir'] * eps)
            x2 = hl['cx'] + c2 * rx
            y2 = hl['cy'] + s2 * ry
            ang = math.atan2(y2 - y, x2 - x)
            prev = hl['ang']
            if dt > 0.0:
                ang_u = prev + _wrap(ang - prev)
                omega = _wrap(ang_u - prev) / dt
                target_bank = _clamp(omega * 1.05, -0.36, 0.36)
                hl['bank'] += (target_bank - hl['bank']) * min(1.0, dt * 2.6)
                target_pitch = 0.03 * math.cos(t * 0.7 + hl['phase'])
                hl['pitch'] += (target_pitch - hl['pitch']) * min(1.0, dt * 2.0)
                hl['ang'] = ang_u
            else:
                hl['ang'] = ang
                hl['bank'] = 0.0
                hl['pitch'] = 0.0
            hl['x'], hl['y'] = x, y
            hl['alt'] = (335.0 + 20.0 * math.sin(t * 0.45 + hl['phase'])
                         + 6.0 * math.sin(t * 1.05 + hl['phase'] * 1.6))

        # gull flocks
        for fi, fl in enumerate(self._flocks):
            th = fl['theta0'] + fl['omega'] * t
            c, sn = math.cos(th), math.sin(th)
            lx = fl['cx'] + c * fl['rx']
            ly = fl['cy'] + sn * fl['ry']
            vx = -sn * fl['rx'] * fl['omega']
            vy = c * fl['ry'] * fl['omega']
            vl = math.hypot(vx, vy) or 1.0
            tx, ty = vx / vl, vy / vl
            nx, ny = -ty, tx
            lead_ang = math.atan2(ty, tx)
            bank_t = _clamp(fl['omega'] * 1.1, -0.26, 0.26)
            for b in self.birds:
                if b['flock'] != fi:
                    continue
                wv = math.sin(t * 0.72 + b['phase']) * b['weave']
                b['x'] = lx - tx * (b['back'] + wv * 0.35) + nx * (b['lat'] + wv)
                b['y'] = ly - ty * (b['back'] + wv * 0.35) + ny * (b['lat'] + wv)
                b['alt'] = fl['alt'] + b['alt_off'] + 5.0 * math.sin(t * 0.85 + b['phase'] * 1.3)
                b['ang'] = lead_ang + 0.085 * math.cos(t * 0.72 + b['phase'])
                b['bank'] = bank_t + 0.05 * math.sin(t * 0.6 + b['phase'])
                if dt > 0.0:
                    s = math.sin(t * 0.82 + b['phase'] * 1.7)
                    amp = _clamp(0.50 + 1.5 * s, 0.22, 1.0)
                    b['flap_amp'] = amp
                    b['flap_phase'] = (b['flap_phase'] + dt * b['flap_rate'] * (0.72 + 0.48 * amp)) % math.tau

        # clouds drift slowly across a wide halo, wrapping far outside the view
        wx0, wy0, wx1, wy1 = self._cloud_wrap
        if dt > 0.0:
            wspan = wx1 - wx0
            hspan = wy1 - wy0
            for cl in self.clouds:
                cl['x'] += cl['vx'] * dt
                cl['y'] += cl['vy'] * dt
                if cl['x'] > wx1:
                    cl['x'] -= wspan
                if cl['y'] > wy1:
                    cl['y'] -= hspan

    # ══════════════════════════════════════════════════════════════════════
    # Rendering entry points
    # ══════════════════════════════════════════════════════════════════════
    def draw_ocean(self, screen, cam, atmo):
        if not self.enabled:
            return
        self.artist.draw_ocean(screen, cam, atmo or {}, self.time_sec, self.ships, self.whale)

    def draw_air_shadows(self,screen,cam,strength):
        if self.enabled:
            self.artist.draw_air_shadows(screen,cam,strength,self.planes,self.airport.planes,self.heli)

    def draw_apron(self,screen,cam,light):
        self.artist.draw_apron(screen,cam,self.airport.planes,self.time_sec,light)

    def draw_sky(self, screen, cam, atmo):
        if not self.enabled:
            return
        self.artist.draw_sky(screen,cam,atmo,self.time_sec,self.planes,self.heli,self.birds,
                             self.clouds,self.airport.active)
