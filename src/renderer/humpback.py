"""Original procedural humpback whale for the isometric coastal layer.

A real 3D loft in ground-metric coordinates (hypot(dx, 2*dy)) projected with
wx = u - v, wy = (u + v)/2 - z, so it foreshortens correctly at every heading.
Geometry is clipped against the sea plane instead of covered by a water strip.
"""

import math
from functools import lru_cache
import pygame

_INK = (22, 34, 58); _BD = (18, 36, 60); _BM = (30, 62, 92); _BL = (52, 110, 134); _BS = (146, 188, 186)
_BSH = (146, 150, 186); _BMID = (216, 212, 218); _BHI = (255, 246, 226)
_FSH = (152, 182, 202); _FMID = (226, 232, 224); _FHI = (255, 250, 236)
_SPOT = (150, 186, 180); _BLOW = (18, 28, 48); _LX, _LY, _LZ = -0.38, 0.24, 0.89


def _clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def _sstep(a, b, x):
    t = _clamp((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _mix(a, b, t):
    if t <= 0.0:
        return a
    if t >= 1.0:
        return b
    return (int(a[0] + (b[0] - a[0]) * t + 0.5), int(a[1] + (b[1] - a[1]) * t + 0.5),
            int(a[2] + (b[2] - a[2]) * t + 0.5))


def _prof(u):
    """Profile at u=0 nose .. 1 peduncle: half-width, centre, top and bottom extents."""
    u = _clamp(u, 0.0, 1.0)
    s = math.sin(math.pi * u); sp = s ** 0.6 if s > 0.0 else 0.0; u2 = u * u
    rw = 33.0 * sp * (1.0 - 0.58 * u2 * u2 ** 0.4) + 4.2 * u2 * u
    ht = 29.5 * sp * (1.0 - 0.46 * u2 * u) + 3.6 * u2 + 2.8 * math.exp(-((u - 0.62) / 0.085) ** 2)
    hb = 27.0 * sp * (1.0 - 0.38 * u2 * u + 0.16 * math.exp(-((u - 0.30) / 0.15) ** 2)) + 2.8 * u2
    return rw, 2.4 * s - 1.2 * u, ht, hb


def _qnorm(a, b, c, d):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    wx, wy, wz = d[0] - a[0], d[1] - a[1], d[2] - a[2]
    nx = uy * vz - uz * vy + vy * wz - vz * wy
    ny = uz * vx - ux * vz + vz * wx - vx * wz
    nz = ux * vy - uy * vx + vx * wy - vy * wx
    ln = math.sqrt(nx * nx + ny * ny + nz * nz)
    return (nx / ln, ny / ln, nz / ln) if ln > 1e-9 else (0.0, 0.0, 1.0)


def _hull(pts):
    if len(pts) < 3:
        return list(pts)
    pts.sort()
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and (lo[-1][0] - lo[-2][0]) * (p[1] - lo[-2][1]) <= (lo[-1][1] - lo[-2][1]) * (p[0] - lo[-2][0]):
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and (up[-1][0] - up[-2][0]) * (p[1] - up[-2][1]) <= (up[-1][1] - up[-2][1]) * (p[0] - up[-2][0]):
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def _lut(stops):
    n = len(stops) - 1
    out = []
    for k in range(32):
        t = k / 31.0 * n; i = min(n - 1, int(t)); u = t - i; a, b = stops[i], stops[i + 1]
        out.append(tuple(int(a[j] + (b[j] - a[j]) * u) for j in range(3)))
    return tuple(out)


_BACK = _lut((_BD, _BM, _BL, _BS)); _BELLY = _lut((_BSH, _BMID, _BHI)); _PALE = _lut((_FSH, _FMID, _FHI))

# LOD tables: (station count, ring segments, fluke segs, flipper segs)
_LODS = []
for _n, _m, _fk, _fp in ((8,8,3,3),(14,12,6,7),(25,32,15,14)):
    _v = []
    for _i in range(_n + 1):
        _u = 0.5 * (1.0 - math.cos(math.pi * _i / _n)); _f = 116.0 - 224.0 * _u
        _rw, _yc, _ht, _hb = _prof(_u)
        for _j in range(_m):
            _a = math.tau * _j / _m; _s, _c = math.sin(_a), math.cos(_a)
            _v.append((_f, _rw * _c, _yc + (_ht if _s >= 0.0 else _hb) * _s))
    _fc = []
    for _i in range(_n):
        for _j in range(_m):
            _k = 1 if _j + 1 < _m else 1 - _m; _a = _i * _m + _j; _b = _a + _m
            _fc.append((_a, _b, _b + _k, _a + _k) + _qnorm(_v[_a], _v[_b], _v[_b + _k], _v[_a + _k]))
    _LODS.append((tuple(_v), _n + 1, _m, tuple(_fc), _fk, _fp))

@lru_cache(maxsize=1)
def _mist():
    # A single smooth falloff shared by the plume, bubbles and back markings.
    pic = pygame.Surface((128,128),pygame.SRCALPHA)
    for r in range(64,0,-1):
        a = round(255*(1-((r-.5)/64)**2)**2)
        pygame.draw.circle(pic,(255,255,255,a),(64,64),r)
    return pic


@lru_cache(maxsize=44)
def _mist_sprite(radius,col):
    pic = pygame.transform.smoothscale(_mist(),(radius*2,radius*2))
    pic.fill(col,special_flags=pygame.BLEND_RGB_MULT)
    return pic


def _puff(screen,x,y,r,col,alpha):
    if r<.7 or alpha<4:
        return
    radius = max(1,round(r)) if r<8 else min(76,round(r/4)*4)
    pic = _mist_sprite(radius,col)
    pic.set_alpha(round(alpha))
    screen.blit(pic,(round(x)-radius,round(y)-radius))


@lru_cache(maxsize=1)
def _canvas(w,h,depth):
    return pygame.Surface((2*w,2*h),depth=depth)


def _silhouette(gx,gy,sc,angle,pitch):
    dx,dy = math.cos(angle),2*math.sin(angle)
    size = sc/math.hypot(dx,dy)
    dx,dy = dx*size,dy*size
    c,s = math.cos(pitch),math.sin(pitch)
    def p(f,r):
        return gx+f*dx*c-r*dy,gy+(f*dy*c+r*dx)*.5-f*s*sc
    half = ((116,0),(111,9),(94,18),(64,26),(22,31),(11,31),(-15,27),
            (-45,22),(-77,12),(-106,5),(-113,24),(-128,41),(-151,57),
            (-164,60),(-150,41),(-146,20),(-136,6),(-128,0))
    return [p(f,r) for f,r in half]+[p(f,-r) for f,r in half[-2:0:-1]]


def draw_shadow(screen,gx,gy,scale,angle,color):
    pts = _silhouette(gx,gy,scale,angle,0)
    pygame.draw.polygon(screen,color,pts)
    pygame.draw.aalines(screen,color,True,pts)


def draw_whale(screen, cam, atmo, w, t):
    """Draw the whale, its waterline foam, spout mist and ballistic spray."""
    sc = cam.zoom
    if sc < 0.015 or not (w.get('visible') or w.get('tail_only')):
        return
    gx,gy = cam.world_to_screen(w['x'],w['y'])
    W,H = screen.get_size()
    # Cull at the animal's elevation, not at the sea surface. Leave space
    # above the blowhole for mist, but don't loft a submerged/off-screen body.
    centre = gy-w['z']*sc
    margin = 185*sc+4
    if (gx < -margin or gx > W+margin or centre < -margin or
            centre > H+margin+90*sc*w['spout'] or w['z'] < -151):
        return
    # At city scale a 12-pixel back needs a silhouette, not several hundred
    # triangles. The same profile casts the moving, submerged shadow.
    if sc<.16:
        if w['z'] < -23:
            return
        y = gy-sc*w['z']
        pts = _silhouette(gx,y,sc,w['ang'],w['pitch'])
        pygame.draw.polygon(screen,_BM,pts)
        pygame.draw.aalines(screen,_BL,True,pts)
        if w['spout']>.02:
            _puff(screen,gx,y-64*sc,32*sc,_BHI,158*w['spout'])
            _puff(screen,gx,y-109*sc,55*sc,_BHI,92*w['spout'])
        return
    lod = 0 if sc < .33 else (1 if sc < .83 else 2)
    fv, n_st, m, faces, Kf, Kp = _LODS[lod]
    ang = w.get('ang', 0.0); ca, sa = math.cos(ang), math.sin(ang)
    ln = math.sqrt(ca * ca + 4.0 * sa * sa); ct, st = ca / ln, 2.0 * sa / ln
    cr, sr = math.cos(w.get('roll', 0.0)), math.sin(w.get('roll', 0.0))
    cp, sp = math.cos(w.get('pitch', 0.0)), math.sin(w.get('pitch', 0.0))
    z = w.get('z', 0.0); phase = w.get('phase', 'cruise'); pt = w.get('phase_t', 0.0)
    atmo = atmo or {}
    foam = atmo.get('ocean_foam', (242, 252, 255)); mid = atmo.get('ocean_mid', (58, 158, 206))
    shal = atmo.get('ocean_shallow', (108, 212, 226))
    items = []
    original = screen
    # Apply 2x edge coverage only inside the visible footprint of the animal.
    # Quantized bounds let the same local canvas survive an entire swim.
    if lod:
        width = math.ceil(366*sc/16)*16
        height = math.ceil((245+120*abs(sp))*sc/32)*32
        box = pygame.Rect(0,0,width,height)
        box.center = round(gx),round(gy-z*sc)
        box = box.clip(screen.get_rect())
        if box.w and box.h:
            screen = _canvas(box.w,box.h,original.get_bitsize())
            pygame.transform.scale(original.subsurface(box),screen.get_size(),screen)
            gx,gy = 2*(gx-box.x),2*(gy-box.y)
            sc *= 2
            W,H = screen.get_size()
    gyo = gy-z*sc

    def tp(f, r, h):
        r1 = r * cr + h * sr; h1 = h * cr - r * sr
        fw = f * cp - h1 * sp; hw = f * sp + h1 * cp
        xm = fw * ct - r1 * st; ym = fw * st + r1 * ct
        return gx + xm * sc, gyo + (0.5 * ym - hw) * sc, z + hw, 2.0 * ym + hw

    def rotn(nf, nr, nh):
        r1 = nr * cr + nh * sr; h1 = nh * cr - nr * sr
        fw = nf * cp - h1 * sp; hw = nf * sp + h1 * cp
        return fw * ct - r1 * st, fw * st + r1 * ct, hw

    def clip_poly(vs):
        hs = [v[2] for v in vs]
        if max(hs) < 0.0:
            return None
        if min(hs) >= 0.0:
            return [(v[0], v[1]) for v in vs], sum(v[3] for v in vs) / len(vs)
        out = []; n = len(vs)
        for k in range(n):
            a, b = vs[k], vs[(k + 1) % n]
            if a[2] >= 0.0:
                out.append(a)
            if (a[2] >= 0.0) != (b[2] >= 0.0):
                tt = a[2] / (a[2] - b[2])
                out.append((a[0] + (b[0]-a[0])*tt, a[1] + (b[1]-a[1])*tt,
                            0.0, a[3] + (b[3]-a[3])*tt))
        if len(out)<3:
            return None
        return [(p[0],p[1]) for p in out], sum(p[3] for p in out)/len(out)

    def emit_poly(vs, col, bias=0.0, outline=None):
        r = clip_poly(vs)
        if r is not None:
            items.append((r[1] + bias, 0, r[0], col, outline))

    def emit_line(vs, col, width=1, aa=True, bias=1.2, split=False):
        runs, cur, prev = [], [], None
        for v in vs:
            if v is None:
                if len(cur) >= 2:
                    runs.append(cur)
                cur, prev = [], None
                continue
            inb = v[2] >= 0.0
            if prev is not None and (prev[2] >= 0.0) != inb:
                tt = prev[2] / (prev[2] - v[2])
                c = (prev[0] + (v[0] - prev[0]) * tt, prev[1] + (v[1] - prev[1]) * tt,
                     0.0, prev[3] + (v[3] - prev[3]) * tt)
                if inb:
                    cur = [c, v]
                else:
                    if cur:
                        cur.append(c)
                        runs.append(cur)
                    cur = []
            elif inb:
                cur.append(v)
            elif cur:
                cur = []
            prev = v
        if len(cur) >= 2:
            runs.append(cur)
        for run in runs:
            if split:
                for k in range(len(run) - 1):
                    a, b = run[k], run[k + 1]
                    items.append(((a[3] + b[3]) * 0.5 + bias, 1, [(a[0], a[1]), (b[0], b[1])], col, width, aa))
            else:
                items.append((sum(p[3] for p in run) / len(run) + bias, 1, [(p[0], p[1]) for p in run], col, width, aa))

    def surf_t(u, e, ns, out=0.7):
        rw, yc, ht, hb = _prof(u); se = math.sin(e)
        return tp(116.0 - 224.0 * u, ns * (rw + out) * math.cos(e), yc + ((ht + out) if se >= 0.0 else (hb + out)) * se)

    def visible(e, ns):
        nx, ny, nz = rotn(0.0, ns * math.cos(e), math.sin(e))
        return 2.0 * ny + nz

    # ── loft vertices, hull underlay and AA rim ─────────────────────────────
    tv = [tp(*v) for v in fv]
    hpts = [v for v in tv if v[2]>=0]
    crossing = len(hpts)!=len(tv)
    for i in range(n_st if crossing else 0):
        base = i * m
        for j in range(m):
            a, b = tv[base + j], tv[base + (j + 1) % m]
            if (a[2] >= 0.0) != (b[2] >= 0.0):
                tt = a[2] / (a[2] - b[2])
                hpts.append((a[0] + (b[0] - a[0]) * tt, a[1] + (b[1] - a[1]) * tt, 0.0))
            if i + 1 < n_st:
                c = tv[base + m + j]
                if (a[2] >= 0.0) != (c[2] >= 0.0) and (a[2] < 0.0 or c[2] < 0.0):
                    tt = a[2] / (a[2] - c[2])
                    hpts.append((a[0] + (c[0] - a[0]) * tt, a[1] + (c[1] - a[1]) * tt, 0.0))
    hull = _hull(hpts)
    if len(hull) >= 3:
        hp = [(p[0], p[1]) for p in hull]
        pygame.draw.polygon(screen, _mix(_BM, _INK, 0.25), hp)
        if lod:
            ex = 0.9 if lod == 2 else 0.7
            mx = sum(p[0] for p in hp) / len(hp); my = sum(p[1] for p in hp) / len(hp)
            rim = []
            for px, py in hp:
                dx, dy = px - mx, py - my; dl = math.hypot(dx, dy) or 1.0; k = (dl + ex) / dl
                rim.append((mx + dx * k, my + dy * k))
            run = []; nh = len(hull)
            for k in range(nh):
                if hull[k][2] <= 0.3 and hull[(k + 1) % nh][2] <= 0.3:
                    if len(run) >= 2:
                        pygame.draw.aalines(screen, _INK, False, run)
                    run = []
                else:
                    run = [rim[k]] if not run else run
                    run.append(rim[(k + 1) % nh])
            if len(run) >= 2:
                pygame.draw.aalines(screen, _INK, False, run)

    # ── waterline contour curves along camera-facing ring crossings ─────────
    curves, active = [], []
    for i in range(n_st if crossing else 0):
        base = i * m; cs = []
        for j in range(m):
            a, b = tv[base + j], tv[base + (j + 1) % m]
            if (a[2] >= 0.0) != (b[2] >= 0.0):
                tt = a[2] / (a[2] - b[2]); ta = (j + tt) % m; th = ta / m * math.tau
                nx, ny, nz = rotn(0.0, math.cos(th), math.sin(th))
                if 2.0 * ny + nz > 0.04:
                    cs.append((ta, a[0] + (b[0] - a[0]) * tt, a[1] + (b[1] - a[1]) * tt, a[3] + (b[3] - a[3]) * tt))
        if not cs:
            active = []
            continue
        na, used = [], set()
        for li, la, cv in active:
            if li != i - 1:
                continue
            best, bd = -1, 1e9
            for k, c in enumerate(cs):
                if k not in used:
                    da = abs(c[0] - la); da = min(da, m - da)
                    if da < bd:
                        bd, best = da, k
            if best >= 0 and bd <= 1.3:
                c = cs[best]; used.add(best); cv.append((c[1], c[2], c[3])); na.append((i, c[0], cv))
        for k, c in enumerate(cs):
            if k not in used:
                cv = [(c[1], c[2], c[3])]; curves.append(cv); na.append((i, c[0], cv))
        active = na
    curves = [cv for cv in curves if len(cv) >= 2]

    # ── body faces: culled, lit, water-clipped ──────────────────────────────
    for ia, ib, ic, idd, nf, nr, nh in faces:
        va, vb, vc, vd = tv[ia], tv[ib], tv[ic], tv[idd]
        ha, hb, hc, hd = va[2], vb[2], vc[2], vd[2]
        if ha <= 0.0 and hb <= 0.0 and hc <= 0.0 and hd <= 0.0:
            continue
        nx, ny, nz = rotn(nf, nr, nh)
        if 2.0 * ny + nz <= 0.0:
            continue
        lit = nx * _LX + ny * _LY + nz * _LZ
        kb = int(_clamp(0.34 + 0.56 * lit, 0.0, 1.0) * 31.0)
        kl = int(_clamp(0.70 + 0.30 * lit - 0.18 * (0.0 if nz > 0.0 else -nz), 0.0, 1.0) * 31.0)
        col = _mix(_BELLY[kl],_BACK[kb],_sstep(-.42,.045,nh))
        if ha >= 0.0 and hb >= 0.0 and hc >= 0.0 and hd >= 0.0:
            items.append(((va[3] + vb[3] + vc[3] + vd[3]) * 0.25, 0,
                          [(va[0], va[1]), (vb[0], vb[1]), (vc[0], vc[1]), (vd[0], vd[1])], col, None))
        else:
            emit_poly((va, vb, vc, vd), col)
    tail_row = tv[(n_st - 1) * m:n_st * m]
    nxf, nyf, nzf = rotn(-1.0, 0.0, 0.0)
    if 2.0 * nyf + nzf > 0.0:
        emit_poly(tail_row, _BACK[int(_clamp(0.40 + 0.56 * (nxf * _LX + nyf * _LY + nzf * _LZ), 0.0, 1.0) * 31.0)])

    # ── flukes: attached crescent lobes with notch ──────────────────────────
    if phase == 'breach':
        fa, dih = 0.10 + 0.20 * math.sin(t * 4.8 + pt * 3.0), 12.0 + 2.5 * math.sin(t * 3.4)
    elif phase == 'dive':
        fa, dih = 0.08 + 0.14 * math.sin(t * 3.8 + 0.7), 13.5
    else:
        fa, dih = 0.07 + 0.08 * math.sin(t * 2.2), 12.0 + 1.2 * math.sin(t * 1.7)

    def fluke_h(f, q):
        return -1.6 + dih * q ** 1.35 + fa * (-(f + 102.0)) * 0.5

    for sgn in (1.0, -1.0):
        lp, mp, tp_ = [], [], []
        for k in range(Kf + 1):
            q = k/Kf
            fl = -102.0-42*q*q-18*q
            ft = -129-34*q**.48-5*math.sin(math.pi*q)**2
            fm = fl * 0.42 + ft * 0.58; r = sgn * (3.0 * q + 61.0 * q ** 0.95)
            lp.append((fl, r, fluke_h(fl, q))); mp.append((fm, r, fluke_h(fm, q) - 1.2))
            tp_.append((ft, r, fluke_h(ft, q) - 1.0))
        outv = lp + tp_[::-1]
        for zone in (0, 1):
            p0s, p1s = (lp, mp) if zone == 0 else (mp, tp_)
            for k in range(Kf):
                a0, a1, b1, b0 = p0s[k], p0s[k + 1], p1s[k + 1], p1s[k]
                nfx, nfy, nfz = _qnorm(a0, a1, b1, b0)
                if nfz < 0.0:
                    nfx, nfy, nfz = -nfx, -nfy, -nfz
                nx, ny, nz = rotn(nfx, nfy, nfz)
                bottom = 2*ny+nz<0
                lit = nx*_LX+ny*_LY+nz*_LZ
                col = (_PALE[int(_clamp(.51-.35*lit,0,1)*31)] if bottom else
                       _BACK[int(_clamp(.34+.56*lit,0,1)*31)])
                if zone == 1:
                    wm = _clamp(((k + 0.5) / Kf - 0.40) / 0.50, 0.0, 1.0) * 0.42
                    col = _mix(col, _PALE[int(_clamp(0.56 + 0.42 * lit, 0.0, 1.0) * 31.0)], wm)
                emit_poly([tp(*a0), tp(*a1), tp(*b1), tp(*b0)], col)
        if lod:
            ov = [tp(*p) for p in outv]; ov.append(ov[0])
            emit_line(ov, _BM, 1, True, bias=1.0)

    # ── pectoral flippers: long knobby pale blades, tucked roots ────────────
    lift = 7+2.4*math.sin(t*2.1)+18*math.sin(math.pi*pt) if phase=='breach' else 7+2.4*math.sin(t*2.1)
    wb = 1.28 if lod == 0 else (1.10 if lod == 1 else 1.0)
    for ns in (1.0, -1.0):
        if tp(38.0, ns * 24.0, -8.0)[2] < 4.0:
            continue
        le_l, te_l, le_w, te_w = [], [], [], []
        for k in range(Kp + 1):
            s = k / Kp; fc = 38.0 - 40.0 * s ** 1.10 - 16.0 * s ** 2.2; rc = ns * (24.0 + 66.0 * s ** 0.95)
            hc = -8.0 - 11.0 * s + lift * s + 3.5 * math.sin(math.pi * s)
            cw = (2.0 + (12.5 + 4.5 * math.sin(math.pi * s)) * (1.0 - s ** 2.9)) * wb
            kn = 1.8 * abs(math.sin(s * math.pi * 5.0)) * (0.25 + 0.75 * s) if s < 0.95 else 0.0
            le = (fc + cw + kn, rc + ns * 0.16 * cw, hc + 0.14 * kn)
            te = (fc - cw, rc - ns * 0.06 * cw, hc - 0.04 * cw)
            le_l.append(le); te_l.append(te); le_w.append(tp(*le)); te_w.append(tp(*te))
        for k in range(Kp):
            sm = (k + 0.5) / Kp; a0, a1, b1, b0 = le_l[k], le_l[k + 1], te_l[k + 1], te_l[k]
            nx, ny, nz = rotn(*_qnorm(b0, a0, a1, b1))
            if 2.0 * ny + nz < 0.0:
                nx, ny, nz = -nx, -ny, -nz
            lit = nx * _LX + ny * _LY + nz * _LZ
            dark = _BACK[int(_clamp(0.34 + 0.56 * lit, 0.0, 1.0) * 31.0)]
            pale = _PALE[int(_clamp(0.54 + 0.44 * lit, 0.0, 1.0) * 31.0)]
            if sm < 0.10:
                col = dark
            elif sm < 0.28:
                col = _mix(dark, pale, (sm - 0.10) / 0.18)
            else:
                col = pale if sm <= 0.68 else _mix(pale, _mix(_BL, foam, 0.4), 0.14)
            emit_poly([tp(*b0), tp(*a0), tp(*a1), tp(*b1)], col)
        if lod:
            ov = le_w + te_w[::-1]; ov.append(ov[0])
            emit_line(ov, _BM, 1, True, bias=1.0)

    # ── dorsal hump fin, base buried in the back ────────────────────────────
    fin_prof = ((-8,-4),(-14,1),(-20,5),(-26,10),(-30,12),(-35,12.6),
                (-37,11.8),(-36,8),(-35,5),(-36,2),(-41,0),(-45,-4))
    side_pts = {}
    for ns in (1.0, -1.0):
        pl = []
        for f, ho in fin_prof:
            rw, yc, ht, hb = _prof((116.0 - f) / 224.0)
            pl.append((f, ns * 2.7 * (0.35 + 0.65 * _clamp((ho + 4.0) / 16.0, 0.0, 1.0)), yc + ht + ho))
        side_pts[ns] = pl
        nfx, nfy, nfz = _qnorm(pl[0], pl[1], pl[2], pl[3])
        if nfy * ns < 0.0:
            nfx, nfy, nfz = -nfx, -nfy, -nfz
        nx, ny, nz = rotn(nfx, nfy, nfz)
        if 2.0 * ny + nz > 0.0:
            vs = [tp(*p) for p in pl]
            emit_poly(vs, _BACK[int(_clamp(0.34 + 0.56 * (nx * _LX + ny * _LY + nz * _LZ), 0.0, 1.0) * 31.0)])
            if lod:
                emit_line(vs + [vs[0]], _INK, 1, True, bias=1.0)
    for k in range(len(fin_prof)-1):
        a0, a1 = side_pts[1.0][k], side_pts[-1.0][k]; b0, b1 = side_pts[1.0][k + 1], side_pts[-1.0][k + 1]
        nfx, nfy, nfz = _qnorm(a0, a1, b1, b0)
        if nfz < 0.0:
            nfx, nfy, nfz = -nfx, -nfy, -nfz
        nx, ny, nz = rotn(nfx, nfy, nfz)
        if 2.0 * ny + nz > 0.0:
            emit_poly([tp(*a0), tp(*a1), tp(*b1), tp(*b0)],
                      _BACK[int(_clamp(0.42 + 0.58 * (nx * _LX + ny * _LY + nz * _LZ), 0.0, 1.0) * 31.0)])

    # ── surface details ─────────────────────────────────────────────────────
    if lod:
        if visible(1.5, 1.0) > 0.12:
            emit_line([surf_t(0.285 + 0.565 * k / 7.0, 1.52, 1.0, 0.8) for k in range(8)],
                      _mix(_BL, _BHI, 0.42), 1, True, 2.4, True)
        spots = ((0.16, 0.82, 3.2), (0.30, 0.55, 2.6), (0.37, 1.12, 3.6),
                 (0.50, 0.78, 2.8), (0.62, 1.02, 3.2), (0.72, 0.48, 2.2))
        for ns in (1.0, -1.0):
            for u, e, sz in (spots[:3] if lod == 1 else spots):
                if visible(e, ns) > 0.22:
                    v = surf_t(u, e, ns, 0.5)
                    if v[2] > 0.5:
                        items.append((v[3] + 2.6, 2, v[0], v[1], max(1.6, sz * sc * 0.95), _SPOT, 72.0))
        grooves = (0.0, 0.25, 0.5, 0.75, 1.0) if lod == 2 else (0.08, 0.5, 0.92)
        gw = max(1,round(.6*sc))
        for ns in (1.0, -1.0):
            for g in grooves:
                e0 = -(.43+.92*g)
                if visible(e0, ns) < 0.05:
                    continue
                vs = []
                for k in range(15):
                    u = .065+.55*k/14
                    e = e0+.085*math.sin(math.pi*k/14)
                    vs.append(surf_t(u, e, ns, 0.8) if visible(e, ns) > 0.04 else None)
                emit_line(vs,_mix(_BSH,_BMID,.28),gw,gw==1,4,True)
            us = (0.025, 0.07, 0.12, 0.17, 0.22, 0.26, 0.288)
            es = (-0.20, -0.25, -0.31, -0.37, -0.42, -0.44, -0.34)
            emit_line([surf_t(u, e, ns, 0.9) if visible(e, ns) > 0.04 else None for u, e in zip(us, es)],
                      _INK, 2 if (lod == 2 and sc > 1.05) else 1, lod < 2 or sc <= 1.05, 2.8, True)
            if visible(0.20, ns) > 0.08:
                v = surf_t(0.238, 0.20, ns, 1.0)
                if v[2] > 1.0 and -40 < v[0] < W + 40 and -40 < v[1] < H + 40:
                    rr = max(1.0, 2.6 * sc)
                    for rad, col, bias, nseg, ox, oy in (
                            (3.45*sc,_mix(_BL,_BHI,.38),3.5,10,0.0,0.0),
                            (rr,_INK,3.7,10,0.0,0.0),
                            (rr*.31,_BHI,3.9,6,-rr*.30,-rr*.32)):
                        if nseg == 10 or lod == 2:
                            items.append((v[3] + bias, 0, [(v[0] + ox + math.cos(math.tau * j / nseg) * rad,
                                                           v[1] + oy + math.sin(math.tau * j / nseg) * rad) for j in range(nseg)], col, None))
    if lod and visible(1.57, 1.0) > 0.22:
        rw, yc, ht, hb = _prof(0.270)
        for ro in (-2.0, 2.0):
            emit_line([tp(116.0 - 224.0 * 0.270 - 1.4, ro, yc + ht + 0.5),
                       tp(116.0 - 224.0 * 0.270 + 1.4, ro, yc + ht + 0.5)], _BLOW, 1, True, 2.6)

    # ── painter pass: polygons, lines, soft spots ───────────────────────────
    items.sort(key=lambda it: it[0])
    for it in items:
        k = it[1]
        if k == 0:
            if len(it[2]) >= 3:
                pygame.draw.polygon(screen, it[3], it[2])
                if it[4] is not None and lod:
                    pygame.draw.aalines(screen, it[4], True, it[2])
        elif k == 1:
            if len(it[2]) >= 2:
                if it[4] <= 1 and it[5]:
                    pygame.draw.aalines(screen, it[3], False, it[2])
                else:
                    pygame.draw.lines(screen, it[3], False, it[2], it[4])
        else:
            _puff(screen, it[2], it[3], it[4], it[5], it[6])

    # ── waterline foam crest & fine spray ───────────────────────────────────
    for near in curves:
        kl = len(near) - 1; nsp = 5 if lod else 2; foam_hi = _mix(foam, (255, 255, 255), 0.45)
        for k in range(nsp):
            idx = (k + 0.5) / nsp * kl; i0 = int(idx); a, b = near[i0], near[min(kl, i0 + 1)]; fr = idx - i0; ph = t * 2.1 + k * 1.9
            _puff(screen, a[0] + (b[0] - a[0]) * fr + 5.0 * sc * math.sin(ph),
                  a[1] + (b[1] - a[1]) * fr - (2.0 + 3.0 * math.sin(ph * 1.1)) * sc,
                  (6.5 + 4.5 * (0.5 + 0.5 * math.sin(ph * 1.3))) * sc, foam, 62.0)
        pts = [(p[0], p[1]) for p in near]
        if lod:
            pygame.draw.lines(screen, _mix(mid, foam, 0.5), False, pts, max(2, int(round(2.6 * sc))))
            pygame.draw.aalines(screen, foam_hi, False, pts)
            for k in range(3 if lod == 2 else 2):
                ii = int((k + 0.5) / 3.0 * kl); wob = math.sin(t * 3.1 + k * 2.3) * 4.0 * sc
                pygame.draw.circle(screen, foam, (int(round(near[ii][0] + wob)), int(round(near[ii][1] + 1.5 * sc))),
                                   max(1, int(round((2.2 + 0.9 * math.sin(t * 2.7 + k)) * sc))))
        else:
            pygame.draw.lines(screen, foam_hi, False, pts, max(1, int(round(2.0 * sc))))

    if screen is not original:
        pygame.transform.smoothscale(screen,box.size,original.subsurface(box))
        screen = original
        gx,gy = gx*.5+box.x,gy*.5+box.y
        sc *= .5
        gyo = gy-z*sc
        W,H = screen.get_size()

    # ── spout: continuous translucent fountain mist ─────────────────────────
    spout = float(w.get('spout', 0.0) or 0.0)
    if spout > 0.03:
        rw, yc, ht, hb = _prof(0.270); bh = tp(116.0 - 224.0 * 0.270, 0.0, yc + ht + 0.6)
        if bh[2] > 0.0:
            bx,by = bh[:2]
            hp = spout*(111+5*math.sin(t*4))*sc
            bright = (255,254,249)
            # A narrow stem opens into wind-swept vapour; coarse droplets
            # follow short arcs instead of freezing at the plume's apex.
            steps = 38 if lod else 15
            for i in range(steps):
                f = i/steps
                x = bx+sc*f*(7+2.6*math.sin(4*t+f*4))
                _puff(screen,x,by-hp*f,(5+21*f*f)*sc,bright,spout*(148-123*f))
            for sign in (-1,1):
                for j in range(13 if lod else 6):
                    f = (t*.92+j/(13 if lod else 6)+sign*.05)%1
                    spread = (24+9*math.sin(j*4.3))*sign
                    x = bx+(spread*f+17*f*f)*sc*spout
                    y = by-(.44+f*1.45-f*f)*hp
                    _puff(screen,x,y,(6+21*f)*sc,foam,spout*(1-f)*99)
                for j in range(12 if lod else 3):
                    f = (t*1.32+j*.618+sign*.04)%1
                    x = bx+sc*(5+sign*(23+17*math.sin(j*7.4))*f+7*f*f)*spout
                    y = by-hp*(.42+1.4*f-1.65*f*f)*(.8+.25*math.cos(j*3.1))
                    _puff(screen,x,y,(1.1+.7*math.sin(j*5))*sc,bright,spout*(1-f)*215)

    # ── ballistic droplets from the simulation ──────────────────────────────
    drops = w.get('drops') or ()
    if drops:
        dcol = _mix(foam, (255, 255, 255), 0.4); dtail = _mix(foam, shal, 0.45)
        for x, y, dz, vx, vy, vz, age, life in drops:
            f = age / life; sx, sy = cam.world_to_screen(x, y); py = sy - dz * sc
            if sx < -20.0 or sx > W + 20.0 or py < -20.0 or py > H + 20.0:
                continue
            if lod == 0:
                if f < 0.85:
                    pygame.draw.circle(screen, dcol, (int(sx), int(py)), 1)
                continue
            rr = max(1.0, (2.3 - 1.1 * f) * sc)
            if rr > 1.5:
                pygame.draw.aaline(screen, dtail, (sx - vx * sc * 0.032, py - (vy * 0.5 - vz) * sc * 0.032), (sx, py))
            pygame.draw.circle(screen, dcol, (int(round(sx)), int(round(py))), int(round(rr)))
            if lod == 2 and rr > 1.7:
                pygame.draw.circle(screen, (255, 255, 255), (int(round(sx - rr * 0.3)), int(round(py - rr * 0.3))),
                                   max(1, int(round(rr * 0.42))))
