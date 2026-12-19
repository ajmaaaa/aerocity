from assets.components.terrain import beach, contains
from src.core.graph import project


class Pulau:
    """Geometry used for placement, drawing, the minimap and coastal navigation."""
    def __init__(self, rim, phase):
        self.grass = [project(*p) for p in rim]
        self.sand = beach(rim, 52, phase)
        self.surf = beach(rim, 76, phase)
        self.reef = beach(rim, 172, phase)
        xs, ys = zip(*self.sand)
        self.bounds = min(xs), min(ys), max(xs), max(ys)
        self.x, self.y = (min(xs)+max(xs))/2, (min(ys)+max(ys))/2
        self.rad_c, self.rad_r = (max(xs)-min(xs))/2, (max(ys)-min(ys))/2

    def is_point_inside(self, pt):
        x0, y0, x1, y1 = self.bounds
        return x0 <= pt[0] <= x1 and y0 <= pt[1] <= y1 and contains(self.grass, pt)
