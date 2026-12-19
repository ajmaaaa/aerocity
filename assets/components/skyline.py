"""Floor plates in ground coordinates, lofted into six distinct city silhouettes."""
import math
import random
from assets.components.diorama import Model, shade

KINDS = ('Gedung', 'GedungA', 'GedungB', 'GedungC', 'GedungD', 'Bank')
STONE = (244, 237, 217)
GARDEN = (92, 155, 97)


def _plate(a, b, c, d, chamfer=6):
    e = chamfer
    return [(a+e,b),(c-e,b),(c,b+e),(c,d-e),(c-e,d),(a+e,d),(a,d-e),(a,b+e)]


def _scale(points, k):
    x = sum(p[0] for p in points)/len(points)
    y = sum(p[1] for p in points)/len(points)
    return [(x+(u-x)*k, y+(v-y)*k) for u,v in points]


def _loft(m, bottom, top, z0, z1, color, rng=None):
    for i, (a,b) in enumerate(bottom):
        c,d = bottom[i-1]
        run = c-d-a+b
        if run < .1:
            continue
        x,y = top[i-1]
        w,h = top[i]
        # Use physical edge length for the lighting normal. Near-tangent
        # faces of the oval tower have almost zero projected width.
        shade_ratio = .83 + .16*((c-a)+(d-b))/math.hypot(c-a,d-b)
        face = shade(color, shade_ratio)
        m.face(face,(c,d,z0),(a,b,z0),(w,h,z1),(x,y,z1))
        if rng is None:
            continue
        n = max(1, round(run/14))
        for j in range(n):
            p,q = (j+.05)/n,(j+.91)/n
            lum = rng.choice(((255,213,120,228),(255,233,171,220),(255,188,102,195))) if rng.random() < .39 else None
            glass = shade(face,.91+.11*math.cos((j+z0*.06)*.79)+rng.random()*.1)
            m.face(glass, (c+(a-c)*p,d+(b-d)*p,z0+1),(c+(a-c)*q,d+(b-d)*q,z0+1),
                   (x+(w-x)*q,y+(h-y)*q,z1-2),(x+(w-x)*p,y+(h-y)*p,z1-2),lit=lum)
            if run > 28:
                m.line(shade(face,1.26),(c+(a-c)*p,d+(b-d)*p,z0),(x+(w-x)*p,y+(h-y)*p,z1),2)
    m.face(color,*((u,v,z1) for u,v in top))


def _tower(m, floors, plate, glass, trim, rng, z=32, step=24, balcony=1.03):
    for i in range(floors):
        lower, upper = plate(i), plate(i+1)
        _loft(m,lower,upper,z,z+step-3,shade(glass, .88+.28*i/floors),rng)
        z += step
        rim = _scale(upper, balcony)
        _loft(m,rim,rim,z-3,z,trim)
    roof = _scale(plate(floors),.84)
    _loft(m,roof,roof,z,z+1,(138,157,152))
    return z


def _plant(m,u,v,z):
    m.box(u-10,v-8,u+10,v+7,z,z+4,STONE)
    m.box(u-9,v-7,u+9,v+6,z+4,z+13,GARDEN)


def make_tower(kind, variant):
    k = KINDS.index(kind)
    rng = random.Random(k*51+variant)
    m = Model((370, 686), (185, 586), samples=3)
    m.box(-81,-81,81,81,-3,2,(224,218,197))
    glass = ((104,171,181),(135,175,180),(129,153,167),(90,153,158),
             (133,183,197),(155,172,164))[(k+variant)%6]
    trim = (STONE, (228,216,192), (209,227,219))[variant]
    base = _plate(-75,-74,68,63,12)
    _loft(m,base,base,3,29,(77,127,139),rng)
    _loft(m,_scale(base,1.06),_scale(base,1.06),29,33,trim)
    if kind == 'Gedung':
        # Folded sail with a raking cornice and two full-height fins.
        levels = 12+variant*2
        def plate(i):
            return _plate(-63+i*1.7,-58,60-i*.35,55-i*2,9+i*.4)
        z = _tower(m,levels,plate,glass,(167,197,195),rng)
        for i in (3, 4):
            m.line(STONE,(*plate(0)[i],32),(*plate(levels)[i],z+34),8)
        m.face(trim,(*plate(levels)[1],z),(*plate(levels)[2],z),(*plate(levels)[3],z+34),(*plate(levels)[4],z+34))
    elif kind == 'GedungA':
        # Tapered lantern tower with rooftop antenna.
        z = 33
        for i in range(3):
            size = 61-12*i
            p = _plate(-size,-size,size,size,17)
            z = _tower(m,6-i+variant,lambda _: p,glass,trim,rng,z=z,step=22)
        m.box(-15,-15,15,15,z,z+19,trim)
        m.line((72,93,97),(0,0,z+19),(0,0,z+61),3,lit=(243,173,92,140))
    elif kind == 'GedungB':
        # Two parallel residential slabs, joined by a suspended winter garden.
        levels = 9+variant
        for i, (a,c) in enumerate(((-66,-18),(9,57))):
            p = _plate(a,-56,c,50,5)
            z = _tower(m,levels+(2 if i == 0 else 0),lambda _:p,glass,trim,rng,balcony=1.1)
            m.box(a+8,-35,c-7,-4,z,z+14,trim)
            if not i:
                m.box(-18,-18,22,22,159,184,trim,(105,174,165),(85,134,139))
    elif kind == 'GedungC':
        # Hotel with offset planted terraces and a sun deck.
        z = 33
        for i in range(3+variant):
            p = _plate(-68,-63,64-i*14,62-i*16,9)
            z = _tower(m,3,lambda _:p,glass,trim,rng,z=z,step=23,balcony=1.08)
            for u in range(-47,46-i*14,28):
                _plant(m,u,54-i*16,z+1)
        m.box(-49,-47,-14,-22,z,z+4,(83,198,191))
    elif kind == 'GedungD':
        # Terracotta brise-soleil on a low, L-shaped office block.
        p = [(-67,-63),(61,-63),(61,-4),(-4,-4),(-4,58),(-67,58)]
        z = _tower(m,6+variant*2,lambda _:p,glass,trim,rng,step=28)
        for v in range(-58,-4,10):
            m.box(60,v,69,v+3,34,z+2,(210,126,85))
        for u in range(-60,-4,10):
            m.box(u,57,u+3,63,34,z+2,(222,144,89))
        _plant(m,30,32,33)
    else:
        # Oval rotunda with tall brass blades around the glazed drum.
        levels = 8+variant*2
        def drum(i):
            radius = 51+8*math.sin(i*math.pi/levels)
            return [(radius*1.05*math.cos(t*math.tau/24), radius*math.sin(t*math.tau/24)) for t in range(24)]
        z = _tower(m,levels,drum,glass,(219,203,168),rng,step=27,balcony=1.07)
        for i in range(-2,9,2):
            for j in range(levels):
                m.line((227,188,121),(*drum(j)[i],32+j*27),(*drum(j+1)[i],59+j*27),3)
        m.box(-19,-16,19,16,z,z+12,trim)
    for i in range(3):
        m.box(-15,60+i*6,29,66+i*6,2,9-2*i,STONE)
    for x,y in ((-51,70),(65,66),(72,-49)):
        _plant(m,x,y,3)
    return m.finish()
