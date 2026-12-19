"""Metric lanes and smooth junction turns shared by ambient traffic and A*."""
import math
from bisect import bisect_right
from itertools import accumulate

from src.core.geometry import cubic_bezier
from src.core.graph import direction, distance, offset

CRUISE = 182.0
RING = 140.25
STOP = 117.0


class Track:
    def __init__(self, points):
        self.points = [points[0]]
        self.axes = []
        lengths = []
        for p in points[1:]:
            prev = self.points[-1]
            ds = distance(prev, p)
            if ds > .0001:
                self.axes.append(direction(prev, p))
                self.points.append(p)
                lengths.append(ds)
        self.stations = list(accumulate(lengths, initial=0.0))
        self.length = self.stations[-1]

    def sample(self, s):
        if not self.axes:
            return self.points[0], (1.0, 0.0)
        s = min(self.length, max(0, s))
        i = min(len(self.axes)-1, bisect_right(self.stations, s)-1)
        return offset(self.points[i], self.axes[i], s-self.stations[i]), self.axes[i]

    def closest(self, point):
        best = math.inf
        at = 0.0
        for i, (dx, dy) in enumerate(self.axes):
            p = self.points[i]
            s = (point[0]-p[0])*dx + (point[1]-p[1])*dy*2
            s = max(0, min(self.stations[i+1]-self.stations[i], s))
            d = distance(point, offset(p, (dx, dy), s))
            if d < best:
                best, at = d, self.stations[i]+s
        return at

    def portion(self, a, b):
        return [self.sample(a)[0], *(p for s, p in zip(self.stations, self.points) if a < s < b),
                self.sample(b)[0]]


def parallel(points, left):
    if not left:
        return points
    result = []
    for i, p in enumerate(points):
        axis = direction(points[max(i-1, 0)], points[min(i+1, len(points)-1)])
        result.append(offset(p, axis, 0, left))
    return result


def oriented(edge, src, curves):
    line = curves.get(id(edge)) if curves else None
    if not line:
        line = [edge[0].point, edge[1].point]
    return line if edge[0] is src else line[::-1]


class Lane(Track):
    def __init__(self, edge, src, curves):
        self.src = src
        self.dst = edge[1] if edge[0] is src else edge[0]
        self.road = edge
        width = getattr(edge, 'half_width', 48)
        self.left = 0 if getattr(edge, 'one_way', False) else width/2
        line = oriented(edge, src, curves)
        center = Track(line)
        # Do not shorten clicks on the same segment into an inverted curve.
        def cut(node):
            if node.is_roundabout:
                return RING+42
            if len(node.edges) < 3:
                return 0
            return min(STOP, center.length*.4)
        self.entry, self.exit = cut(src), cut(self.dst)
        super().__init__(parallel(center.portion(self.entry, center.length-self.exit), self.left))


def lane_graph(nodes, curves):
    return {(u, v): Lane(e, u, curves) for u in nodes for e, v in u.connections()}


def turn(incoming, outgoing):
    center = incoming.dst
    p, t = incoming.points[-1], incoming.axes[-1]
    q, d = outgoing.points[0], outgoing.axes[0]
    if center.is_roundabout:
        # Clockwise circulation: enter tangent to the outer ring, not over the garden.
        def bearing(point):
            return math.atan2(2*(point[1]-center.y), point[0]-center.x)
        a, b = bearing(p)+.25, bearing(q)-.25
        sweep = (b-a) % math.tau
        count = max(5, math.ceil(sweep*9))
        arc = [(center.x+RING*math.cos(a+sweep*i/count),
                center.y+RING*.5*math.sin(a+sweep*i/count)) for i in range(count+1)]
        return Track([p, offset(p, t, 23), *arc, offset(q, d, -23), q])
    if distance(p, q) < .01:
        return Track([p])
    handle = min(distance(p, q)*.42, max(14, incoming.exit*.78), max(14, outgoing.entry*.78))
    p1, p2 = offset(p, t, handle), offset(q, d, -handle)
    return Track([cubic_bezier(p, p1, p2, q, i/14) for i in range(15)])


def drive_plan(path, curves, lanes, start_time):
    """Use the actual lane even when temporary A* nodes split it under a pin."""
    pieces = []
    prev = None
    at = start_time
    for src, dst, e in path:
        parent = getattr(e, 'parent', None)
        root = parent if parent is not None else e
        a, b = root if e[0] is src else root[::-1]
        lane = lanes.get((a, b)) if lanes else None
        if lane is None:
            lane = Lane(root, a, curves)
        if prev is not None:
            bend = turn(prev, lane)
            if bend.length > 0.01:
                end = at + bend.length / CRUISE
                pieces.append(dict(start=at, end=end, curve=bend.points, lane=prev, track=bend,
                                   s0=0.0, s1=bend.length, to=src, **{'from': src}))
                at = end
        s0 = 0.0 if a is src else lane.closest(src.point)
        s1 = lane.length if b is dst else lane.closest(dst.point)
        s1 = max(s0, s1)
        line = lane.points if s0 == 0 and s1 == lane.length else lane.portion(s0, s1)
        end = at + max(.001, (s1-s0)/CRUISE)
        pieces.append(dict(start=at, end=end, curve=line, lane=lane, track=lane,
                           s0=s0, s1=s1, to=dst, **{'from': src}))
        at = end
        prev = lane
    return pieces, at
