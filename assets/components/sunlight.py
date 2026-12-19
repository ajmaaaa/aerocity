"""Soft ground projections, computed once when building the city atlas."""
import math

import pygame


# The bright sides of the models face the upper-left key light. One unit
# of elevation displaces a shadow by this much on the isometric ground.
SUN_X, SUN_Y = .62, -.115
INK = (35, 50, 66)


class Sunprint:
    def __init__(self, width, height):
        self.cx = math.ceil(width*.5)+12
        self.cy = math.ceil(width*.25-SUN_Y*height)+12
        self.image = pygame.Surface((2*self.cx+math.ceil(height*SUN_X),
                                     self.cy+math.ceil(width*.25)+12), pygame.SRCALPHA)

    def _project(self, u, v, z=0):
        return self.cx+u-v+SUN_X*z, self.cy+(u+v)*.5+SUN_Y*z

    def face(self, vertices):
        # Pavement, markings and thin foundation slabs are receivers, not
        # tall objects. Never extrude a whole site from its plot width.
        if any(len(p)>2 and p[2]>4 for p in vertices):
            pygame.draw.polygon(self.image, INK, [self._project(*p) for p in vertices])

    def line(self, vertices, width):
        if width>=1.5 and any(len(p)>2 and p[2]>4 for p in vertices):
            pygame.draw.lines(self.image, INK, False, [self._project(*p) for p in vertices],round(width))

    def finish(self, span, limit=288):
        rect = self.image.get_bounding_rect()
        if not rect.w:
            return None
        radius = max(1,round(span*.006))
        rect = rect.inflate(radius*6,radius*6).clip(self.image.get_rect())
        pic = pygame.transform.gaussian_blur(self.image.subsurface(rect),radius)
        if rect.w>limit:
            pic = pygame.transform.smoothscale(pic,(limit,max(1,round(rect.h*limit/rect.w))))
        # Straight alpha: the same stamp fades at twilight and in rain.
        # Extend its colour outside the fuzzy edge before filtering at runtime.
        pic.fill(INK,special_flags=pygame.BLEND_RGB_MAX)
        return pic, ((self.cx-rect.x)/span,(self.cy-rect.y)/span,rect.w/span,rect.h/span)


def tree_print(tree):
    image,_,(x,y) = tree
    w,h = image.get_size()
    sun = Sunprint(w,h)
    # Flatten the real seasonal crown, including the gaps in a palm frond.
    # The trunk stays rooted at the original anchor in every projection.
    mask = pygame.mask.from_surface(image)
    for component in mask.connected_components(8):
        points = [(sun.cx+(y-v)*SUN_X+(u-x)*.35,sun.cy+(y-v)*SUN_Y+(u-x)*.42)
                  for u,v in component.outline()]
        pygame.draw.polygon(sun.image,INK,points)
    pygame.draw.ellipse(sun.image,INK,(sun.cx-14,sun.cy-6,28,12))
    return sun.finish(w,96)
