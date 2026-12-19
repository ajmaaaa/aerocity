"""The same road and direction rules are used by routing, traffic and rendering."""
import math


class Node:
    def __init__(self, x, y):
        self.x, self.y = float(x), float(y)
        self.edges = []
        self.is_roundabout = False
        self.signal = None
        self.eval_step = self.disc_step = math.inf

    @property
    def point(self):
        return self.x, self.y

    def connections(self, reverse=False):
        for edge in self.edges:
            outgoing = edge[0] is self
            if getattr(edge, 'one_way', False) and outgoing == reverse:
                continue
            yield edge, edge[1] if outgoing else edge[0]


class Road(tuple):
    """Incident at both endpoints; a one-way road is traversable only from a to b."""
    kind: str
    one_way: bool
    parent: "Road | None"

    def __new__(cls, a, b, kind='street', one_way=False, parent=None):
        road = super().__new__(cls, (a, b))
        road.kind = kind
        road.one_way = one_way
        road.parent = parent
        return road

    @property
    def half_width(self):
        if self.one_way:
            return 33
        return 60 if self.kind in ('avenue', 'bridge') else 48


def project(u, v):
    return u - v, (u + v) * 0.5


def unproject(x, y):
    return y + x * 0.5, y - x * 0.5


def distance(p, q):
    return math.hypot(q[0] - p[0], 2 * (q[1] - p[1]))


def direction(p, q):
    length = distance(p, q)
    return (q[0] - p[0]) / length, (q[1] - p[1]) * 2 / length


def offset(p, axis, along, left=0.0):
    """Translate in ground units. Left-hand traffic, with screen y increasing down."""
    dx, dy = axis
    return p[0] + dx * along + dy * left, p[1] + (dy * along - dx * left) * 0.5
