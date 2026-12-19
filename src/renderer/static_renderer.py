"""A daylight ground plate. Supersample only when the camera leaves the cached area."""
import math
import random
import pygame
from src.core.graph import direction, offset
from src.core.lanes import Track, oriented, parallel, RING, STOP

SAND = (241, 220, 169)
LAWN = (151, 191, 107)
PAVING = (226, 215, 192)
ASPHALT = (102, 109, 115)
PAINT = (249, 240, 213)


def _ellipse(surface, color, center, radius, width=0):
    rect = pygame.Rect(0, 0, round(radius*2), round(radius))
    rect.center = center
    pygame.draw.ellipse(surface, color, rect, width)


class StaticRenderer:
    def __init__(self, screen, cam):
        self.screen, self.cam = screen, cam
        self.show_graph = False
        self.plate = None
        self.zoom = 0.0
        self._city = None
        self._sky = None
        self._size = screen.get_size()
        self._preview = False
        self._season = None

    def _prepare(self, city):
        self._city = city
        self.segments = []
        for edge in city['edges']:
            track = Track(oriented(edge, edge[0], city['edge_curves']))
            a, b = edge
            lo = (RING+55 if a.is_roundabout else STOP if len(a.edges) >= 3 else 37)
            hi = track.length-(RING+55 if b.is_roundabout else STOP if len(b.edges) >= 3 else 37)
            marks = []
            if not edge.one_way and hi-lo > 15:
                n = max(1, round((hi-lo)/75))
                for i in range(n):
                    s = lo+(hi-lo)*i/n
                    marks.append((track.sample(s)[0], track.sample(s+(hi-lo)*.49/n)[0]))
            borders = []
            for extra in (38,34,5,0):
                radius = edge.half_width+extra
                borders.append(parallel(track.points,radius)+parallel(track.points,-radius)[::-1])
            self.segments.append((edge,track,marks,borders))
        self.plate = None

    def draw_map(self, city, moving=False, season='spring'):
        if city is not self._city:
            self._prepare(city)
        if self._season != season:
            self._season = season
            self.plate = None
        cam = self.cam
        w, h = self.screen.get_size()
        if self._size != (w,h):
            self._size = w,h
            self.plate = None
        if self.plate is not None:
            ratio = self.zoom/cam.zoom
            rect = pygame.Rect(0, 0, max(1,round(w*ratio)), max(1,round(h*ratio)))
            rect.center = (round((cam.cam_x-self.center[0])*self.zoom+self.plate.get_width()/2),
                           round((cam.cam_y-self.center[1])*self.zoom+self.plate.get_height()/2))
            if self.plate.get_rect().contains(rect):
                if rect.size == (w,h) and (moving or not self._preview):
                    self.screen.blit(self.plate, (0,0), rect)
                    return
                if moving and ratio > .52:
                    pygame.transform.smoothscale(self.plate.subsurface(rect), (w,h), self.screen)
                    return
        self._preview = moving
        self._bake(city)

    def _bake(self, city):
        cam = self.cam
        w,h = self._size
        # Leave room for panning. On a zoom gesture use the existing plate until
        # its resolution is no longer sufficient, and refine when motion stops.
        mx,my = (min(118,w//7),min(84,h//7)) if cam.zoom>.22 or self._preview else (12,12)
        size = w+2*mx, h+2*my
        self.center = cam.cam_x,cam.cam_y
        self.zoom = cam.zoom
        self.plate = None
        factor = 1 if self._preview else 2
        winter = self._season=='winter'
        lawn = {'summer':(202,175,100),'winter':(208,226,228),'rain':(116,166,103)}.get(self._season,LAWN)
        asphalt = {'rain':(73,91,100),'winter':(114,126,133)}.get(self._season,ASPHALT)
        paving = (227,235,233) if winter else PAVING
        z = cam.zoom*factor
        tw,th = size[0]*factor,size[1]*factor
        canvas = pygame.Surface((tw,th))
        ox,oy = tw/2-cam.cam_x*z, th/2-cam.cam_y*z
        def xy(p):
            return ox+p[0]*z, oy+p[1]*z
        def poly(col,pts):
            pygame.draw.polygon(canvas,col,[xy(p) for p in pts])
        def line(col, a, b, width):
            pygame.draw.line(canvas,col,xy(a),xy(b),max(1,round(z*width)))

        if self._sky is None or self._sky.get_height() != th:
            ramp = pygame.Surface((1, 3))
            for i, col in enumerate(((48,137,152), (65,163,174), (86,184,184))):
                ramp.set_at((0,i),col)
            self._sky = pygame.transform.smoothscale(ramp,(1,th))
        pygame.transform.scale(self._sky,canvas.get_size(),canvas)
        rng = random.Random(city['seed'])
        for _ in range(440):
            x,y = rng.randrange(tw), rng.randrange(th)
            r = rng.uniform(3,15)*factor
            col = rng.choice(((96,185,187),(63,155,166),(136,202,195)))
            pygame.draw.aalines(canvas, col, False, [(x-r,y),(x-r*.4,y-2),(x+r*.35,y+1),(x+r,y-1)])
        for island in city['islands']:
            poly((90,190,184),island.reef)
            poly((132,211,192),island.surf)
            for i in range(0,len(island.surf)-2,3):
                if rng.random() < .62:
                    pygame.draw.lines(canvas,(220,242,218),False,[xy(p) for p in island.surf[i:i+3]], max(1,round(4*z)))
            for points, drop, color in ((island.sand,19,(191,169,124)), (island.sand,13,SAND),
                                         (island.grass,15,(145,135,106)), (island.grass,7,(178,169,120)),
                                         (island.grass,0,lawn)):
                pygame.draw.polygon(canvas,color,[(ox+x*z,oy+(y+drop)*z) for x,y in points])
            for p in island.grass[::3]:
                if rng.random() > .45:
                    continue
                x,y = xy(p)
                for _ in range(3):
                    rr = rng.uniform(6,20)*z
                    center = (x+rng.uniform(-35,35)*z,y+z*rng.uniform(11,20))
                    _ellipse(canvas,(137,133,112),center,rr)
                    _ellipse(canvas,(241,248,245) if winter else (192,182,150),(center[0],center[1]-rr*.24),rr*.91)
        # Fill all block interiors up to the sidewalk, regardless of lot size.
        for block in city['blocks']:
            color = {'garden': (134,183,108), 'residential': (173,201,127), 'worship': (227,211,184),
                     'port': (199,196,175), 'terminal': (172,182,157), 'sports': (157,194,120),
                     'mixed': (217,207,184)}.get(block.path_type, (225,214,196))
            corners = block.get_corners()
            if winter:
                color = (204,220,223) if block.path_type in ('residential','garden') else (220,223,218)
            elif self._season=='summer' and block.path_type in ('residential','garden','sports'):
                color = (223,197,125)
            poly(paving,corners)
            poly(color,[(block.x+(x-block.x)*.94,block.render_y+(y-block.render_y)*.94) for x,y in corners])
        for bed in city['gardens']:
            poly(lawn,bed)
            pygame.draw.lines(canvas,(214,202,174),True,[xy(p) for p in bed],max(1,round(6*z)))
        # Every path end is a perpendicular ground-space cut. Border first,
        # then all paving, so a seam never runs through another footpath.
        for width,col in ((13,(187,177,158)),(10,(240,233,215) if not winter else (238,243,244))):
            for a,b in city['paths']:
                axis = direction(a,b)
                poly(col,[offset(p,axis,0,t) for p,t in ((a,width),(b,width),(b,-width),(a,-width))])
                _ellipse(canvas,col,xy(a),width*z)
                _ellipse(canvas,col,xy(b),width*z)

        # A single outline per road, not a sequence of overlapping discs. World
        # widths are perpendicular on the ground, then foreshortened by projection.
        visible = []
        for edge, track, marks, borders in self.segments:
            a,b = xy(track.points[0]),xy(track.points[-1])
            r = (215 if edge.kind == 'bridge' else 180)*z
            if max(a[0],b[0]) < -r or min(a[0],b[0]) > tw+r or max(a[1],b[1]) < -r or min(a[1],b[1]) > th+r:
                continue
            visible.append((edge,track,marks,borders))
        curb = (246,250,248) if winter else (235,224,202)
        for index,(extra,color) in enumerate(((38,(173,160,137)),(34,curb),(5,(244,235,217)),(0,asphalt))):
            for edge, track, _, borders in visible:
                half = edge.half_width+extra
                poly(color,borders[index])
                for node in edge:
                    _ellipse(canvas,color,xy(node.point),half*z)
            for rb in city['roundabouts']:
                _ellipse(canvas,color,xy(rb.point),(RING+44+extra)*z)
        for edge, track, marks,_ in visible:
            if winter or self._season=='rain':
                for i in range(120,int(track.length)-130,67):
                    p,d = track.sample(i)
                    side = -1 if (i//67)%2 else 1
                    if winter:
                        pt = offset(p,d,0,side*(edge.half_width+18))
                        _ellipse(canvas,(251,252,247),xy(pt),(14+7*math.cos(i))*z)
                    else:
                        pt = offset(p,d,0,side*(edge.half_width-12))
                        _ellipse(canvas,(98,119,124),xy(pt),z*(9+6*math.sin(i)))
            if edge.one_way:
                p,axis = track.sample(track.length*.5)
                poly(PAINT,[offset(p,axis,f,l) for f,l in ((-31,4),(1,4),(1,14),(31,0),(1,-14),(1,-4),(-31,-4))])
            else:
                for a,b in marks:
                    line((244,214,137),a,b,3.3)
            for i, n in enumerate(edge):
                if n.is_roundabout or len(n.edges)<3:
                    continue
                axis = track.axes[0] if i == 0 else (-track.axes[-1][0],-track.axes[-1][1])
                if z>=.29:
                    stripes = int((edge.half_width-6)/11)
                    for j in range(-stripes,stripes+1):
                        poly(PAINT,[offset(n.point,axis,f,j*11+r) for f,r in
                                    ((72,-2.7),(89,-2.7),(89,2.7),(72,2.7))])
                if (i or not edge.one_way) and n.signal is not None:
                    left,right = 2-edge.half_width,edge.half_width-2 if edge.one_way else -2
                    poly(PAINT,[offset(n.point,axis,f,r) for f,r in
                                ((93,left),(97,left),(97,right),(93,right))])
        for rb in city['roundabouts']:
            center = xy(rb.point)
            for radius,col,drop in ((98,PAINT,0),(91,(94,155,83),0),(70,(114,179,93),-4),
                                    (51,(236,225,200),-4),(42,(101,195,186),-5),(16,PAINT,-6)):
                _ellipse(canvas,col,(center[0],center[1]+drop*z),radius*z)
            for i in range(15):
                t = i*math.tau/15
                _ellipse(canvas,(238,159,97),(center[0]+75*z*math.cos(t),center[1]+37*z*math.sin(t)),7*z)
        self.plate = pygame.transform.smoothscale(canvas,size) if factor>1 else canvas
        self.screen.blit(self.plate, (0,0), (mx,my,w,h))

    def draw_graph(self, nodes, edges, edge_curves):
        ws = self.cam.world_to_screen
        for edge in edges:
            points = [ws(*p) for p in oriented(edge,edge[0],edge_curves)]
            pygame.draw.aalines(self.screen,(255,215,115),False,points)
        for n in nodes:
            p = ws(n.x,n.y)
            pygame.draw.circle(self.screen,(44,70,62),p,4)
            pygame.draw.circle(self.screen,(255,236,174),p,2)
