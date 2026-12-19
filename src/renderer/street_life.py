import math
import pygame
from functools import lru_cache
from assets.components.sunlight import INK, SUN_X, SUN_Y
from src.core.graph import direction, distance, offset
from src.core.traffic import signal
from src.renderer.people import person


@lru_cache(maxsize=24)
def halo(radius, color, flat):
    h = radius//2 if flat else radius
    pic = pygame.Surface((2*radius+2,2*h+2), pygame.SRCALPHA)
    for i in range(16,0,-1):
        w1,h1 = round(radius*i/16),round(h*i/16)
        pygame.draw.ellipse(pic, (*color,round(146*(1-i/17)**2)),
                            (radius-w1,h-h1,2*w1+1,2*h1+1))
    return pic


def glow(screen, pt, radius, level, color=(255,183,74), flat=False):
    img = halo(max(3,round(radius)),color,flat)
    img.set_alpha(round(255*level))
    screen.blit(img,img.get_rect(center=pt))


def bridge(screen, cam, edge, front):
    a,b = edge[0].point, edge[1].point
    axis, length, z = direction(a,b),distance(a,b),cam.zoom
    x0,y0 = cam.world_to_screen(*a)
    x1,y1 = cam.world_to_screen(*b)
    if (max(x0,x1)<-106*z or min(x0,x1)>cam.sw+106*z or
            max(y0,y1)<-84*z or min(y0,y1)>cam.sh+286*z):
        return
    side = 1 if (axis[0] < 0) == front else -1
    dx,dy = x1-x0,y1-y0
    across_x,across_y = axis[1]*z,-axis[0]*z*.5
    if z<.36:
        rect = pygame.Rect(math.floor(min(x0,x1)-102*z)-2,math.floor(min(y0,y1)-290*z)-2,
                           math.ceil(abs(dx)+204*z)+5,math.ceil(abs(dy)+374*z)+5)
        rect = rect.clip(screen.get_rect())
        if not rect.w or not rect.h:
            return
        screen = pygame.Surface(rect.size,pygame.SRCALPHA)
        x0,y0 = x0-rect.x,y0-rect.y
    def p(t, height, lateral=78*side):
        return x0+dx*t+across_x*lateral,y0+dy*t+across_y*lateral-height*z
    def rod(c, start, end, w):
        if w*z > 1.5:
            pygame.draw.line(screen,c,start,end,round(w*z))
        else:
            pygame.draw.aaline(screen,c,start,end)
    if not front:
        # The road itself is part of the graph, including its zebra crossings.
        for t in (.3,.7):
            rod((250,214,156),p(t,193,-75),p(t,193,75),14)
            rod((126,82,62),p(t,162,-75),p(t,162,75),14)
    if front:
        pygame.draw.polygon(screen,(111,106,102),[p(.14,-2),p(.86,-2),p(.86,-27),p(.14,-27)])
        rod((230,220,197),p(.14,0),p(.86,0),7)
    rod((241,224,199),p(.08,16),p(.92,16),4)
    for j in range(33):
        t = .08+.84*j/32
        rod((153,139,116),p(t,0),p(t,16),2)
    for t,sign in ((.30,1),(.70,-1)):
        for i in range(1,7):
            for sign2 in (-1,1):
                rod((253,232,201),p(t,222-10*i),p(t+sign*sign2*.029*i,13),2.1)
        rod((115,80,67),p(t,-13),p(t,238),24)
        rod((209,78,47),p(t,-13),p(t,238),17)
        rod((252,156,78),p(t,183),p(t,238),8)
        rod((249,227,185),p(t,220),p(t,228),19)
        if front:
            rod((135,126,122),p(t,-35),p(t,2),36)
            rod((187,177,156),p(t,-27),p(t,-8),26)
    if z<.36:
        return screen,rect,None,pygame.BLEND_PREMULTIPLIED


def bridge_lights(screen,cam,edge,level):
    a,b = edge[0].point,edge[1].point
    axis,length,z = direction(a,b),distance(a,b),cam.zoom
    for i in range(3,18):
        for side in (-1,1):
            x,y = cam.world_to_screen(*offset(a,axis,length*i/20,78*side))
            y -= 16*z
            if not -30 < x < cam.sw+30 or not -30 < y < cam.sh+250*z:
                continue
            if i in (6,14):
                p = x,y-222*z
                glow(screen,p,z*37,level,(255,111,62))
                pygame.draw.circle(screen,(255,145,82),p,max(1,round(4*z)))
            if y<cam.sh+24 and (z>.25 or i%2==0):
                glow(screen,(x,y),z*23,level)
                pygame.draw.circle(screen,(255,211,113),(x,y),max(1,round(2*z)))


def turbine(screen,cam,b,t):
    x,y = cam.world_to_screen(b['x'],b['y'])
    z = cam.zoom*b['width']/180
    def p(u,h): return x+z*u,y-z*h
    def face(color,*pts):
        pygame.draw.polygon(screen,color,pts)
        pygame.draw.aalines(screen,color,True,pts)
    face((213,220,209),p(-14,0),p(-10,7),p(12,9),p(16,2),p(2,-4))
    face((183,200,202),p(-7,3),p(7,3),p(4,138),p(-4,138))
    face((255,251,235),p(-7,3),p(1,3),p(0,138),p(-4,138))
    face((116,135,139),p(-9,136),p(8,129),p(13,132),p(13,139),p(-6,146))
    face((245,245,224),p(-8,146),p(0,149),p(15,142),p(11,138))
    for i in range(3):
        a = t*1.42+b['variant']+i*math.tau/3
        c,s = math.cos(a),math.sin(a)
        def blade(r,w):
            u = r*c-w*s
            return p(-8+.8*u,140+r*s+w*c+.26*u)
        face((250,249,239),blade(0,0),blade(13,5),blade(65,0),blade(27,-2))
        pygame.draw.aaline(screen,(178,197,199),blade(0,0),blade(65,0))
        face((230,111,72),blade(55,1),blade(65,0),blade(55,-1))
    pygame.draw.circle(screen,(239,113,66),p(-8,140),max(1,round(5*z)))
    pygame.draw.circle(screen,(255,251,235),p(-9,141),max(1,round(3*z)))


def draw_wheel(screen,cam,b,t):
    x,y = cam.world_to_screen(b['x'],b['y'])
    z = cam.zoom*b['width']/680
    width = max(1,round(6*z))
    def pt(u,v,h):
        return x+(u-v)*z, y+((u+v)*.5-h)*z
    def line(c,a,b,w):
        if w > 1:
            pygame.draw.line(screen,c,a,b,w)
        pygame.draw.aaline(screen,c,a,b)
    def rim(i,v,r):
        angle = t*.22+i*math.tau/24
        return pt(r*math.cos(angle),v,209+r*math.sin(angle))
    for r,col in ((145,(222,205,175)),(122,(242,218,175)),(94,(183,143,98))):
        pygame.draw.polygon(screen,col,[pt(r*math.cos(i*math.pi/16),r*math.sin(i*math.pi/16),0) for i in range(32)])
    for side in ((-24,24) if z>.27 else (24,)):
        for leg in (-91,91):
            line((100,93,98),pt(leg,side,0),pt(0,side,213),width*2)
            line((251,165,73),pt(leg,side,0),pt(0,side,213),width)
        for i in range(0,24,1 if z>.27 else 2):
            line((243,222,178),pt(0,side,209),rim(i,side,166),1)
        for r in (151,166):
            pygame.draw.aalines(screen,(250,244,213),True,[rim(i*.5,side,r) for i in range(48)])
    for i in range(12):
        a = t*.22+i*math.tau/12
        u,h = 166*math.cos(a),209+166*math.sin(a)
        paint = ((208,76,49),(239,165,39),(40,134,124),(129,99,141))[i%4]
        if z < .21:
            pygame.draw.circle(screen,paint,pt(u,0,h-14),max(2,round(z*21)))
            continue
        def cabin(col,*pts):
            points = [pt(u+i,j,h+k) for i,j,k in pts]
            pygame.draw.polygon(screen,col,points)
            pygame.draw.aalines(screen,col,True,points)
        line((78,90,85),pt(u,0,h),pt(u,0,h-9),max(1,width//2))
        dark = tuple(int(c*.7) for c in paint)
        cabin(paint,(-13,10,-8),(13,10,-8),(10,10,-36),(-9,10,-36))
        cabin(dark,(13,10,-8),(13,-10,-8),(10,-10,-36),(10,10,-36))
        cabin((222,239,224),(-10,10,-11),(10,10,-11),(9,10,-25),(-9,10,-25))
        cabin((145,189,186),(13,8,-11),(13,-8,-11),(12,-7,-25),(12,7,-25))
        cabin((255,229,171),(-14,-11,-7),(14,-11,-7),(14,11,-7),(-14,11,-7))
        line(paint,pt(u,10,h-9),pt(u,10,h-28),max(1,round(2*z)))
    pygame.draw.circle(screen,(249,189,71),pt(0,24,209),max(2,round(20*z)))
    pygame.draw.circle(screen,(221,86,55),pt(0,24,209),max(1,round(13*z)))


def wheel_lights(screen,cam,b,t,level,buildings):
    x,y = cam.world_to_screen(b['x'],b['y'])
    z = cam.zoom*b['width']/680
    for i in range(24):
        a = t*.22+i*math.tau/24
        u = 166*math.cos(a)
        p = x+(u-24)*z,y+(.5*(u+24)-209-166*math.sin(a))*z
        if not buildings.occluded(*p):
            color = ((255,172,79),(255,226,167),(244,124,79),(142,232,200))[i%4]
            glow(screen,p,z*22,level,color)
            pygame.draw.circle(screen,color,p,max(1,round(3*z)))


def tower_clock(screen,cam,building,hour,buildings):
    # Face centres on +v and +u; rightward travel has opposite projected
    # slopes on the two walls. The time is the same on both dials.
    scale = building['width']*cam.zoom/378.2
    if scale < .15:
        return
    x,y = cam.world_to_screen(building['x'],building['y'])
    for side in (-1,1):
        centre = x+side*34*scale,y-115*scale
        if buildings.pick(centre) is not building:
            continue
        for angle,length,width in ((math.tau*hour/12,10,2.55),(math.tau*hour,16,1.75)):
            dx = math.sin(angle)*length*scale
            tip = centre[0]+dx,centre[1]-math.cos(angle)*length*scale-side*.5*dx
            if width*scale>1.35:
                pygame.draw.line(screen,(45,58,62),centre,tip,round(width*scale))
            pygame.draw.aaline(screen,(45,58,62),centre,tip)
        pygame.draw.circle(screen,(181,97,51),centre,max(1,round(scale*2)))


@lru_cache(maxsize=48)
def post_shadow(height,dx,dy,signal=False):
    # Anchor is the foot of the pole, not the centre of the pavement.
    pad = max(3,round(height*.15))
    x,y = round(height*SUN_X),round(height*SUN_Y)
    origin = pad,pad-y-min(0,dy)
    image = pygame.Surface((x+max(0,dx)+pad*2,-y+abs(dy)+pad*2),pygame.SRCALPHA)
    tip = origin[0]+x,origin[1]+y
    end = tip[0]+dx,tip[1]+dy
    pygame.draw.lines(image,INK,False,(origin,tip,end),max(1,round(height*.05)))
    if signal:
        pygame.draw.line(image,INK,(origin[0]+x*.63,origin[1]+y*.63),tip,max(2,round(height*.13)))
    else:
        pygame.draw.circle(image,INK,end,max(1,round(height*.06)))
    image = pygame.transform.gaussian_blur(image,max(1,round(height*.013)))
    return image,origin


def lamp(screen,base,head,z):
    x,y = base
    h = 57*z
    points = [base,(x,y-h*.87),(x,y-h),head]
    if z > .65:
        pygame.draw.lines(screen,(75,80,76),False,points,max(2,round(3*z)))
    pygame.draw.aalines(screen,(66,77,77),False,points)
    pygame.draw.circle(screen,(255,229,163),head,max(1,round(3*z)))


def signal_head(screen,cam,node,axis,point,time):
    x,y = cam.world_to_screen(*point)
    z = cam.zoom
    y0 = y-50*z
    state = signal(node,axis,time)
    colors = {'green':(99,247,148),'amber':(255,190,62),'red':(255,82,63)}
    if z < .28:
        pygame.draw.circle(screen,(41,57,52),(x,y0),2)
        pygame.draw.circle(screen,colors[state],(x,y0),1)
        return
    width = max(2,round(4*z))
    pygame.draw.line(screen,(47,53,50),(x,y),(x,y0),width)
    case = pygame.Rect(0,0,max(5,round(13*z)),max(11,round(32*z)))
    case.center = x,y0
    pygame.draw.rect(screen,(41,52,48),case,border_radius=width)
    for j,k in enumerate(('red','amber','green')):
        p = (x,case.y+case.height*(j+.5)/3)
        pygame.draw.circle(screen,colors[k] if k == state else (78,85,79),p,max(1,round(case.w*.29)))


def walker(screen,cam,track,side,speed,phase,shirt,t):
    f = (phase+t*speed/track.length)%2
    p,d = track.sample(89+(track.length-178)*(1-abs(f-1)))
    p = offset(p,d,0,side)
    x,y = cam.world_to_screen(*p)
    z = cam.zoom
    if not -6 < x < cam.sw+6 or not -6 < y < cam.sh+30*z:
        return
    axis = d if f<1 else (-d[0],-d[1])
    skin = ((186,124,83),(231,180,133),(137,83,57))[int(phase*6)%3]
    gait = math.sin(t*speed*.44+phase*32)
    person(screen,(x,y),axis,z,gait,shirt,skin,(67,48,39),(59,67,82),phase<.6)


def beacon(screen,cam,point,t,k):
    x,y = cam.world_to_screen(*point)
    z = cam.zoom
    y -= 216*z*191/244
    if not -650*z < x < cam.sw+650*z or not -400*z < y < cam.sh+400*z:
        return
    if k > .05:
        rad = max(5, round(510*z))
        angle = t*.78
        glow(screen,(x,y),46*z,k,(255,205,95))
        ex,ey = math.cos(angle)*rad,math.sin(angle)*rad*.5
        w,h = int(abs(ex)+rad*.22)+4,int(abs(ey)+rad*.12)+4
        beam = pygame.Surface((w,h),pygame.SRCALPHA)
        ox,oy = w*.5-ex*.5,h*.5-ey*.5
        for i in range(3):
            a = .097-.027*i
            pts = [(ox+rad*math.cos(angle+f*a),oy+rad*.5*math.sin(angle+f*a)) for f in (-1,1)]
            pygame.draw.polygon(beam,(255,218,115,round(k*(20+i*9))),[(ox,oy),*pts])
        screen.blit(beam,(x-ox,y-oy))
    pygame.draw.circle(screen,(255,245,168),(x,y),max(1,round(8*z)))
