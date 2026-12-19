"""A folded route monogram and the map's own small pictograms."""
from functools import lru_cache
import math
from typing import NamedTuple

import pygame

INK = (27,51,46)
PAPER = (255,252,242)
WARM = (255,188,68)
RED = (187,63,42)
GREEN = (20,111,83)
MUTED = (86,105,96)
LIGHT = (229,237,223)


class Palette(NamedTuple):
    surface: tuple
    hover: tuple
    text: tuple
    muted: tuple
    green: tuple
    red: tuple
    water: tuple
    land: tuple
    road: tuple


DAY = Palette(PAPER,LIGHT,INK,MUTED,GREEN,RED,(102,163,161),(217,221,164),(92,119,89))
NIGHT = Palette((25,39,37),(47,66,61),(250,247,229),(178,197,186),(119,227,182),
                (255,147,124),(31,62,66),(74,94,75),(177,188,152))


@lru_cache(maxsize=10)
def city_mark(size):
    # The left fold is an A, the right fold a shore road seen from above.
    n = size*4
    canvas = pygame.Surface((n,n),pygame.SRCALPHA)
    def shape(color,*points):
        pygame.draw.polygon(canvas,color,[(round(x*n/64),round(y*n/64)) for x,y in points])
    shape((17,90,75),(3,54),(29,7),(38,6),(32,31),(20,54))
    shape((85,204,159),(3,54),(29,7),(38,6),(15,48))
    shape((224,102,50),(29,7),(38,6),(61,54),(44,54),(32,28))
    shape((255,195,72),(29,7),(38,6),(61,54),(51,49))
    shape((249,143,49),(19,47),(44,36),(52,48),(13,58))
    shape((255,223,132),(19,47),(44,36),(46,40),(13,58))
    shape((29,114,93),(23,55),(49,48),(40,57),(20,60))
    return pygame.transform.smoothscale(canvas,(size,size))


@lru_cache(maxsize=144)
def mark(kind,size,color=INK):
    n = size*5
    img = pygame.Surface((n,n),pygame.SRCALPHA)
    k = n/32
    def p(x,y): return round(x*k),round(y*k)
    def dot(x,y,r,c=color): pygame.draw.circle(img,c,p(x,y),round(r*k))
    def line(*pts,w=2.65,c=color):
        coords = [p(*point) for point in pts]
        pygame.draw.lines(img,c,False,coords,max(1,round(w*k)))
        for point in coords:
            pygame.draw.circle(img,c,point,round(w*k/2))
    def area(*pts,c=color): pygame.draw.polygon(img,c,[p(*q) for q in pts])
    def ring(x,y,r,w=2.4,c=color):
        pygame.draw.circle(img,c,p(x,y),round(r*k),max(1,round(w*k)))
    def arc(x,y,r,start,span):
        return [(x+math.cos(start+span*j/20)*r,y+math.sin(start+span*j/20)*r) for j in range(21)]
    hole = (0,0,0,0)
    if kind=='start':
        line((4,12),(27,4),(19,28),(14,17),(4,12),w=2.9)
        line((14,17),(25,6),w=2.3)
    elif kind=='end':
        line((6,28),(6,5),w=2.9)
        area((6,5),(12,3),(21,6),(28,4),(28,18),(21,20),(13,17),(6,19))
        area((13,6),(20,8),(20,14),(13,12),c=hole)
        line((3,28),(10,28),w=2.5)
    elif kind=='acak':
        # A tipped die rather than the playback shuffle symbol.
        def tilt(x,y): return 16+x*.96+y*.28,16+y*.96-x*.28
        line(*[tilt(x,y) for x,y in ((-8,-11),(8,-11),(11,-8),(11,8),(8,11),(-8,11),(-11,8),(-11,-8),(-8,-11))])
        for xy in ((0,0),(-5,-5),(5,5),(-5,5),(5,-5)):
            dot(*tilt(*xy),1.9)
    elif kind=='play':
        area((8,6),(10,5),(28,15),(28,17),(10,27),(8,26))
        for x,y in ((9,6.5),(9,25.5),(26.5,16)):
            dot(x,y,1.7)
    elif kind=='go':
        line((4,16),(27,16),w=3.1)
        line((17,6),(27,16),(17,26),w=3.1)
    elif kind=='thumb':
        dot(16,16,13)
        dot(16,16,6,WARM)
    elif kind=='pause':
        for x in (10,22): line((x,7),(x,25),w=6.4)
    elif kind=='reset':
        line(*arc(16,16,11.4,-math.pi*.87,math.pi*1.65),w=2.85)
        line((5,4),(5.5,12),(13,11),w=2.85)
    elif kind=='places':
        line((11,26),(5,26),(3,29),(29,29),(27,26),(21,26),w=2.1)
        dot(16,11,9.7)
        area((7.4,15),(24.6,15),(16,26))
        dot(16,11,4.15,hole)
    elif kind=='guide':
        line((16,26),(9,23),(3,23),(3,6),(10,6),(16,9),(22,6),(29,6),(29,23),(23,23),(16,26))
        line((16,10),(16,25),w=2.25)
    elif kind=='more':
        line((3,10),(16,4),(29,10),(16,16),(3,10),w=2.4)
        line((3,16),(16,22),(29,16),w=2.4)
        line((3,22),(16,28),(29,22),w=2.4)
    elif kind=='down':
        line((7,12),(16,21),(25,12),w=3.3)
    elif kind in ('prev','next'):
        s = 1 if kind=='next' else -1
        area((16+6*s,16),(16-9*s,6),(16-9*s,26))
        line((16+9*s,7),(16+9*s,25),w=3)
    elif kind=='center':
        for a in range(4):
            x,y=math.cos(a*math.pi/2),math.sin(a*math.pi/2)
            line((16+x*11-y*4,16+y*11+x*4),(16+x*11-y*11,16+y*11+x*11),(16+x*4-y*11,16+y*4+x*11))
        dot(16,16,4)
    elif kind in ('in','out'):
        line((6,16),(26,16),w=3)
        if kind=='in': line((16,6),(16,26),w=3)
    elif kind=='theme':
        ring(16,16,13)
        area(*arc(16,16,11,math.pi/2,math.pi))
    elif kind=='moon':
        dot(15,17,12)
        dot(21,11,11,hole)
        area((23,2),(24.5,7.5),(30,9),(24.5,10.5),(23,16),(21.5,10.5),(16,9),(21.5,7.5))
    elif kind=='summer':
        dot(16,16,7)
        for j in range(8):
            a = math.pi*j/4
            line(*[(16+math.cos(a)*r,16+math.sin(a)*r) for r in (10.5,14)],w=2.4)
    elif kind=='winter':
        for j in range(6):
            a = math.pi*j/3
            def flake(x,y): return 16+math.sin(a)*x+math.cos(a)*y,16+math.cos(a)*x-math.sin(a)*y
            line((16,16),flake(14,0),w=2.1)
            line(flake(11,-3.5),flake(7,0),flake(11,3.5),w=1.9)
    elif kind=='rain':
        dot(9,14,6); dot(16,11,8); dot(23,14,6)
        line((9,17),(23,17),w=6)
        for x in (10,17,24): line((x,23),(x-2,28),w=2.4)
    elif kind=='spring':
        for j in range(5):
            a=math.tau*j/5-math.pi/2
            dot(16+math.cos(a)*8.5,16+math.sin(a)*8.5,5.4)
        dot(16,16,7); dot(16,16,3.75,hole)
    elif kind=='check':
        line((4,16),(12,24),(28,7),w=3.6)
    return pygame.transform.smoothscale(img,(size,size))


def icon(screen,kind,center,size=20,color=INK):
    pic = mark(kind,size,color)
    screen.blit(pic,pic.get_rect(center=center),special_flags=pygame.BLEND_PREMULTIPLIED)
