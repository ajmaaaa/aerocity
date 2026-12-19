"""World clock, transport and depth-ordered street scene."""
import random
import pygame
from assets.components.harbor import draw_hoist
from src.core.coastal_life import CoastalLife
from src.core.graph import offset
from src.core.lanes import Track, oriented, STOP
from src.core.railway import Railway
from src.core.traffic import Traffic
from src.renderer import street_life as street
from src.renderer.vehicles import draw_car


class LivingWorld:
    def __init__(self, city):
        self.city = city
        self.enabled = True
        self.time_sec = 0.0
        self.coast = CoastalLife(city)
        self.rail = Railway(city)
        self.traffic = Traffic(city)
        self.lamps = []
        self.pedestrians = []
        self.signals = []
        self._heads = ([],[])
        self._bridges = [[],[]]
        self._tower = None
        self._signals = ([],[])
        self._lit_cars = []
        self._wheel = None
        self._layers = [[], []]
        self._moving = [[], []]
        self._view = None
        r = random.Random(city['seed']+731)
        for edge in city['edges']:
            if edge.kind == 'bridge':
                continue
            track = Track(oriented(edge,edge[0],city['edge_curves']))
            if track.length < 285:
                continue
            count = max(1,round((track.length-150)/310))
            for i in range(count):
                p,axis = track.sample(120+(track.length-240)*(i+.5)/count)
                side = 1 if i%2 else -1
                self.lamps.append((offset(p,axis,0,side*(edge.half_width+24)),axis,side))
            for _ in range(r.randint(1, 2)):
                shirt = r.choice(((215,105,65),(251,204,93),(59,121,120),(241,228,198),(126,89,111)))
                self.pedestrians.append((track,r.choice((-1,1))*(edge.half_width+15),
                                         r.uniform(12,22),r.uniform(0,2),shirt))
        for lane in self.traffic.lanes.values():
            if lane.dst.signal is not None:
                axis = lane.axes[-1]
                point = offset(lane.dst.point,axis,-STOP+21,lane.road.half_width+11)
                self.signals.append((lane.dst,axis,point))

    def update(self, dt, drive=False):
        if self.enabled:
            self.time_sec += dt
            self.coast.update(dt)
            self.rail.update(dt)
        if self.enabled or drive:
            self.traffic.update(dt,drive)

    def _prepare(self, cam, buildings, lit, weather):
        # Keep both depth bands in sync with the visible tiles and their light
        # mask. Drop references before decoding a new view, not a frame later.
        view = cam.cam_x,cam.cam_y,cam.zoom,cam.sw,cam.sh,lit,weather.ground,weather.plaza,cam.zooming
        if self._view == view:
            return
        self._view = view
        for layer in self._layers:
            layer.clear()
        self._wheel = self._tower = None
        for y,pic,b,rect in buildings.prepare(self.city,lit,weather.ground,weather.plaza):
            if b['type']=='MenaraJam':
                self._tower = b
            layer = self._layers[self.rail.path.foreground(b['x'],y)]
            if rect is None:
                layer.append((y,pic,b))
                if pic=='Bianglala':
                    self._wheel = b
                continue
            # Batch adjacent static sprites. Keep their individual depth keys
            # so a moving car can pass between neighbouring trees and houses.
            if not layer or layer[-1][2] is not None or len(layer[-1][1])>=24:
                layer.append(([],[],None))
            depths,sprites,_ = layer[-1]
            depths.append(y)
            sprites.append((pic,rect,None,pygame.BLEND_PREMULTIPLIED))
        for group in (*self._heads,*self._signals):
            group.clear()
        z = cam.zoom
        # Cache the two cable planes only when they are small. Close views
        # are drawn clipped, rather than retaining a pair of large buffers.
        for front,images in enumerate(self._bridges):
            images.clear()
            if z<.36:
                for bridge in self.city['bridges']:
                    image = street.bridge(buildings.screen,cam,bridge,front)
                    if image:
                        images.append(image)
        if lit:
            for bridge in self.city['bridges']:
                street.bridge_lights(buildings.windows,cam,bridge,1)
            self.rail.station_lights(buildings.windows,cam,buildings)
        if lit or z >= .24:
            for p,axis,side in self.lamps:
                x,y = cam.world_to_screen(*p)
                if -50 < x < cam.sw+50 and -30 < y < cam.sh+100*z:
                    tip = cam.world_to_screen(*offset(p,axis,0,-side*15))
                    head = tip[0],tip[1]-57*z
                    # A pole behind a building can have a visible tip above
                    # the roofline. Its stem still belongs behind the roof.
                    front = not (buildings.occluded(x,y,p[1]) or buildings.occluded(*head,p[1]))
                    if z >= .24:
                        self._heads[front].append(((x,y),head))
                        if z>=.45 and not cam.zooming:
                            pic,(u,v) = street.post_shadow(round(z*57),round(tip[0]-x),round(tip[1]-y))
                            buildings.shadows.append((pic,(round(x)-u,round(y)-v)))
                    if lit and not buildings.occluded(*head,p[1]):
                        if not buildings.occluded(x,y,p[1]):
                            street.glow(buildings.windows,(x,y),z*82,1,flat=True)
                        street.glow(buildings.windows,head,z*39,1)
                        pygame.draw.circle(buildings.windows,(255,216,142),head,max(1,round(z*3.6)))
        for node,axis,p in self.signals:
            x,y = cam.world_to_screen(*p)
            if -10 < x < cam.sw+10 and -10 < y < cam.sh+75*z:
                front = not (buildings.occluded(x,y,p[1]) or buildings.occluded(x,y-50*z,p[1]))
                self._signals[front].append((node,axis,p))
                if z>=.45 and not cam.zooming:
                    pic,(u,v) = street.post_shadow(round(z*66),0,0,True)
                    buildings.shadows.append((pic,(round(x)-u,round(y)-v)))

    def _draw_bridges(self,screen,cam,front):
        if cam.zoom<.36:
            screen.blits(self._bridges[front],False)
        else:
            for bridge in self.city['bridges']:
                street.bridge(screen,cam,bridge,front)

    def _objects(self,screen,cam,light):
        moving = self._moving
        for cars in moving:
            cars.clear()
        self._lit_cars.clear()
        pad = 58*cam.zoom
        for car in self.traffic.vehicles:
            pt,axis = car.pose
            x,y = cam.world_to_screen(*pt)
            if not -pad < x < cam.sw+pad or not -pad < y < cam.sh+pad:
                continue
            moving[self.rail.path.foreground(*pt,25)].append((pt[1],car,pt,axis))
            if light > .12:
                self._lit_cars.append((car,pt,axis))
        for i,layer in enumerate(self._layers):
            if i:
                self.rail.draw(screen,cam,light)
            cars = moving[i]
            cars.sort(key=lambda item:item[0], reverse=True)
            for y,pic,b in layer:
                if b is None:
                    while cars and cars[-1][0]<=y[0]:
                        _,car,pt,axis = cars.pop()
                        draw_car(screen,cam,car,pt,axis)
                    if not cars or cars[-1][0]>y[-1]:
                        screen.blits(pic,False)
                        continue
                    for depth,(image,rect,_,flag) in zip(y,pic):
                        while cars and cars[-1][0]<=depth:
                            _,car,pt,axis = cars.pop()
                            draw_car(screen,cam,car,pt,axis)
                        screen.blit(image,rect,special_flags=flag)
                    continue
                while cars and cars[-1][0]<=y:
                    _,car,pt,axis = cars.pop()
                    draw_car(screen,cam,car,pt,axis)
                if pic=='Hoist':
                    draw_hoist(screen,cam,(b['x'],y),self.time_sec)
                elif pic=='Apron':
                    self.coast.draw_apron(screen,cam,light)
                elif pic=='Bianglala':
                    street.draw_wheel(screen,cam,b,self.time_sec)
                else:
                    street.turbine(screen,cam,b,self.time_sec)
            for _,car,pt,axis in reversed(cars):
                draw_car(screen,cam,car,pt,axis)

    def draw(self,screen,cam,buildings,clock,weather):
        k = clock.intensity
        t,z = self.time_sec,cam.zoom
        self._prepare(cam,buildings,k>0,weather)
        sunlight = buildings.draw_ground(k,weather.rain,weather.snow)
        if sunlight:
            self.coast.draw_air_shadows(screen,cam,sunlight)
        self._draw_bridges(screen,cam,False)
        if z >= .28:
            for track,side,speed,phase,shirt in self.pedestrians:
                street.walker(screen,cam,track,side,speed,phase,shirt,t)
        for base,head in self._heads[0]:
            street.lamp(screen,base,head,z)
        for node,axis,p in self._signals[0]:
            street.signal_head(screen,cam,node,axis,p,self.traffic.time)
        self.rail.minutes = clock.hour*60
        self._objects(screen,cam,k)
        for base,head in self._heads[1]:
            street.lamp(screen,base,head,z)
        self._draw_bridges(screen,cam,True)
        tint = clock.tint
        if weather.grade != (255,255,255):
            tint = tuple(round(a*b/255) for a,b in zip(tint,weather.grade))
        if tint != (255,255,255):
            screen.fill(tint,special_flags=pygame.BLEND_RGB_MULT)
        if k>0:
            buildings.illuminate(k)
            self.rail.train_lights(screen,cam,k,buildings)
            if self._wheel:
                street.wheel_lights(screen,cam,self._wheel,t,k,buildings)
            for car,point,axis in self._lit_cars:
                for f in (-1,1):
                    x,y = cam.world_to_screen(*offset(point,axis,f*car.length*.46))
                    p = x,y-7*z
                    if buildings.occluded(*p):
                        continue
                    color = (255,233,166) if f>0 else (255,88,54)
                    if f>0 or car.waiting:
                        street.glow(screen,p,z*21,k,color)
                    pygame.draw.circle(screen,color,p,max(1,round(z*2.1)))
        if self._tower is not None:
            street.tower_clock(screen,cam,self._tower,clock.hour,buildings)
        for node,axis,p in self._signals[1]:
            street.signal_head(screen,cam,node,axis,p,self.traffic.time)
        street.beacon(screen,cam,self.city['lighthouse'],t,k)
        self.coast.draw_sky(screen,cam,clock.atmo)
