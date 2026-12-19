"""Generate districts, their shared streets, then the shoreline around them.

Lots are planned in two perpendicular ground axes u,v. Convert to the game's
isometric coordinates only at the boundary; neither coast nor traffic uses an
ellipse as a stand-in for an island.
"""
import math
import random
from collections import Counter
from itertools import accumulate

from assets.components import Pulau, BasePlatform, RoadSegment, Roundabout
from assets.components.terrain import coast
from config import BUILDING_META_UI
from src.core.alignment import Alignment
from src.core.graph import Node, Road, project, unproject, direction, offset, distance


HOUSES = ('RumahA', 'RumahB', 'RumahC', 'RumahD')
OFFICES = ('Gedung', 'GedungA', 'GedungB', 'GedungC', 'GedungD', 'GedungHijau',
           'PencakarLangit', 'MenaraKembar', 'MenaraPrisma')


def _sides(rect):
    a, b, c, d = rect
    corners = ((a, b), (c, b), (c, d), (a, d))
    return tuple(zip(corners, corners[1:] + corners[:1]))


def _key(a, b):
    return (a, b) if a < b else (b, a)


def _mid(a, b):
    return (a+b)*0.5


class MapGen:
    def __init__(self, seed=None):
        self.seed = random.randrange(1 << 31) if seed is None else seed
        self.rng = random.Random(self.seed)
        self.entities = []
        self.islands = []
        self.roads = []
        self.buildings = []
        self.blocks = []
        self.paths = []
        self.promenades = []
        self.gardens = []
        self.nodes = {}
        self.edges = []
        self.bridges = []
        self.curves = {}
        self.roundabouts = []

    def generate(self):
        if self.entities:
            return self.entities
        r = self.rng
        u = list(accumulate([r.randint(758, 830), *(r.randint(510, 643) for _ in range(4)),
                             r.randint(565, 665)], initial=0))
        v = list(accumulate([r.randint(492, 685), r.randint(760, 846), r.randint(748, 846),
                             r.randint(625, 750), r.randint(485, 675), r.randint(448, 615)], initial=0))
        # A narrow headland in the north, broad transport spine, then bays
        # on alternating sides. The cargo quay always has a continuous shore.
        west = r.randint(0, 3)
        spans = [(west, r.randint(max(4,west+2),6)), (0, 6), (0, 6),
                 (r.choice((0, 1, 1)), 6), (r.randint(0, 2), r.randint(4, 6))]
        if r.random() < 0.58:
            start = r.randint(spans[-1][0], spans[-1][1]-2)
            spans.append((start, start+2))
        rows = [(u[i], v[j], u[k], v[j+1]) for j, (i, k) in enumerate(spans)]
        cells = {(i, j): (u[i], v[j], u[i+1], v[j+1])
                 for j, (lo, hi) in enumerate(spans) for i in range(lo, hi)}
        self._island(rows, u[-1])
        self.port_uv = u[-1], v[2]+165
        self.harbor = project(*self.port_uv)
        self.central = r.choice((2,3))
        offsets = (r.randint(170,224), r.choice((r.randint(-235,-173),r.randint(326,388))), 165)
        stops = zip((0, self.central, 5), offsets, ('Bandara', 'Sentral', 'Pelabuhan'))
        self.rail_stops = [(*project(_mid(u[i], u[i+1]), v[2]+dv), name) for i,dv,name in stops]
        self.rail = Alignment(self.rail_stops)
        self.rail_crossings = [project(x, self.rail.v_at(x)) for x in u[1:-1]]
        for (x,y),(xx,yy) in zip(self.rail.uv,self.rail.uv[1:]):
            if min(y,yy) <= v[2] < max(y,yy):
                self.rail_crossings.append(project(x+(xx-x)*(v[2]-y)/(yy-y),v[2]))
        # One landing per open coast. The eastern shipping approach stays clear.
        sides = r.sample(('west','north','south'),r.choice((1,2,2,3)))
        satellites = {side:self._satellite(rows,u,v,spans,side) for side in sides}
        self._streets(cells,u,v,satellites)
        fair = r.choice([None,*sides])
        self._districts(cells,fair is not None)
        for side,(bridge,parcels) in satellites.items():
            self._seaside_village(parcels,bridge[1],side==fair)
        self._port()
        self._groves()
        self._skerries(u[-1], rows[-1][3])
        self._sea_lanes(u[-1],rows[-1][3],satellites)
        self.buildings.sort(key=lambda b: b['y'])
        return self.entities

    def compile_graph(self) -> dict:
        self.generate()
        xs, ys = zip(*(p for island in self.islands for p in island.sand), self.beacon)
        return dict(seed=self.seed, entities=self.entities, nodes=list(self.nodes.values()),
                    edges=self.edges, edge_curves=self.curves, roundabouts=self.roundabouts,
                    islands=self.islands, blocks=self.blocks, buildings=self.buildings, paths=self.paths,
                    gardens=self.gardens,
                    bounds=(min(xs), min(ys), max(xs), max(ys)), bridges=self.bridges,
                    rail_stops=self.rail_stops, rail_crossings=self.rail_crossings, rail_path=self.rail,
                    harbor=self.harbor, harbor_gate=self.nodes[self.port_uv], lighthouse=self.beacon,
                    sea_lanes=self.sea_lanes)

    def _island(self, rows, quay=None):
        island = Pulau(coast(rows, self.rng, quay), self.rng.uniform(0, 6.28))
        self.islands.append(island)
        self.entities.append(island)

    def _satellite(self, rows, u, v, spans, side):
        # A landing along the occupied edge, with terraces growing away from
        # the bridge. Every new terrace shares a street with the previous one.
        r = self.rng
        west = side == 'west'
        gap = r.randint(1020,1470)
        if west:
            along = r.choice((v[1],v[2],v[3]))
            a,b = (0,along),(-gap,along)
            limit = rows[-1][3]
        else:
            i = 0 if side == 'north' else -1
            along = u[r.randint(spans[i][0]+1,spans[i][1]-1)]
            y = 0 if i == 0 else rows[-1][3]
            a,b = (along,y),(along,y-gap if i==0 else y+gap)
            limit = u[-1]
        widths = [r.randint(433,585) for _ in range(r.randint(2,4))]
        landings = [i for i in range(1,len(widths))
                    if sum(widths[:i]) < along and sum(widths[i:]) < limit-along]
        if not landings:
            widths = [r.randint(415, min(515,along-10)), r.randint(415,min(515,limit-along-10))]
            landings = [1]
        landing = r.choice(landings)
        marks = list(accumulate(widths,initial=along-sum(widths[:landing])))
        origin = b[0] if west else b[1]
        sign = 1 if side == 'south' else -1
        lo,hi = 0,len(widths)
        cells = []
        depth = r.choice((2,2,3)) if hi == 2 else r.choice((1,2,2))
        for j in range(depth):
            end = origin+sign*r.randint(459,652)
            low,high = sorted((origin,end))
            for l,h in zip(marks[lo:hi],marks[lo+1:hi+1]):
                cells.append((low,l,high,h) if west else (l,low,h,high))
            origin = end
            if hi-lo > 1 and r.random() < .86:
                if r.getrandbits(1):
                    lo += r.randint(1,hi-lo-1)
                else:
                    hi -= r.randint(1,hi-lo-1)
        coast_rows = []
        for y in sorted({c[1] for c in cells}):
            strip = [c for c in cells if c[1]==y]
            coast_rows.append((min(c[0] for c in strip),y,max(c[2] for c in strip),strip[0][3]))
        self._island(coast_rows)
        return (a,b),cells

    def _seaside_village(self, parcels, landing, fair):
        r = self.rng
        def access(rect):
            a,b,c,d = rect
            return math.dist(landing,(_mid(a,c),_mid(b,d)))
        lots = sorted(parcels,key=access)
        # Visitors arrive at shops; housing, beaches and the occasional
        # amusement park occupy different headlands, not a fixed second lot.
        market = ['KafeKota',r.choice(('VillaTeras','Minimarket','Taman'))]
        self._block(lots.pop(0),'market',market)
        self._block(lots.pop(r.randrange(len(lots))),'residential',[])
        if fair:
            self._block(lots.pop(r.randrange(len(lots))),'garden',['Bianglala'])
        for rect in lots:
            theme = r.choice(('homes','homes','water','villas','inn'))
            if theme == 'homes':
                self._block(rect,'residential',[])
            elif theme == 'water':
                self._block(rect,'garden',[r.choice(('Danau','Taman'))])
            else:
                self._block(rect,'mixed',['VillaTeras', 'Apartemen' if theme=='inn' else 'KafeKota'])

    def _streets(self, cells, u, v, satellites):
        r = self.rng
        outlines = [_sides(rect) for rect in cells.values()]
        crossings = [bridge for bridge,_ in satellites.values()]
        landings = {p for bridge in crossings for p in bridge}
        for _,parcels in satellites.values():
            outlines.extend(_sides(rect) for rect in parcels)
        sides = Counter(_key(a,b) for loop in outlines for a,b in loop)
        shores = {_key(a,b):(a,b) for loop in outlines for a,b in loop if sides[_key(a,b)] == 1
                  and a[0] != u[-1] and b[0] != u[-1]}
        # Remove local cross-streets between adjoining lots, leaving connected T junctions.
        # Each one-way quartet remains a directed cycle: no block can become a trap.
        directed = {}
        for index in ((2, 1), (4, 3), r.choice(((1, 3), (4, 1)))):
            clockwise = r.random() < 0.5
            for a, b in _sides(cells[index]):
                directed[_key(a, b)] = (a, b) if clockwise else (b, a)
        gaps = [k for k, n in sides.items() if n == 2 and k not in directed
                and k[0][1] != v[2] and k[1][1] != v[2]
                and k[0][0] >= 0 and k[0][1] >= 0 and k[1][1] <= v[-1]
                and all(p not in landings for p in k)]
        r.shuffle(gaps)
        removed = set()
        for a, b in gaps:
            if len(removed) >= 8:
                break
            # Only remove a shared boundary if both endpoints remain junctions.
            if a in removed or b in removed:
                continue
            if all(sum(p in k for k in sides) == 4 for p in (a, b)):
                del sides[a, b]
                removed.update((a, b))
                self.promenades.append((a,b))
                self.paths.append((project(*a), project(*b)))
        # Split the existing quay road at the station entrance, never an offshore spur.
        a, b = (u[-1], v[2]), (u[-1], v[3])
        del sides[a, b]
        sides[a, self.port_uv] = sides[self.port_uv, b] = 1
        for crossing in crossings:
            sides[crossing] = 1
        for xy in sides:
            for pt in xy:
                if pt not in self.nodes:
                    self.nodes[pt] = Node(*project(*pt))
        coastal = {}
        for k in sides:
            a, b = directed.get(k, k)
            if k in crossings:
                kind = 'bridge'
            elif a[0] == b[0] and a[0] in (u[1], u[3], u[-1]) or a[1] == b[1] == v[2]:
                kind = 'avenue'
            else:
                kind = 'street'
            road = Road(self.nodes[a], self.nodes[b], kind, k in directed)
            self.edges.append(road)
            if k in shores:
                coastal[road] = 1 if shores[k][0]==a else -1
            for node in road:
                node.edges.append(road)
            if kind == 'bridge':
                self.bridges.append(road)
        candidates = [n for pt, n in self.nodes.items() if len(n.edges) >= 3 and pt not in landings
                      and pt[1] != v[2] and 0 < pt[0] < u[-1]
                      and 0 < pt[1] <= v[4] and all(not e.one_way for e in n.edges)]
        r.shuffle(candidates)
        for node in candidates:
            if len(self.roundabouts) == 2:
                break
            if any(distance(node.point, n.point) < 1180 for n in self.roundabouts):
                continue
            node.is_roundabout = True
            self.roundabouts.append(node)
            self.entities.append(Roundabout(0, 0, *node.point))
        for pt, node in self.nodes.items():
            if not node.is_roundabout and (len(node.edges) == 4 or
                    (len(node.edges) == 3 and any(e.kind == 'avenue' for e in node.edges))):
                node.signal = r.randrange(12)
        self._round_corners(coastal)

    def _round_corners(self,coastal):
        # Keep the graph node on the road by sharing half a quadratic bend with
        # each incident segment, instead of drawing over a square graph corner.
        tips = {}
        for node in self.nodes.values():
            if len(node.edges) != 2 or node is self.nodes[self.port_uv]:
                continue
            p = node.point
            e0, e1 = node.edges
            axes = [direction(p, (e[1] if e[0] is node else e[0]).point) for e in node.edges]
            if abs(axes[0][0]*axes[1][1]-axes[0][1]*axes[1][0]) < 0.5:
                continue
            radius = self.rng.randint(135, 188)
            a, b = [offset(p, axis, radius) for axis in axes]
            curve = [(a[0]*(1-t)**2+2*t*(1-t)*p[0]+t*t*b[0],
                      a[1]*(1-t)**2+2*t*(1-t)*p[1]+t*t*b[1]) for t in (i/12 for i in range(13))]
            node.x, node.y = curve[6]
            tips[node, e0], tips[node, e1] = curve[6::-1], curve[6:]
        self._road_bounds = []
        for e in self.edges:
            a, b = e
            before = tips.get((a,e),[a.point])
            after = tips.get((b,e),[b.point])[::-1]
            points = before.copy()
            start,end = before[-1],after[0]
            length = distance(start,end)
            if e in coastal and length > 340:
                # Keep surveyed straights straight. Only set a street back
                # inland where an actual inlet leaves too little promenade.
                axis = direction(start,end)
                island = next(isle for isle in self.islands if isle.is_point_inside(start))
                side = coastal[e]
                reach = 0
                for i in range(3,14):
                    while reach < 28 and not island.is_point_inside(offset(
                            start,axis,length*i/16,side*(e.half_width+48-reach))):
                        reach += 4
                if reach:
                    points.extend(offset(start,axis,length*i/16,-side*reach*(i*(16-i)/64)**2)
                                  for i in range(1,16))
            points.extend(after)
            us,vs = zip(*(unproject(*p) for p in points))
            self._road_bounds.append((min(us)-80,min(vs)-80,max(us)+80,max(vs)+80))
            if len(points) > 2:
                self.curves[id(e)] = points
            segment = RoadSegment(*a.point, *b.point, nodes=points)
            segment.is_bridge = e.kind == 'bridge'
            self.roads.append(segment)
            self.entities.append(segment)

    def _districts(self, cells, offshore_fair):
        r = self.rng
        # The transport spine and special sites constrain zoning, not vice versa.
        sites = {(0, 1): ('terminal', ['Bandara']), (5, 1): ('port', ['GarasiIndustri', 'SPBU']),
                 (5, 2): ('port', ['VillaTeras', 'KafeKota']), (5, 3): ('garden', ['Taman']),
                 (1,1): ('residential', []),  # Low-rise frontage beyond the runway.
                 (self.central,2): ('market', ['KafeKota','VillaTeras']),
                 (r.choice((2, 3, 4)), 1): ('center', ['MenaraLengkung', 'Bank', 'GedungHijau', 'KafeKota'])}
        stadium = r.choice([k for k in cells if k[1] == 3 and k not in sites and k[0] < 4])
        sites[stadium] = ('sports', ['Stadion'])
        free = [k for k in cells if k not in sites]
        r.shuffle(free)
        center = r.uniform(2, 3.6), r.uniform(1.1, 2.1)
        free.sort(key=lambda k: math.dist(k, center))
        for kinds in (['PencakarLangit', 'MenaraPrisma', 'GedungD', 'Apartemen'],
                      ['MenaraKembar', 'Observatorium', 'GedungC', 'KafeKota'],
                      ['PusatPerbelanjaan', 'GedungA', 'GedungB', 'KafeKota']):
            sites[free.pop(0)] = ('center', kinds)
        mosque = next(k for k in free if k[1] >= 3 or k[0] >= 4)
        sites[mosque] = ('worship', ['Masjid'])
        free.remove(mosque)
        for kinds in (['BalaiKota', 'MenaraJam', 'AlunAlun', 'Taman'],
                      ['RumahSakit', 'KantorPolisi', 'Pemadam', 'Minimarket'],
                      ['Museum', 'Taman'], ['Sekolah', 'Apartemen'], ['Danau']):
            sites[free.pop(0)] = ('garden' if 'Danau' in kinds else 'civic', kinds)
        if not offshore_fair:
            shore = [k for k in free if k[1]>=3 or k[1]==0]
            sites[free.pop(free.index(r.choice(shore or free)))] = ('garden',['Bianglala'])
        for i, k in enumerate(free):
            if i < len(free)*0.38:
                pool = r.sample(OFFICES, 2) + ['Apartemen', r.choice(('KafeKota', 'Minimarket', 'VillaTeras'))]
                r.shuffle(pool)
                sites[k] = ('mixed', pool)
            else:
                sites[k] = ('residential', [])
        for k, rect in cells.items():
            zone, kinds = sites[k]
            # Keep the line of sight from the southern concourse clear.
            if k[1]==2 and k[0] in (1,self.central+1) and len(kinds)==4:
                kinds = sorted(kinds,key=lambda t: t not in ('KafeKota','Minimarket','VillaTeras','Taman'))
            if k[1] in (1,2):
                # The alignment is monotone between consecutive stations.
                # Reserve the actual viaduct envelope in each adjoining lot.
                a,b,c,d = rect
                values = [self.rail.v_at(x) for x in (a,_mid(a,c),c)]
                room = 104 if k[0] in (0, self.central,5) else 65
                if k[1] == 1:
                    d = min(d,min(values)-room+66)
                else:
                    b = max(b,max(values)+room-66)
                rect = a,b,c,d
            self._block(rect,zone,kinds)

    def _block(self, rect, zone, kinds):
        r = self.rng
        a, b, c, d = rect
        # Street, curb and shade-tree strip outside buildable lots.
        a, b, c, d = a+66, b+66, c-66, d-66
        center = _mid(a, c), _mid(b, d)
        platform = BasePlatform(*project(*center), zone, (c-a)/2, (d-b)/2)
        self.entities.append(platform)
        self.blocks.append(platform)
        w, h = c-a, d-b
        if zone == 'residential':
            nx, ny = max(2, round(w/158)), max(2, round(h/158))
            kinds = []
            for j in range(ny):
                for i in range(nx):
                    avoid = {kinds[-1] if i else None, kinds[-nx] if j else None}
                    kinds.append(r.choice([k for k in HOUSES if k not in avoid]))
            if r.random() < 0.68:
                kinds[r.randrange(len(kinds))] = r.choice(('KafeKota', 'Minimarket', 'Apartemen'))
        elif len(kinds) == 2:
            nx, ny = (2, 1) if w > h else (1, 2)
        elif len(kinds) == 4:
            nx, ny = 2, 2
        else:
            nx, ny = 1, 1
        # Offset the courtyard paths and setbacks, and alternate towers and lower frontage.
        def split(lo, hi, n):
            return [lo]+[lo+(hi-lo)*(i+r.uniform(-0.085, 0.085))/n for i in range(1,n)]+[hi]
        us, vs = split(a, c, nx), split(b, d, ny)
        # A pedestrianised street has no curb. Extend the perpendicular
        # walkway to its centre instead of abandoning it in the verge.
        left,top,right,bottom = a-12,b-12,c+12,d+12
        for (u0,v0),(u1,v1) in self.promenades:
            if v0==v1 and u0<=center[0]<=u1:
                if rect[1]==v0:
                    top = v0
                elif rect[3]==v0:
                    bottom = v0
            elif u0==u1 and v0<=center[1]<=v1:
                if rect[0]==u0:
                    left = u0
                elif rect[2]==u0:
                    right = u0
        for x in us[1:-1]:
            self.paths.append((project(x,top),project(x,bottom)))
        for y in vs[1:-1]:
            self.paths.append((project(left,y),project(right,y)))
        for ix, kind in enumerate(kinds):
            i, j = ix % nx, ix // nx
            x, y = _mid(us[i], us[i+1]), _mid(vs[j], vs[j+1])
            size = min(us[i+1]-us[i], vs[j+1]-vs[j])
            coverage = {'terminal': .96, 'sports': .93, 'worship': .78, 'garden': .89,
                        'center': .84, 'mixed': .82, 'port': .9, 'civic': .86}.get(zone, .79)
            width = size*2*coverage*r.uniform(.93, 1.0)
            if kind in HOUSES:
                width = min(245, width)
            if kind == 'Stadion':
                width = min(960, width)
            if kind == 'Masjid':
                width = min(650, width)
            # Long parcels receive an offset building and a landscaped strip
            # on the remaining frontage, not a tiny object on an empty slab.
            uw,vh = us[i+1]-us[i],vs[j+1]-vs[j]
            extra = max(uw,vh)-width*.5
            if extra > 112 and kind!='Bianglala':
                strip = min(120,extra*.66)
                if uw > vh:
                    x -= strip*.45
                    gx,gy = us[i+1]-strip/2,y
                    gu,gv = strip*.37,vh*.39
                else:
                    y -= strip*.45
                    gx,gy = x,vs[j+1]-strip/2
                    gu,gv = uw*.39,strip*.37
                self.gardens.append([project(gx+gu*du,gy+gv*dv) for du,dv in ((-1,-1),(1,-1),(1,1),(-1,1))])
                n = max(2,round(max(gu,gv)*2/74))
                for k in range(n):
                    t = (k+.5)*2/n-1
                    self._add('PohonPalem' if k%3==0 else 'PohonBulat',gx+(gu*t if gu>gv else 0),
                              gy+(gv*t if gv>gu else 0),r.choice((52,64,69)))
            self._add(kind, x, y, width, zone=zone)
        # Continuous street planting, with a break for the building entrance.
        if zone != 'terminal':
            for p, q in _sides((a, b, c, d)):
                n = max(2, int(math.dist(p, q)/111))
                species = r.choice(('PohonBulat', 'PohonBulat', 'PohonPalem', 'PohonSakura'))
                for j in range(n):
                    if (n > 2 and j == n//2) or r.random() < .25:
                        continue
                    t = (j+.5)/n
                    self._add(species, p[0]+(q[0]-p[0])*t, p[1]+(q[1]-p[1])*t, r.choice((53, 63, 74)))

    def _add(self, kind, u, v, width, zone='coast'):
        x, y = project(u, v)
        # Foliage needs neither a second render instance nor a hover card.
        b = dict(type=kind, x=x, y=y, width=width, variant=self.rng.randrange(3), zone=zone)
        if kind in BUILDING_META_UI:
            b['name'],b['category'] = BUILDING_META_UI[kind]
        self.buildings.append(b)

    def _port(self):
        # The quay is a continuation of the east avenue. Its solid part covers
        # the entire foreshore; the fingers and moored hulls are seaward of it.
        u, v = self.port_uv
        self._add('Pelabuhan', u+192, v-254, 860, 'port')
        self._add('PelabuhanMarina', u+192, v+252, 1020, 'port')
        self.beacon = project(u+574, v-636)
        self._add('Mercusuar', u+574, v-636, 191, 'port')

    def _skerries(self, east, south):
        r = self.rng
        # Small, uninhabited outcrops occupy different corners of the strait.
        sites = [(-355, -368), (east+357, -378), (-405, south+277)]
        r.shuffle(sites)
        for u, v in sites[:r.randint(1, 3)]:
            rx, ry = r.uniform(95, 235), r.uniform(90, 204)
            phase = r.uniform(0, math.tau)
            rim = []
            for j in range(40):
                t = math.tau*j/40
                f = 1+.16*math.sin(3*t+phase)+.08*math.sin(5*t)
                rim.append((u+rx*f*math.cos(t), v+ry*f*math.sin(t)))
            self.islands.append(Pulau(rim, phase))
            self.entities.append(self.islands[-1])
            for j in range(7):
                self._add(r.choice(('PohonPalem','PohonBulat')), u+r.uniform(-.54,.54)*rx,
                          v+r.uniform(-.54,.54)*ry, r.choice((57, 72, 85)))
            if rx > 165:
                self._add('KincirAngin', u, v-42, 180)

    def _groves(self):
        r = self.rng
        for island in self.islands:
            points = island.grass
            for i, pt in enumerate(points):
                if r.random() < .19:
                    continue
                axis = direction(points[i-1], points[(i+1) % len(points)])
                count = r.randint(1, 3)
                for j in range(count):
                    p = offset(pt, axis, r.uniform(-30, 30), -r.uniform(42, 108+j*38))
                    u, v = unproject(*p)
                    if u > self.port_uv[0]-35 and abs(v-self.port_uv[1]) < 570:
                        continue
                    if not island.is_point_inside(p):
                        continue
                    # Test against the limited set of shoreline roads in ground space.
                    if any(x0 < u < x1 and y0 < v < y1 for x0,y0,x1,y1 in self._road_bounds):
                        continue
                    species = r.choice(('PohonBulat','PohonPinus','PohonPalem','PohonBulat','PohonPinus'))
                    self._add(species, u, v, r.choice((68, 82, 96, 113)))

    def _sea_lanes(self,east,south,satellites):
        # Separate shipping corridors outside the widest beach, pier and bridge.
        _, v = self.port_uv
        # Allow room for a breaching whale's full projected height between
        # the animal and the tips of the marina piers, even on a turn.
        lanes = [((east+1125, v+154), (east+1125, v+1130)),
                 ((east+800, v-1660), (east+800, v-826)),
                 ((east+650, v+1210), (east+650, v+2150))]
        for key, start, end, boundary in (('west', 40, south-80, -598),
                                          ('south', 50, east-55, south+616),
                                          ('north', 85, east-170, -627)):
            if key in satellites:
                satellite = satellites[key][1]
                boundary = (min(c[0] for c in satellite)-610 if key == 'west' else
                            min(c[1] for c in satellite)-620 if key == 'north'
                            else max(c[3] for c in satellite)+620)
            mid = _mid(start, end)
            for lo, hi in ((start, mid-142), (mid+142, end)):
                if key == 'west':
                    lanes.append(((boundary, lo), (boundary, hi)))
                else:
                    lanes.append(((lo, boundary), (hi, boundary)))
        self.sea_lanes = [(project(*p), project(*q)) for p, q in lanes]
