import math
import os
import unittest

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame
from src.core.city_gen import MapGen
from src.core.aviation import Airport, PERIOD, RUNWAY, STAND
from src.ui.marks import DAY, NIGHT
from src.ui.ribbon import Ribbon
from src.core.living_world import LivingWorld
from src.core.daylight import Daylight
from src.core.graph import Node, Road, distance
from src.core.traffic import Traffic, Vehicle, signal
from src.core.railway import Railway
from src.algorithm.pathfinder import run_astar_anim
from src.renderer.camera import Camera
from src.ui.title_screen import TitleScreen
from src.core.weather import Weather
from src.mapgen.building_renderer import BuildingRenderer
from src.renderer.coastal_art import make_basis_at


class TestLivingWorldAndAssets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not pygame.get_init():
            pygame.init()

    def test_living_world_initializes_and_animates(self):
        city = MapGen(444).compile_graph()
        lw = LivingWorld(city)

        coast = lw.coast
        moving = [coast.ships[0],coast.planes[0],coast.heli,coast.birds[0],coast.clouds[0]]
        initial = [(obj['x'],obj['y']) for obj in moving]
        phases = set()
        sprayed = breached = splashed = False
        for _ in range(150):
            lw.update(.1)
            whale = coast.whale
            phases.add(whale['phase'])
            sprayed |= whale['spout'] > 0
            breached |= whale['z'] > 0 and whale['phase']=='breach'
            splashed |= bool(whale['splashes'])
        for point,obj in zip(initial,moving):
            self.assertNotEqual(point,(obj['x'],obj['y']))
        self.assertTrue(sprayed and breached and splashed)
        self.assertTrue({'breach','dive','cruise'} <= phases)

    def test_airport_rotates_gates_and_follows_the_runway(self):
        field = Airport(dict(x=210,y=170,width=1100))
        previous = {p['gate']:(p['u'],p['v'],0) for p in field.planes}
        departures,landings,returns = set(),set(),set()
        for tick in range(math.ceil(PERIOD*3*20)+1):
            field.update(tick/20)
            self.assertLessEqual(sum(p['state']!='parked' for p in field.planes),1)
            for plane in field.planes:
                gate = plane['gate']
                u,v,h = plane['u'],plane['v'],plane['height']
                old = previous[gate]
                self.assertLess(math.dist(old,(u,v,h)),10)
                previous[gate] = u,v,h
                if plane['state']=='parked':
                    self.assertEqual((u,v,h),(gate,STAND,0))
                    if gate in landings:
                        returns.add(gate)
                if plane['state'] in ('approach','takeoff','landing'):
                    self.assertAlmostEqual(v,RUNWAY)
                    self.assertAlmostEqual(plane['ang'],math.atan2(.5,1))
                    self.assertGreater(u,old[0])
                if plane['state']=='takeoff' and h>0:
                    self.assertGreater(u,0)
                    departures.add(gate)
                if plane['state']=='landing':
                    self.assertIn(gate,departures)
                    self.assertEqual(h,0)
                    self.assertEqual(plane['gear'],1)
                    landings.add(gate)
        self.assertEqual(returns,{p['gate'] for p in field.planes})

    def test_navigation_contrast_is_independent_of_city_time(self):
        controls = Ribbon(420,340)
        clock = Daylight()
        clock.select('night')
        self.assertIs(controls.palette(clock),NIGHT)
        for appearance,expected in (('light',DAY),('dark',NIGHT),('auto',NIGHT)):
            controls.click(controls.theme.center)
            rect = next(r for k,_,_,r in controls.menu_items['theme'] if k=='theme:'+appearance)
            self.assertEqual(controls.click(rect.center),'theme:'+appearance)
            controls.appearance = appearance
            self.assertIs(controls.palette(clock),expected)
        clock.select('day')
        self.assertIs(controls.palette(clock),DAY)

    def test_plaza_changes_without_waiting_for_snow_to_melt(self):
        weather = Weather()
        weather.select('winter')
        weather.advance(.5)
        self.assertEqual(weather.plaza,'snowfall')
        weather.advance(weather.SETTLE)
        self.assertEqual(weather.plaza,'winter')
        for season in ('rain','summer','spring'):
            weather.select(season)
            weather.advance(.1)
            self.assertEqual(weather.plaza,season)
            self.assertNotIn('Natal',weather.plaza_name)

    def test_train_stops_then_reverses_on_land(self):
        city = MapGen(444).compile_graph()
        rail = Railway(city)
        main = city['islands'][0]
        path = city['rail_path']
        chord = sum(distance(a,b) for a,b in zip(rail.stations,rail.stations[1:]))
        self.assertGreater(path.length,chord)
        self.assertEqual([p[2] for p in rail.stations],['Bandara','Sentral','Pelabuhan'])
        visits = []
        for _ in range(1100):
            rail.update(.1)
            p,axis = path.pose(rail.position)
            self.assertTrue(main.is_point_inside(p))
            if rail.dwell > 0:
                self.assertEqual(rail.speed,0)
                i = min(range(len(rail.stations)),key=lambda j: distance(p,rail.stations[j]))
                self.assertAlmostEqual(distance(p,rail.stations[i]),0)
                for ds in (-135,135):
                    _,bearing = path.pose(rail.position+ds)
                    self.assertAlmostEqual(axis[0]*bearing[1]-axis[1]*bearing[0],0)
                if not visits or visits[-1]!=i:
                    visits.append(i)
        self.assertEqual(visits[:5],[0,1,2,1,0])

    def test_red_light_queue_and_safe_restart(self):
        traffic = Traffic(MapGen(444).compile_graph())
        lane = next(l for l in traffic.lanes.values() if l.dst.signal is not None and l.length>400)
        traffic.vehicles.clear()
        for queue in traffic.queues.values():
            queue.clear()
        traffic.time = next(i for i in range(12) if signal(lane.dst,lane.axes[-1],i)=='red'
                            and signal(lane.dst,lane.axes[-1],i+4)=='red')
        front = Vehicle(lane,lane.length-40,'bus',(233,188,45),134,78)
        back = Vehicle(lane,lane.length-188,'car',(128,187,45),156,124)
        traffic.vehicles.extend((front,back))
        traffic.queues[lane].extend((front,back))
        for _ in range(120):
            traffic.update(1/30)
            self.assertGreaterEqual(front.s-back.s,front.gap(back)-.0001)
        self.assertTrue(front.waiting and back.waiting)
        self.assertAlmostEqual(front.s,lane.length)
        self.assertFalse(traffic.reservations)
        traffic.update(4)
        self.assertTrue(front.bend is not None or front.lane is not lane)

    def test_probe_follows_same_phases_and_queues_as_traffic(self):
        a,b,c,d = Node(0,0),Node(600,300),Node(1200,600),Node(1200,0)
        b.signal = 6
        for end in (a,c,d):
            e = Road(b,end)
            b.edges.append(e)
            end.edges.append(e)
        city = dict(nodes=[a,b,c,d],seed=33,edge_curves={})
        t = Traffic(city)
        for q in t.queues.values():
            q.clear()
        t.vehicles.clear()
        _,plan,_,_,_ = run_astar_anim(a,c,city['nodes'],city['edge_curves'],lanes=t.lanes)
        self.assertTrue(t.enter_route(plan,plan[0]['end']-.15))
        t.update(2,True)
        self.assertTrue(t.player.waiting)
        self.assertAlmostEqual(t.player.progress,plan[0]['end'])
        t.update(7,True)
        self.assertGreater(t.player.progress,plan[0]['end'])
        t.remove_player()
        self.assertFalse(t.reservations)

    def test_automatic_lighting_is_continuous_and_manual_time_can_resume(self):
        clock = Daylight()
        self.assertEqual(clock.mode,'auto')
        start = clock.hour
        lights = []
        for _ in range(240):
            previous = clock.tint
            clock.advance(clock.PERIOD/240)
            lights.append(clock.intensity)
            self.assertLess(max(abs(a-b) for a,b in zip(previous,clock.tint)),20)
        self.assertAlmostEqual(start,clock.hour)
        self.assertEqual((min(lights),max(lights)),(0,1))
        clock.select('night')
        clock.advance(37)
        self.assertEqual(clock.intensity,1.0)
        clock.select('auto')
        clock.advance(clock.PERIOD/2)
        self.assertEqual(clock.intensity,0.0)

    def test_zoom_preserves_the_point_under_the_cursor(self):
        cam = Camera(900,600)
        cam.focus(1362,-736,.34,instant=True)
        p = (631,477)
        anchor = cam.screen_to_world(*p)
        cam.magnify(2.4,p)
        for _ in range(70):
            cam.advance(1/60)
            self.assertLess(distance(anchor,cam.screen_to_world(*p)),.001)
        self.assertAlmostEqual(cam.zoom,.34*2.4)

    def test_park_shade_falls_on_the_lawn_not_the_adjacent_street(self):
        screen = pygame.Surface((720,400))
        cam = Camera(*screen.get_size())
        cam.focus(0,0,1,instant=True)
        renderer = BuildingRenderer(screen,cam)
        self.addCleanup(renderer.atlas.file.close)
        park = dict(type='Taman',x=0,y=0,variant=0,width=540)
        renderer.prepare(dict(seed=12,buildings=[park]),False)

        def ground(night=0,rain=0):
            screen.fill((230,220,204))
            renderer.draw_ground(night,rain,0)
            return screen.copy()

        unlit,day,wet = ground(night=1),ground(),ground(rain=1)
        dry_drop = wet_drop = 0
        for y in range(0,400,4):
            for x in range(0,720,4):
                base = unlit.get_at((x,y)).r
                shade = base-day.get_at((x,y)).r
                if abs(x-360)+2*abs(y-200)>276:
                    self.assertEqual(shade,0,(x,y))
                else:
                    dry_drop += shade
                    wet_drop += base-wet.get_at((x,y)).r
        self.assertGreater(dry_drop,wet_drop)
        self.assertGreater(wet_drop,0)
    def test_civic_lights_are_visible_and_switch_off_in_daylight(self):
        screen = pygame.Surface((600,700),pygame.SRCALPHA)
        cam = Camera(*screen.get_size())
        cam.focus(0,-145,1,instant=True)
        renderer = BuildingRenderer(screen,cam)
        self.addCleanup(renderer.atlas.file.close)
        for i,kind in enumerate(('MenaraJam','Masjid','Taman','Bandara','Sekolah','AlunAlun')):
            with self.subTest(kind=kind):
                b = dict(type=kind,x=0,y=0,variant=0,width=432)
                city = dict(buildings=[b],seed=i)
                screen.fill((0,0,0,0))
                renderer.prepare(city,True)
                renderer.illuminate(1)
                self.assertGreater(pygame.mask.from_surface(screen,32).count(),25)
                renderer.prepare(city,False)
                screen.fill((0,0,0,0))
                renderer.illuminate(1)
                self.assertEqual(screen.get_bounding_rect().width,0)

    def test_snow_accumulates_and_thaws_before_the_ground_changes(self):
        weather = Weather()
        for season in ('summer','rain'):
            weather.advance(weather.DURATION)
            self.assertEqual(weather.ground,season)
        self.assertGreater(weather.rain,0)
        weather.select('winter')
        weather.advance(1)
        self.assertNotEqual(weather.ground,'winter')
        weather.advance(weather.SETTLE)
        self.assertEqual((weather.rain,weather.ground),(0,'winter'))
        weather.select('summer')
        weather.advance(1)
        self.assertEqual(weather.ground,'winter')
        weather.advance(7)
        self.assertEqual((weather.ground,weather.snow),('summer',0))
        weather.select('auto')
        weather.advance(weather.DURATION)
        self.assertEqual(weather.season,'rain')

    def test_ship_hull_and_beam_match_the_perspective_of_a_quay(self):
        for a in (0,math.atan2(.5,1),math.pi/2,math.atan2(-.5,-1)):
            _,_,fx,fy,rx,ry,ux,uy = make_basis_at(0,0,1,a)
            self.assertAlmostEqual(math.atan2(fy,fx),a)
            self.assertAlmostEqual(fx*rx+4*fy*ry,0)
            self.assertAlmostEqual(math.hypot(fx,2*fy),1)
            self.assertAlmostEqual(math.hypot(rx,2*ry),1)
            self.assertEqual((ux,uy),(0,-1))

    def test_realistic_house_stadium_airport_proportions(self):
        city = MapGen(444).compile_graph()
        by_type = {}
        for b in city['buildings']:
            by_type.setdefault(b['type'], []).append(b)
        self.assertIn('Stadion', by_type)
        self.assertIn('Bandara', by_type)
        self.assertIn('PelabuhanMarina', by_type)
        w_house = max(b['width'] for b in city['buildings'] if b['type'] in ('RumahA','RumahB','RumahC','RumahD'))
        w_stad = by_type['Stadion'][0]['width']
        w_band = by_type['Bandara'][0]['width']
        self.assertGreater(w_band, w_stad)
        self.assertGreater(w_stad, 2*w_house)
        self.assertLessEqual(w_stad / max(1.0, w_house), 5.5)

    def test_game_title_screen_renders_and_handles_clicks(self):
        ts = TitleScreen(1400, 860)
        surf = pygame.Surface((1400, 860), pygame.SRCALPHA)
        ts.draw(surf,DAY)
        self.assertTrue(ts.active)
        act = ts.handle_click(*ts._btn_rects['start'].center)
        self.assertEqual(act, 'transition')
        self.assertTrue(ts.exiting)
