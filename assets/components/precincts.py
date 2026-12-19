"""Civic landmarks, street-front shops and recreation in the coastal palette."""
import math
import pygame
from assets.components.diorama import Model, shade

IVORY = (249,240,219)
CONCRETE = (222,211,193)
GLASS = (62,130,144)
JADE = (70,150,131)
PEARL = (194,214,198)
BRICK = (196,90,59)
CORAL = (240,136,84)
GOLD = (245,179,58)
SLATE = (65,81,93)
MINT = (141,188,114)
PALM = (72,137,84)
LIGHT = (255,213,126,229)


def _ring(m, u, v, z, radius, color, n=24, lit=None):
    vals = [(u+radius*math.cos(i*math.tau/n),v+radius*math.sin(i*math.tau/n),z) for i in range(n)]
    m.face(color,*vals,lit=lit)


def _drum(m,u,v,z0,z1,r0,r1,color,n=24):
    for i in range(-n//8,3*n//8):
        a,b = i*math.tau/n,(i+1)*math.tau/n
        def at(t,r,z):
            return u+r*math.cos(t),v+r*math.sin(t),z
        m.face(shade(color,.83+.145*math.sin(a-.48)),at(a,r0,z0),at(b,r0,z0),at(b,r1,z1),at(a,r1,z1))
    _ring(m,u,v,z1,r1,color,n)


def _lantern(m,u,v,h=34):
    m.line(SLATE,(u,v,0),(u,v,h),2)
    m.box(u-3,v-3,u+3,v+3,h-1,h+5,IVORY)
    _ring(m,u,v,h+6,4,GOLD,10,LIGHT)


def _boxwood(m,u,v):
    m.box(u-11,v-7,u+11,v+7,1,5,IVORY)
    m.box(u-10,v-6,u+10,v+6,5,14,PALM)
    m.box(u-10,v-6,u+10,v+6,14,15,MINT)
    for j in (-7,0,6):
        _ring(m,u+j,v+(j%4)-2,16,2,CORAL,6)


def _storey(m,a,b,c,d,z,h,stone,glass=GLASS,unit=19):
    m.box(a,b,c,d,z,z+h,stone)
    for left in (True,False):
        lo,hi = (a,c) if left else (b,d)
        count = max(1,round((hi-lo)/unit))
        width = (hi-lo-8)/count
        for j in range(count):
            x0 = lo+4+j*width
            x1 = x0+width-3
            def pt(x,t):
                return (x,d,t) if left else (c,x,t)
            windows = (pt(x0,z+5),pt(x1,z+5),pt(x1,z+h-3),pt(x0,z+h-3))
            col = shade(glass,(1.15 if left else .87)+.07*math.cos(j*.7+z*.08))
            m.face(col,*windows,lit=LIGHT if (j*11+z*3+lo)%13<6 else None)
            m.line(PEARL,pt(x0+1,z+5),pt(x0+1,z+h-3))
            if unit>17:
                m.line(shade(col,1.32),pt(x0+3,z+h-7),pt(x1-2,z+h-7),2)
    m.box(a-2,b-2,c+2,d+2,z+h-2,z+h+2,IVORY)


def _canopy(m,u,v,z,w,color):
    for x in (u-w*.42,u+w*.42):
        m.line(SLATE,(x,v+16,2),(x,v+16,z),3)
    m.box(u-w*.5,v,u+w*.5,v+20,z-3,z+1,color)
    for i in range(7):
        a=u-w*.5+i*w/7
        m.line(IVORY,(a,v,z+2),(a,v+20,z+2),2)


def _terrace(m,u,v,z):
    m.box(u-22,v-13,u+24,v+16,z,z+7,IVORY)
    for x in (-13,0,13):
        m.box(u+x-5,v-10,u+x+5,v+12,z+7,z+10,SLATE)
        m.line(PEARL,(u+x,v-7,z+11),(u+x,v+9,z+11))


def _hall(m,kind):
    # An auditorium with a folded roof; a colonnaded municipal hall; a
    # two-wing campus with an open sports court.
    if kind == 'Museum':
        _storey(m,-76,-63,69,41,3,43,SLATE,unit=14)
        for j in range(4):
            u=-76+j*37
            top=93-8*j
            m.face(CONCRETE,(u,47,46),(u+37,47,46),(u+37,47,top))
            m.face(IVORY,(u,-65,46),(u+37,-65,top),(u+37,47,top),(u,47,46))
            m.face(GLASS,(u+37,-65,46),(u+37,47,46),(u+37,47,top),(u+37,-65,top))
        _canopy(m,-32,42,26,62,BRICK)
        for z in range(5):
            m.box(11+5*z,64-z*3,42+5*z,77-z*3,z*7+2,z*7+10,(224,113,61))
    elif kind == 'BalaiKota':
        for i in range(4):
            m.box(-71,-54,71,69-i*6,2+i*3,5+i*3,IVORY)
        for z in (13,49):
            _storey(m,-67,-48,61,37,z,35,CONCRETE,unit=18)
        for i in range(8):
            u=-64+i*18
            m.box(u,39,u+5,46,14,86,IVORY)
        m.box(-72,-52,72,51,85,93,IVORY)
        m.face(BRICK,(-72,51,93),(72,51,93),(32,0,131),(-33,0,131))
        m.face((153,77,63),(72,51,93),(72,-52,93),(32,0,131))
        m.line(GOLD,(-33,0,131),(32,0,131),5)
        m.line(SLATE,(0,0,130),(0,0,171),2)
        for z,color in ((162,IVORY),(171,(214,63,41))):
            m.face(color,(0,0,z-9),(23,0,z-9),(23,0,z),(0,0,z))
    else:
        for i in range(2):
            _storey(m,-80,-75,68,-27,3+26*i,25,IVORY,unit=15)
            _storey(m,-80,-25,-31,67,3+26*i,25,CONCRETE,unit=14)
        m.box(-82,-76,72,-24,55,59,BRICK)
        m.box(-82,-25,-27,72,55,59,CORAL)
        m.box(-14,-12,77,52,2,4,JADE)
        for x in (-10,31,73):
            m.line(IVORY,(x,-8,5),(x,48,5),2)
        for y in (-8,48):
            m.line(IVORY,(-10,y,5),(73,y,5),2)
        for x in (-9,73):
            m.line(SLATE,(x,23,5),(x,23,23),2)
            m.box(x-1,17,x+1,29,21,30,IVORY)
        _canopy(m,-54,67,27,39,GOLD)
        for r in (11,13):
            pts = [(31+r*math.cos(i*math.pi/14),20+r*math.sin(i*math.pi/14),5) for i in range(29)]
            for p,q in zip(pts,pts[1:]):
                m.line(IVORY,p,q)
        m.box(-76,-68,-38,-31,59,70,IVORY)
        for x in (-21,22):
            _terrace(m,x,-50,59)
        for x in (2,64):
            _lantern(m,x,57,38)
        m.line(SLATE,(-18,70,2),(-18,70,68),2)
        for col,z in ((IVORY,61),(BRICK,68)):
            m.face(col,(-18,70,z),(-3,70,z+1),(5,70,z-2),(5,70,z-9),(-3,70,z-6),(-18,70,z-7))


def _highrise(m,kind):
    if kind == 'MenaraKembar':
        # Pair of slender copper-edged towers linked by a glazed sky lobby.
        for x,floors in ((-68,11),(9,9)):
            for i in range(floors):
                _storey(m,x,-47,x+53,31,3+26*i,25,PEARL,unit=13)
            top = 3+26*floors
            m.box(x+7,-34,x+44,20,top,top+15,IVORY)
            for dx in (0,50):
                m.box(x+dx,31,x+dx+4,36,3,top+8,(201,140,84))
            if x<0:
                _storey(m,-16,-25,10,6,169,21,SLATE,unit=8)
        _canopy(m,0,32,27,105,JADE)
    elif kind=='MenaraPrisma':
        for i in range(9):
            h=2+i*26
            a=-67+i*4
            _storey(m,a,-36,59,38,h,25,SLATE,(69,142,152),unit=15)
        m.face(IVORY,(-31,40,236),(61,40,236),(61,40,264))
        m.face(PEARL,(61,40,236),(61,-39,236),(61,-39,264),(61,40,264))
        m.face((234,210,159),(-31,40,236),(-31,-39,236),(61,-39,264),(61,40,264))
        for i in (-11,12,35):
            m.line(IVORY,(i-42,40,3),(i,40,236),5)
        _storey(m,-71,39,-5,68,3,30,BRICK)
    else:
        for i in range(3):
            _storey(m,-69,-62,68,33,3+i*29,28,IVORY,unit=18)
        _drum(m,-6,-13,89,102,48,48,JADE)
        for j in range(9):
            a,b = j*math.pi/18,(j+1)*math.pi/18
            _drum(m,-6,-13,102+48*math.sin(a),102+48*math.sin(b),48*math.cos(a),48*math.cos(b),shade(PEARL,.96+.025*j))
        m.line(SLATE,(29,-13,133),(-6,-13,152),6)
        m.line(GLASS,(22,-13,139),(39,-13,158),8)
        _canopy(m,-12,34,30,54,JADE)


def _clock_tower(m):
    for i in range(4):
        m.box(-60+6*i,-60+6*i,60-6*i,60-6*i,2+i*3,5+i*3,IVORY)
    for k in range(4):
        m.box(-38+k,-38+k,38-k,38-k,14+2*k,16+2*k,CONCRETE)
    for lo,hi in ((22,58),(62,101),(105,159),(163,173)):
        m.box(-34,-34,34,34,lo,hi,BRICK)
        for face in (0,1):
            def point(x,z):
                return (x,34,z) if face==0 else (34,x,z)
            for z in range(lo+4,hi,5):
                m.line(shade(BRICK,.91),point(-30,z),point(30,z),.58)
            for u in (-31,31):
                m.face(IVORY if not face else CONCRETE,point(u-3,lo),point(u+3,lo),point(u+3,hi),point(u-3,hi))
                m.line(PEARL,point(u-1,lo),point(u-1,hi),1.5)
        m.box(-36,-36,36,36,hi,hi+4,IVORY)
    for i in range(2):
        _storey(m,-25,-25,25,25,177+24*i,23,PEARL,unit=12)
    for face in (0,1):
        def pt(u,z):
            return (u,34,z) if face==0 else (34,u,z)
        for base,n,rise in ((23,1,21),(65,3,19)):
            for j in range(n):
                middle = (j-(n-1)/2)*17
                radius = 9 if n==1 else 4.5
                for pad,color in ((2.5,IVORY),(0,GLASS)):
                    rad = radius+pad
                    crown = [pt(middle+rad*math.cos(k*math.pi/18),base+rise+rad*math.sin(k*math.pi/18)) for k in range(19)]
                    m.face(color,pt(middle-rad,base),pt(middle+rad,base),*crown,
                           lit=LIGHT if not pad and (n==1 or j!=1) else None)
                m.line(SLATE,pt(middle,base),pt(middle,base+rise+radius),2)
                m.line(SLATE,pt(middle-radius,base+rise),pt(middle+radius,base+rise),2)
        for r,col in ((26,CONCRETE),(24.5,SLATE),(22.5,GOLD),(21,IVORY)):
            m.face(col,*(pt(r*math.sin(i*math.pi/16),132+r*math.cos(i*math.pi/16)) for i in range(32)),lit=LIGHT if r==21 else None)
        for i in range(12):
            m.line(SLATE,pt(17*math.cos(i*math.pi/6),132+17*math.sin(i*math.pi/6)),pt(19*math.cos(i*math.pi/6),132+19*math.sin(i*math.pi/6)),2)
    m.box(-33,-33,33,33,224,229,IVORY)
    m.face(JADE,(-34,34,229),(34,34,229),(0,0,279))
    m.face(shade(JADE,.69),(34,34,229),(34,-34,229),(0,0,279))
    for a,b in [((-34,34,229),(0,0,279)),((34,34,229),(0,0,279)),((34,-34,229),(0,0,279))]:
        m.line(GOLD,a,b,2)
    m.line(GOLD,(0,0,276),(0,0,304),3,lit=LIGHT)
    _drum(m,0,0,285,292,4,5,GOLD,12)
    _drum(m,0,0,292,297,5,1,GOLD,12)
    m.face(BRICK,(0,0,304),(24,0,298),(18,0,293),(23,0,289),(0,0,293))


def _service(m,kind,variant):
    if kind == 'GarasiIndustri':
        # Sawtooth roof with dock shelters, loading bays and a waiting truck.
        _storey(m,-77,-76,61,34,3,57,PEARL,unit=28)
        for i in range(3):
            x=-76+46*i
            m.face((123,150,157),(x,-77,60),(x+46,-77,83),(x+46,34,83),(x,34,60))
            m.face(CONCRETE,(x,34,60),(x+46,34,83),(x+46,34,60))
            m.face(GLASS,(x+46,-77,83),(x+46,34,83),(x+46,34,60),(x+46,-77,60))
            m.box(x+3,34,x+41,37,3,39,SLATE)
            for z in range(17,39,4):
                m.line(PEARL,(x+6,37,z),(x+39,37,z))
        _canopy(m,-8,35,43,144,GOLD)
        m.box(-62,56,-6,78,6,30,IVORY)
        m.box(-5,56,18,78,6,24,CORAL)
        m.box(-2,55,17,79,15,21,SLATE)
        return
    if kind == 'SPBU':
        _storey(m,-75,-76,63,-29,3,33,IVORY,unit=18)
        m.box(-76,-77,66,-27,36,40,JADE)
        for x in (-57,-9,40):
            m.box(x,16,x+15,46,2,6,CONCRETE)
            m.box(x+3,22,x+12,39,6,26,IVORY)
            m.box(x+3,22,x+12,39,20,25,SLATE)
            m.box(x+6,16,x+11,21,7,48,JADE)
        m.box(-69,3,65,54,46,50,BRICK)
        m.box(-69,3,65,54,50,55,IVORY)
        for i in range(6):
            m.box(-62+i*20,9,-44+i*20,44,55,58,(65,106,120))
        m.box(72,48,80,65,3,56,JADE)
        for h in (25,32,39):
            m.line(LIGHT[:3],(73,66,h),(80,66,h),2,lit=LIGHT)
        return
    if kind=='VillaTeras':
        _storey(m,-66,-70,46,35,2,35,IVORY)
        _storey(m,-63,-67,13,20,38,32,CONCRETE)
        m.box(-68,-70,17,23,71,75,CORAL)
        _terrace(m,-25,-25,75)
        m.box(20,46,72,68,3,5,(98,196,188))
        _canopy(m,-25,35,32,60,JADE)
        return
    trim = {'RumahSakit':JADE,'Pemadam':BRICK,'KantorPolisi':SLATE,
            'PusatPerbelanjaan':GOLD,'Minimarket':(CORAL,JADE,GOLD)[variant]}[kind]
    tiers = {'RumahSakit':5,'Pemadam':2,'KantorPolisi':3,'PusatPerbelanjaan':3,'Minimarket':1}[kind]
    for i in range(tiers):
        a = -68+min(i,2)*6
        _storey(m,a,-63,66,45-i*4,3+30*i,29,IVORY if i%2==0 else PEARL,unit=23 if kind=='Minimarket' else 15)
    top = 3+30*tiers
    m.box(-72+min(tiers-1,2)*6,-68,69,49-(tiers-1)*4,top,top+6,trim)
    _terrace(m,-11,-17,top+6)
    if kind=='RumahSakit':
        m.box(-58,27,-13,51,4,top+18,IVORY)
        m.box(-40,51,-30,54,top-25,top+4,BRICK)
        m.box(-51,51,-20,55,top-16,top-6,BRICK)
    if kind=='Pemadam':
        for u in (-59,-17,25):
            m.box(u,46,u+35,48,3,31,BRICK)
            for k in (6,15,24):
                m.box(u+k-2,48,u+k+4,50,16,24,GLASS)
        m.box(39,-56,60,-32,top,top+39,BRICK)
        m.box(36,-59,63,-29,top+39,top+44,SLATE)
    else:
        _canopy(m,13,46,28,94,trim)
    if kind=='PusatPerbelanjaan':
        for j in range(8):
            m.box(66,-58+j*13,74,-53+j*13,30,top+4,BRICK if j%2 else CORAL)


def _bench(m,along,edge,swap):
    def at(a,b,h):
        return (b,a,h) if swap else (a,b,h)
    def box(a,b,c,d,z,top,col):
        if swap:
            a,b,c,d = b,a,d,c
        m.box(a,b,c,d,z,top,col)
    rear = edge+math.copysign(3,edge)
    for x in (along-7,along+7):
        box(x-1,edge-3,x+1,edge+3,2,7,SLATE)
        m.line(SLATE,at(x,rear,5),at(x,rear,14),1.35)
    for i in (-2,0,2):
        box(along-10,edge+i-.85,along+10,edge+i+.85,7,8.6,(191,122,72))
    for z in (11,14):
        m.line((172,86,53),at(along-10,rear,z),at(along+10,rear,z),2.2)


def _flower_lamp(m,u,v):
    _drum(m,u,v,2,6,16,17,IVORY,36)
    _ring(m,u,v,6.5,15,PALM,36)
    for j in range(16):
        a = j*math.pi/8
        x,y = u+11*math.cos(a),v+11*math.sin(a)
        _ring(m,x,y,7,3,JADE if j%2 else MINT,10)
        _ring(m,x,y,8,2.25,(GOLD,CORAL,IVORY)[j%3],10)
        _ring(m,x,y,8.5,.75,BRICK if j%3==0 else GOLD,6)
    _drum(m,u,v,7,12,3.4,2.3,SLATE,12)
    m.line(SLATE,(u,v,11),(u,v,34),1.7)
    _drum(m,u,v,33,35,2,4,SLATE,12)
    _drum(m,u,v,35,41,3,4,IVORY,12)
    _drum(m,u,v,41,44,5,1,JADE,16)
    m.line(GOLD,(u,v,44),(u,v,46),1.5)
    # The lamp glass, halo and pool share the normal day/night light mask.
    scale = m.samples
    for z,r,peak in ((4,25,65),(38,15,126)):
        w,h = r*scale,round(r*scale*(.5 if z==4 else 1))
        glow = pygame.Surface((2*w,2*h),pygame.SRCALPHA)
        for i in range(24,0,-1):
            rx,ry = round(w*i/24),round(h*i/24)
            pygame.draw.ellipse(glow,(255,193,95,round(peak*(1-(i/25)**2)**2)),(w-rx,h-ry,2*rx,2*ry))
        x,y = m.at(u,v,z)
        m.lights.blit(glow,(x-w,y-h))
    pygame.draw.circle(m.lights,(255,240,171,242),m.at(u,v,38),round(3.6*scale))


def _fountain(m):
    _drum(m,0,0,2,5,46,46,CONCRETE,64)
    _drum(m,0,0,5,8,46,47,IVORY,64)
    _ring(m,0,0,8,42,(59,150,151),64,lit=(57,158,163,77))
    _ring(m,0,0,9,39,(94,184,181),64,lit=(89,203,194,78))
    _drum(m,0,0,9,27,12,6,CONCRETE,32)
    _drum(m,0,0,27,32,8,24,IVORY,48)
    _ring(m,0,0,33,21,(98,191,184),48,lit=(124,230,208,95))
    for i in range(12):
        t=i*math.pi/6
        x,y=32*math.cos(t),32*math.sin(t)
        pts=[(x*j/18,y*j/18,32+2.5*j-.2075*j*j) for j in range(19)]
        for p,q in zip(pts,pts[1:]):
            m.line((209,247,234),p,q,.78,lit=(146,230,218,184))
        _ring(m,x,y,10,2.5,(157,224,207),10,lit=(96,217,204,117))
        _ring(m,x,y,10.6,1.25,IVORY,10,lit=(207,251,228,179))
    m.line((209,250,230),(0,0,32),(0,0,55),2,lit=(167,246,214,224))
    for x,y in ((-6,0),(6,0),(0,6),(0,-6)):
        for j in range(8):
            m.line((210,245,234),(x*j/8,y*j/8,54+j-j*j*.45),
                   (x*(j+1)/8,y*(j+1)/8,55+j-(j+1)**2*.45),.65,lit=(144,233,217,142))


def _garden(m,kind):
    if kind == 'Danau':
        # Dry west bank: the inn and its entire stone terrace are outside
        # the maximum water radius, including the two small coves.
        for radius,col in ((70,CONCRETE),(65,(112,196,177)),(58,(83,179,169)),(48,(61,154,159))):
            rim=[]
            for j in range(72):
                t=j*math.tau/72
                r=radius*(1+.075*math.sin(3*t)+.038*math.cos(5*t))
                rim.append((9+r*math.cos(t),8+r*math.sin(t),3))
            m.face(col,*rim)
        m.box(-88,-85,-48,-45,3,5,CONCRETE)
        m.box(-77,-48,-65,5,3,4,CONCRETE)
        _storey(m,-84,-81,-52,-54,5,21,IVORY,unit=9)
        m.box(-86,-83,-50,-52,26,29,BRICK)
        for a,b in (((-86,-52,29),(-50,-52,29)),((-50,-52,29),(-50,-83,29))):
            m.face(BRICK if a[0]==-86 else shade(BRICK,.78),a,b,(-68,-67,41))
        _lantern(m,-54,-48,26)
        for u,v in ((35,-29),(-21,-16),(-27,32),(51,5),(34,39)):
            m.line((193,226,195),(u-5,v,4),(u+4,v,4))
            _ring(m,u-5,v+8,4,4,(111,177,108),12)
            _ring(m,u-4,v+8,5,1.6,IVORY,8)
        m.box(-3,26,15,90,2,5,(191,137,84))
        for y in range(27,89,5):
            m.line((241,189,125),(-3,y,6),(15,y,6))
        for u in (-2,14):
            for v in (26,51,73):
                _drum(m,u,v,4,11,1.7,1.7,SLATE,9)
                _ring(m,u,v,12,1.9,IVORY,8,LIGHT)
    else:
        # Draw seats in front of the rear flower beds, not through them.
        _flower_lamp(m,-60,-60)
        for side in (-1,1):
            if side>0:
                _flower_lamp(m,-60,60)
                _flower_lamp(m,60,-60)
                _fountain(m)
            for i in (-24,24):
                for swap in (False,True):
                    _bench(m,i,side*65,swap)
        _flower_lamp(m,60,60)


def make_precinct(kind,variant):
    park = kind in ('Danau','Taman','TamanDasar')
    scale = 5 if park or kind in ('Sekolah','Museum','MenaraJam') else 3
    m = Model((408,490),(204,383),samples=scale)
    m.box(-94,-94,94,94,-3,1,CONCRETE)
    m.box(-90,-90,90,90,1,2,MINT if park else (241,229,204))
    if park:
        length = 81 if kind=='Danau' else 94
        for left in (True,False):
            a,b = (length,9) if left else (9,length)
            m.box(-a,-b,a,b,2,3,CONCRETE)
        if kind=='TamanDasar':
            return m.finish()
        if kind=='Taman':
            # Keep the exact same crop and origin as the lawn underneath.
            # Sunlight can now fall between the grass and the benches.
            m.image.fill((0,0,0,0))
        _garden(m,kind)
    elif kind in ('MenaraKembar','MenaraPrisma','Observatorium'):
        _highrise(m,kind)
    elif kind=='MenaraJam':
        _clock_tower(m)
    elif kind in ('Sekolah','BalaiKota','Museum'):
        _hall(m,kind)
    else:
        _service(m,kind,variant)
    if kind=='Taman':
        return m.finish()
    for x,y in ((-70,78),(54,79),(80,-54)):
        _boxwood(m,x,y)
    for x,y in ((-49,82),(80,55)):
        _lantern(m,x,y)
    return m.finish()
