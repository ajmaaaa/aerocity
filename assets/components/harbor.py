"""One continuous working quay, with separate freight and passenger berths."""
import math
import pygame
from assets.components.diorama import Model, shade
from assets.components.precincts import _drum, _ring

IVORY = (251, 246, 220)
METAL = (66, 79, 83)
ORANGE = (242, 142, 44)
SUN = (255, 198, 60)
GLASS = (53, 108, 119)
LIT = (255, 212, 123, 238)
FREIGHT = ((190, 69, 52), (44, 125, 125), (243, 175, 56), (228, 227, 205), (85, 118, 151))


def _quay(m, lo, hi):
    m.box(-129, lo, 78, hi, -27, 1, (217, 207, 184), (151, 140, 125), (106, 102, 102))
    m.box(-129, lo, -79, hi, 1, 2, (134, 131, 125))
    for v in range(lo+14, hi-10, 38):
        m.line(IVORY, (-104,v,3), (-104,v+17,3), 2)
    m.box(67, lo, 78, hi, 1, 5, (251, 225, 162))
    for v in range(lo+9, hi-9, 29):
        m.box(76, v, 81, v+10, -22, 3, METAL)
        m.box(68, v, 75, v+6, 5, 11, ORANGE)
    for v in range(lo+42, hi-25, 81):
        m.line((186, 177, 160), (-78, v, 2), (65, v, 2))
        m.line(METAL,(-75,v,2),(-75,v,39),3)
        m.line(IVORY,(-75,v,39),(-65,v,39),4,lit=LIT)
        _ring(m,70,v,6,2.5,IVORY,10,LIT)


def _container(m, u, v, z, color, width=23, length=56):
    m.box(u, v, u+width, v+length, z, z+21, color)
    for j in range(4, length, 6):
        m.line(shade(color, .51), (u+width, v+j, z+2), (u+width, v+j, z+19), 2)
        m.line(shade(color, 1.12), (u+1, v+j, z+21), (u+width-1, v+j, z+21))
    for i in (5, width-5):
        m.line(shade(color,.56), (u+i,v+length,z+3), (u+i,v+length,z+18), 2)


def _freighter(m):
    # Flared stern, bow and dark waterline, with a stepped bridge aft.
    hull = [(99,-176), (113,-192), (183,-192), (199,-174), (199,132),
            (189,166), (149,212), (111,166), (99,132)]
    for z, shift, c in ((-24, 11, (32, 112, 115, 175)), (-16, 3, (242, 218, 172)),
                         (-10, 0, (167, 62, 44)), (3, 0, (42, 67, 78)), (13, 0, (54, 79, 85))):
        m.face(c, *((u+shift, v+shift, z) for u,v in hull))
    for i in range(3, len(hull)-1):
        a, b = hull[i:i+2]
        m.face((173, 64, 45), (*a,-14), (*b,-14), (*b,-5), (*a,-5))
        m.face((38, 67, 73) if i == 3 else (54, 78, 88), (*a,-5), (*b,-5), (*b,14), (*a,14))
        m.line(IVORY, (*a,14), (*b,14), 3)
    m.box(116,-174,180,-119,14,55,IVORY)
    m.box(109,-171,188,-124,55,72,GLASS)
    for v in range(-169,-123,10):
        m.line(IVORY,(188,v,55),(188,v,72),2)
    m.box(106,-174,191,-120,72,76,IVORY)
    m.box(121,-169,142,-144,76,98,(201,80,55))
    m.box(121,-169,142,-144,98,106,METAL)
    m.line(METAL,(162,-136,76),(162,-136,131),3)
    m.line(IVORY,(150,-136,118),(175,-136,118),3)
    for j in range(4):
        for i in range(3):
            for k in range(1+((j+i) % 3 != 0)):
                _container(m, 108+i*28, -106+j*61, 14+k*21, FREIGHT[(i+3*j+k)%5], 26)
    m.box(140, 161, 157, 177, 13, 23, IVORY)
    for u in (109, 189):
        m.line(METAL, (u,125,16), (u,152,18), 2)


def _gantry(m, v, high):
    # Twin A-frames, rails, lattice trolley beam, spreader and suspended load.
    for j in (v-27, v+27):
        for u in (-40, 45):
            m.box(u-8,j-7,u+8,j+12,1,13,METAL)
            tip = (12+(u*.30), j, high)
            m.line((156,83,42),(u,j,10),tip,12)
            m.line(ORANGE,(u-3,j,10),tip,8)
        m.line(SUN,(-22,j,60),(32,j,60),6)
        m.line(ORANGE,(-24,j,62),(24,j,high-15),4)
        m.line(ORANGE,(32,j,62),(0,j,high-15),4)
    m.box(-12,v-34,31,v+34,high-8,high+6,ORANGE)
    m.box(-76,v-13,196,v+13,high,high+8,SUN)
    m.box(-71,v-14,-41,v+14,high-23,high, (100, 98, 91))
    m.line(SUN, (4,v,high), (4,v,high+78), 10)
    m.line(IVORY,(4,v,high+78),(4,v,high+89),5,lit=LIT)
    for u in (-70, 98, 195):
        m.line(METAL, (4,v,high+73), (u,v,high+8), 2)
    for z in (high+9, high+21):
        m.line(ORANGE, (-74,v+13,z), (196,v+13,z), 4)
    for i in range(-74,190,18):
        m.line(SUN,(i,v+13,high+10),(i+9,v+13,high+21),3)
        m.line(SUN,(i+9,v+13,high+21),(i+18,v+13,high+10),3)
    m.box(25,v+11,44,v+31,high-22,high,IVORY,GLASS,GLASS)
    for x in (27,35):
        m.face(GLASS,(x,v+31,high-17),(x+6,v+31,high-17),
               (x+6,v+31,high-4),(x,v+31,high-4),lit=LIT)
    for x in (-65,62,129,192):
        _ring(m,x,v,high+10,3,IVORY,10,LIT)
    if v < 0:
        m.box(88,v-15,109,v+15,high-8,high,ORANGE)
        for j in (v-17, v+17):
            m.line(METAL, (98,j,high), (98,j,high-48), 2)
        _container(m, 86,v-22,high-70,FREIGHT[1],24,45)


def draw_hoist(screen, cam, anchor, seconds):
    """Lift on the apron, traverse the boom and lower over the hold."""
    x,y = cam.world_to_screen(*anchor)
    sc = cam.zoom
    t = seconds*math.tau/16
    u = 62-79*math.cos(t)
    height = 58+76*math.sin(t)**2
    def point(a, b, z):
        return x+(u+a-119-b)*sc, y+((u+a+119+b)/2-z)*sc
    for v in (-18,18):
        pygame.draw.aaline(screen,METAL,point(0,v,180),point(0,v,height))
    for vertices, color in (
        (((-12,22,0),(12,22,0),(12,22,-21),(-12,22,-21)),FREIGHT[0]),
        (((12,-22,0),(12,22,0),(12,22,-21),(12,-22,-21)),(136,64,53)),
        (((-12,-22,0),(12,-22,0),(12,22,0),(-12,22,0)),(235,127,86)),
    ):
        pygame.draw.polygon(screen,color,[point(a,b,height+z) for a,b,z in vertices])
    pygame.draw.line(screen,ORANGE,point(0,-17,180),point(0,17,180),max(2,round(sc*9)))


def _passenger_hall(m):
    # Glazed ferry terminal and folded shell roof.
    m.box(-64,-218,49,-22,2,17,(238,225,198))
    m.box(-56,-210,38,-30,17,76,IVORY,(75,146,151),GLASS)
    for j in range(-208,-31,14):
        m.face((87+(j%23),163,169), (39,j,26),(39,j+10,26),(39,j+10,68),(39,j,68),
               lit=LIT if j%3 else None)
        m.line(IVORY, (40,j,18),(40,j,76), 2)
    for z in (24,50,68):
        m.line(IVORY,(39,-210,z),(39,-30,z),2)
    for j in range(3):
        v = -224+j*68
        for i in range(14):
            def rib(k):
                return v+k*5, 76+25*math.sin(math.pi*k/14)
            a,z = rib(i)
            b,t = rib(i+1)
            m.face(shade(IVORY,.92+.08*math.sin(i*.35)), (-69,a,z),(58,a,z),(58,b,t),(-69,b,t))
            m.face((148,95,64),(58,a,z),(58,b,t),(58,b,t-6),(58,a,z-6))
    m.box(-58,-19,49,5,35,40,(214,108,69))
    for u in (-51, 38):
        m.line(IVORY,(u,0,2),(u,0,37),4)
    for j in range(5):
        m.box(-46,2+j*5,29,7+j*5,2,14-j*2,(234,221,194))


def _pier(m, v, length):
    m.box(78,v,length,v+22,-15,2,(195,143,91),(143,91,62),(112,74,58))
    for i in range(82,length-1,9):
        m.line((164,112,78),(i,v,3),(i,v+22,3))
    for i in range(100,length,48):
        m.box(i,v+18,i+6,v+24,-18,11,(96,78,71))
        m.box(i,v+18,i+6,v+24,10,14,IVORY)
        _ring(m,i+3,v+21,15,3,IVORY,10,LIT)


def _boat(m, u, v, length, beam, ferry=False):
    tip = length*.56
    hull = [(-length*.5,-beam*.44), (length*.24,-beam*.50), (tip,0),
            (length*.24,beam*.50), (-length*.47,beam*.44)]
    for z, c, drift in ((-20,(58,126,132,170),8),(-14,GLASS,0),(0,(216,217,206),0),(6,IVORY,0)):
        m.face(c, *((u+x+drift,v+y+drift,z) for x,y in hull))
    for i in range(1,4):
        x,y = hull[i]
        a,b = hull[i+1]
        m.face((166,191,193) if i < 3 else (223,223,207), (u+x,v+y,6),(u+a,v+b,6),
               (u+a-4,v+b*.85,-10),(u+x-4,v+y*.85,-10))
        m.line(IVORY, (u+x,v+y,6),(u+a,v+b,6),3)
    w = beam*.34
    a,b = u-length*.35,u+length*.16
    m.box(a,v-w,b,v+w,6,24,GLASS)
    m.box(a-3,v-w-3,b+4,v+w+3,24,28,IVORY)
    if ferry:
        for x in range(int(a)+4,int(b),13):
            m.line(IVORY,(x,v+w,7),(x,v+w,24),2)
        m.box(a+20,v-w+4,b-9,v+w-4,28,44,GLASS)
        m.box(a+16,v-w,b-6,v+w,44,49,(228,99,62))
        m.box(a+22,v-7,a+34,v+6,49,65,METAL)
        m.line(IVORY, (b-22,v,49), (b-22,v,79), 3)
    else:
        m.line(METAL,(u,v,28),(u,v,118),2)
        m.line(IVORY,(u,v,116),(u+length*.29,v,8))
        m.line(IVORY,(u,v,115),(a-12,v,8))
        m.face((207,86,56),(u,v,116),(u-24,v,108),(u,v,102))


def _lighthouse():
    m = Model((268,367),(134,286),samples=2)
    _drum(m,0,0,-8,3,85,78,(105,146,144),16)
    _drum(m,0,0,3,15,76,64,(164,153,127),15)
    for i in range(11):
        a = i*2.4
        _drum(m,62*math.cos(a),60*math.sin(a),4,13+i%4*3,17,10,(186,175,149),7)
    _drum(m,0,0,15,20,52,52,IVORY)
    for i in range(5):
        _drum(m,0,0,20+34*i,54+34*i,36-3*i,33-3*i,(208,73,48) if i%2 else IVORY)
        if i in (1,3):
            m.box(17,18,23,23,32+34*i,45+34*i,GLASS)
    _drum(m,0,0,190,197,23,37,METAL)
    _drum(m,0,0,197,201,37,37,IVORY)
    _drum(m,0,0,201,231,18,18,GLASS,12)
    for i in range(8):
        t=i*math.pi/4
        m.line(IVORY,(18*math.cos(t),18*math.sin(t),201),(18*math.cos(t),18*math.sin(t),231),2)
    _drum(m,0,0,231,250,25,4,(194,72,49))
    m.line(METAL,(0,0,249),(0,0,265),3)
    _ring(m,0,0,266,4,ORANGE,8,LIT)
    m.box(-11,31,8,38,21,51,METAL)
    m.box(-14,29,11,44,51,55,(159,78,53))
    return m.finish()


def make_harbor(kind):
    if kind == 'Mercusuar':
        return _lighthouse()
    m = Model((998, 755), (401, 363),samples=2)
    if kind == 'Pelabuhan':
        _quay(m,-254,254)
        for i in range(3):
            for j in range(7):
                if j in (1, 5):
                    continue
                for k in range(1+(i+j)%2):
                    _container(m,-69+26*i,-236+67*j,3+k*21,FREIGHT[(2*i+j+k)%5])
        _freighter(m)
        _gantry(m,-133,167)
        _gantry(m,119,180)
    else:
        _quay(m,-252,252)
        _passenger_hall(m)
        _pier(m,-224,362)
        _boat(m,220,-155,232,72,True)
        _pier(m,-95,299)
        for v in (4,111,217):
            _boat(m,191,v-40,145,43)
            _pier(m,v,267)
        for v in range(57,227,43):
            m.box(-55,v,-13,v+30,2,9,(187,158,116))
            m.box(-52,v+3,-16,v+27,9,20,(110,158,80))
            m.line(METAL,(40,v,2),(40,v,48),3)
            _ring(m,40,v,48,6,IVORY,10,LIT)
    return m.finish()
