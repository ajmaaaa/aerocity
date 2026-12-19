"""Bidirectional A* over directed roads, including temporary points on a road."""
import math
import time
from contextlib import contextmanager

from src.algorithm.heuristic import euclidean_distance
from src.algorithm.min_heap import MinHeap
from src.core.graph import Road, distance
from src.core.lanes import Track, drive_plan, oriented


@contextmanager
def route_graph(city, start, end, start_edge, end_edge):
    """Split each selected road once, preserving direction and its original lane."""
    curves = city.get('edge_curves', {})
    insert = {}
    for node, edge in ((start, start_edge), (end, end_edge)):
        if edge is not None:
            insert.setdefault(edge, []).append(node)
    if not insert:
        yield city['nodes'], city['edges'], curves
        return
    nodes = list(city['nodes'])
    edges = [e for e in city['edges'] if e not in insert]
    curves = dict(curves)
    old = {n: n.edges for e in insert for n in e}
    try:
        for n in old:
            n.edges = [e for e in old[n] if e not in insert]
        for edge, new in insert.items():
            a, b = edge
            line = Track(oriented(edge, a, curves))
            for n in new:
                n.edges = []
            nodes.extend(new)
            new.sort(key=lambda n: line.closest(n.point))
            u, s = a, 0.0
            for v in [*new, b]:
                t = line.length if v is b else line.closest(v.point)
                part = Road(u, v, getattr(edge, 'kind', 'street'), getattr(edge, 'one_way', False), edge)
                edges.append(part)
                u.edges.append(part)
                v.edges.append(part)
                curves[id(part)] = line.portion(s, t)
                u, s = v, t
        yield nodes, edges, curves
    finally:
        for n, original in old.items():
            n.edges = original


def run_astar_anim(start, end, nodes, edge_curves=None, *, lanes=None):
    t0 = time.perf_counter()
    for n in nodes:
        n.eval_step = n.disc_step = math.inf
    start.disc_step = end.disc_step = 0.0
    if start is end:
        start.eval_step = 0.0
        return [], [], 0.0, 0.0, 0.0
    # Balanced potentials sum to zero. Unlike terminating at first contact,
    # this allows a cheaper meeting point to replace a tentative one.
    potential = {n: (euclidean_distance(n, end)-euclidean_distance(n, start))/2 for n in nodes}
    queues = MinHeap(), MinHeap()
    queues[0].put(start, potential[start])
    queues[1].put(end, -potential[end])
    costs = ({start: 0.0}, {end: 0.0})
    closed = set(), set()
    parents = {}, {}
    best, meeting = math.inf, None
    searches = []
    clock = 0.0
    while not queues[0].empty() and not queues[1].empty():
        if queues[0].elements[0][0] + queues[1].elements[0][0] >= best:
            break
        side = int(len(closed[0]) > len(closed[1]))
        current = queues[side].get()
        if current in closed[side]:
            continue
        closed[side].add(current)
        current.eval_step = min(clock, current.eval_step)
        for edge, other in current.connections(reverse=bool(side)):
            if other in closed[side]:
                continue
            points = oriented(edge, current, edge_curves)
            cost = costs[side][current] + sum(distance(p, q) for p, q in zip(points, points[1:]))
            if cost >= costs[side].get(other, math.inf):
                continue
            parents[side][other] = current, edge
            costs[side][other] = cost
            queues[side].put(other, cost + (-1 if side else 1)*potential[other])
            other.disc_step = min(other.disc_step, clock+.22)
            searches.append({'from': current, 'to': other, 'curve': points,
                             'dir': 'b' if side else 'f', 'start': clock, 'end': clock+.22})
            total = cost + costs[1-side].get(other, math.inf)
            if total < best:
                best, meeting = total, other
        clock += .112
    elapsed = (time.perf_counter()-t0)*1000
    if meeting is None:
        return searches, [], 0.0, elapsed, clock+.22
    path = []
    n = meeting
    while n is not start:
        prev, edge = parents[0][n]
        path.append((prev, n, edge))
        n = prev
    path.reverse()
    n = meeting
    while n is not end:
        nxt, edge = parents[1][n]
        path.append((n, nxt, edge))
        n = nxt
    plan, finish = drive_plan(path, edge_curves, lanes, clock+.32)
    return searches, plan, best, elapsed, finish
