import unittest
from collections import Counter

from assets.components.terrain import contains
from src.core.city_gen import MapGen, HOUSES
from src.core.coastal_life import CoastalLife
from src.core.graph import distance, offset, unproject
from src.core.lanes import Track, oriented


class TestMapGen(unittest.TestCase):
    def test_city_generation(self):
        generator = MapGen(123)
        entities = generator.generate()
        kinds = Counter(e.__class__.__name__ for e in entities)
        self.assertGreaterEqual(kinds['Pulau'],2)
        self.assertEqual(kinds['RoadSegment'],len(generator.edges))
        self.assertEqual(kinds['BasePlatform'],len(generator.blocks))
        self.assertTrue(generator.roundabouts)
        self.assertTrue(any(b['type'] in HOUSES for b in generator.buildings))
        self.assertTrue(any(b['type'].startswith('Pohon') for b in generator.buildings))

    def test_every_junction_can_reach_and_leave_port(self):
        for seed in (11,12,13,44,321,444,1001):
            city = MapGen(seed).compile_graph()
            self.assertTrue(any(e.one_way for e in city['edges']))
            self.assertTrue(all(not e.one_way for e in city['bridges']))
            for reverse in (False,True):
                stack = [city['harbor_gate']]
                seen = set(stack)
                while stack:
                    for _,other in stack.pop().connections(reverse):
                        if other not in seen:
                            stack.append(other)
                            seen.add(other)
                self.assertEqual(set(city['nodes']),seen,(seed,reverse))

    def test_road_surface_on_land_except_bridge(self):
        for seed in (11,12,13,321,444,999):
            city = MapGen(seed).compile_graph()
            land = city['islands'][:len(city['bridges'])+1]
            for edge in city['edges']:
                a,b = edge
                island = next(i for i in land if i.is_point_inside(a.point))
                if edge.kind == 'bridge':
                    other = next(i for i in land if i.is_point_inside(b.point))
                    self.assertIsNot(island,other)
                    continue
                road = Track(oriented(edge,a,city['edge_curves']))
                for i in range(11):
                    p,d = road.sample(road.length*i/10)
                    for side in (-1,1):
                        curb = offset(p,d,0,side*(edge.half_width+9))
                        self.assertTrue(island.is_point_inside(curb),(seed,curb))

    def test_quay_straddles_shore_and_sea_lanes_are_clear(self):
        for seed in (12,15,113,444):
            city = MapGen(seed).compile_graph()
            counts = Counter(b['type'] for b in city['buildings'])
            for kind in ('Pelabuhan','PelabuhanMarina','Mercusuar'):
                self.assertEqual(counts[kind],1)
            shore = city['islands'][0]
            self.assertTrue(shore.is_point_inside(city['harbor_gate'].point))
            self.assertFalse(contains(shore.sand,city['lighthouse']))
            self.assertLess(distance(city['harbor'],city['rail_stops'][-1]),600)
            self.assertGreater(distance(city['harbor'],city['lighthouse']),800)
            for b in city['buildings']:
                if b['type'] in ('Pelabuhan','PelabuhanMarina'):
                    p = b['x'],b['y']
                    self.assertTrue(shore.is_point_inside((p[0]-120,p[1]-60)))
                    self.assertFalse(contains(shore.sand,(p[0]+240,p[1]+120)))
            sea = CoastalLife(city)
            for vessel in [sea.whale,*sea.ships]:
                path = vessel['path']
                for i in range(40):
                    p = path.at(path.total*i/40)[:2]
                    self.assertFalse(any(contains(island.sand,p) for island in city['islands']), (seed,p))

    def test_buildings_clear_asphalt_and_fill_residential_blocks(self):
        for seed in (124,321,444):
            city = MapGen(seed).compile_graph()
            roads = [(Track(oriented(e,e[0],city['edge_curves'])),e.half_width) for e in city['edges']]
            homes = [b for b in city['buildings'] if b['type'] in HOUSES]
            self.assertGreater(len(homes),10)
            self.assertGreaterEqual(len({b['type'] for b in homes}),3)
            for b in city['buildings']:
                if b['type'].startswith('Pohon') or b['type'] in ('Pelabuhan','PelabuhanMarina','Mercusuar'):
                    continue
                p = b['x'],b['y']
                clearance = min(distance(road.sample(road.closest(p))[0],p)-w for road,w in roads)
                self.assertGreater(clearance,b['width']*.28,(seed,b['type'],p))

    def test_satellite_districts_and_railway_vary_without_losing_access(self):
        patterns,alignments,wheel_sites,counts = set(),set(),set(),set()
        for seed in range(16):
            city = MapGen(seed).compile_graph()
            counts.add(len(city['bridges'])+1)
            for i,bridge in enumerate(city['bridges'],1):
                island = city['islands'][i]
                self.assertTrue(island.is_point_inside(bridge[1].point))
                uses = tuple(sorted(b.path_type for b in city['blocks'] if island.is_point_inside((b.x,b.render_y))))
                patterns.add(uses)
                self.assertIn('market',uses)
                self.assertIn('residential',uses)
            wheels = [b for b in city['buildings'] if b['type']=='Bianglala']
            self.assertEqual(len(wheels),1)
            wheel_sites.add(city['islands'][0].is_point_inside((wheels[0]['x'],wheels[0]['y'])))
            line = city['rail_path']
            middle = unproject(*city['rail_stops'][1][:2])
            alignments.add(line.uv[0][1]>middle[1])
            for a,b in zip(line.points,line.points[1:]):
                self.assertLess(a[0],b[0])
                self.assertLess(a[1],b[1])
        self.assertGreaterEqual(len(counts),2)
        self.assertGreater(max(counts),2)
        self.assertGreater(len(patterns),3)
        self.assertEqual(wheel_sites,{True,False})
        self.assertEqual(alignments,{True,False})

    def test_new_seeds_change_the_coastline_and_satellite_bearing(self):
        signatures = set()
        bearings = set()
        for seed in (11,12,13,14,15,16,17,18):
            city = MapGen(seed).compile_graph()
            main = city['islands'][0]
            signatures.add(tuple(main.grass))
            for a,b in city['bridges']:
                u,v = unproject(b.x-a.x,b.y-a.y)
                bearings.add((u<0,v<0,v>0))
        self.assertEqual(len(signatures),8)
        self.assertGreater(len(bearings),1)
