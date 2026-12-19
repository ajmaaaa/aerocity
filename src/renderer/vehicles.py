"""Small cars, vans and buses in a heading-relative three-dimensional basis."""
import math
from functools import lru_cache
import pygame
from assets.components.diorama import shade


@lru_cache(maxsize=64)
def _body(model, paint, heading, pixels):
    bus, van = model == 'bus', model == 'van'
    length = 76 if bus else 52 if van else 44
    half, w = length/2, 12 if bus or van else 10
    scale = 3*pixels / length
    size = round(pixels*4.3)+6
    pic = pygame.Surface((size,size), pygame.SRCALPHA)
    ang = heading*math.tau/96
    dx,dy = math.cos(ang),math.sin(ang)
    near, end = 1 if dx >= 0 else -1, 1 if dy >= 0 else -1
    def p(f,r,h):
        return size/2+scale*(f*dx-r*dy),size*.61+scale*((f*dy+r*dx)*.5-h)
    def quad(col,*vertices):
        pygame.draw.polygon(pic,col,[p(*v) for v in vertices])
    def strip(col, pts, width):
        pygame.draw.lines(pic,col,False,[p(*v) for v in pts],max(1,round(width*scale)))
    def deck(a,b,width,z):
        return [(a,-width,z),(b,-width,z),(b,width,z),(a,width,z)]
    def shell(base, cap, col, top):
        i = 2 if near == 1 else 0
        j = 1 if end == 1 else 3
        for k in (i,j):
            m = (k+1)%4
            quad(shade(col,.80 if k == i else .65),base[k],base[m],cap[m],cap[k])
        quad(top,*cap)
    a,b = -half,half
    quad((29,39,48,110),*deck(a-1,b+1,w+1,0))
    shell(deck(a+1,b-1,w-1,2),deck(a,b,w,5), (51,54,59),paint)
    shell(deck(a,b,w,5),deck(a+1,b-1,w,11),paint,shade(paint,1.07))
    for x in (-half*.62,half*.64):
        for radius,tyre in ((4.7,(36,41,46)),(2.4,(197,199,189)),(1.0,(97,100,108))):
            pts = [p(x+radius*math.cos(i*math.pi/7),near*(w+.3),4.1+radius*math.sin(i*math.pi/7)) for i in range(14)]
            pygame.draw.polygon(pic,tyre,pts)
    roof = 27 if bus else 23 if van else 18
    back,front = (a+1,b-1) if bus else (a+1,b-5) if van else (a+6,b-8)
    inset = 1 if bus or van else 3.5
    glass = (75,116,125) if end == 1 else (67,92,104)
    top = deck(back+inset,front-inset,w-1.4,roof)
    shell(deck(back,front,w-.5,11),top,glass,(244,236,215) if bus else shade(paint,1.15))
    f = 5 if bus else 2
    for i in range(1,f):
        x = back+(front-back)*i/f
        strip(paint,[(x,near*(w-.45),11),(x,near*(w-1.4),roof)],1.7)
    if van:
        quad(paint,(back,near*w,10),(4,near*w,10),(4,near*(w-1.4),roof),(back+1,near*(w-1.4),roof))
    if bus:
        quad((164,173,169),*deck(-19,4,7,roof+.7))
        strip((255,212,111),[(a,near*w,9),(b,near*w,9)],2.2)
    if model == 'taxi':
        quad((245,234,194),*deck(-4,2,5,roof+2.5))
    if model == 'route':
        quad((255,248,222),*deck(-8,5,2,roof+.5))
    for side in (-1,1):
        x = end*(half-.3)
        quad((255,249,206) if end > 0 else (251,66,39), (x,side*(w-1),6), (x,side*4,6),
             (x,side*4,9),(x,side*(w-1),9))
    strip((37,47,54),[(end*half,-4,6),(end*half,4,6)],2.3)
    out = pygame.transform.smoothscale(pic.premul_alpha(), (size//3,size//3))
    return out, out.get_width()//2, round(out.get_height()*.61)


def draw_car(screen, cam, car, xy, axis):
    z = cam.zoom
    x,y = cam.world_to_screen(*xy)
    heading = round(math.atan2(axis[1],axis[0])*96/math.tau)%96
    image,ax,ay = _body(car.model,car.color,heading,max(6, round(z*car.length)))
    screen.blit(image,(round(x)-ax,round(y)-ay),special_flags=pygame.BLEND_PREMULTIPLIED)
