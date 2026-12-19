"""Small isometric painter for cached models. Coordinates are u, v, height."""
import pygame
from assets.components.sunlight import Sunprint


def shade(color, factor):
    return tuple(min(255, int(c*factor)) for c in color[:3])


class Model:
    def __init__(self, size, origin, samples=1):
        self.samples = samples
        self.origin = origin
        self.bounds = pygame.Rect(0,0,0,0)
        self.bounds.center = self.at(0,0,0)
        self.image = pygame.Surface((size[0]*samples,size[1]*samples), pygame.SRCALPHA)
        self.lights = pygame.Surface(self.image.get_size(), pygame.SRCALPHA)
        self.sun = Sunprint(*size)

    def at(self, u, v, z):
        return round((self.origin[0]+u-v)*self.samples), round((self.origin[1]+(u+v)*.5-z)*self.samples)

    def face(self, color, *vertices, lit=None):
        self.sun.face(vertices)
        points = [self.at(*p) for p in vertices]
        self.bounds.union_ip(pygame.draw.polygon(self.image, color, points))
        if self.samples == 1:
            pygame.draw.aalines(self.image, color, True, points)
        # Opaque front geometry also occludes luminous surfaces behind it.
        pygame.draw.polygon(self.lights, lit or (0, 0, 0, 0), points)

    def line(self, color, a, b, width=1, lit=None):
        self.sun.line((a,b),width)
        p, q = self.at(*a), self.at(*b)
        width = max(1,round(width*self.samples))
        if width > 1:
            self.bounds.union_ip(pygame.draw.line(self.image, color, p, q, width))
        else:
            self.bounds.union_ip(pygame.draw.aaline(self.image, color, p, q))
        pygame.draw.line(self.lights, lit or (0,0,0,0), p, q, width)

    def box(self, a, b, c, d, z, top, color, left=None, right=None):
        if z < top:
            self.face(left or shade(color, .88), (a,d,z), (c,d,z), (c,d,top), (a,d,top))
            self.face(right or shade(color, .68), (c,b,z), (c,d,z), (c,d,top), (c,b,top))
        self.face(color, (a,b,top), (c,b,top), (c,d,top), (a,d,top))

    def finish(self):
        rect = self.bounds.inflate(2*self.samples,2*self.samples).clip(self.image.get_rect())
        return (self.image.subsurface(rect),self.lights.subsurface(rect),
                (self.origin[0]*self.samples-rect.x,self.origin[1]*self.samples-rect.y),
                self.sun.finish(rect.w/self.samples))
