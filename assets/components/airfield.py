"""An apron behind the terminal: live aircraft pass between these two layers."""
import math
from assets.components.diorama import Model
from src.core.aviation import HALF_FIELD, RUNWAY, GATES, TAXI, PUSH, OUT, IN
from assets.components.precincts import _drum, _storey, _ring, _canopy, _terrace, _boxwood, _lantern
from assets.components.precincts import CONCRETE, IVORY, SLATE, GLASS, PEARL, JADE, GOLD, BRICK, LIGHT


def make_airfield():
    m = Model((902,640),(451,410),samples=4)
    m.box(-HALF_FIELD,-HALF_FIELD,HALF_FIELD,HALF_FIELD,-2,1,(151,180,126))
    m.box(-207,-206,206,-113,1,2,(77,86,94))
    for y in (-200,-119):
        m.line(PEARL,(-203,y,3),(203,y,3),2)
        for x in range(-200,202,16):
            _ring(m,x,y,4,1.8,IVORY,6,LIGHT)
    for x in range(-139,150,35):
        m.line(IVORY,(x,RUNWAY,3),(x+17,RUNWAY,3),2.2,lit=(248,238,178,107))
    for x in (-195,169):
        for y in range(-191,-123,6):
            m.line(IVORY,(x,y,3),(x+26,y,3),3)
    for x in (-163,162):
        m.box(x-22,-113,x+22,-54,1,2,(136,140,134))
    m.box(-185,-110,185,141,1,2,(172,176,166))
    m.box(-192,142,190,207,1,2,(114,121,119))
    for x in range(-178,180,24):
        m.line(IVORY,(x,182,3),(x+13,182,3),2)
    for x in GATES:
        for y in (-58,37):
            m.line(PEARL,(x-48,y,3),(x+48,y,3),1.2)
        m.line(GOLD,(x,-16,3),(x,20,3),2)
        m.line(GOLD,(x-8,12,3),(x+8,12,3),2)
        for s in (-1,1):
            m.line(CONCRETE,(x+48*s,-58,3),(x+48*s,37,3),1.4)
    for route in (*PUSH.values(),OUT[119],*IN.values()):
        n = math.ceil(route.length/3)
        x,y,_ = route.pose(0)
        for i in range(1,n+1):
            u,v,_ = route.pose(i/n)
            m.line(GOLD,(x,y,3),(u,v,3),1.4,lit=(255,211,98,82))
            x,y = u,v
    for x in range(-160,161,16):
        _ring(m,x,TAXI-15,3.5,1.3,PEARL,8,(110,224,208,230))
    for x in (-204,204):
        for y in range(-191,-119,8):
            _ring(m,x,y,4,1.55,IVORY,8,(141,255,178,246) if x<0 else (255,110,76,232))
    for x in (-62,65):
        m.box(x,13,x+22,24,3,13,IVORY)
        m.box(x+14,13,x+23,24,9,14,GOLD)
    yield m.finish()
    # Keep identical origins and trim so a wheel can pass behind a jet bridge.
    ground = m.bounds
    m = Model((902,640),(451,410),samples=4)
    m.bounds = ground
    for x in (-143,-26,94):
        m.box(x,7,x+18,86,9,19,IVORY,GLASS,GLASS)
        for v in range(12,82,7):
            m.line(PEARL,(x+18,v,9),(x+18,v,19),1.5)
        m.box(x-1,4,x+21,11,4,21,SLATE,GLASS,GLASS)
        m.line(GOLD,(x+1,5,22),(x+18,5,22),2,lit=LIGHT)
    _storey(m,-165,75,154,131,3,28,PEARL,unit=13)
    m.box(-168,73,160,133,32,36,IVORY)
    _storey(m,-75,74,94,136,4,43,SLATE,unit=14)
    for i in range(11):
        u=-79+i*16
        m.face(IVORY,(u,70,48),(u+16,70,48),(u+16,141,57),(u,141,57))
        m.face(PEARL,(u,141,48),(u+16,141,48),(u+16,141,57),(u,141,57))
        m.line((151,181,177),(u,70,49),(u,141,58),2)
        m.line(GLASS,(u+2,97,53),(u+14,97,53),6)
    for u in (-61,66):
        m.line(IVORY,(u,133,3),(u,148,57),5)
    _canopy(m,4,136,28,129,GOLD)
    _terrace(m,123,104,36)
    x,y = -132,108
    _drum(m,x,y,36,119,11,8,PEARL)
    _drum(m,x,y,119,128,10,22,IVORY)
    _drum(m,x,y,128,144,22,26,GLASS)
    _drum(m,x,y,144,148,28,28,IVORY)
    for i in range(-2,6):
        t = i*math.pi/8
        u,v = math.cos(t),math.sin(t)
        m.line(PEARL,(x+22*u,y+22*v,128),(x+26*u,y+26*v,144),2)
        m.line(GOLD,(x+26*u,y+26*v,143),(x+26*math.cos(t+.33),y+26*math.sin(t+.33),143),2,lit=LIGHT)
    m.line(SLATE,(x,y,148),(x,y,174),2)
    _ring(m,x,y,175,3,BRICK,8,(255,93,52,255))
    for x in (-140,-62,79,128):
        m.box(x,157,x+27,170,5,12,IVORY if x<0 else GOLD)
        m.box(x+7,158,x+21,169,12,16,GLASS)
        m.box(x+9,159,x+19,168,16,17,IVORY)
        for j in (3,20):
            m.box(x+j,169,x+j+5,171,2,7,SLATE)
    for x in (-152,-128,101,131):
        _boxwood(m,x,136)
        _lantern(m,x,147)
    yield m.finish()
