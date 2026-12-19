def catmull_rom(p0, p1, p2, p3, t):
    t2 = t * t
    t3 = t2 * t
    # Koefisien Catmull-Rom yang lebih stabil
    f1 = -0.5*t3 + t2 - 0.5*t
    f2 =  1.5*t3 - 2.5*t2 + 1.0
    f3 = -1.5*t3 + 2.0*t2 + 0.5*t
    f4 =  0.5*t3 - 0.5*t2
    x = p0[0]*f1 + p1[0]*f2 + p2[0]*f3 + p3[0]*f4
    y = p0[1]*f1 + p1[1]*f2 + p2[1]*f3 + p3[1]*f4
    return x, y

def cubic_bezier(p0, p1, p2, p3, t):
    u = 1.0 - t
    tt = t * t
    uu = u * u
    uuu = uu * u
    ttt = tt * t
    x = uuu*p0[0] + 3*uu*t*p1[0] + 3*u*tt*p2[0] + ttt*p3[0]
    y = uuu*p0[1] + 3*uu*t*p1[1] + 3*u*tt*p2[1] + ttt*p3[1]
    return x, y


def find_closest_road_point(wx, wy, edges, edge_curves=None):
    """Snap to a directed road's centerline in ground rather than screen units."""
    from src.core.graph import distance
    from src.core.lanes import Track, oriented, RING

    point = (wx, wy)
    best_dist = float('inf')
    best_pt = best_edge = None
    for edge in edges:
        track = Track(oriented(edge, edge[0], edge_curves))
        start = RING + 42 if edge[0].is_roundabout else 0
        end = track.length - (RING + 42 if edge[1].is_roundabout else 0)
        s = min(end, max(start, track.closest(point)))
        if s < 10:
            s = 0
        elif track.length - s < 10:
            s = track.length
        p, _ = track.sample(s)
        d = distance(p, point)
        if d < best_dist:
            best_dist, best_pt, best_edge = d, p, edge
    return best_pt, best_edge

