"""Build a softened shoreline around an occupied, row-convex set of blocks."""
import math
from src.core.graph import project


def outline(rows):
    # Clockwise in the u,v plane. Keep recesses between headlands, not a hull.
    corners = []
    for a, b, c, d in rows:
        corners.extend(((c, b), (c, d)))
    for a, b, c, d in reversed(rows):
        corners.extend(((a, d), (a, b)))
    unique = [p for i, p in enumerate(corners) if p != corners[i-1]]
    return [p for i, p in enumerate(unique)
            if not (unique[i-1][0] == p[0] == unique[(i+1) % len(unique)][0] or
                    unique[i-1][1] == p[1] == unique[(i+1) % len(unique)][1])]


def _mix(a, b, t):
    return (a[0] + (b[0]-a[0])*t, a[1] + (b[1]-a[1])*t)


def coast(rows, rng, quay_u=None):
    loop = outline(rows)
    sides = []
    for a, b in zip(loop, loop[1:] + loop[:1]):
        length = math.dist(a, b)
        normal = (b[1]-a[1])/length, (a[0]-b[0])/length
        quay = a[0] == b[0] == quay_u
        margin = 178 if quay else rng.uniform(166, 293)
        sides.append((normal, margin, quay))
    corners = []
    for i, (u, v) in enumerate(loop):
        for j in (i-1, i):
            (du, dv), margin, _ = sides[j]
            u += du * margin
            v += dv * margin
        corners.append((u, v))

    arcs = []
    for i, p in enumerate(corners):
        a, b = corners[i-1], corners[(i+1) % len(corners)]
        radius = min(0.41*math.dist(a, p), 0.41*math.dist(p, b), rng.uniform(245, 430))
        arcs.append((_mix(p, a, radius/math.dist(a, p)), _mix(p, b, radius/math.dist(p, b))))
    rim = []
    for i, p in enumerate(corners):
        start, end = arcs[i]
        for j in range(9):
            t = j/9
            rim.append(_mix(_mix(start, p, t), _mix(p, end, t), t))
        next_start = arcs[(i+1) % len(arcs)][0]
        n = max(2, math.ceil(math.dist(end, next_start)/74))
        (du, dv), _, quay = sides[i]
        amp, phase = rng.uniform(42, 110), rng.uniform(0, 6.28)
        for j in range(n):
            t = j/n
            x, y = _mix(end, next_start, t)
            wave = 0 if quay else math.sin(t*math.pi)**2 * (
                amp*math.sin(j*0.38 + phase) + 17*math.sin(j*0.93 + phase) + 24)
            rim.append((x+du*wave, y+dv*wave))
    return rim


def beach(rim, width, phase):
    outer = []
    for i, (u, v) in enumerate(rim):
        a, b = rim[i-1], rim[(i+1) % len(rim)]
        norm = math.dist(a, b)
        d = width * (0.83 + 0.19*math.sin(phase+0.24*i) + 0.08*math.sin(phase+i*0.47)) / norm
        outer.append(project(u+(b[1]-a[1])*d, v-(b[0]-a[0])*d))
    return outer


def contains(poly, p):
    x, y = p
    inside = False
    ax, ay = poly[-1]
    for bx, by in poly:
        if (ay > y) != (by > y) and x < ax + (y-ay)*(bx-ax)/(by-ay):
            inside = not inside
        ax, ay = bx, by
    return inside
